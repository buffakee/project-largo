#!/usr/bin/python3
"""GNOME-scoped Qt platform selection; all other desktops retain their route."""
import os
import sys
import argparse


def environment(original, major):
    env = dict(original)
    if 'gnome' in env.get('XDG_CURRENT_DESKTOP', '').lower().split(':'):
        env['QT_QPA_PLATFORMTHEME'] = 'qt' + str(major) + 'ct'
        env['QT_STYLE_OVERRIDE'] = 'Fusion'
        # QtWayland's default client decoration does not consume GTK CSS. Route
        # enrolled GNOME windows through Xwayland so Mutter's GTK4 frame helper
        # owns title bars, just as it does for the existing Chromium/Spotify route.
        # Preserve explicit backend choices (including offscreen tests), and do
        # not force an unusable X11 backend in a Wayland-only/no-display session.
        if env.get('DISPLAY') and not env.get('QT_QPA_PLATFORM'):
            env['QT_QPA_PLATFORM'] = 'xcb'
    return env


def main(argv=None):
    parser = argparse.ArgumentParser(prog='project-largo qt-run', description=__doc__)
    parser.add_argument('--major', choices=(5, 6), type=int, required=True)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command:
        parser.error('Specify an application after --')
    os.execvpe(command[0], command, environment(os.environ, args.major))


if __name__ == '__main__':
    main()
