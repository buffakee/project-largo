"""Session-aware Flatpak launch routes. Never invoke a shell or edit profiles here."""
import configparser
import os
from pathlib import Path
import re
import shlex
import sys

APPS = ('com.spotify.Client', 'org.chromium.Chromium')


def command(value, app):
    args = shlex.split(value)
    if len(args) < 3 or args[0] not in ('flatpak', '/usr/bin/flatpak') or args[1] != 'run':
        raise ValueError('Only direct Flatpak launch commands are supported; preserve custom wrappers')
    if app not in args[2:]:
        raise ValueError('Launcher application identity mismatch')
    index = args.index(app, 2)
    if any(a.startswith('--user-data-dir') for a in args[index + 1:]):
        raise ValueError('Custom Chromium data directories require separate enrollment')
    if app == 'org.chromium.Chromium' and any(a.startswith('--app-id') for a in args[index + 1:]):
        raise ValueError('Installed Chromium PWAs require a reviewed URL-app launcher for native frames')
    return args


def route(args, app, desktop):
    # Original arguments and backend remain intact outside GNOME.
    if not {'GNOME', 'GNOME-Classic'}.intersection(desktop.split(':')):
        return list(args)
    index = args.index(app, 2)
    prefix = [a for a in args[:index] if a not in (
        '--socket=x11', '--nosocket=x11', '--socket=fallback-x11', '--nosocket=fallback-x11')]
    # fallback-x11 overrides x11 when Wayland is available. Explicitly disable
    # that conditional permission before forcing the GNOME X11 backend.
    prefix += ['--nosocket=fallback-x11', '--socket=x11']
    suffix = [a for a in args[index + 1:] if not a.startswith('--ozone-platform=')]
    suffix.append('--ozone-platform=x11')
    if app == 'org.chromium.Chromium':
        suffix = [a for a in suffix if not a.startswith('--gtk-version=')]
        suffix.append('--gtk-version=3')
    return prefix + [app] + suffix


def quote(value):
    # Desktop Exec uses double quotes, not shell single-quote syntax. Preserve
    # desktop field codes so the desktop launcher expands them normally.
    if value in ('%u', '%U', '%f', '%F', '%i', '%c', '%k'):
        return value
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"').replace('`', '\\`').replace('$', '\\$') + '"'


def enroll(raw, app, helper):
    text = raw.decode()
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str
    parser.read_string(text)
    entry = parser['Desktop Entry']
    value = entry['Exec']
    prefix = ['/usr/bin/python3', str(helper), '--app', app, '--']
    parsed = shlex.split(value)
    original = parsed[len(prefix):] if parsed[:len(prefix)] == prefix else command(value, app)
    command(shlex.join(original), app)
    sections = ['Desktop Entry'] + ['Desktop Action ' + action for action in
                                  entry.get('Actions', '').split(';') if action]
    for section in sections:
        parsed = shlex.split(parser[section]['Exec'])
        args = parsed[len(prefix):] if parsed[:len(prefix)] == prefix else command(parser[section]['Exec'], app)
        command(shlex.join(args), app)
        if app == 'org.chromium.Chromium' and profile(args) != profile(original):
            raise ValueError('Desktop actions targeting other Chromium profiles require separate enrollment')
        replacement = 'Exec=' + ' '.join(quote(a) for a in prefix + args)
        start = re.search(r'(?m)^\[' + re.escape(section) + r'\][ \t]*$', text)
        if start is None:
            raise ValueError('Unsupported desktop section syntax')
        end = re.search(r'(?m)^\[', text[start.end():])
        stop = start.end() + end.start() if end else len(text)
        body = text[start.end():stop]
        body, count = re.subn(r'(?m)^Exec=.*$', lambda m: replacement, body, count=1)
        if count != 1:
            raise ValueError('Ambiguous desktop Exec syntax')
        text = text[:start.end()] + body + text[stop:]
    return text.encode(), original


def profile(args):
    for index, value in enumerate(args):
        if value.startswith('--profile-directory='):
            name = value.split('=', 1)[1]
            break
        if value == '--profile-directory' and index + 1 < len(args):
            name = args[index + 1]
            break
    else:
        name = 'Default'
    if not re.fullmatch(r'[A-Za-z0-9 _-]+', name):
        raise ValueError('Unsupported Chromium profile directory')
    return name


def main():
    if len(sys.argv) < 7 or sys.argv[1] != '--app' or sys.argv[2] not in APPS or sys.argv[3] != '--':
        raise SystemExit('Use the generated Largo application launcher')
    app, args = sys.argv[2], sys.argv[4:]
    command(shlex.join(args), app)
    args = route(args, app, os.environ.get('XDG_CURRENT_DESKTOP', ''))
    os.execvp(args[0], args)


if __name__ == '__main__':
    main()
