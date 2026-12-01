#!/usr/bin/python3
"""Suspend theme overrides reversibly; Vanilla is a mode, not another color palette."""
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib

NAME = 'Vanilla Gnome'
DARK_NAME = 'Vanilla Gnome Dark'
NAMES = (NAME, DARK_NAME)


def active():
    if 'gnome' not in os.environ.get('XDG_CURRENT_DESKTOP', '').lower().split(':'):
        return False
    path = Path.home() / '.local/state/oma-theme/gnome.json'
    return path.exists() and json.loads(path.read_text()).get('palette') in NAMES


def setting(text, key, value, section=None):
    if section:
        # Only own this section's key; retain comments and identically named keys elsewhere.
        match = re.search(r'(?m)^\[' + re.escape(section) + r'\][^\n]*\n?', text)
        if match is None:
            return text + ('\n' if text and not text.endswith('\n') else '') + f'[{section}]\n{key}={value}\n'
        following = re.search(r'(?m)^\[', text[match.end():])
        end = match.end() + following.start() if following else len(text)
        body = setting(text[match.end():end], key, value)
        header = text[:match.end()]
        return header + ('' if header.endswith('\n') else '\n') + body + text[end:]
    pattern = r'(?m)^' + re.escape(key) + r'\s*=.*$'
    updated, count = re.subn(pattern, lambda _: key + '=' + value, text)
    if not count:
        updated = key + '=' + value + '\n' + updated
    return updated


def plan(e, directory, dark=False):
    from gi.repository import Gio
    original = e.selection()
    name = original.get('palette')
    if name in NAMES:
        name = original.get('previous_palette', 'oma Gruvbox')
    if name not in e.palettes():
        name = 'oma Gruvbox'
    generated, _, _ = e.stage_palette(name, directory, desktop='niri')
    outputs = {path: b'/* Vanilla Gnome: no palette override. */\n'
               for path in generated if path.suffix == '.css'}
    for relative in ('.config/kitty/themes/noctalia.conf', '.config/alacritty/themes/noctalia.toml',
                     '.config/foot/themes/noctalia'):
        path = e.HOME / relative
        if path.exists():
            outputs[path] = b''
    outputs[e.HOME / '.local/state/omarchy/current/theme/colors.toml'] = None
    outputs[e.HOME / '.local/state/omarchy/current/theme/zotero-pdf-theme.json'] = b'{"enabled":false}\n'
    for version in (3, 4):
        path = e.HOME / f'.config/gtk-{version}.0/settings.ini'
        text = e.planned_text(path, '[Settings]\n')
        for key, value in {'gtk-theme-name': 'Adwaita-dark' if dark and version == 3 else 'Adwaita', 'gtk-icon-theme-name': 'Adwaita',
                           'gtk-application-prefer-dark-theme': 'true' if dark else 'false',
                           'gtk-font-name': Gio.Settings.new(e.SCHEMA).get_default_value('font-name').unpack()}.items():
            text = setting(text, key, value, 'Settings')
        outputs[path] = text.encode()
    # Qt appearance belongs to the maintained adapters. Their neutral Fusion
    # light/dark palettes are journaled independently, like other enrolled apps.
    # Application profiles (including Zed) and native GTK content settings are
    # suspended by refresh_integrations below, with independent per-app journals.
    # Do not put their settings in this global file-only suspension plan.
    tui = e.HOME / '.config/opencode/tui.json'
    if tui.exists():
        data = json.loads(e.planned_text(tui))
        data.pop('theme', None)
        outputs[tui] = (json.dumps(data, indent=2) + '\n').encode()
    codex = e.HOME / '.codex/config.toml'
    if codex.exists():
        text = e.planned_text(codex)
        expected = copy.deepcopy(tomllib.loads(text))
        desktop = expected.get('desktop', {})
        for key in ('appearanceTheme', 'appearanceDarkChromeTheme', 'appearanceLightChromeTheme'):
            desktop.pop(key, None)
        # Remove only appearance tables/keys; never print any other configuration.
        text = re.sub(r'(?ms)^\[desktop\.appearance(?:Dark|Light)ChromeTheme(?:\.[^\]]+)?\][^\n]*\n.*?(?=^\[|\Z)', '', text)
        def remove_key(text, table, key):
            pattern = r'(?ms)(^\[' + re.escape(table) + r'\][^\n]*\n)(.*?)(?=^\[|\Z)'
            return re.sub(pattern, lambda match: match[1] + re.sub(r'(?m)^' + re.escape(key) + r'\s*=.*\n?', '', match[2]), text)
        text = remove_key(text, 'desktop', 'appearanceTheme')
        if expected.get('tui', {}).get('theme') == 'noctalia':
            expected['tui'].pop('theme')
            text = remove_key(text, 'tui', 'theme')
        if tomllib.loads(text) != expected:
            raise ValueError('Unexpected non-theme Codex configuration change')
        outputs[codex] = text.encode()
    fastfetch = e.HOME / '.config/fastfetch/config.jsonc'
    if fastfetch.exists():
        text = re.sub(r'\s*// BEGIN NOCTALIA ROLE COLORS.*?// END NOCTALIA ROLE COLORS\n?', '\n', e.planned_text(fastfetch), flags=re.S)
        outputs[fastfetch] = text.encode()
    starship = Path(os.environ.get('STARSHIP_CONFIG', e.HOME / '.config/starship.toml')).expanduser()
    if starship.exists():
        text = re.sub(r'(?ms)^# >>> NOCTALIA STARSHIP PALETTE >>>\n.*?^# <<< NOCTALIA STARSHIP PALETTE <<<\n?', '', e.planned_text(starship))
        text = re.sub(r'(?m)^palette\s*=\s*["\']noctalia["\']\s*\n?', '', text)
        tomllib.loads(text)
        outputs[starship] = text.encode()
    btop = e.HOME / '.config/btop/btop.conf'
    if btop.exists():
        outputs[btop] = setting(e.planned_text(btop), 'color_theme', '"Default"').encode()
    # YAMIS-only aliases have no Adwaita counterpart; use each web app's original icon.
    for launcher in (e.HOME / '.local/share/applications').glob('org.chromium.Chromium.chrome-*-Default.desktop'):
        icon_name = launcher.stem.removeprefix('org.chromium.Chromium.')
        icon = e.HOME / '.var/app/org.chromium.Chromium/data/icons/hicolor/512x512/apps' / (icon_name + '.png')
        if icon.is_file():
            outputs[launcher] = setting(e.planned_text(launcher), 'Icon', str(icon), 'Desktop Entry').encode()
    return outputs


