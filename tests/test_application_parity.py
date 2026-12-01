"""Portable application planners: no regular profiles or live settings touched.

LARGO_NATIVE_PARITY=1 additionally renders all bundled palettes through the real
Noctalia binary, with HOME/XDG directories redirected to disposable directories.
"""
import configparser
import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets/noctalia'
APPS = ASSETS / 'application-themes'


def load(name):
    return runpy.run_path(str(APPS / (name + '.py')))


def fixture():
    p = {key: '#cccccc' for key in (
        'foreground', 'accent', 'on_accent', 'secondary', 'tertiary', 'muted',
        'error', 'success', 'warning', 'outline', 'outline_variant',
        'selection_foreground', 'on_hover')}
    p.update(background='#101010', lighter_background='#202020', hover='#303030',
             shadow='#000000', selection_background='#777777', on_accent='#101010')
    ansi = {kind + '_' + color: '#aabbcc' for kind in ('normal', 'bright')
            for color in ('black', 'red', 'green', 'yellow', 'blue', 'magenta', 'cyan', 'white')}
    return p, ansi


class RendererModeTests(unittest.TestCase):
    def test_invalid_mode_rejected_before_io(self):
        renderer = runpy.run_path(str(ROOT / 'src/renderer.py'))['NoctaliaRenderer']()
        with tempfile.TemporaryDirectory() as root, patch('subprocess.run') as command:
            for mode in ('auto', '', None, 1, [], {}):
                with self.subTest(mode=mode), self.assertRaises(ValueError):
                    renderer.render({'dark': {}, '_mode': mode}, [], Path(root) / 'missing')
            command.assert_not_called()
            self.assertFalse((Path(root) / 'missing').exists())

    def test_mode_flags_and_legacy_maps(self):
        renderer = runpy.run_path(str(ROOT / 'src/renderer.py'))['NoctaliaRenderer']()
        for mode in ('dark', 'light'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as root:
                definition = {'dark': {'mSurface': '#123456'}, 'light': {'mSurface': '#ffffff'}}
                if mode == 'light':
                    definition['_mode'] = mode
                with patch('subprocess.run', return_value=Mock(stdout='{"surface":"#123456"}')) as command:
                    renderer.render(definition, [], root)
                for call in command.call_args_list:
                    args = call.args[0]
                    self.assertIn('--' + mode, args)
                    self.assertEqual(args[args.index('--default-mode') + 1], mode)
                source = json.loads((Path(root) / 'input.json').read_text())
                self.assertEqual(source['light'], source['dark'])


class ApplicationPlannerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.p, self.ansi = fixture()

    def app(self, name, installed=True):
        module = load(name)
        module['_c']['installed'] = Mock(return_value=installed)
        return module

    def initialize(self, relative, text='{}'):
        path = self.home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def test_absent_apps_skip_and_zed_default_settings_can_be_planned(self):
        self.initialize('.config/zed/settings.json', 'not valid JSON')
        self.initialize('.var/app/ai.storyteller.wordcraft/config/wordcraft/project-largo.json')
        for name in ('zed', 'wordcraft', 'opencode-desktop'):
            adapter = self.app(name, False)
            kwargs = {} if name == 'zed' else {'supported': True}
            self.assertEqual(adapter['plan'](self.home, self.p, **kwargs), {})
        (self.home / '.config/zed/settings.json').unlink()
        self.assertEqual(self.app('zed')['plan'](self.home, self.p, self.ansi), {},
                         'Synthetic renderer homes must never manufacture personal settings')
        planned = self.app('zed')['plan'](self.home, self.p, self.ansi, initialize=True)
        self.assertIn(self.home / '.config/zed/settings.json', planned)
        self.assertFalse((self.home / '.config/zed/settings.json').exists())

    def test_runtime_capability_required_even_when_installed(self):
        for name in ('wordcraft', 'opencode-desktop'):
            adapter = self.app(name)
            self.assertEqual(adapter['plan'](self.home, self.p), {})
            self.assertEqual(adapter['plan'](self.home, vanilla=True), {})
            adapter['_c']['installed'].assert_not_called()

    def test_wordcraft_bounded_payload_and_vanilla(self):
        adapter = self.app('wordcraft')
        self.assertEqual(adapter['plan'](self.home, self.p, supported=True), {})
        path = self.initialize(adapter['RELATIVE'], 'original')
        for mode in ('dark', 'light'):
            value = adapter['plan'](self.home, self.p, supported=True, mode=mode)[path]
            data = json.loads(value)
            self.assertLess(len(value), 32768)
            self.assertEqual(data['dark'], mode == 'dark')
            self.assertTrue(data['enabled'])
        self.assertEqual(json.loads(adapter['plan'](self.home, vanilla=True, supported=True)[path]), {'enabled': False})
        self.assertEqual(path.read_text(), 'original')

    def test_opencode_protocol_and_invalid_colors(self):
        adapter = self.app('opencode-desktop')
        outputs = adapter['plan'](self.home, self.p, supported=True, mode='light')
        value = next(iter(outputs.values()))
        data = json.loads(value)
        self.assertEqual(data['mode'], 'light')
        self.assertEqual(data['variant']['overrides']['background-base'], self.p['background'])
        self.assertEqual(data['variant']['v2Overrides']['v2-text-text-base'], self.p['foreground'])
        self.assertEqual(data['selectionText'], self.p['selection_foreground'])
        self.assertLess(len(value), 32768)
        self.assertFalse(any(path.exists() for path in outputs))
        for bad in (None, {}, {'background': 12}, {'background': 'red'}):
            with self.assertRaises(ValueError):
                adapter['plan'](self.home, bad, supported=True)
        disabled = adapter['plan'](self.home, vanilla=True, supported=True)
        self.assertEqual(json.loads(next(iter(disabled.values()))), {'enabled': False})

    def test_zed_jsonc_preservation_idempotence_and_vanilla(self):
        adapter = self.app('zed')
        text = '''{
 // personal preferences
 "theme": "Old",
 "font_size": 15,
 "theme_overrides": {
   "Personal": { /* retain nested comments */ "background": "#abcdef", },
 },
 "languages": {"Python": {"format_on_save": "off"}},
}'''
        path = self.initialize('.config/zed/settings.json', text)
        result = adapter['plan'](self.home, self.p, self.ansi, mode='light')
        updated = result[path].decode()
        self.assertIn('/* retain nested comments */', updated)
        self.assertIn('// personal preferences', updated)
        parsed = adapter['parse'](updated)
        self.assertEqual(parsed['theme']['mode'], 'light')
        self.assertEqual(parsed['languages'], adapter['parse'](text)['languages'])
        self.assertEqual(parsed['theme_overrides']['Personal'], {'background': '#abcdef'})
        style = parsed['theme_overrides'][adapter['NAMES'][0]]
        self.assertEqual(style['terminal.ansi.red'], self.ansi['normal_red'])
        self.assertEqual(style['players'][0]['selection'], self.p['hover'])
        self.assertEqual(path.read_text(), text)  # planning is read-only
        path.write_text(updated)
        self.assertEqual(adapter['plan'](self.home, self.p, self.ansi, mode='light'), result)
        reset = adapter['plan'](self.home, vanilla=True, dark=True)[path].decode()
        self.assertEqual(adapter['parse'](reset)['theme'], 'One Dark')
        self.assertEqual(adapter['parse'](reset)['theme_overrides'], {'Personal': {'background': '#abcdef'}})
        self.assertIn('/* retain nested comments */', reset)

    def test_zed_malformed_settings_fail_without_writes(self):
        adapter = self.app('zed')
        path = self.initialize('.config/zed/settings.json')
        for text in ('[]', '{"theme":1,"theme":2}', '{"theme_overrides":[]}', '{bad'):
            path.write_text(text)
            with self.assertRaises((ValueError, TypeError)):
                adapter['plan'](self.home, self.p, self.ansi)
            self.assertEqual(path.read_text(), text)
        self.assertFalse((path.parent / 'themes').exists())

    def test_zed_family_is_self_contained_and_changes_with_the_palette(self):
        adapter = self.app('zed')
        self.initialize('.config/zed/settings.json')
        family = self.home / '.config/zed/themes/project-largo.json'
        first = adapter['plan'](self.home, self.p, self.ansi)
        for theme in json.loads(first[family])['themes']:
            self.assertEqual(theme['style']['background'], self.p['background'])
            self.assertEqual(theme['style']['terminal.ansi.red'], self.ansi['normal_red'])
        second = adapter['plan'](self.home, dict(self.p, background='#222233'), self.ansi)
        self.assertNotEqual(first[family], second[family], 'Native theme registry must observe a changed theme file')

    def test_symlinked_profiles_rejected(self):
        adapter = self.app('zed')
        outside = self.initialize('outside/settings.json')
        (self.home / '.config').mkdir()
        (self.home / '.config/zed').symlink_to(outside.parent, target_is_directory=True)
        with self.assertRaises(ValueError):
            adapter['plan'](self.home, self.p, self.ansi)
        self.assertEqual(outside.read_text(), '{}')
        with self.assertRaises(ValueError):
            adapter['_c']['target'](self.home, '../escape')

    def test_discovery_does_not_launch_apps(self):
        common = load('common')
        with patch('shutil.which', return_value=None), patch('subprocess.run') as command:
            self.assertFalse(common['installed'](('zed',), flatpak='app.id'))
            command.assert_not_called()
        with patch('shutil.which', side_effect=lambda s: '/usr/bin/flatpak' if s == 'flatpak' else None):
            with patch('subprocess.run', return_value=Mock(returncode=1)) as command:
                self.assertFalse(common['installed'](flatpak='app.id'))
                self.assertEqual(command.call_args.args[0], ['/usr/bin/flatpak', 'info', 'app.id'])
            with patch('subprocess.run', side_effect=subprocess.TimeoutExpired('flatpak', 10)):
                self.assertFalse(common['installed'](flatpak='app.id'))

    def test_gtk_plan_scoped_to_registered_profiles(self):
        gtk = runpy.run_path(str(ASSETS / 'gtk-apps.py'))
        self.assertEqual(gtk['plan'](self.home, b'palette', b'scheme', objects={}), {})
        objects = {gtk['TEXT_EDITOR']: Mock(), gtk['PROFILE'] + ':/org/gnome/Ptyxis/Profiles/test/': Mock()}
        outputs = gtk['plan'](self.home, b'palette', b'scheme', objects=objects)
        self.assertEqual(len(outputs), 4)
        self.assertTrue(all(not p.exists() for p in outputs))
        with self.assertRaises(ValueError):
            gtk['plan'](self.home, b'{{missing}}', b'scheme', objects=objects)
        with self.assertRaises(ValueError):
            gtk['keys']('unrelated.schema')

    def test_gtk_discovery_uses_only_registered_safe_profile_ids(self):
        gtk = runpy.run_path(str(ASSETS / 'gtk-apps.py'))
        gio = Mock()
        gio.SettingsSchemaSource.get_default.return_value.lookup.return_value.has_key.return_value = True
        gio.Settings.new.return_value.get_strv.return_value = ['one', '../../other', '', 'two-2']
        gtk['_c']['installed'] = Mock(return_value=True)
        with patch.dict(sys.modules, {'gi.repository': SimpleNamespace(Gio=gio)}):
            objects = gtk['settings_objects']()
        self.assertEqual(len(objects), 3)
        self.assertEqual([c.args[1] for c in gio.Settings.new_with_path.call_args_list],
                         ['/org/gnome/Ptyxis/Profiles/one/', '/org/gnome/Ptyxis/Profiles/two-2/'])
        gio.reset_mock()
        gtk['_c']['installed'] = Mock(return_value=False)
        with patch.dict(sys.modules, {'gi.repository': SimpleNamespace(Gio=gio)}):
            self.assertEqual(gtk['settings_objects'](), {})
        gio.Settings.new.assert_not_called()

    def test_gtk_apply_preflights_assets_and_preserves_unmanaged_vanilla(self):
        gtk = runpy.run_path(str(ASSETS / 'gtk-apps.py'))
        gio, editor, profile = Mock(), Mock(), Mock()
        editor.get_string.return_value = 'project-largo'
        profile.get_string.return_value = 'project-largo-a'
        objects = {gtk['TEXT_EDITOR']: editor, gtk['PROFILE'] + ':profile': profile}
        with patch.dict(sys.modules, {'gi.repository': SimpleNamespace(Gio=gio)}):
            with self.assertRaises(ValueError):
                gtk['apply'](home=self.home, objects=objects)
            editor.set_string.assert_not_called()
            for path, value in gtk['plan'](self.home, b'palette', b'scheme', objects=objects).items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(value)
            gtk['apply'](home=self.home, objects=objects)
            editor.set_string.assert_called_once_with('style-scheme', 'project-largo')
            profile.set_string.assert_called_once_with('palette', 'project-largo-b')
            profile.get_string.return_value = 'personal-palette'
            gtk['apply'](vanilla=True, home=self.home, objects=objects)
            editor.reset.assert_called_once_with('style-scheme')
            profile.reset.assert_not_called()

    def test_optional_aggregator_does_not_publish_or_probe_disabled_runtimes(self):
        renderer = load('render')
        with patch('shutil.which', return_value=None), patch('subprocess.run') as command:
            self.assertEqual(renderer['plan_optional'](self.home, self.p, self.ansi), {})
            command.assert_not_called()
        self.assertEqual(list(self.home.iterdir()), [])


class IconCompatibilityTests(unittest.TestCase):
    def test_aliases_geometry_source_preservation_and_revision(self):
        icons = runpy.run_path(str(ASSETS / 'yamis-colour.py'))
        with tempfile.TemporaryDirectory() as root:
            source, dest = Path(root) / 'source', Path(root) / 'dest'
            status = source / 'status/scalable'
            status.mkdir(parents=True)
            (source / 'index.theme').write_text('[Icon Theme]\nName=Original\n')
            original = '<svg><path fill="currentColor" d="M1 1h20v20z"/></svg>'
            (status / 'bluetooth-active.svg').write_text(original)
            (status / 'bluetooth-disabled-symbolic.svg').write_text('<svg/>')
            with patch('subprocess.run'):
                icons['render'](source, dest, '#123456')
            alias = dest / 'status/scalable/bluetooth-active-symbolic.svg'
            self.assertTrue(alias.is_symlink())
            self.assertTrue(alias.resolve().is_relative_to(dest))
            self.assertIn('d="M1 1h20v20z"', alias.read_text())
            self.assertIn('#123456', alias.read_text())
            self.assertEqual((status / 'bluetooth-active.svg').read_text(), original)
            self.assertEqual((dest / 'status/scalable/bluetooth-disabled-symbolic.svg').read_text(), '<svg/>')
            self.assertEqual((dest / '.noctalia-compat-revision').read_text().strip(), icons['COMPAT_REVISION'])
            square = ET.fromstring((dest / 'apps/scalable/opencode-square.svg').read_text())
            self.assertEqual(square[0].attrib['fill'], '#123456')

    def test_external_alias_rejected(self):
        icons = runpy.run_path(str(ASSETS / 'yamis-colour.py'))
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            (root / 'outside.svg').write_text('<svg/>')
            source = root / 'source'
            source.mkdir()
            (source / 'external.svg').symlink_to(root / 'outside.svg')
            with patch('subprocess.run') as command, self.assertRaises(ValueError):
                icons['render'](source, root / 'dest', '#123456')
            command.assert_not_called()


class MaintainedApplicationFlowTests(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(ROOT / 'src'))
        import integrations
        import integration_apps
        import engine
        self.i, self.apps, self.engine = integrations, integration_apps, engine
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.c = integrations.Context(self.home, processes=lambda names: [])
        self.native = {'zed', 'ptyxis', 'gnome-text-editor'}
        self.c.native = lambda name, candidates=(): '/fixture/' + name if name in self.native else None
        self.c.flatpak = lambda name: False
        from gi.repository import GLib
        class Setting:
            def __init__(self, value):
                self.value = GLib.Variant('s', value) if value is not None else None
                self.fail = False
                self.transitions = []
            def get_user_value(self, key):
                return self.value
            def get_string(self, key):
                return self.value.unpack() if self.value else 'default'
            def set_value(self, key, value):
                if self.fail:
                    return False
                self.transitions.append(value.unpack())
                self.value = value
                return True
            def reset(self, key):
                self.value = None
        self.editor, self.terminal = Setting(None), Setting('personal')
        self.objects = {'org.gnome.TextEditor': self.editor,
                        'org.gnome.Ptyxis.Profile:/org/gnome/Ptyxis/Profiles/fixture/': self.terminal}
        self.c.gtk_settings = lambda: self.objects
        self.zed = self.home / '.config/zed/settings.json'
        self.zed.parent.mkdir(parents=True)
        self.original = '{// original\n"theme":"Personal", "theme_overrides":{"Other":{/* keep */"background":"#ffffff"}}, "font_size":14}\n'
        self.zed.write_text(self.original)
        self.p, self.ansi = fixture()
        self.artifacts = self.payload('dark')

    def payload(self, mode):
        root = self.home / '.local/state/project-largo/rendered'
        return {root / 'zed-terminal.json': json.dumps(dict(palette=self.p, terminal=self.ansi, mode=mode)).encode(),
                root / 'ptyxis.palette': ('[Palette]\nName=Project Largo ' + mode).encode(),
                root / 'gtksource.xml': ('<style-scheme id="project-largo" name="' + mode + '"/>').encode()}

    def execute(self, app, action='setup', palette='oma Largo', **kwargs):
        return self.i.execute(self.c, action, app, artifacts=self.artifacts, palette=palette, **kwargs)

    def setup_apps(self):
        for name in ('zed', 'ptyxis', 'text-editor'):
            report = self.execute(name)
            self.assertFalse(report['failed'], report)
            self.assertEqual(report['results'][0]['state'], 'Restart required' if name == 'zed' else 'Ready', report)

    def test_zed_without_preferences_enrolls_and_restores_without_profile_fabrication(self):
        self.zed.unlink()
        self.zed.parent.rmdir()
        for action, dry in (('status', False), ('setup', True)):
            report = self.execute('zed', action, dry_run=dry)
            self.assertEqual(report['results'][0]['state'], 'Setup needed')
            self.assertFalse(self.zed.exists())
        report = self.execute('zed')
        self.assertEqual(report['results'][0]['state'], 'Restart required', report)
        operation = report['results'][0]['operation']
        self.assertEqual(load('zed')['parse'](self.zed.read_text())['theme']['mode'], 'dark')
        self.i.restore(self.c, operation)
        self.assertFalse(self.zed.exists())
        self.assertEqual(self.c.registry(), {})

    def test_zed_new_preferences_restore_keeps_later_user_settings(self):
        self.zed.unlink()
        report = self.execute('zed')
        module = load('zed')
        self.zed.write_text(module['member'](self.zed.read_text(), 'buffer_font_size', 18))
        self.i.restore(self.c, report['results'][0]['operation'])
        self.assertEqual(module['parse'](self.zed.read_text()), {'buffer_font_size': 18})

    def refresh(self, palette, mode='dark'):
        self.artifacts = self.payload(mode)
        for path, value in self.artifacts.items():
            self.i.atomic(path, value)
        with patch.object(self.i, 'Context', return_value=self.c), patch.object(self.engine, 'HOME', self.home):
            return self.engine.refresh_integrations(palette)

    def test_setup_ordinary_apply_vanilla_and_journal_restore(self):
        self.setup_apps()
        count = len(list((self.c.state / 'operations').iterdir()))
        self.setup_apps()
        self.assertEqual(len(list((self.c.state / 'operations').iterdir())), count)
        self.assertEqual(self.editor.get_string('style-scheme'), 'project-largo')
        first_slot = self.terminal.get_string('palette')
        self.assertTrue(all(r['ok'] for r in self.refresh('oma Bubblegum', 'light').values()))
        self.assertNotEqual(self.terminal.get_string('palette'), first_slot)
        self.assertEqual(load('zed')['parse'](self.zed.read_text())['theme']['mode'], 'light')
        self.refresh('Vanilla Gnome Dark')
        self.assertIsNone(self.editor.get_user_value('style-scheme'))
        self.assertIsNone(self.terminal.get_user_value('palette'))
        self.assertEqual(load('zed')['parse'](self.zed.read_text())['theme'], 'One Dark')
        self.refresh('oma Largo')
        self.assertEqual(self.editor.get_string('style-scheme'), 'project-largo')
        # Later unrelated JSONC edits survive restoration of every operation.
        self.zed.write_text(self.zed.read_text().replace('"font_size":14', '"font_size":19 /* later */'))
        for directory in sorted((self.c.state / 'operations').iterdir(), reverse=True):
            self.i.restore(self.c, directory.name)
        data = load('zed')['parse'](self.zed.read_text())
        self.assertEqual(data['theme'], 'Personal')
        self.assertEqual(data['font_size'], 19)
        self.assertIn('/* later */', self.zed.read_text())
        self.assertIn('/* keep */', self.zed.read_text())
        self.assertIsNone(self.editor.get_user_value('style-scheme'))
        self.assertEqual(self.terminal.get_string('palette'), 'personal')
        self.assertEqual(self.c.registry(), {})

    def test_status_dry_run_and_absence_do_not_write_even_with_zed_running(self):
        before = self.zed.read_bytes()
        self.c.processes = lambda names: ['123:456'] if 'zed' in names else []
        for action, dry in (('status', False), ('setup', True)):
            self.execute('zed', action, dry_run=dry)
            self.execute('ptyxis', action, dry_run=dry)
        self.assertFalse(self.c.state.exists())
        self.assertEqual(self.zed.read_bytes(), before)
        self.native.clear()
        for app in ('zed', 'ptyxis', 'text-editor'):
            self.assertEqual(self.execute(app)['results'][0]['state'], 'Not installed')
        self.assertFalse(self.c.state.exists())
        self.assertIsNone(self.editor.value)

    def test_running_zed_stages_custom_vanilla_with_restart_notice_and_recovery(self):
        self.c.processes = lambda names: ['123:456'] if 'zed' in names else []
        self.assertEqual(self.execute('zed')['results'][0]['state'], 'Restart required')
        for palette, mode, expected in (('oma Bubblegum', 'light', 'light'),
                                         ('Vanilla Gnome', 'dark', 'One Light'),
                                         ('Vanilla Gnome Dark', 'dark', 'One Dark'),
                                         ('oma Largo', 'dark', 'dark')):
            with self.subTest(palette=palette):
                report = self.refresh(palette, mode)
                self.assertTrue(report)
                self.assertTrue(all(r['ok'] and r['state'] == 'Restart required' for r in report.values()), report)
                text = self.zed.read_text()
                data = load('zed')['parse'](text)
                actual = data['theme']['mode'] if isinstance(data['theme'], dict) else data['theme']
                self.assertEqual(actual, expected)
                self.assertEqual(data['font_size'], 14)
                self.assertIn('/* keep */', text)
                if palette.startswith('Vanilla'):
                    self.assertEqual(set(data['theme_overrides']), {'Other'})
        for directory in sorted((self.c.state / 'operations').iterdir(), reverse=True):
            self.i.restore(self.c, directory.name)
        self.assertEqual(self.zed.read_text(), self.original)

    def test_running_zed_rejects_concurrent_edit_since_plan(self):
        self.c.processes = lambda names: ['123:456'] if 'zed' in names else []
        write = self.i.Transaction.write
        def race(tx, path, content, *args, **kwargs):
            if path == self.zed:
                self.zed.write_text(self.original.replace('14', '22'))
            return write(tx, path, content, *args, **kwargs)
        with patch.object(self.i.Transaction, 'write', race):
            report = self.execute('zed')
        self.assertTrue(report['failed'], report)
        self.assertIn('changed since planning', report['results'][0]['detail'])
        self.assertEqual(self.zed.read_text(), self.original.replace('14', '22'))
        self.assertFalse((self.zed.parent / 'themes/project-largo.json').exists())
        self.assertEqual(self.execute('zed')['results'][0]['state'], 'Restart required')
        self.assertEqual(load('zed')['parse'](self.zed.read_text())['font_size'], 22)

    def test_zed_ready_requires_fresh_process_and_owned_signature(self):
        self.assertEqual(self.execute('zed')['results'][0]['state'], 'Restart required')
        with patch.object(self.c, 'started_after', return_value=False):
            self.assertEqual(self.execute('zed', 'status')['results'][0]['state'], 'Restart required')
        with patch.object(self.c, 'started_after', return_value=True):
            self.assertEqual(self.execute('zed', 'status')['results'][0]['state'], 'Ready')
            self.zed.write_text(self.zed.read_text().replace('"font_size":14', '"font_size":19'))
            self.assertEqual(self.execute('zed', 'status')['results'][0]['state'], 'Ready')
            self.artifacts = self.payload('light')
            self.assertEqual(self.execute('zed', 'apply')['results'][0]['state'], 'Restart required',
                             'Freshness for an old publication must not certify new writes to the same preset')

    def second_terminal(self):
        second = type(self.terminal)('personal')
        self.objects['org.gnome.Ptyxis.Profile:/org/gnome/Ptyxis/Profiles/second/'] = second
        return second

    def test_two_ptyxis_profiles_transition_and_restore_shared_files(self):
        second = self.second_terminal()
        report = self.execute('ptyxis')
        self.assertFalse(report['failed'], report)
        self.assertEqual([obj.get_string('palette') for obj in (self.terminal, second)],
                         ['project-largo-a', 'project-largo-a'])
        old_bytes = (self.home / '.local/share/org.gnome.Ptyxis/palettes/project-largo-a.palette').read_bytes()
        self.artifacts = self.payload('light')
        report = self.execute('ptyxis', 'apply', 'oma Bubblegum')
        self.assertEqual([r['state'] for r in report['results']], ['Ready', 'Ready'], report)
        self.assertEqual([obj.get_string('palette') for obj in (self.terminal, second)],
                         ['project-largo-b', 'project-largo-b'])
        manifests = [json.loads((self.c.state / 'operations' / r['operation'] / 'manifest.json').read_text())
                     for r in report['results']]
        self.assertEqual([len(m['files']) for m in manifests], [2, 0])
        self.assertEqual([len(m['settings']) for m in manifests], [1, 1])
        count = len(list((self.c.state / 'operations').iterdir()))
        repeat = self.execute('ptyxis', 'apply', 'oma Bubblegum')
        self.assertEqual([r['state'] for r in repeat['results']], ['Ready', 'Ready'])
        self.assertEqual(len(list((self.c.state / 'operations').iterdir())), count)
        for row in reversed(report['results']):
            self.i.restore(self.c, row['operation'])
        self.assertEqual([obj.get_string('palette') for obj in (self.terminal, second)],
                         ['project-largo-a', 'project-largo-a'])
        for slot in ('a', 'b'):
            self.assertEqual((self.home / f'.local/share/org.gnome.Ptyxis/palettes/project-largo-{slot}.palette').read_bytes(), old_bytes)

    def test_apply_enrolls_new_terminal_profile_only_after_app_setup(self):
        untouched = self.execute('ptyxis', 'apply', enrolled_only=True)
        self.assertEqual(untouched['results'], [])
        self.assertEqual(self.terminal.get_string('palette'), 'personal')
        self.execute('ptyxis')
        second = self.second_terminal()
        self.artifacts = self.payload('light')
        report = self.execute('ptyxis', 'apply', 'oma Bubblegum', enrolled_only=True)
        self.assertEqual([r['state'] for r in report['results']], ['Ready', 'Ready'])
        self.assertIn(second.get_string('palette'), ('project-largo-a', 'project-largo-b'))
        self.assertEqual(len(self.c.registry()), 2)

    def test_ptyxis_failed_second_profile_retries_transition_after_shared_publication(self):
        second = self.second_terminal()
        self.execute('ptyxis')
        self.artifacts = self.payload('light')
        second.fail = True
        report = self.execute('ptyxis', 'apply', 'oma Bubblegum')
        self.assertEqual([r['state'] for r in report['results']], ['Ready', 'Failed'], report)
        self.assertEqual(second.get_string('palette'), 'project-largo-a')
        second.fail = False
        report = self.execute('ptyxis', 'apply', 'oma Bubblegum')
        self.assertEqual([r['state'] for r in report['results']], ['Ready', 'Ready'], report)
        self.assertEqual(second.transitions, ['project-largo-a', 'project-largo-b'])
        self.assertEqual(self.terminal.transitions, ['project-largo-a', 'project-largo-b'])

    def test_per_app_failure_rolls_back_files_and_allows_other_apps(self):
        self.editor.fail = True
        selected = [self.apps.TextEditor(self.c), self.apps.Zed(self.c), self.apps.Ptyxis(self.c)]
        with patch.object(self.apps, 'adapters', return_value=selected):
            report = self.i.execute(self.c, 'setup', artifacts=self.artifacts, palette='oma Largo')
        states = {r['app']: r['state'] for r in report['results']}
        self.assertEqual(states, {'text-editor': 'Failed', 'zed': 'Restart required', 'ptyxis': 'Ready'})
        self.assertFalse((self.home / '.local/share/gtksourceview-5/styles/project-largo.xml').exists())
        self.assertIsNone(self.editor.value)

    def test_restore_refuses_owned_setting_conflict_before_files(self):
        report = self.execute('ptyxis')
        operation = report['results'][0]['operation']
        path = self.home / '.local/share/org.gnome.Ptyxis/palettes/project-largo-a.palette'
        before = path.read_bytes()
        from gi.repository import GLib
        self.terminal.value = GLib.Variant('s', 'later-personal-choice')
        with self.assertRaisesRegex(ValueError, 'Later application setting'):
            self.i.restore(self.c, operation)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.terminal.get_string('palette'), 'later-personal-choice')

    def test_zed_restore_preserves_later_override_in_new_container(self):
        self.zed.write_text('{"theme":"Personal"}')
        report = self.execute('zed')
        text = self.zed.read_text().replace('"theme_overrides": {',
                    '"theme_overrides": {\n"Later": {/* keep later */ "background":"#abcdef"},')
        self.zed.write_text(text)
        self.i.restore(self.c, report['results'][0]['operation'])
        restored = load('zed')['parse'](self.zed.read_text())
        self.assertEqual(restored['theme_overrides'], {'Later': {'background': '#abcdef'}})
        self.assertIn('/* keep later */', self.zed.read_text())

    def test_advanced_runtime_requires_verified_capability_and_is_journaled(self):
        self.c.flatpak = lambda app: app == 'ai.storyteller.wordcraft'
        wc = self.home / load('wordcraft')['RELATIVE']
        wc.parent.mkdir(parents=True)
        report = self.execute('wordcraft')
        self.assertEqual(report['results'][0]['state'], 'Setup needed')
        self.assertFalse(wc.exists())
        self.assertNotIn('wordcraft', [a.name for a in self.apps.adapters(self.c)])
        self.i.atomic(self.home / '.config/project-largo/integrations.json',
                      b'{"advanced_palette_capabilities":["wordcraft"]}')
        # A stale manual flag is insufficient after an app update.
        report = self.execute('wordcraft')
        self.assertEqual(report['results'][0]['state'], 'Setup needed')
        with patch('runtime_capabilities.detect', return_value={'wordcraft': {'verified': True}}):
            report = self.execute('wordcraft')
        self.assertEqual(report['results'][0]['state'], 'Ready', report)
        self.assertTrue(json.loads(wc.read_bytes())['enabled'])
        self.i.atomic(self.home / '.config/project-largo/integrations.json', b'{}')
        self.i.restore(self.c, report['results'][0]['operation'])
        self.assertFalse(wc.exists())


