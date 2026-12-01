import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import preview


class PreviewTests(unittest.TestCase):
    def test_private_environment_ignores_desktop_overrides(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
                'HOME': '/personal', 'GTK_THEME': 'Personal', 'QT_QPA_PLATFORMTHEME': 'qt6ct',
                'QT_PLUGIN_PATH': '/personal/plugins', 'DISPLAY': ':1', 'WAYLAND_DISPLAY': 'wayland-0',
                'XDG_CONFIG_HOME': '/personal/config', 'DBUS_SESSION_BUS_ADDRESS': 'unix:path=/personal/bus'}):
            env = preview.environment(directory)
            self.assertNotIn('GTK_THEME', env)
            self.assertNotIn('QT_QPA_PLATFORMTHEME', env)
            self.assertNotIn('QT_PLUGIN_PATH', env)
            self.assertNotIn('DISPLAY', env)
            self.assertNotIn('WAYLAND_DISPLAY', env)
            self.assertEqual(env['GSETTINGS_BACKEND'], 'memory')
            self.assertEqual(env['DBUS_SESSION_BUS_ADDRESS'], 'unix:path=/nonexistent')
            for key in ('HOME', 'XDG_CONFIG_HOME', 'XDG_CACHE_HOME', 'XDG_RUNTIME_DIR', 'XDG_STATE_HOME'):
                self.assertTrue(Path(env[key]).is_relative_to(directory))
            self.assertEqual(os.environ['HOME'], '/personal')

    def test_draft_resolves_memory_without_writing_state(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            state = home / 'state'
            state.mkdir()
            image = home / 'my wallpaper.png'
            image.write_bytes(b'fixture')
            memory = state / 'wallpapers.json'
            content = json.dumps({'version': 1, 'themes': {'Vanilla Gnome Dark': {
                'picture-uri-dark': image.as_uri(), 'picture-uri': '', 'picture-options': 'zoom'}}})
            memory.write_text(content)
            e = SimpleNamespace(STATE=state, HOME=home, ROOT=ROOT / 'src', presets=lambda: {'Vanilla Gnome Dark': None})
            result = preview.draft(e, 'Vanilla Gnome Dark')
            self.assertEqual(result['wallpaper'], str(image))
            self.assertEqual(result['mode'], 'dark')
            self.assertIsNone(result['definition'])
            self.assertEqual(memory.read_text(), content)
            with self.assertRaisesRegex(ValueError, 'Unknown preview'):
                preview.draft(e, 'missing')

    def test_unsaved_draft_uses_real_renderer_boundary(self):
        definition = json.loads((ROOT / 'assets/noctalia/palettes/oma Bubblegum.json').read_text())
        # Changing an unsaved draft neither needs nor creates a preset file.
        definition['dark']['mSurface'] = '#abcdef'
        tokens = {'terminal_normal_magenta': '#700070', 'terminal_normal_blue': '#000080',
                  'primary': '#ffaaaa', 'outline': '#555555'}
        qt = preview.qt_support.neutral(False)
        with tempfile.TemporaryDirectory() as directory, patch.object(preview.NoctaliaRenderer, 'render',
                return_value=(tokens, {0: b'/* rendered GTK */', 1: json.dumps(qt).encode()})) as render:
            preview.prepare(dict(definition=definition, mode='light', scale=2), ROOT / 'assets/noctalia/templates', directory)
            self.assertEqual(render.call_args.args[0]['dark']['mSurface'], '#abcdef')
            self.assertIn('--accent-color: #700070', (Path(directory) / 'gtk.css').read_text())
            self.assertEqual((Path(directory) / 'qt.conf').read_bytes(), preview.qt_support.palette(qt, 6))
            self.assertEqual(json.loads((Path(directory) / 'request.json').read_text())['scale'], 2)
            with self.assertRaisesRegex(ValueError, 'mode does not match'):
                preview.prepare(dict(definition=definition, mode='dark'), ROOT, directory)

    def test_cancelled_job_never_launches_renderer(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(preview.subprocess, 'Popen') as launch:
            job = preview.Job(dict(definition=None, mode='light'), ROOT, directory)
            job.cancel()
            self.assertIsNone(job.run())
            launch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