def json_restore(before, base, current):
    """Undo our semantic JSON edits while retaining unrelated subsequent settings."""
    if before == base:
        return current
    if isinstance(before, dict) and isinstance(base, dict) and isinstance(current, dict):
        result = copy.deepcopy(current)
        for key in before.keys() | base.keys():
            if before.get(key) == base.get(key) and (key in before) == (key in base):
                continue
            if key not in before:
                result.pop(key, None)
            elif key not in base:
                result[key] = copy.deepcopy(before[key])
            else:
                result[key] = json_restore(before[key], base[key], current.get(key))
        return result
    if all(isinstance(value, list) for value in (before, base, current)):
        result = [value for value in current if value not in base or value in before]
        return result + [value for value in before if value not in base and value not in result]
    return copy.deepcopy(before)


def resume_plan(e):
    directory = e.STATE / 'vanilla-suspended'
    manifest = directory / 'applied.json'
    if not manifest.exists():
        return {}
    before = {record['path']: record for record in json.loads(e.planned_text(directory / 'files.json'))}
    outputs = {}
    for record in json.loads(e.planned_text(manifest)):
        path = Path(record['path'])
        previous = before[str(path)]
        original = e.planned_bytes(directory / previous['file']) if previous['exists'] else None
        default = e.planned_bytes(directory / ('default-' + previous['file'])) if record['exists'] else None
        current = e.planned_bytes(path)
        if current == default:
            outputs[path] = original
        elif original == default:
            continue
        elif path.suffix == '.json' and all(value is not None for value in (original, default, current)):
            data = json_restore(json.loads(original), json.loads(default), json.loads(current))
            outputs[path] = (json.dumps(data, indent=2) + '\n').encode()
        elif all(value is not None for value in (original, default, current)):
            with tempfile.TemporaryDirectory(dir=e.STATE, prefix='merge-') as temporary:
                paths = [Path(temporary) / name for name in ('current', 'default', 'custom')]
                for file, value in zip(paths, (current, default, original)):
                    file.write_bytes(value)
                merged = subprocess.run(['/usr/bin/git', 'merge-file', '-p', *map(str, paths)], capture_output=True)
                if merged.returncode:
                    raise ValueError('Theme-related settings changed while Vanilla was selected; preserving ' + str(path))
                outputs[path] = merged.stdout
        else:
            raise ValueError('Theme override changed while Vanilla was selected; preserving ' + str(path))
    return outputs


def publish(e, outputs):
    changed = set()
    for path, value in outputs.items():
        if value is None:
            if e.remove(path):
                changed.add(path)
        elif e.atomic(path, value):
            changed.add(path)
    return changed


