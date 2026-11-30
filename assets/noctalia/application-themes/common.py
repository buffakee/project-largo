"""Portable, read-only helpers for optional application output planners.

Planners return bytes; the caller owns enrollment, atomic publication, snapshots
and recovery. Discovery never launches an application or creates its profile.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess


def installed(commands=(), flatpak=None, paths=()):
    if any(shutil.which(command) for command in commands):
        return True
    if any(Path(path).is_file() and os.access(path, os.X_OK) for path in paths):
        return True
    binary = shutil.which('flatpak')
    if not flatpak or not binary:
        return False
    try:
        return subprocess.run([binary, 'info', flatpak], capture_output=True,
                              timeout=10).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def target(home, relative):
    """Reject symlinked profile paths rather than modifying shared configuration."""
    home = Path(home).absolute()
    path = home / relative
    if not path.is_relative_to(home) or '..' in path.parts:
        raise ValueError('Output must stay under the selected home')
    for parent in (path, *path.parents):
        if parent.is_symlink():
            raise ValueError('Refusing symlinked application path: ' + str(parent))
        if parent == home:
            break
    return path


def validate(palette):
    if not isinstance(palette, dict) or not palette or any(
            not isinstance(c, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', c)
            for c in palette.values()):
        raise ValueError('Invalid application palette')


def mode(palette, value=None):
    if value is not None:
        if value not in ('dark', 'light'):
            raise ValueError('Mode must be dark or light')
        return value
    # Compatibility for native Noctalia post-hooks without palette metadata.
    rgb = lambda c: sum(int(c[i:i+2], 16) for i in (1, 3, 5))
    return 'dark' if rgb(palette['background']) < rgb(palette['foreground']) else 'light'


def mix(a, b, amount):
    return '#' + ''.join(f'{round(int(a[i:i+2],16)*(1-amount)+int(b[i:i+2],16)*amount):02x}'
                         for i in (1, 3, 5))


def contrast(a, b):
    def lum(c):
        values = [int(c[i:i+2], 16)/255 for i in (1, 3, 5)]
        return sum(w*(v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4)
                   for w, v in zip((.2126, .7152, .0722), values))
    x, y = sorted((lum(a), lum(b)))
    return (y+.05)/(x+.05)


def readable(color, palette, surfaces=('background', 'lighter_background', 'hover')):
    for step in range(101):
        candidate = mix(color, palette['foreground'], step/100)
        if min(contrast(candidate, palette[k]) for k in surfaces) >= 4.5:
            return candidate
    raise ValueError('No readable application palette ink')


def encode(data):
    value = (json.dumps(data, indent=2) + '\n').encode()
    if len(value) > 32768:
        raise ValueError('Application palette exceeds 32 KiB')
    return value
