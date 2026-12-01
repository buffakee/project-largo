#!/usr/bin/python3
"""Build a palette-coloured YAMIS theme from the unmodified upstream source."""
import fcntl
import configparser
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

HOME = Path.home()
ICONS = HOME / ".local/share/icons"
SOURCE = "yet-another-monochrome-icon-set"
PACKAGE_SOURCE = Path('/usr/share/icons/Project-Largo-YAMIS')
SLOTS = ("yamis-noctalia-a", "yamis-noctalia-b")
STATE = HOME / ".local/state/noctalia"
GSETTINGS = ["/usr/bin/gsettings"]
SCHEMA = "org.gnome.desktop.interface"
COMPAT_REVISION = "gnome-tray-1-opencode-square-1-ptyxis-1"


def tray_aliases(destination):
    """Expose existing artwork under GNOME symbolic names without replacing it.

    Missing artwork in a different upstream revision falls back to inheritance.
    Existing definitions win; aliases must remain internal to the generated pack.
    """
    status = destination / 'status/scalable'
    aliases = {
        # Fedora's default Terminal requests its application ID rather than
        # utilities-terminal. Keep this alias inside the generated theme.
        'org.gnome.Ptyxis': 'apps/scalable/utilities-terminal.svg',
        'bluetooth-active-symbolic': 'status/scalable/bluetooth-active.svg',
        'bluetooth-disabled-symbolic': 'status/scalable/bluetooth-disabled.svg',
        'bluetooth-disconnected-symbolic': 'status/scalable/bluetooth-offline.svg',
        'bluetooth-acquiring-symbolic': 'status/scalable/bluetooth-active.svg',
        'network-wired-symbolic': 'status/scalable/network-wired.svg',
        'network-wireless-symbolic': 'status/scalable/network-wireless.svg',
        'network-wireless-disabled-symbolic': 'status/scalable/network-wireless-off.svg',
        'audio-volume-overamplified-symbolic': 'status/scalable/audio-volume-high.svg',
        'audio-input-microphone-symbolic': 'devices/scalable/audio-input-microphone.svg',
        'camera-web-symbolic': 'devices/scalable/camera-web.svg',
        'battery-level-100-charged-symbolic': 'status/scalable/battery-full-charged-symbolic.svg',
        'screencast-stop-symbolic': 'actions/16/media-playback-stop.svg',
    }
    for name in (
        'airplane-mode', 'network-vpn', 'network-vpn-acquiring',
        'network-wired-acquiring', 'network-wired-no-route',
        'network-wireless-no-route', 'network-wireless-offline',
        'network-wireless-encrypted', 'network-error',
        'network-cellular-acquiring', 'network-cellular-connected',
        'network-cellular-signal-none', 'network-cellular-signal-low',
        'network-cellular-signal-ok', 'network-cellular-signal-good',
        'network-cellular-signal-excellent',
        'microphone-sensitivity-low', 'microphone-sensitivity-medium',
        'microphone-sensitivity-high', 'microphone-sensitivity-muted',
    ):
        aliases[name + '-symbolic'] = 'status/scalable/' + name + '.svg'
    for level in range(0, 101, 10):
        for charging in ('', '-charging'):
            aliases[f'battery-level-{level}{charging}-symbolic'] = (
                f'status/scalable/battery-{level:03d}{charging}-symbolic.svg')
    for name, relative in aliases.items():
        target = destination / relative
        if not target.resolve().is_relative_to(destination.resolve()):
            raise ValueError(f'External YAMIS tray artwork: {target}')
        if not target.is_file():
            continue
        status.mkdir(parents=True, exist_ok=True)
        directory = destination / 'apps/scalable' if name == 'org.gnome.Ptyxis' else status
        directory.mkdir(parents=True, exist_ok=True)
        alias = directory / (name + '.svg')
        if not alias.exists() and not alias.is_symlink():
            alias.symlink_to(os.path.relpath(target, directory))