@unittest.skipUnless(os.environ.get('LARGO_NATIVE_PARITY') == '1', 'opt-in native renderer check')
class NativeApplicationParityTests(unittest.TestCase):
    def test_installed_setup_apply_vanilla_recovery(self):
        with tempfile.TemporaryDirectory(prefix='largo-app-install-') as root:
            env = dict(os.environ, HOME=root, GSETTINGS_BACKEND='memory',
                       XDG_CONFIG_HOME=root + '/.config', XDG_DATA_HOME=root + '/.local/share',
                       XDG_STATE_HOME=root + '/.local/state', XDG_CACHE_HOME=root + '/.cache',
                       LARGO_PARITY_HOME=root, DBUS_SESSION_BUS_ADDRESS='unix:path=/nonexistent')
            subprocess.run([sys.executable, '-B', str(ROOT / 'install.py')], env=env,
                           check=True, capture_output=True, text=True)
            worker = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), '--installed-worker'],
                                    env=env, capture_output=True, text=True, timeout=120)
            self.assertEqual(worker.returncode, 0, worker.stdout + worker.stderr)
            self.assertIn('installed application flow passed', worker.stdout)

    def test_all_bundled_palettes(self):
        import gi
        gi.require_version('GtkSource', '5')
        from gi.repository import GtkSource
        renderer = runpy.run_path(str(ROOT / 'src/renderer.py'))['NoctaliaRenderer']()
        zed, wc, oc = load('zed'), load('wordcraft'), load('opencode-desktop')
        common = load('common')
        templates = [ASSETS / 'templates' / name for name in
                     ('roles-ptyxis.palette', 'roles-gtksource.xml', 'roles-zed-terminal.json')]
        with tempfile.TemporaryDirectory() as root:
            home = Path(root)
            wcpath = home / wc['RELATIVE']
            wcpath.parent.mkdir(parents=True)
            wc['_c']['installed'] = Mock(return_value=True)
            oc['_c']['installed'] = Mock(return_value=True)
            env = {'HOME': root, 'GSETTINGS_BACKEND': 'memory', 'XDG_CONFIG_HOME': root + '/.config',
                   'XDG_DATA_HOME': root + '/.local/share', 'XDG_STATE_HOME': root + '/.local/state',
                   'XDG_CACHE_HOME': root + '/.cache'}
            with patch.dict(os.environ, env):
                for source in sorted((ASSETS / 'palettes').glob('*.json')):
                    with self.subTest(palette=source.stem):
                        definition = json.loads(source.read_text())
                        mode = definition.get('_mode', 'dark')
                        tokens, outputs = renderer.render(definition, templates, home / source.stem)
                        data = json.loads(outputs[2])
                        p, ansi = data['palette'], data['terminal']
                        palette = configparser.ConfigParser(interpolation=None)
                        palette.read_string(outputs[0].decode())
                        self.assertEqual(palette['Dark']['Background'], tokens['surface'])
                        self.assertEqual(dict(palette['Light']), dict(palette['Dark']))
                        self.assertEqual(palette['Dark']['Color15'], ansi['bright_white'])
                        self.assertEqual(ET.fromstring(outputs[1]).attrib['id'], 'project-largo')
                        manager = GtkSource.StyleSchemeManager.new()
                        manager.set_search_path([str(home / source.stem)])
                        scheme = manager.get_scheme('project-largo')
                        self.assertIsNotNone(scheme)
                        self.assertEqual(scheme.get_style('text').props.background, tokens['surface'])
                        style = zed['style'](p, ansi)
                        for key in ('text', 'text.muted', 'text.accent'):
                            for bg in ('background', 'lighter_background', 'hover'):
                                self.assertGreaterEqual(common['contrast'](style[key], p[bg]), 4.5)
                        record = json.loads(wc['plan'](home, p, supported=True, mode=mode)[wcpath])
                        self.assertEqual(record['dark'], mode == 'dark')
                        record = json.loads(next(iter(oc['plan'](home, p, supported=True, mode=mode).values())))
                        self.assertEqual(record['mode'], mode)