def hook(command):
    try:
        process = subprocess.run(list(map(str, command)), capture_output=True, text=True, timeout=90, check=True)
        output = (process.stdout + process.stderr).strip()
        return {'ok': True, 'detail': output[-1500:], 'pending': 'deferred until reopen' in output}
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        return {'ok': False, 'returncode': getattr(error, 'returncode', None),
                'detail': str(getattr(error, 'stderr', '') or error)[-1500:]}


def apply_default(e, restore=False, name=NAME):
    from gi.repository import Gio
    before = e.selection()
    dark = name == DARK_NAME
    cursor = Gio.Settings.new(e.SCHEMA)
    cursor_before = [cursor.get_value(key).unpack() for key in ('cursor-theme', 'cursor-size')]
    with tempfile.TemporaryDirectory(dir=e.STATE, prefix='vanilla-render-') as temporary:
        outputs = plan(e, Path(temporary), dark=dark)
        suspended = e.STATE / 'vanilla-suspended'
        already_suspended = (suspended / 'applied.json').exists()
        transaction = e.STATE / 'transactions' / str(time.time_ns())
        extra = [e.STATE / 'gnome.json', e.HOME / '.config/gtk-4.0/gtk.css']
        e.snapshot(e.INSTALL / 'application-before', list(outputs) + extra)
        e.snapshot(suspended, list(outputs))
        e.snapshot(transaction, list(outputs) + extra)
        try:
            changed = publish(e, outputs)
            settings = e.settings_objects()
            for key in ('gtk-theme', 'icon-theme', 'color-scheme', 'accent-color',
                        'font-name', 'document-font-name', 'monospace-font-name'):
                e.set_value(e.SCHEMA, key, None)
            e.set_string('org.gnome.shell.extensions.user-theme', 'name', '')
            if dark:
                e.set_string(e.SCHEMA, 'color-scheme', 'prefer-dark')
                e.set_string(e.SCHEMA, 'gtk-theme', 'Adwaita-dark')
            if not e.restore_wallpaper(name) and not restore:
                for key in ('picture-uri', 'picture-uri-dark'):
                    e.set_value('org.gnome.desktop.background', key, None)
            Gio.Settings.sync()
            assert cursor_before == [cursor.get_value(key).unpack() for key in ('cursor-theme', 'cursor-size')]
            if e.gtk_live_reload():
                changed.add(e.HOME / '.config/gtk-4.0/gtk.css')
        except Exception:
            if getattr(e, 'ACTIVE_OPERATION', None) is None:
                e.restore_snapshot(transaction)
                if not already_suspended:
                    shutil.rmtree(suspended)
            raise
        records = {record['path']: record for record in json.loads((suspended / 'files.json').read_text())}
        applied = []
        for path, value in outputs.items():
            record = records[str(path.resolve()) if path.is_symlink() else str(path)]
            if value is not None:
                e.atomic(suspended / ('default-' + record['file']), value)
            applied.append({'path': record['path'], 'exists': value is not None})
        e.atomic(suspended / 'applied.json', json.dumps(applied, indent=2) + '\n')
        record = {'palette': name, 'desktop': 'gnome', 'changed_files': len(changed),
                  'previous_palette': before.get('palette') if before.get('palette') != name else before.get('previous_palette', 'oma Gruvbox'),
                  'shell_extension': e.shell_status(), 'transaction': str(transaction),
                  'cursor_preserved': True, 'time': time.strftime('%Y-%m-%d %H:%M:%S')}
        record = e.finish_palette(record, lambda: refresh_apps(e, name, explicit=not restore))
        e.prune_snapshots()
        return record


def refresh_apps(e, name, explicit=True, only=None):
    results = {}
    if only is None or 'kitty' in only:
        results['kitty'] = hook(['/usr/bin/pkill', '-USR1', '-x', 'kitty'])
        if results['kitty'].get('returncode') == 1:
            results['kitty'] = {'ok': True, 'detail': 'No running Kitty instance'}
    if only is None:
        results.update(e.refresh_integrations(name, explicit=explicit))
    spotify = e.HOME / '.spicetify/spicetify'
    if spotify.exists() and (only is None or 'spotify' in only):
        results['spotify'] = hook([spotify, '-q', 'restore', '--no-restart'])
        if results['spotify']['ok']:
            e.atomic(e.STATE / 'spotify-needs-apply', 'Restore saved Spicetify configuration on the next Oma/Niri application.\n')
    return results


if __name__ == '__main__':
    raise SystemExit(0 if active() else 1)