def render(source, destination, accent):
    """Retain geometry, transparency, relative aliases and explicit status colours."""
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
        raise ValueError("Expected a six-digit accent colour")
    shutil.copytree(source, destination, symlinks=True,
                    ignore=shutil.ignore_patterns(".git", "icon-theme.cache"))
    for entry in destination.rglob('*'):
        if entry.is_symlink() and not entry.resolve().is_relative_to(destination.resolve()):
            raise ValueError(f'External icon alias: {entry}')
    count = 0
    for icon in destination.rglob("*.svg"):
        if icon.is_symlink():
            # Upstream aliases must resolve inside the generated theme.
            if not icon.resolve().is_relative_to(destination.resolve()):
                raise ValueError(f"External icon alias: {icon}")
            continue
        text = icon.read_text()
        # Resolve currentColor explicitly: GTK and Qt otherwise handle the
        # pack's KDE ColorScheme-Text classes differently.
        coloured = re.sub(r"\bcurrentColor\b", accent, text, flags=re.I)
        coloured = re.sub(r"#d8dee9\b", accent, coloured, flags=re.I)
        if coloured != text:
            icon.write_text(coloured)
            count += 1
    tray_aliases(destination)
    app_icons = destination / 'apps/scalable'
    app_icons.mkdir(parents=True, exist_ok=True)
    square = (f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">'
              f'<path fill="{accent}" fill-rule="evenodd" d="M6 6H42V42H6Z M14 14V34H34V14Z"/></svg>\n')
    for icon_name in ('opencode-square', 'ai.opencode.desktop'):
        icon_path = app_icons / (icon_name + '.svg')
        if icon_path.is_symlink():
            icon_path.unlink()
        icon_path.write_text(square)
    index = destination / "index.theme"
    text = index.read_text()
    text = re.sub(r"(?m)^Name=.*$", "Name=YAMIS — Project Largo", text)
    text = text.replace("FollowsColorScheme=true", "FollowsColorScheme=false")
    index.write_text(text)
    (destination / ".noctalia-accent").write_text(accent + "\n")
    (destination / '.noctalia-compat-revision').write_text(COMPAT_REVISION + '\n')
    subprocess.run(["/usr/bin/gtk-update-icon-cache", "-f", "-t", str(destination)],
                   check=True)
    return count


def main():
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / "yamis-colour.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        accent = json.loads((STATE / "yamis-colour.json").read_text())["accent"]
        current = subprocess.check_output(
            GSETTINGS + ["get", SCHEMA, "icon-theme"], text=True).strip().strip("'")
        if current not in (SOURCE, 'Project-Largo-YAMIS', *SLOTS):
            print("YAMIS: another icon theme is selected; leaving it selected")
            return
        marker = ICONS / current / ".noctalia-accent"
        revision = ICONS / current / '.noctalia-compat-revision'
        if (marker.exists() and marker.read_text().strip() == accent
                and revision.exists() and revision.read_text().strip() == COMPAT_REVISION):
            print(f"YAMIS: already using {accent}")
            return
        # Alternate two bounded output directories so applications see a real
        # theme-name change and invalidate their in-memory icon caches.
        name = SLOTS[1] if current == SLOTS[0] else SLOTS[0]
        destination = ICONS / name
        if destination.exists():
            if not (destination / ".noctalia-accent").exists():
                raise RuntimeError(f"Refusing to replace an unowned directory: {destination}")
            shutil.rmtree(destination)
        source = PACKAGE_SOURCE if (PACKAGE_SOURCE / 'index.theme').is_file() else ICONS / SOURCE
        count = render(source, destination, accent)
        for version in (3, 4):
            settings = HOME / f".config/gtk-{version}.0/settings.ini"
            parser = configparser.ConfigParser(interpolation=None)
            if settings.exists():
                parser.read_string(settings.read_text())
            if not parser.has_section('Settings'):
                text = settings.read_text() if settings.exists() else ''
                text = text.rstrip() + '\n[Settings]\ngtk-icon-theme-name=' + name + '\n'
            else:
                text = settings.read_text()
                section = re.search(r'(?m)^\[Settings\][^\n]*\n?', text)
                following = re.search(r'(?m)^\[', text[section.end():])
                stop = section.end() + following.start() if following else len(text)
                body = text[section.end():stop]
                body, matches = re.subn(r'(?m)^gtk-icon-theme-name\s*=.*(?:\n|$)',
                                      lambda _: 'gtk-icon-theme-name=' + name + '\n', body)
                if matches == 0:
                    body = 'gtk-icon-theme-name=' + name + '\n' + body
                text = text[:section.end()].rstrip('\n') + '\n' + body + text[stop:]
            settings.parent.mkdir(parents=True, exist_ok=True)
            settings.write_text(text)
        subprocess.run(GSETTINGS + ["set", SCHEMA, "icon-theme", name], check=True)
        print(f"YAMIS: applied {accent} to {count} SVGs ({name})")


if __name__ == "__main__":
    main()