def installed_worker():
    """Run installed modules with native renderer/schemas and a memory backend.

    Only desktop refresh hooks, Shell's theme setting, application presence and
    process discovery are fixtures. Installation, staging, setup dispatch, file
    publication, native GTK settings, Vanilla, journals and restoration are real.
    """
    home = Path.home()
    assert str(home) == os.environ['LARGO_PARITY_HOME']
    assert os.environ['GSETTINGS_BACKEND'] == 'memory'
    assert home.name.startswith('largo-app-install-')
    sys.path.insert(0, str(home / '.config/oma-theme'))
    import engine
    import integrations
    from gi.repository import Gio, GLib
    assert Path(engine.__file__).is_relative_to(home)
    assert (home / '.config/noctalia/gtk-apps.py').read_bytes() == (ASSETS / 'gtk-apps.py').read_bytes()
    editor = Gio.Settings.new('org.gnome.TextEditor')
    terminal = Gio.Settings.new('org.gnome.Ptyxis')
    terminal.set_strv('profile-uuids', ['test-profile', 'second-profile'])
    profile = Gio.Settings.new_with_path('org.gnome.Ptyxis.Profile', '/org/gnome/Ptyxis/Profiles/test-profile/')
    second_profile = Gio.Settings.new_with_path('org.gnome.Ptyxis.Profile', '/org/gnome/Ptyxis/Profiles/second-profile/')
    profile.set_string('palette', 'personal')
    second_profile.set_string('palette', 'personal')
    zed = home / '.config/zed/settings.json'
    zed.parent.mkdir(parents=True)
    zed.write_text('{// user\n"theme":"Personal", "font_size":14}\n')
    shell = Mock()
    shell.get_string.return_value = ''
    shell.get_value.return_value = GLib.Variant('s', '')
    shell_values = {}
    shell.get_user_value.side_effect = lambda key: shell_values.get(key)
    shell.get_value.side_effect = lambda key: shell_values.get(key, GLib.Variant('s', ''))
    shell.get_string.side_effect = lambda key: shell_values.get(key, GLib.Variant('s', '')).unpack()
    shell.set_value.side_effect = lambda key, value: shell_values.__setitem__(key, value) or True
    shell.reset.side_effect = lambda key: shell_values.pop(key, None)
    objects = {engine.SCHEMA: Gio.Settings.new(engine.SCHEMA),
               'org.gnome.desktop.background': Gio.Settings.new('org.gnome.desktop.background'),
               'org.gnome.shell.extensions.user-theme': shell}
    native = lambda self, name, candidates=(): '/fixture/' + name if name in ('zed', 'ptyxis', 'gnome-text-editor') else None
    with patch.object(integrations.Context, 'native', native), \
         patch.object(integrations.Context, 'flatpak', return_value=False), \
         patch.object(integrations.Context, '_processes', side_effect=lambda names: ['123:456'] if 'zed' in names else []), \
         patch.object(engine, 'settings_objects', return_value=objects), \
         patch.object(engine, 'refresh_apps', return_value={}), \
         patch.object(engine, 'shell_status', return_value={'active': True}), \
         contextlib.redirect_stdout(io.StringIO()) as captured:
        engine.apply('oma Largo')
        assert not (home / '.local/share/org.gnome.Ptyxis/palettes').exists()
        assert not (zed.parent / 'themes').exists()
        for name in ('zed', 'ptyxis', 'text-editor'):
            assert integrations.main(['setup', '--app', name, '--json'], engine) == 0, captured.getvalue()
        context = integrations.Context(home)
        assert len(context.registry()) == 4
        assert editor.get_string('style-scheme') == 'project-largo'
        slot = profile.get_string('palette')
        assert second_profile.get_string('palette') == slot
        engine.apply('oma Bubblegum')
        assert profile.get_string('palette') != slot
        assert second_profile.get_string('palette') == profile.get_string('palette')
        assert context.app_module('zed')['parse'](zed.read_text())['theme']['mode'] == 'light'
        selected = home / '.local/share/org.gnome.Ptyxis/palettes' / (profile.get_string('palette') + '.palette')
        palette = configparser.ConfigParser(interpolation=None)
        palette.read(selected)
        assert palette['Dark']['Background'] == '#f4c4c1'
        engine.apply('Vanilla Gnome Dark')
        assert editor.get_user_value('style-scheme') is None
        assert profile.get_user_value('palette') is None
        assert second_profile.get_user_value('palette') is None
        assert context.app_module('zed')['parse'](zed.read_text())['theme'] == 'One Dark'
        engine.apply('oma Largo')
        assert editor.get_string('style-scheme') == 'project-largo'
        zed.write_text(zed.read_text().replace('"font_size":14', '"font_size":19 /* later */'))
        before = zed.read_bytes()
        subprocess.run([sys.executable, '-B', str(ROOT / 'install.py')],
                       check=True, capture_output=True, text=True)
        assert zed.read_bytes() == before
        for directory in sorted((context.state / 'operations').iterdir(), reverse=True):
            assert integrations.main(['restore', directory.name], engine) == 0
        assert context.registry() == {}
        assert editor.get_user_value('style-scheme') is None
        assert profile.get_string('palette') == 'personal'
        assert second_profile.get_string('palette') == 'personal'
        restored = context.app_module('zed')['parse'](zed.read_text())
        assert restored['theme'] == 'Personal' and restored['font_size'] == 19
        assert '/* later */' in zed.read_text()
        assert not selected.exists()
    print('installed application flow passed')


if __name__ == '__main__':
    if sys.argv[1:] == ['--installed-worker']:
        installed_worker()
    else:
        unittest.main()
