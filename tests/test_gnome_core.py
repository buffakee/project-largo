"""GNOME consolidation: isolated publication, recovery and chrome-role checks."""
import configparser
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]


def module(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), ROOT / 'src' / (name + '.py'))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


class CoreParity(unittest.TestCase):
    def test_bubblegum_portable_mode_and_pairs(self):
        e = module('engine')
        e.NOCTALIA = ROOT / 'assets/noctalia'
        p = json.loads(e.palettes()['oma Bubblegum'].read_text())
        self.assertEqual(e.palette_mode('oma Bubblegum'), 'light')
        self.assertEqual(e.palette_mode('oma Largo'), 'dark')
        self.assertNotIn('_wallpaper', p)
        self.assertEqual(p['dark'], p['light'])
        for source in e.palettes().values():
            self.assertNotIn('/home/', source.read_text())
        for ink, bg in [('mOnSurface', 'mSurface'), ('mOnPrimary', 'mPrimary'), ('mOnHover', 'mHover')]:
            self.assertGreaterEqual(e.contrast(p['dark'][ink], p['dark'][bg]), 4.5)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'invalid.json'
            path.write_text('{"_mode":"invalid"}')
            with patch.object(e, 'palettes', return_value={'invalid': path}):
                with self.assertRaisesRegex(ValueError, 'Unsupported palette mode'):
                    e.palette_mode('invalid')

    def test_shell_roles_scope_states_and_geometry(self):
        s = module('shell-roles')
        stock = '''#panel .new-control:hover, .popup-menu, #panel-extra {
color: #eeeeee; background-color: rgba(255, 255, 255, 0.1); padding: 12px;
box-shadow: 0 2px 3px rgba(0, 0, 0, 0.5); }
#dash .dash-background { background-color: #222226; border-radius: 18px; }
#dash .show-apps:checked { color: white; background-color: -st-accent-color; }
.popup-menu { color: black; }'''
        roles = {'background': '#38132f', 'foreground': '#ffffff', 'dash_background': '#b99af8'}
        css = s.render(stock, {'primary': '#ff92a0'}, roles, lambda c: c)
        self.assertIn('#panel .new-control:hover', css)
        self.assertIn('rgba(255, 255, 255, 0.1)', css)
        self.assertIn('rgba(0, 0, 0, 0.5)', css)
        self.assertIn('background-color: #b99af8', css)
        for excluded in ('.popup-menu', '#panel-extra', 'padding', 'border-radius'):
            self.assertNotIn(excluded, css)
        for invalid in ({'background': []}, dict(roles, foreground='#38132f'), dict(roles, typo='#ffffff')):
            with self.assertRaises(ValueError):
                s.render(stock, {'primary': '#ff92a0'}, invalid, lambda c: c)
        with self.assertRaisesRegex(ValueError, 'flat compiled'):
            s.render('@media screen { #panel { color: white; } }', {}, roles, lambda c: c)

    def test_settings_edits_preserve_sections_and_comments(self):
        v = module('vanilla')
        original = '# keep\n[Other]\ngtk-theme-name=Other\n[Settings]\n# font\ngtk-font-name=Example 11\n'
        updated = v.setting(original, 'gtk-theme-name', 'adw-gtk3', 'Settings')
        updated = v.setting(updated, 'gtk-application-prefer-dark-theme', 'false', 'Settings')
        parser = configparser.ConfigParser()
        parser.read_string(updated)
        self.assertEqual(parser['Other']['gtk-theme-name'], 'Other')
        self.assertEqual(parser['Settings']['gtk-theme-name'], 'adw-gtk3')
        self.assertEqual(parser['Settings']['gtk-font-name'], 'Example 11')
        self.assertIn('# keep', updated)
        self.assertIn('# font', updated)
        self.assertEqual(v.setting(updated, 'gtk-theme-name', 'adw-gtk3', 'Settings'), updated)
        parser.read_string(v.setting('[Other]\nfoo=bar\n', 'gtk-theme-name', 'Adwaita', 'Settings'))
        self.assertEqual(parser['Settings']['gtk-theme-name'], 'Adwaita')

    def test_marker_symlink_and_snapshot_recovery(self):
        e = module('engine')
        live = module('gtk-live')
        with tempfile.TemporaryDirectory() as tmp:
            e.HOME = Path(tmp)
            entry = live.entry_path(e)
            self.assertFalse(e.gtk_live_reload())
            entry.parent.mkdir(parents=True)
            target = e.HOME / 'user.css'
            original = '@import url("noctalia.css");\n/* personal CSS */\nbutton { padding: 7px; }\n'
            target.write_text(original)
            entry.symlink_to(target)
            with patch.object(e, 'capture_settings', return_value={}), patch.object(e, 'restore_settings') as restore:
                snapshot = e.HOME / 'snapshot'
                e.snapshot(snapshot, [entry])
                e.gtk_live_reload()
                e.gtk_live_reload()
                self.assertEqual(target.read_text().count('Project Largo GTK4 live reload:'), 1)
                target.write_text('/* failed transaction */')
                e.restore_snapshot(snapshot)
                restore.assert_called_once_with({})
            self.assertTrue(entry.is_symlink())
            self.assertEqual(live.MARKER.sub('', target.read_text()), original)

    def test_custom_failure_recovers_css_before_marker(self):
        e = module('engine')
        live = module('gtk-live')
        with tempfile.TemporaryDirectory() as tmp:
            e.HOME = Path(tmp)
            e.STATE = e.HOME / 'state'
            e.INSTALL = e.STATE / 'baseline'
            entry = live.entry_path(e)
            entry.parent.mkdir(parents=True)
            entry.write_text('@import url("noctalia.css");\n')
            css = entry.with_name('noctalia.css')
            css.write_bytes(b'/* original */')
            with patch.object(e, 'stage_palette', return_value=({css: b'/* new */'}, {}, {'pair': 5})), \
                 patch.object(e, 'validate_css'), patch.object(e, 'capture_settings', return_value={}), \
                 patch.object(e, 'restore_settings'), patch.object(e, 'appearance', side_effect=ValueError('injected')), \
                 patch.object(e, 'refresh_apps') as refresh:
                with self.assertRaisesRegex(ValueError, 'injected'):
                    e._apply_custom('oma Bubblegum', desktop='niri')
                refresh.assert_not_called()
            self.assertEqual(css.read_bytes(), b'/* original */')
            self.assertEqual(live.MARKER.sub('', entry.read_text()), '@import url("noctalia.css");\n')

    def test_codex_cache_includes_mode(self):
        e = module('engine')
        with tempfile.TemporaryDirectory() as tmp:
            e.HOME = Path(tmp)
            e.NOCTALIA = e.HOME / '.config/noctalia'
            e.STATE = e.HOME / 'state'
            e.STATE.mkdir()
            palette = e.NOCTALIA / 'codex-appearance/palette.json'
            palette.parent.mkdir(parents=True)
            palette.write_text('{}')
            config = e.HOME / '.codex/config.toml'
            config.parent.mkdir()
            config.write_text('')
            with patch.object(e.subprocess, 'run', return_value=types.SimpleNamespace(stdout='', stderr='')) as run:
                result = e.refresh_apps(mode='dark')
                e.atomic(e.STATE / 'last-application.json', json.dumps({'hooks': result}))
                result = e.refresh_apps(mode='light')
                self.assertEqual(run.call_count, 2)
                self.assertEqual(run.call_args.args[0][-2:], ['--mode', 'light'])
                e.atomic(e.STATE / 'last-application.json', json.dumps({'hooks': result}))
                self.assertTrue(e.refresh_apps(mode='light')['codex']['skipped'])
                self.assertEqual(run.call_count, 2)

    def test_light_dark_and_vanilla_settings_isolated(self):
        code = r'''
import configparser, contextlib, io, tempfile, types
from pathlib import Path
from unittest.mock import Mock, patch
from gi.repository import Gio, GLib
import engine as e
v = e.load_module('vanilla_test', e.ROOT / 'vanilla.py')
e.NOCTALIA = e.ROOT.parent / 'assets/noctalia'
with tempfile.TemporaryDirectory() as tmp:
    e.HOME = Path(tmp)
    e.STATE = e.HOME / 'state'
    e.STATE.mkdir()
    e.INSTALL = e.STATE / 'baseline'
    interface = Gio.Settings.new(e.SCHEMA)
    background = Gio.Settings.new('org.gnome.desktop.background')
    shell = Mock()
    shell.get_string.return_value = ''
    shell.get_value.return_value = GLib.Variant('s', '')
    e.settings_objects = lambda: {e.SCHEMA: interface, 'org.gnome.desktop.background': background,
        'org.gnome.shell.extensions.user-theme': shell}
    entry = e.HOME / '.config/gtk-4.0/gtk.css'
    entry.parent.mkdir(parents=True)
    entry.write_text('@import url("noctalia.css");\n')
    for name, mode in [('oma Bubblegum', 'light'), ('oma Largo', 'dark')]:
        e.appearance({'primary': '#ff92a0'}, name, 'gnome')
        assert interface.get_string('color-scheme') == 'prefer-' + mode
        ini = configparser.ConfigParser()
        ini.read(e.HOME / '.config/gtk-3.0/settings.ini')
        assert ini['Settings'].getboolean('gtk-application-prefer-dark-theme') == (mode == 'dark')
    css = entry.with_name('noctalia.css')
    css.write_bytes(b'/* custom */')
    e.stage_palette = lambda *a, **kw: ({css: b'/* rendered */'}, {}, {})
    e.refresh_integrations = lambda *a, **kw: {}
    e.shell_status = lambda: {}
    with patch.object(v, 'hook', return_value={'ok': True}), contextlib.redirect_stdout(io.StringIO()):
        for name, dark in [('Vanilla Gnome', False), ('Vanilla Gnome Dark', True)]:
            v.apply_default(types.SimpleNamespace(**vars(e)), name=name)
            assert interface.get_string('gtk-theme') == ('Adwaita-dark' if dark else interface.get_default_value('gtk-theme').unpack())
            assert 'Project Largo GTK4 live reload:' in entry.read_text()
    plan = v.resume_plan(e)
    assert plan[css] == b'/* custom */'
    assert entry not in plan  # runtime marker is not a suspended override
'''
        env = dict(os.environ, GSETTINGS_BACKEND='memory', PYTHONPATH=str(ROOT / 'src'))
        result = subprocess.run([sys.executable, '-c', code], env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


@unittest.skipUnless(os.environ.get('LARGO_NATIVE_CORE_CHECK') == '1', 'opt-in native renderer/CSS check')
class NativeCore(unittest.TestCase):
    def test_all_palettes_render_and_parse_without_publication(self):
        code = r'''
import json, tempfile
from pathlib import Path
import engine as e
e.NOCTALIA = e.ROOT.parent / 'assets/noctalia'
for name in e.palettes():
    with tempfile.TemporaryDirectory() as tmp:
        e.HOME = Path(tmp) / 'home'
        e.STATE = e.HOME / '.local/state/oma-theme'
        directory = Path(tmp) / 'render'
        outputs, tokens, contrasts = e.stage_palette(name, directory)
        e.validate_css(directory)
        assert min(contrasts.values()) >= 4.5
        if name == 'oma Bubblegum':
            assert json.loads(outputs[e.HOME / '.local/state/noctalia/yamis-colour.json'])['accent'] == '#ffffff'
            css = outputs[e.HOME / '.config/gtk-4.0/noctalia.css'].decode()
            assert '--accent-color: #753889' in css
            shell = (directory / 'gnome-shell.css').read_text()
            assert '#panel { background-color: #38132f; }' in shell
            assert 'background-color: #b99af8' in shell
        assert not e.HOME.exists(), 'staging must not publish into target home'
        print(name, 'PASS', flush=True)
'''
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, HOME=tmp, GSETTINGS_BACKEND='memory', PYTHONPATH=str(ROOT / 'src'))
            result = subprocess.run([sys.executable, '-c', code], env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
