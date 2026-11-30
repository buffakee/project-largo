"""Installer lifecycle and refusal checks in disposable homes only."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class InstallUpgrade(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        spec = importlib.util.spec_from_file_location('largo_installer', ROOT / 'install.py')
        self.installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.installer)
        self.installer.HOME = self.home
        self.installer.BACKUP = self.home / '.local/state/oma-theme/project-largo-install'

    def seed(self, relative, data):
        path = self.home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def fixture(self, gtk=b'@import url("noctalia.css");\n'):
        source = self.seed('.config/oma-theme/picker.py', b'# installed source\n')
        entry = self.seed('.config/gtk-4.0/gtk.css', gtk)
        records = [{'path': str(p), 'exists': False, 'file': str(i), 'mode': 420,
                    'installed_sha256': self.installer.digest(p.read_bytes())}
                   for i, p in enumerate((source, entry))]
        self.seed('.local/state/oma-theme/project-largo-install/files.json',
                  json.dumps(records).encode())
        return source, entry

    def snapshot(self):
        return {str(p.relative_to(self.home)): (hashlib.sha256(p.read_bytes()).hexdigest(),
                                               p.stat().st_mode)
                 for p in self.home.rglob('*') if p.is_file()}

    def test_local_migration_preserves_appearance_and_records_sources(self):
        code = '''
import runpy
from pathlib import Path
from gi.repository import Gio
o = Gio.Settings.new('org.gnome.desktop.interface')
o.set_string('icon-theme', 'personal-icons')
o.set_string('cursor-theme', 'personal-cursor')
o.set_string('gtk-theme', 'adw-gtk3-dark')
runpy.run_path('install.py', run_name='__main__')
assert o.get_string('icon-theme') == 'personal-icons'
assert o.get_string('cursor-theme') == 'personal-cursor'
assert o.get_string('gtk-theme') == 'adw-gtk3-dark'
assert (Path.home()/'.local/state/oma-theme/appearance-install.json').is_file()
'''
        env = dict(os.environ, HOME=str(self.home), GSETTINGS_BACKEND='memory',
                   XDG_CONFIG_HOME=str(self.home / '.config'), XDG_DATA_HOME=str(self.home / '.local/share'),
                   XDG_STATE_HOME=str(self.home / '.local/state'), XDG_CACHE_HOME=str(self.home / '.cache'))
        result = subprocess.run([sys.executable, '-B', '-c', code, '--migrate-local'],
                                cwd=ROOT, env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        source = self.home / '.config/oma-theme/engine.py'
        self.assertEqual(source.read_bytes(), (ROOT / 'src/engine.py').read_bytes())

    def test_upgrade_and_dry_run_refuse_before_any_writes(self):
        source, entry = self.fixture()
        source.write_bytes(b'# locally edited\n')
        before = self.snapshot()
        for dry_run in (False, True):
            with self.subTest(dry_run=dry_run), patch.object(self.installer, 'plan') as plan:
                with self.assertRaisesRegex(SystemExit, 'Installed file changed'):
                    self.installer.install(dry_run)
                plan.assert_not_called()
                self.assertEqual(self.snapshot(), before)

    def test_legacy_marker_only_normalization_is_narrow(self):
        source, entry = self.fixture(gtk=b'/* user CSS, no final newline */')
        manifest = self.installer.BACKUP / 'files.json'
        records = json.loads(manifest.read_text())
        entry.write_bytes(entry.read_bytes() + b'\n/* Project Largo GTK4 live reload: 123 */\n')
        self.installer.check_owned(records, 'reinstalling')
        self.installer.check_owned(records, 'uninstalling')
        entry.write_bytes(entry.read_bytes() + b'/* user addition */\n')
        with self.assertRaisesRegex(SystemExit, 'Installed file changed'):
            self.installer.check_owned(records, 'reinstalling')
        entry.write_bytes(b'/* user CSS, no final newline */')
        source.write_bytes(source.read_bytes() + b'/* Project Largo GTK4 live reload: 123 */\n')
        with self.assertRaisesRegex(SystemExit, 'Installed file changed'):
            self.installer.check_owned(records, 'uninstalling')

    def test_missing_source_and_retargeted_symlink_refuse(self):
        source, entry = self.fixture()
        records = json.loads((self.installer.BACKUP / 'files.json').read_text())
        original = source.read_bytes()
        source.unlink()
        with self.assertRaisesRegex(SystemExit, 'Installed file changed'):
            self.installer.check_owned(records, 'reinstalling')
        other = self.seed('other.py', original)
        source.symlink_to(other)
        with self.assertRaisesRegex(SystemExit, 'target changed'):
            self.installer.check_owned(records, 'reinstalling')

    def test_legacy_entry_symlink_and_malformed_marker(self):
        source, entry = self.fixture()
        records = json.loads((self.installer.BACKUP / 'files.json').read_text())
        target = self.home / 'user-gtk.css'
        entry.rename(target)
        entry.symlink_to(target)
        records[1]['path'] = str(target)
        body = target.read_bytes()
        target.write_bytes(body + b'/* Project Largo GTK4 live reload: 789 */\n')
        self.installer.check_owned(records, 'reinstalling')
        target.write_bytes(body + b'/* Project Largo GTK4 live reload: edited */\n')
        with self.assertRaisesRegex(SystemExit, 'Installed file changed'):
            self.installer.check_owned(records, 'uninstalling')

    def upgrade_fixture(self):
        """Real installer publication, small source kit and no desktop enrollment."""
        first = self.seed('.config/oma-theme/first.py', b'# before Largo\n')
        second = self.home / '.config/oma-theme/second.py'
        files = {first: (b'# release one\n', 0o644), second: (b'# release one\n', 0o755)}
        for name, replacement in (
                ('plan', lambda: files), ('provenance', lambda _: {'version': 'test'})):
            mock = patch.object(self.installer, name, replacement)
            mock.start()
            self.addCleanup(mock.stop)
        for name in ('setup', 'restore_setup'):
            mock = patch.object(self.installer.appearance, name, return_value=False)
            mock.start()
            self.addCleanup(mock.stop)
        self.installer.install()
        before = self.snapshot()
        files[first] = (b'# release two\n', 0o644)
        files[second] = (b'# release two\n', 0o755)
        return first, second, files, before

    def test_failed_mid_publication_rolls_back_and_retry_uninstalls_originals(self):
        first, second, files, before = self.upgrade_fixture()
        manifest = self.installer.BACKUP / 'files.json'
        committed = manifest.read_bytes()
        original_backup = (self.installer.BACKUP / '0').read_bytes()
        write = self.installer.write
        failed = False
        def failing(path, data, mode, **kwargs):
            nonlocal failed
            if path == second and not failed:
                failed = True
                self.assertEqual(first.read_bytes(), files[first][0])
                self.assertEqual(manifest.read_bytes(), committed)
                # Failure after rename is ambiguous to the caller, too.
                write(path, data, mode, **kwargs)
                raise OSError('injected mid-publication failure')
            write(path, data, mode, **kwargs)
        with patch.object(self.installer, 'write', failing):
            with self.assertRaisesRegex(OSError, 'injected'):
                self.installer.install()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual((self.installer.BACKUP / '0').read_bytes(), original_backup)
        self.installer.install()
        self.assertEqual(first.read_bytes(), files[first][0])
        self.installer.uninstall()
        self.assertEqual(first.read_bytes(), b'# before Largo\n')
        self.assertFalse(second.exists())

    def test_failure_after_manifest_publication_restores_committed_manifest(self):
        first, second, files, before = self.upgrade_fixture()
        manifest = self.installer.BACKUP / 'files.json'
        write = self.installer.write
        failed = False
        def failing(path, data, mode, **kwargs):
            nonlocal failed
            write(path, data, mode, **kwargs)
            if path == manifest and not failed:
                failed = True
                raise OSError('failure after manifest rename')
        with patch.object(self.installer, 'write', failing):
            with self.assertRaisesRegex(OSError, 'manifest rename'):
                self.installer.install()
        self.assertEqual(self.snapshot(), before)
        self.installer.install()
        self.installer.check_owned(json.loads(manifest.read_text()), 'reinstalling')

    def test_process_exit_recovers_on_retry_and_dry_run_is_read_only(self):
        first, second, files, before = self.upgrade_fixture()
        code = '''
import importlib.util, os, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location('installer', sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.HOME = Path(sys.argv[2])
m.BACKUP = m.HOME / '.local/state/oma-theme/project-largo-install'
first, second = (m.HOME / '.config/oma-theme' / name for name in ('first.py', 'second.py'))
write = m.write
def interrupted(path, data, mode, **kwargs):
    write(path, data, mode, **kwargs)
    if path == second:
        os._exit(77)
m.write = interrupted
m.publish_transaction({first: (b'# release two\\n', 420), second: (b'# release two\\n', 493)})
'''
        result = subprocess.run([sys.executable, '-c', code, str(ROOT / 'install.py'), str(self.home)],
                                env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
        self.assertEqual(result.returncode, 77)
        interrupted = self.snapshot()
        with self.assertRaisesRegex(SystemExit, 'Interrupted installer transaction'):
            self.installer.install(dry_run=True)
        self.assertEqual(self.snapshot(), interrupted)
        self.installer.install()
        self.assertFalse((self.installer.BACKUP / 'transaction').exists())
        self.assertEqual(first.read_bytes(), files[first][0])
        self.installer.uninstall()
        self.assertEqual(first.read_bytes(), b'# before Largo\n')

    def test_concurrent_edit_blocks_rollback_without_overwriting_edit(self):
        first, second, files, before = self.upgrade_fixture()
        manifest = self.installer.BACKUP / 'files.json'
        committed = manifest.read_bytes()
        write = self.installer.write
        def failing(path, data, mode, **kwargs):
            if path == second:
                first.write_bytes(b'# concurrent user edit\n')
                raise OSError('publication failed')
            write(path, data, mode, **kwargs)
        with patch.object(self.installer, 'write', failing):
            with self.assertRaisesRegex(SystemExit, 'concurrent edit'):
                self.installer.install()
        self.assertEqual(first.read_bytes(), b'# concurrent user edit\n')
        self.assertEqual(manifest.read_bytes(), committed)
        blocked = self.snapshot()
        with self.assertRaisesRegex(SystemExit, 'concurrent edit'):
            self.installer.uninstall()
        self.assertEqual(self.snapshot(), blocked)
        # Simulate explicit user review/resolution to recognized published bytes.
        first.write_bytes(files[first][0])
        self.installer.install()
        self.assertEqual(first.read_bytes(), files[first][0])
        self.installer.uninstall()
        self.assertEqual(first.read_bytes(), b'# before Largo\n')

    def test_edit_after_intent_before_replace_is_preserved(self):
        first, second, files, before = self.upgrade_fixture()
        write = self.installer.write
        def concurrent(path, data, mode, **kwargs):
            if path == second:
                second.write_bytes(b'# user edit after publication intent\n')
            write(path, data, mode, **kwargs)
        with patch.object(self.installer, 'write', concurrent):
            with self.assertRaisesRegex(SystemExit, 'concurrent edit'):
                self.installer.install()
        self.assertEqual(second.read_bytes(), b'# user edit after publication intent\n')
        self.assertTrue((self.installer.BACKUP / 'transaction/journal.json').exists())

    @unittest.skipIf(os.geteuid() == 0, 'Installer is user-only')
    def test_real_install_upgrade_marker_uninstall_and_fresh_install(self):
        env = dict(os.environ, HOME=str(self.home), GSETTINGS_BACKEND='memory',
                   PYTHONDONTWRITEBYTECODE='1')
        def call(*args):
            result = subprocess.run([sys.executable, str(ROOT / 'install.py'), *args],
                                    env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        original = b'/* original GTK entry */'
        entry = self.seed('.config/gtk-4.0/gtk.css', original)
        call('--dry-run')
        self.assertEqual(entry.read_bytes(), original)
        call()
        provenance = json.loads((self.installer.BACKUP / 'provenance.json').read_text())
        self.assertEqual(provenance['version'], (ROOT / 'VERSION').read_text().strip())
        self.assertIn('src/gtk-live.py', provenance['sources'])
        self.assertNotIn(str(ROOT), json.dumps(provenance))
        image = self.home / '.local/share/project-largo/wallpapers/Bubblegum.png'
        self.assertEqual(hashlib.sha256(image.read_bytes()).hexdigest(),
                         '120798526c126f9a3a043f93ae5e7f93719c4dfea2cbd2ab2454268a38ffb10e')
        # Simulate a prior release by changing both its installed source and recorded hash.
        source = self.home / '.config/oma-theme/picker.py'
        source.write_bytes(b'# previous release\n')
        manifest = self.installer.BACKUP / 'files.json'
        records = json.loads(manifest.read_text())
        for record in records:
            if record['path'] == str(source):
                record['installed_sha256'] = self.installer.digest(source.read_bytes())
        manifest.write_text(json.dumps(records))
        entry.write_bytes(entry.read_bytes() + b'/* Project Largo GTK4 live reload: 123 */\n')
        call()
        self.assertEqual(source.read_bytes(), (ROOT / 'src/picker.py').read_bytes())
        entry.write_bytes(entry.read_bytes().replace(b'reload: 123', b'reload: 456'))
        call('--uninstall')
        self.assertEqual(entry.read_bytes(), original)
        self.assertFalse(manifest.exists())
        call()
        call('--uninstall')
        self.assertEqual(entry.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
