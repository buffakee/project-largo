"""GTK support enrollment tests use disposable homes and no Flatpak commands."""
import configparser
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import gtk_support
import integration_apps
import integrations


class GTKSupportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name) / 'home'
        self.home.mkdir()
        self.source = Path(self.tmp.name) / 'themes'
        for name in ('adw-gtk3', 'adw-gtk3-dark'):
            css = self.source / name / 'gtk-3.0/gtk.css'
            css.parent.mkdir(parents=True)
            css.write_text('/* package theme */')

    def test_override_preserves_other_groups_and_is_idempotent(self):
        original = b'# keep\n[Context]\nfilesystems=xdg-download;\n\n[Environment]\nKEEP=yes\n'
        result = gtk_support.override(original)
        self.assertIn(b'# keep', result)
        self.assertIn(b'xdg-download;', result)
        self.assertIn(b'[Environment]\nKEEP=yes\n', result)
        self.assertEqual(gtk_support.override(result), result)
        for grant in gtk_support.ACCESS:
            self.assertIn(grant.encode(), result)

    def test_denials_and_unknown_lists_refused(self):
        for value in ('!xdg-config;', '!~/.themes;', '!home;', 'path\\;name;',
                      'foo;\nfilesystems=bar;'):
            with self.subTest(value=value), self.assertRaises((ValueError, configparser.Error)):
                gtk_support.override(('[Context]\nfilesystems=' + value).encode())

    def test_existing_create_permission_is_not_downgraded(self):
        raw = b'[Context]\nfilesystems=~/.themes:create;xdg-data/icons:rw;\n'
        result = gtk_support.override(raw)
        self.assertIn(b'~/.themes:create;', result)
        self.assertNotIn(b'~/.themes:ro;', result)
        self.assertNotIn(b'xdg-data/icons:ro;', result)

    def test_missing_package_reuses_complete_managed_copy_only(self):
        for name in ('adw-gtk3', 'adw-gtk3-dark'):
            base = self.home / '.themes' / name
            (base / 'gtk-3.0/assets').mkdir(parents=True)
            (base / 'index.theme').write_text('[Desktop Entry]\nName=theme\n')
            (base / '.project-largo-managed').write_text('existing Largo copy')
            (base / 'gtk-3.0/assets/a.svg').write_text('<svg/>')
            (base / 'gtk-3.0/gtk.css').write_text('a { background: url("assets/a.svg"); }')
        self.assertEqual(gtk_support.theme_files(self.home, self.source / 'missing'), {})
        (base / 'gtk-3.0/assets/a.svg').unlink()
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            gtk_support.theme_files(self.home, self.source / 'missing')

    def test_missing_package_unmanaged_theme_and_symlink_refused(self):
        with self.assertRaises(FileNotFoundError):
            gtk_support.theme_files(self.home, self.source / 'missing')
        theme = self.home / '.themes/adw-gtk3'
        theme.mkdir(parents=True)
        (theme / 'user.css').write_text('/* personal */')
        with self.assertRaisesRegex(ValueError, 'unmanaged'):
            gtk_support.theme_files(self.home, self.source)
        (theme / 'user.css').unlink()
        theme.rmdir()
        theme.symlink_to(self.source / 'adw-gtk3')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            gtk_support.theme_files(self.home, self.source)

    def test_enrollment_and_journal_restore(self):
        context = integrations.Context(self.home, processes=lambda names: [])
        context.flatpak = lambda app: app == 'org.chromium.Chromium'
        adapter = integration_apps.GTKSupport(context)
        target = adapter.discover()[0]
        path = self.home / '.local/share/flatpak/overrides/org.chromium.Chromium'
        path.parent.mkdir(parents=True)
        original = b'[Environment]\nKEEP=yes\n'
        path.write_bytes(original)
        real_theme_files = gtk_support.theme_files
        with patch.object(gtk_support, 'theme_files',
                          side_effect=lambda home: real_theme_files(home, self.source)):
            tx = integrations.Transaction(context, target['key'])
            tx.app, tx.target = adapter.name, target
            adapter.enroll(target, tx, {}, 'oma Bubblegum')
            tx.save('complete')
            self.assertIn(b'xdg-config/gtk-4.0:ro', path.read_bytes())
            self.assertEqual(adapter.inspect(target, {}, 'oma Bubblegum')['state'], 'Ready')
            self.assertFalse((path.parent / 'global').exists())
            self.assertFalse((path.parent / 'com.spotify.Client').exists())
            global_file = path.parent / 'global'
            denial = b'[Context]\nfilesystems=!xdg-config/gtk-3.0;\n'
            global_file.write_bytes(denial)
            # Revoking global access later must not prevent removing our grants.
            integrations.restore(context, tx.directory.name)
            self.assertEqual(global_file.read_bytes(), denial)
            global_file.unlink()
            # Recovery leaves empty directories; they must not prevent setup.
            self.assertTrue(adapter.plan(target, {}, 'oma Largo'))
        self.assertEqual(path.read_bytes(), original)
        self.assertFalse((self.home / '.themes/adw-gtk3/gtk-3.0/gtk.css').exists())

    def test_absent_apps_skip_without_publication(self):
        context = integrations.Context(self.home)
        context.flatpak = lambda app: False
        adapter = integration_apps.GTKSupport(context)
        self.assertEqual(adapter.inspect(adapter.discover()[0])['state'], 'Not installed')
        self.assertFalse((self.home / '.themes').exists())

    def test_global_denial_prevents_more_specific_grants(self):
        context = integrations.Context(self.home)
        context.flatpak = lambda app: app == 'org.chromium.Chromium'
        adapter = integration_apps.GTKSupport(context)
        path = self.home / '.local/share/flatpak/overrides/global'
        path.parent.mkdir(parents=True)
        original = b'[Context]\nfilesystems=!xdg-config;\n'
        path.write_bytes(original)
        with self.assertRaisesRegex(ValueError, 'denial'):
            adapter.plan(adapter.discover()[0], {}, 'oma Largo')
        self.assertEqual(path.read_bytes(), original)
        self.assertFalse((self.home / '.themes').exists())
