"""Portable, per-application GTK Flatpak support; no global overrides."""
import configparser
from pathlib import Path
import re

APPS = ('app.zen_browser.zen', 'org.mozilla.firefox', 'md.obsidian.Obsidian',
        'org.libreoffice.LibreOffice', 'org.chromium.Chromium', 'com.spotify.Client',
        'ai.storyteller.wordcraft')
ACCESS = ('~/.themes:ro', 'xdg-data/icons:ro',
          'xdg-config/gtk-3.0:ro', 'xdg-config/gtk-4.0:ro')


def override(raw):
    """Add only required read-only mounts, retaining unrelated keyfile text."""
    text = (raw or b'').decode('utf-8')
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str
    parser.read_string(text)
    value = parser.get('Context', 'filesystems', fallback='')
    # Escaped list entries require GLib keyfile parsing; refuse rather than alter.
    if '\\' in value:
        raise ValueError('Escaped Flatpak filesystem list requires review')
    values = [v for v in value.split(';') if v]
    for entry in ACCESS:
        base = entry.removesuffix(':ro')
        parents = {base, 'home', 'host', base.split('/')[0]}
        if any(v in {'!' + p for p in parents} for v in values):
            raise ValueError('Existing Flatpak filesystem denial requires review: ' + base)
        if not any(v in (base, base + ':ro', base + ':rw', base + ':create') for v in values):
            values.append(entry)
    line = 'filesystems=' + ';'.join(values) + ';\n'
    sections = list(re.finditer(r'(?m)^\[([^\]\r\n]+)\][ \t]*\r?$', text))
    context = next((m for m in sections if m[1] == 'Context'), None)
    if context is None:
        return (text.rstrip('\n') + ('\n\n' if text else '') + '[Context]\n' + line).encode()
    end = next((m.start() for m in sections if m.start() > context.start()), len(text))
    part = text[context.end():end]
    pattern = r'(?m)^[ \t]*filesystems[ \t]*=.*(?:\n|$)'
    if re.search(pattern, part):
        part = re.sub(pattern, lambda m: line, part, count=1)
    else:
        part = part.rstrip('\n') + '\n' + line
    return (text[:context.end()] + part + text[end:]).encode()


def safe_target(home, relative):
    home = Path(home)
    target = home / relative
    for path in (target, *target.parents):
        if path == home:
            break
        if path.is_symlink():
            raise ValueError('Review GTK support symlink: ' + str(path))
    return target


def theme_files(home, source=Path('/usr/share/themes')):
    """Copy both package themes for dark/light switches, preserving user themes."""
    outputs = {}
    for name in ('adw-gtk3', 'adw-gtk3-dark'):
        root = source / name
        dest = safe_target(home, '.themes/' + name)
        marker = dest / '.project-largo-managed'
        if not (root / 'gtk-3.0/gtk.css').is_file():
            # A migrated installation may retain its complete managed copy
            # after a package update/removal. Validate before accepting it.
            safe_target(home, str(marker.relative_to(home)))
            if (marker.is_file() and (dest / 'index.theme').is_file()
                    and (dest / 'gtk-3.0/gtk.css').is_file()
                    and (dest / 'gtk-3.0/assets').is_dir()):
                for path in dest.rglob('*'):
                    safe_target(home, str(path.relative_to(home)))
                for css in (dest / 'gtk-3.0').glob('*.css'):
                    for url in re.findall(r'url\([\s"\x27]*([^\)"\x27\s]+)', css.read_text()):
                        if ':' not in url and not url.startswith('#'):
                            asset = css.parent / url.split('#')[0]
                            if not asset.resolve().is_relative_to(dest.resolve()) or not asset.is_file():
                                raise ValueError('Incomplete managed GTK theme: ' + str(asset))
                continue
            raise FileNotFoundError('Install the adw-gtk3-theme package before GTK support setup')
        # Journal restoration removes files but may leave empty directories.
        occupied = dest.exists() and any(p.is_file() or p.is_symlink() for p in dest.rglob('*'))
        if occupied and not marker.is_file():
            raise ValueError('Preserving unmanaged user GTK theme: ' + str(dest))
        for path in sorted(root.rglob('*')):
            if not path.is_file():
                continue
            if not path.resolve().is_relative_to(root.resolve()):
                raise ValueError('GTK theme source link escapes package theme')
            target = safe_target(home, str((dest / path.relative_to(root)).relative_to(home)))
            outputs[target] = path.read_bytes()
        outputs[marker] = b'Project Largo: copied from installed adw-gtk3-theme; restore through integration journals.\n'
    return outputs
