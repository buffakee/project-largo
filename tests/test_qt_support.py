"""Qt setup, transitions, launcher routing and recovery in disposable homes."""
import configparser
import json
import os
from pathlib import Path
import shlex
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import integration_apps
import integrations
import qt_launch
import qt_support as qt


class QtSupport(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.c = integrations.Context(self.home, processes=lambda names: [])
        self.assets = {self.home / '.local/state/project-largo/rendered/zed-terminal.json':
                       json.dumps({'palette': qt.neutral(True)}).encode()}
        self.plugins = patch.object(qt, 'plugin', return_value=Path('/fixture/plugin.so'))
        self.plugins.start()
        self.addCleanup(self.plugins.stop)
        self.desktop = self.home / '.local/share/applications/example.desktop'
        self.launchers = patch.object(qt, 'launchers', return_value=({self.desktop: b'[Desktop Entry]\nName=Test\n'}, []))
        self.launchers.start()
        self.addCleanup(self.launchers.stop)
        self.icons = patch.object(integration_apps.QtApplication, 'icon_theme',
                                 side_effect=lambda vanilla: 'Adwaita' if vanilla else 'yamis-noctalia-a')
        self.icons.start()
        self.addCleanup(self.icons.stop)

    def execute(self, major, action='setup', palette='oma Largo', **kwargs):
        return integrations.execute(self.c, action, app='qt' + str(major), artifacts=self.assets,
                                    palette=palette, **kwargs)

    def test_both_versions_custom_light_vanilla_and_journal_restore(self):
        for major in (5, 6):
            path = self.home / f'.config/qt{major}ct/qt{major}ct.conf'
            path.parent.mkdir(parents=True)
            original = b'# keep comment\n[Appearance]\nstyle=Existing\ncustom_palette=false\n[Fonts]\ngeneral=My font\n'
            path.write_bytes(original)
            report = self.execute(major)
            self.assertFalse(report['failed'], report)
            self.assertEqual(report['results'][0]['state'], 'Restart required')
            first = report['results'][0]['operation']
            data = qt.parse(path.read_text())
            self.assertEqual(data['Appearance']['style'], 'Fusion')
            self.assertEqual(data['Fonts']['general'], 'My font')
            self.assertIn('# keep comment', path.read_text())
            ops = []
            for name in ('oma Bubblegum', 'Vanilla Gnome', 'Vanilla Gnome Dark', 'oma Largo'):
                self.assets[next(iter(self.assets))] = json.dumps({'palette': qt.neutral(name == 'oma Largo')}).encode()
                result = self.execute(major, 'apply', name)
                self.assertFalse(result['failed'], result)
                operation = result['results'][0].get('operation')
                if operation and operation not in ops and operation != first:
                    ops.append(operation)
                palette = qt.parse((path.parent / 'colors/project-largo.conf').read_text())['ColorScheme']
                self.assertEqual(len(palette['active_colors'].split(',')), 21 if major == 5 else 22)
            # Preserve a later unrelated edit in the same Appearance section.
            path.write_text(qt.edit(path.read_text(), 'Appearance', {'single_click_activate': 'false'}))
            for operation in reversed(ops):
                integrations.restore(self.c, operation)
            integrations.restore(self.c, first)
            restored = qt.parse(path.read_text())
            self.assertEqual(restored['Appearance']['style'], 'Existing')
            self.assertEqual(restored['Appearance']['single_click_activate'], 'false')
            self.assertEqual(restored['Fonts']['general'], 'My font')

    def test_owned_edit_conflicts_before_any_restore_writes(self):
        report = self.execute(6)
        path = self.home / '.config/qt6ct/qt6ct.conf'
        path.write_text(qt.edit(path.read_text(), 'Appearance', {'style': 'Personal'}))
        colors = path.parent / 'colors/project-largo.conf'
        before = colors.read_bytes()
        with self.assertRaises(ValueError):
            integrations.restore(self.c, report['results'][0]['operation'])
        self.assertEqual(colors.read_bytes(), before)

    def test_missing_plugins_are_actionable_and_do_not_enroll(self):
        with patch.object(qt, 'plugin', return_value=None):
            for major in (5, 6):
                report = self.execute(major)
                row = report['results'][0]
                self.assertEqual(row['state'], 'Setup needed')
                self.assertIn('sudo dnf install qt' + str(major) + 'ct', row['detail'])
        self.assertEqual(self.c.registry(), {})
        self.assertFalse((self.home / '.config/qt5ct').exists())

    def test_status_and_dry_run_never_publish(self):
        for action, kwargs in (('status', {}), ('setup', {'dry_run': True})):
            self.execute(5, action, **kwargs)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_symlinked_configuration_rejected(self):
        path = self.home / '.config/qt6ct'
        path.parent.mkdir()
        path.symlink_to(self.home / 'personal')
        report = self.execute(6)
        self.assertTrue(report['failed'])
        self.assertFalse((self.home / 'personal').exists())

    def test_launch_environment_is_session_scoped(self):
        original = {'XDG_CURRENT_DESKTOP': 'niri', 'QT_QPA_PLATFORMTHEME': 'personal', 'KEEP': 'yes'}
        for major in (5, 6):
            self.assertEqual(qt_launch.environment(original, major), original)
            gnome = dict(original, XDG_CURRENT_DESKTOP='GNOME:GNOME-Classic')
            selected = qt_launch.environment(gnome, major)
            self.assertEqual(selected['QT_QPA_PLATFORMTHEME'], f'qt{major}ct')
            self.assertEqual(selected['QT_STYLE_OVERRIDE'], 'Fusion')
            self.assertEqual(selected['KEEP'], 'yes')
            self.assertEqual(gnome['QT_QPA_PLATFORMTHEME'], 'personal')

    def test_desktop_actions_and_metadata_preserved(self):
        helper = self.home / '.config/oma-theme/qt_launch.py'
        raw = b'[Desktop Entry]\nType=Application\nName=Example\nIcon=example\nExec=/usr/bin/example %U\nActions=new;\n\n[Desktop Action new]\nExec=/usr/bin/example --new %U\n'
        with patch('shutil.which', side_effect=lambda name: name):
            result = qt.desktop(raw, helper, 6, '/usr/bin/example')
            self.assertEqual(qt.desktop(result, helper, 6, '/usr/bin/example'), result)
        parsed = qt.parse(result.decode())
        self.assertEqual(parsed['Desktop Entry']['Icon'], 'example')
        self.assertIn('--new', shlex.split(parsed['Desktop Action new']['Exec']))
        self.assertTrue(parsed['Desktop Entry']['Exec'].endswith(' %U'))
        with self.assertRaisesRegex(ValueError, 'D-Bus'):
            qt.desktop(raw.replace(b'Name=Example', b'Name=Example\nDBusActivatable=true'),
                       helper, 6, '/usr/bin/example')

    def test_gnome_titlebars_use_x11_frames_without_overriding_explicit_backends(self):
        for major in (5, 6):
            env = {'XDG_CURRENT_DESKTOP': 'GNOME', 'DISPLAY': ':42', 'WAYLAND_DISPLAY': 'private-wayland'}
            self.assertEqual(qt_launch.environment(env, major)['QT_QPA_PLATFORM'], 'xcb')
            self.assertNotIn('QT_QPA_PLATFORM', env)
            for backend in ('wayland', 'offscreen', 'xcb'):
                selected = qt_launch.environment(dict(env, QT_QPA_PLATFORM=backend), major)
                self.assertEqual(selected['QT_QPA_PLATFORM'], backend)
            self.assertNotIn('QT_QPA_PLATFORM', qt_launch.environment({'XDG_CURRENT_DESKTOP': 'GNOME'}, major))
            self.assertEqual(qt_launch.environment(dict(env, XDG_CURRENT_DESKTOP='niri'), major),
                             dict(env, XDG_CURRENT_DESKTOP='niri'))

    def test_explicit_qt_platform_launchers_are_not_rewritten(self):
        for flag in ('-platform wayland', '--platform=wayland'):
            raw = ('[Desktop Entry]\nType=Application\nName=Custom\nExec=/usr/bin/example ' + flag + '\n').encode()
            with self.assertRaisesRegex(ValueError, 'platform'):
                qt.desktop(raw, self.home / 'qt_launch.py', 6, '/usr/bin/example')

    def test_ini_restore_preserves_same_section_unrelated_edits(self):
        before = b'[Appearance]\nstyle=Old\n'
        after = qt.edit(before.decode(), 'Appearance', {'style': 'Fusion', 'custom_palette': 'true'}).encode()
        current = qt.edit(after.decode(), 'Appearance', {'later': 'yes'}).encode()
        result = qt.parse(qt.restore_ini(before, after, current).decode())
        self.assertEqual(result['Appearance'], {'style': 'Old', 'later': 'yes'})
        created = qt.edit('', 'Appearance', {'style': 'Fusion'}).encode()
        later = qt.edit(created.decode(), 'Appearance', {'personal': 'keep'}).encode()
        self.assertEqual(qt.parse(qt.restore_ini(None, created, later).decode())['Appearance'], {'personal': 'keep'})

    def test_palette_validation_rejects_template_or_invalid_color(self):
        value = qt.neutral(False)
        value['foreground'] = '{{surface}}'
        with self.assertRaises(ValueError):
            qt.palette(value, 6)

    def test_elf_probe_reads_dependencies_without_executing_binary(self):
        # Minimal 64-bit ELF with a dynamic string table and DT_NEEDED.
        raw = bytearray(512)
        raw[:6] = b'\x7fELF\x02\x01'
        struct.pack_into('<HHIQQQIHHHHHH', raw, 16, 3, 62, 1, 0, 0, 64, 0, 64, 0, 0, 64, 3, 0)
        struct.pack_into('<IIQQQQIIQQ', raw, 128, 0, 3, 0, 0, 320, 32, 0, 0, 1, 0)
        struct.pack_into('<IIQQQQIIQQ', raw, 192, 0, 6, 0, 0, 384, 32, 1, 0, 8, 16)
        raw[320:342] = b'\0libQt6Widgets.so.6\0xxx'
        struct.pack_into('<qQ', raw, 384, 1, 1)
        path = self.home / 'application'
        path.write_bytes(raw)
        self.assertEqual(qt.qt_major(path), 6)
        path.write_bytes(b'#!/bin/sh\nexit 0\n')
        self.assertIsNone(qt.qt_major(path))
