"""First-account resource/write budgets and legacy recovery; no live account."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import runpy
import stat
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import appearance


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


class StartupHotfix(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / 'home'
        self.home.mkdir()
        self.installer = module(ROOT / 'install.py', 'hotfix_installer')
        self.installer.HOME = self.home
        self.installer.BACKUP = self.home / '.local/state/oma-theme/project-largo-install'

    def package(self):
        root = self.root / 'package'
        root.mkdir()
        for name in ('src', 'assets', 'bin', 'desktop', 'packaging'):
            (root / name).symlink_to(ROOT / name, target_is_directory=True)
        (root / 'package.json').write_text('{"user_asset_layout":"system-v1"}')
        self.installer.ROOT = root
        return root

    def test_native_account_plan_excludes_immutable_assets_and_is_bounded(self):
        self.package()
        files = self.installer.plan(self.home)
        self.assertLess(len(files), 200, 'Do not regress to thousands of first-account writes')
        self.assertFalse(any(p.is_relative_to(self.home / '.local/share/icons') for p in files))
        self.assertFalse(any(p.is_relative_to(self.home / '.local/share/project-largo') for p in files))
        self.assertIn(self.home / '.config/oma-theme/engine.py', files)

    def test_source_plan_keeps_existing_portable_asset_behavior(self):
        files = self.installer.plan(self.home)
        self.assertGreater(len(files), 6000)
        self.assertIn(self.home / '.local/share/project-largo/manifest.json', files)

    def legacy_transaction(self, count=8):
        directory = self.installer.BACKUP / 'transaction'
        directory.mkdir(parents=True)
        icons = self.home / '.local/share/icons/old-source/mimetypes'
        icons.mkdir(parents=True)
        entries = []
        for index in range(count):
            path = icons / (str(index) + '.svg')
            data = b'<svg/>'
            path.write_bytes(data)
            entries.append(dict(path=str(path), destination=str(path), before=None,
                                after=dict(sha256=hashlib.sha256(data).hexdigest(), mode=0o644)))
        (directory / 'journal.json').write_text(json.dumps(entries))
        (directory / 'progress.json').write_text(str(count - 1))
        return icons, directory

    def test_interrupted_beta1_cleanup_syncs_directories_not_each_deleted_icon(self):
        icons, directory = self.legacy_transaction(128)
        calls = []
        actual = os.fsync
        def sync(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                calls.append(fd)
            actual(fd)
        progress = []
        with patch.object(self.installer.os, 'fsync', side_effect=sync):
            self.installer.recover_transaction(progress=progress.append)
        self.assertEqual(list(icons.iterdir()), [])
        self.assertFalse(directory.exists())
        self.assertEqual(len(calls), 2, 'One icon-directory flush plus journal retirement, not 128 flushes')
        self.assertTrue(any(event['phase'] == 'recover' and event['current'] == 128 for event in progress))

    def test_interrupted_beta1_cleanup_still_preserves_concurrent_edits(self):
        icons, directory = self.legacy_transaction()
        (icons / '7.svg').write_bytes(b'personal change')
        with self.assertRaisesRegex(SystemExit, 'concurrent edit'):
            self.installer.recover_transaction()
        self.assertEqual(len(list(icons.iterdir())), 8)
        self.assertTrue(directory.exists())

    def small_install(self, progress):
        target = self.home / '.config/oma-theme/example.py'
        with patch.object(self.installer, 'plan', return_value={target: (b'# managed\n', 0o644)}), \
             patch.object(self.installer, 'provenance', return_value={'version': 'fixture'}), \
             patch.object(self.installer.appearance, 'setup', return_value=False):
            self.installer.install(progress=progress)
        self.assertEqual(target.read_bytes(), b'# managed\n')

    def test_preparation_reports_transaction_phases_and_real_counts(self):
        progress = []
        self.small_install(progress.append)
        self.assertTrue({'check', 'assets', 'prepare', 'publish', 'verify', 'finish'}.issubset(
            {event['phase'] for event in progress}))
        verified = [event for event in progress if event['phase'] == 'verify'][-1]
        self.assertEqual(verified['current'], verified['total'])

    def test_disappearing_progress_consumer_does_not_break_transaction(self):
        def failed(event):
            raise BrokenPipeError('consumer disappeared')
        self.small_install(failed)
        self.assertTrue((self.installer.BACKUP / 'files.json').is_file())

    def test_rpm_expands_assets_only_to_unique_system_theme_names(self):
        installer = module(ROOT / 'packaging/install_shared_assets.py', 'hotfix_shared_assets')
        destination = self.root / 'system-icons'
        installer.install(destination)
        self.assertEqual({p.name for p in destination.iterdir()}, {'Project-Largo-Bibata', 'Project-Largo-YAMIS'})
        self.assertTrue((destination / 'Project-Largo-YAMIS/index.theme').is_file())
        self.assertTrue((destination / 'Project-Largo-Bibata/cursors/left_ptr').is_file())

    def test_shared_archive_rejects_traversal_before_writing(self):
        installer = module(ROOT / 'packaging/install_shared_assets.py', 'hotfix_shared_assets_bad')
        source = self.root / 'assets'
        source.mkdir()
        archive = source / 'icons.tar.xz'
        with tarfile.open(archive, 'w:xz') as tar:
            entry = tarfile.TarInfo('../escape.svg')
            entry.size = 1
            tar.addfile(entry, io.BytesIO(b'x'))
        (source / 'manifest.json').write_text(json.dumps(dict(icon_archive='icons.tar.xz', files={
            'icons.tar.xz': dict(sha256=hashlib.sha256(archive.read_bytes()).hexdigest())})))
        with self.assertRaises(ValueError):
            installer.install(self.root / 'output', source)
        self.assertFalse((self.root / 'escape.svg').exists())

    def test_default_wallpaper_uses_package_resources(self):
        root = self.package()
        resources = self.root / 'shared-wallpaper'
        resources.mkdir()
        image = resources / 'example.jpg'
        image.write_bytes(b'image')
        (resources / 'manifest.json').write_text('{"themes":{"Example":{"default":"example.jpg"}}}')
        obj = Mock()
        from types import SimpleNamespace
        from gi.repository import Gio
        with patch.object(appearance, 'shared_assets', return_value=resources), patch.object(Gio.Settings, 'new', return_value=obj):
            self.assertTrue(appearance.default_wallpaper(SimpleNamespace(HOME=self.home), 'Example'))
        obj.set_string.assert_any_call('picture-uri', image.as_uri())

    def test_shared_yamis_source_is_read_only_and_preferred(self):
        values = runpy.run_path(str(ROOT / 'assets/noctalia/yamis-colour.py'))
        main = values['main']
        source = self.root / 'shared-icons'
        source.mkdir()
        (source / 'index.theme').write_text('[Icon Theme]\nName=Shared\n')
        state = self.home / '.local/state/noctalia'
        state.mkdir(parents=True)
        (state / 'yamis-colour.json').write_text('{"accent":"#123456"}')
        render = Mock(return_value=1)
        with patch.dict(main.__globals__, HOME=self.home, ICONS=self.home / '.local/share/icons',
                        STATE=state, PACKAGE_SOURCE=source, render=render), \
             patch('subprocess.check_output', return_value="'Project-Largo-YAMIS'\n"), \
             patch('subprocess.run'):
            main()
        self.assertEqual(render.call_args.args[0], source)
        self.assertEqual((source / 'index.theme').read_text(), '[Icon Theme]\nName=Shared\n')
