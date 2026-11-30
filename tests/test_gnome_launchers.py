"""Session routing and journaled launchers, without starting any application."""
import json
from pathlib import Path
import shlex
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import gnome_launchers as launch
import integration_apps
import integrations


class Launchers(unittest.TestCase):
    def test_session_routing_preserves_arguments_and_app_identity(self):
        for app in launch.APPS:
            args = ['/usr/bin/flatpak', 'run', '--branch=stable', '--arch=aarch64',
                    '--socket=fallback-x11', '--nosocket=x11', app,
                    '--ozone-platform=wayland', '--app=https://example.org/a?b=c', '%U']
            self.assertEqual(launch.route(args, app, 'niri'), args)
            result = launch.route(args, app, 'GNOME:GNOME-Classic')
            self.assertIn('--arch=aarch64', result)
            self.assertIn('--app=https://example.org/a?b=c', result)
            self.assertIn('%U', result)
            self.assertIn('--socket=x11', result[:result.index(app)])
            self.assertIn('--nosocket=fallback-x11', result[:result.index(app)])
            self.assertNotIn('--socket=fallback-x11', result)
            self.assertNotIn('--nosocket=x11', result)
            self.assertIn('--ozone-platform=x11', result)
            self.assertNotIn('--ozone-platform=wayland', result)

    def test_desktop_roundtrip_idempotent_actions_and_fields_preserved(self):
        helper = Path('/home/a user/.config/oma-theme/gnome_launchers.py')
        raw = b'[Desktop Entry]\nName=Music\nIcon=spotify\nExec=/usr/bin/flatpak run com.spotify.Client %U\n\n[Desktop Action Next]\nExec=unchanged\n'
        result, args = launch.enroll(raw, 'com.spotify.Client', helper)
        self.assertEqual(launch.enroll(result, 'com.spotify.Client', helper)[0], result)
        self.assertIn(b'Icon=spotify\n', result)
        self.assertIn(b'[Desktop Action Next]\nExec=unchanged\n', result)
        line = next(line for line in result.decode().splitlines() if line.startswith('Exec='))
        self.assertEqual(shlex.split(line[5:])[5:], args)
        self.assertTrue(line.endswith(' %U'))

    def test_unsupported_launchers_preserved(self):
        for command in ('/home/me/bin/custom-browser',
                        'flatpak run org.chromium.Chromium --app-id=abc',
                        'flatpak run org.chromium.Chromium --user-data-dir=/other'):
            with self.subTest(command=command), self.assertRaises(ValueError):
                launch.command(command, 'org.chromium.Chromium')
        with self.assertRaises(ValueError):
            launch.profile(['--profile-directory=../../escape'])

    def test_listed_desktop_actions_receive_same_route(self):
        raw = b'[Desktop Entry]\nName=Browser\nActions=private;\nExec=flatpak run org.chromium.Chromium %U\n\n[Desktop Action private]\nName=Private\nExec=flatpak run org.chromium.Chromium --incognito %U\n'
        helper = Path('/home/test/.config/oma-theme/gnome_launchers.py')
        result, _ = launch.enroll(raw, 'org.chromium.Chromium', helper)
        commands = [shlex.split(line[5:]) for line in result.decode().splitlines() if line.startswith('Exec=')]
        self.assertEqual(len(commands), 2)
        self.assertTrue(all(args[1] == str(helper) for args in commands))
        self.assertIn('--incognito', commands[1])
        self.assertEqual(launch.enroll(result, 'org.chromium.Chromium', helper)[0], result)

    def test_chromium_enrollment_and_selective_recovery(self):
        with tempfile.TemporaryDirectory() as root:
            home = Path(root)
            context = integrations.Context(home, processes=lambda names: [])
            context.flatpak = lambda app: app == 'org.chromium.Chromium'
            adapter = integration_apps.GNOMELaunchers(context)
            desktop = home / '.local/share/applications/org.chromium.Chromium.chrome-example.desktop'
            desktop.parent.mkdir(parents=True)
            original = b'[Desktop Entry]\nName=Example\nExec=/usr/bin/flatpak run org.chromium.Chromium "--profile-directory=Profile 2" --app=https://example.org %U\n'
            desktop.write_bytes(original)
            prefs = home / '.var/app/org.chromium.Chromium/config/chromium/Profile 2/Preferences'
            prefs.parent.mkdir(parents=True)
            prefs.write_text(json.dumps({'browser': {'custom_chrome_frame': True}, 'keep': 1}))
            target = next(t for t in adapter.discover() if t['destination'] == str(desktop))
            tx = integrations.Transaction(context, target['key'])
            tx.app, tx.target = adapter.name, target
            adapter.enroll(target, tx, {}, 'oma Largo')
            tx.save('complete')
            changed = json.loads(prefs.read_text())
            self.assertFalse(changed['browser']['custom_chrome_frame'])
            self.assertEqual(changed['extensions']['theme']['system_theme'], 1)
            changed['keep'] = 2
            prefs.write_text(json.dumps(changed))
            integrations.restore(context, tx.directory.name)
            self.assertEqual(desktop.read_bytes(), original)
            self.assertEqual(json.loads(prefs.read_text()), {'browser': {'custom_chrome_frame': True}, 'keep': 2})

    def test_running_chromium_and_lock_refuse_enrollment(self):
        with tempfile.TemporaryDirectory() as root:
            home = Path(root)
            context = integrations.Context(home, processes=lambda names: ['running'])
            adapter = integration_apps.GNOMELaunchers(context)
            target = adapter.target('flatpak', home, app_id='org.chromium.Chromium',
                                    destination=str(home / '.local/share/applications/test.desktop'))
            with self.assertRaises(integrations.Blocked):
                adapter.guard(target)
            context.processes = lambda names: []
            lock = home / '.var/app/org.chromium.Chromium/config/chromium/SingletonLock'
            lock.parent.mkdir(parents=True)
            lock.symlink_to('host-pid')
            with self.assertRaises(integrations.Blocked):
                adapter.guard(target)
