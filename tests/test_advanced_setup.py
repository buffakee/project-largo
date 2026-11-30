"""Offline advanced-recipe checks; no builds, installed apps or live profiles."""
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


setup = load('advanced_setup', 'tools/setup-advanced.py')
archive = load('advanced_archive', 'extras/advanced/opencode/archive.py')


def asar(files):
    tree, blobs, offset = {'files': {}}, [], 0
    for name, raw in files.items():
        parent = tree
        parts = name.split('/')
        for part in parts[:-1]:
            parent = parent['files'].setdefault(part, {'files': {}})
        parent['files'][parts[-1]] = dict(offset=str(offset), size=len(raw),
            integrity=dict(algorithm='SHA256', blockSize=4, hash=hashlib.sha256(raw).hexdigest(),
                           blocks=[hashlib.sha256(raw[i:i + 4]).hexdigest() for i in range(0, len(raw), 4)]))
        offset += len(raw)
        blobs.append(raw)
    header = json.dumps(tree, separators=(',', ':')).encode()
    payload = struct.pack('<I', len(header)) + header
    payload += b'\0' * (-len(payload) % 4)
    packed = struct.pack('<I', len(payload)) + payload
    return struct.pack('<II', 4, len(packed)) + packed + b''.join(blobs)


class RecipeTests(unittest.TestCase):
    def test_all_original_payload_checksums(self):
        data = setup.manifest()
        self.assertEqual(set(data['recipes']), {'gtk4', 'wordcraft', 'opencode-desktop'})
        self.assertTrue(all(not r['automatic_install'] for r in data['recipes'].values()))

    def test_bundle_tamper_and_path_escape_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'payload').write_bytes(b'changed')
            data = dict(schema=1, payloads={'payload': '0' * 64})
            (root / 'manifest.json').write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, 'checksum'):
                setup.manifest(root)
            data['payloads'] = {'../outside': '0' * 64}
            (root / 'manifest.json').write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, 'checksum'):
                setup.manifest(root)

    def test_readonly_plan_never_attests(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            config = home / 'config.json'
            original = b'{"advanced_palette_capabilities":[],"unrelated":42}\n'
            config.write_bytes(original)
            with patch.dict('os.environ', HOME=str(home)), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(setup.main(['plan']), 0)
            records = json.loads(out.getvalue())
            self.assertTrue(all(r['recipe_available'] for r in records))
            self.assertTrue(all(not r['installed_runtime_verified'] for r in records))
            self.assertTrue(all(r['capability_flags_written'] == [] for r in records))
            self.assertEqual(config.read_bytes(), original)
            self.assertEqual(list(home.iterdir()), [config])

    def test_stock_app_presence_is_insufficient(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'resources').mkdir()
            (root / 'resources/app.asar').write_bytes(b'stock')
            (root / 'ai.opencode.desktop').write_bytes(b'stock')
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = setup.main(['check-source', '--recipe', 'opencode-desktop', '--source', str(root)])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(out.getvalue())['capability_flags_written'], [])

    def test_gtk_wrong_version_bytes_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'gtk-4.22.5.tar.xz'
            path.write_bytes(b'correct filename is not sufficient')
            with self.assertRaisesRegex(ValueError, 'exact GTK'):
                setup.check_source('gtk4', path, setup.manifest())

    def test_wordcraft_preimages_lockfile_and_existing_patch(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            data = copy.deepcopy(setup.manifest())
            recipe = data['recipes']['wordcraft']
            (root / 'Cargo.lock').write_bytes(b'locked')
            recipe['lock_sha256'] = hashlib.sha256(b'locked').hexdigest()
            recipe['preimage_git_blobs'] = {'crates/ui-egui/src/lib.rs': hashlib.sha1(b'blob 3\0abc').hexdigest()}
            path = root / 'crates/ui-egui/src/lib.rs'
            path.parent.mkdir(parents=True)
            path.write_bytes(b'abc')
            setup.check_source('wordcraft', root, data)
            path.write_bytes(b'abd')
            with self.assertRaisesRegex(ValueError, 'preimage'):
                setup.check_source('wordcraft', root, data)
            path.write_bytes(b'abc')
            path.with_name('largo.rs').write_bytes(b'conflict')
            with self.assertRaisesRegex(ValueError, 'already patched'):
                setup.check_source('wordcraft', root, data)
            (root / 'Cargo.lock').write_bytes(b'drift')
            with self.assertRaisesRegex(ValueError, 'lockfile'):
                setup.check_source('wordcraft', root, data)


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='largo advanced ')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / 'source'
        (self.source / 'resources').mkdir(parents=True)
        self.files = {
            'package.json': b'{"version":"1.19.4"}',
            'out/main/index.js': b'// main',
            'out/preload/index.js': b'// preload',
            'out/renderer/assets/main-test.js': b'function resolveThemeVariant(){} function resolveThemeVariantV2(){}',
            'unchanged.txt': b'preserve exactly',
        }
        self.raw = asar(self.files)
        (self.source / 'resources/app.asar').write_bytes(self.raw)
        (self.source / 'ai.opencode.desktop').write_bytes(b'fixture executable; never run')
        (self.source / 'support.dat').write_bytes(b'support')
        (self.source / 'resources/other.dat').write_bytes(b'other')
        self.hashes = {name: archive.digest(self.source / name) for name in archive.SOURCE_HASHES}
        # Only fixture input hashes differ; real hook/version/structure guards still run.
        guard = patch.dict(archive.SOURCE_HASHES, self.hashes)
        guard.start()
        self.addCleanup(guard.stop)

    def test_exactly_three_changes_and_recomputed_integrity(self):
        encoded = archive.adapted(self.source)
        self.assertEqual(encoded, archive.adapted(self.source))
        result = archive.Archive(encoded)
        changed = [name for name, raw in self.files.items() if result.get(name) != raw]
        self.assertEqual(set(changed), set(self.files) - {'package.json', 'unchanged.txt'})
        for name in changed:
            info = dict(result.entries())[name]
            raw = result.get(name)
            self.assertEqual(info['integrity']['hash'], hashlib.sha256(raw).hexdigest())
            self.assertEqual(info['integrity']['blocks'],
                             [hashlib.sha256(raw[i:i + 4]).hexdigest() for i in range(0, len(raw), 4)])
        self.assertEqual((self.source / 'resources/app.asar').read_bytes(), self.raw)

    def test_stage_verify_and_stock_runtime_rejection(self):
        runtime = self.root / 'new runtime'
        archive.stage(self.source, runtime)
        archive.verify_runtime(self.source, runtime)
        self.assertTrue((runtime / 'support.dat').is_symlink())
        (runtime / 'resources/app.asar').write_bytes(self.raw)
        with self.assertRaisesRegex(ValueError, 'ASAR mismatch'):
            archive.verify_runtime(self.source, runtime)

    def test_no_overwrite_or_nested_install(self):
        runtime = self.root / 'occupied'
        runtime.mkdir()
        (runtime / 'keep').write_bytes(b'user work')
        with self.assertRaisesRegex(ValueError, 'must be new'):
            archive.stage(self.source, runtime)
        self.assertEqual((runtime / 'keep').read_bytes(), b'user work')
        with self.assertRaisesRegex(ValueError, 'outside'):
            archive.stage(self.source, self.source / 'nested')
        self.assertFalse((self.source / 'nested').exists())

    def test_package_update_invalidates_runtime(self):
        runtime = self.root / 'runtime'
        archive.stage(self.source, runtime)
        (self.source / 'ai.opencode.desktop').write_bytes(b'new package')
        with self.assertRaisesRegex(ValueError, 'Unreviewed'):
            archive.verify_runtime(self.source, runtime)

    def test_runtime_support_link_drift_rejected(self):
        runtime = self.root / 'runtime'
        archive.stage(self.source, runtime)
        (runtime / 'support.dat').unlink()
        (runtime / 'support.dat').write_bytes(b'support')
        with self.assertRaisesRegex(ValueError, 'support link'):
            archive.verify_runtime(self.source, runtime)

    def test_wrong_embedded_version_despite_allowed_hash(self):
        self.files['package.json'] = b'{"version":"2.0.0"}'
        path = self.source / 'resources/app.asar'
        path.write_bytes(asar(self.files))
        with patch.dict(archive.SOURCE_HASHES, {'resources/app.asar': archive.digest(path)}):
            with self.assertRaisesRegex(ValueError, 'version'):
                archive.adapted(self.source)

    def test_malformed_archive_and_out_of_bounds(self):
        with self.assertRaisesRegex(ValueError, 'Truncated'):
            archive.Archive(b'bad')
        with self.assertRaisesRegex(ValueError, 'entry'):
            archive.Archive(self.raw[:-4])


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='migration home ')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.config = self.home / '.config/project-largo/integrations.json'
        # Runtime verification itself is exercised with exact-byte fixtures in
        # test_runtime_capabilities. No migration test probes installed apps.
        def overlay(home, config):
            result = copy.deepcopy(config)
            result['advanced_palette_capabilities'] = ['future', 'opencode-desktop']
            return result
        guard = patch.dict(setup.CAPABILITIES, effective_config=overlay)
        guard.start()
        self.addCleanup(guard.stop)

    def seed(self):
        self.config.parent.mkdir(parents=True)
        raw = b'{"unrelated":{"keep":42},"advanced_palette_capabilities":["future"]}\n'
        self.config.write_bytes(raw)
        self.config.chmod(0o640)
        return raw

    def test_migrate_preserves_preimage_config_mode_data_and_repeat(self):
        original = self.seed()
        data = self.home / '.local/state/noctalia/application-themes/opencode-desktop.json'
        data.parent.mkdir(parents=True)
        data.write_bytes(b'{"enabled":false}\n')
        record = setup.migrate(self.home)
        self.assertTrue(record['changed'])
        self.assertEqual(Path(record['backup']).read_bytes(), original)
        self.assertEqual(Path(record['backup']).stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.config.stat().st_mode & 0o777, 0o640)
        self.assertEqual(json.loads(self.config.read_text())['unrelated'], {'keep': 42})
        self.assertEqual(data.read_bytes(), b'{"enabled":false}\n')
        self.assertEqual(record['capability_flags_written'], ['opencode-desktop'])
        self.assertFalse(setup.migrate(self.home)['changed'])
        self.assertEqual(len(list(self.config.parent.glob('integrations.before-advanced-*'))), 1)

    def test_no_verified_runtime_and_no_config_creates_nothing(self):
        with patch.dict(setup.CAPABILITIES, effective_config=lambda h, c: {'advanced_palette_capabilities': []}):
            self.assertFalse(setup.migrate(self.home)['changed'])
        self.assertEqual(list(self.home.iterdir()), [])

    def test_atomic_replace_failure_keeps_original_and_backup(self):
        original = self.seed()
        with patch.object(setup.os, 'replace', side_effect=OSError('injected failure')):
            with self.assertRaises(OSError):
                setup.migrate(self.home)
        self.assertEqual(self.config.read_bytes(), original)
        self.assertEqual(len(list(self.config.parent.glob('integrations.before-advanced-*'))), 1)
        self.assertEqual(list(self.config.parent.glob('.advanced-*')), [])

    def test_invalid_config_and_redirected_target_rejected(self):
        self.seed()
        self.config.write_bytes(b'not json')
        with self.assertRaises(ValueError):
            setup.migrate(self.home)
        self.assertEqual(self.config.read_bytes(), b'not json')
        self.config.unlink()
        outside = self.home / 'keep'
        outside.write_bytes(b'preserve')
        self.config.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, 'redirected'):
            setup.migrate(self.home)
        self.assertEqual(outside.read_bytes(), b'preserve')

    def test_concurrent_edit_is_preserved(self):
        original = self.seed()
        def changed_during_verification(home, config):
            self.config.write_bytes(b'{"concurrent":true}\n')
            return {'advanced_palette_capabilities': ['opencode-desktop']}
        with patch.dict(setup.CAPABILITIES, effective_config=changed_during_verification):
            with self.assertRaisesRegex(ValueError, 'changed during migration'):
                setup.migrate(self.home)
        self.assertEqual(self.config.read_bytes(), b'{"concurrent":true}\n')
        backup = next(self.config.parent.glob('integrations.before-advanced-*'))
        self.assertEqual(backup.read_bytes(), original)
        self.assertEqual(list(self.config.parent.glob('.advanced-*')), [])

    def test_conflicting_backup_and_redirected_parent_refused(self):
        original = self.seed()
        backup = self.config.with_name('integrations.before-advanced-' + hashlib.sha256(original).hexdigest() + '.json')
        backup.write_bytes(b'conflict')
        with self.assertRaisesRegex(ValueError, 'Conflicting migration backup'):
            setup.migrate(self.home)
        self.assertEqual(self.config.read_bytes(), original)
        self.config.parent.rename(self.home / 'redirected')
        self.config.parent.symlink_to(self.home / 'redirected')
        with self.assertRaisesRegex(ValueError, 'redirected migration path'):
            setup.migrate(self.home)

    def test_detect_cli_is_read_only_and_migrate_requires_explicit_home(self):
        before = list(self.home.iterdir())
        records = {'wordcraft': {'verified': False}, 'opencode-desktop': {'verified': True}}
        with patch.dict(setup.CAPABILITIES, detect=lambda home: records), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(setup.main(['detect', '--home', str(self.home)]), 0)
        self.assertEqual(json.loads(out.getvalue()), records)
        self.assertEqual(list(self.home.iterdir()), before)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            setup.main(['migrate'])


if __name__ == '__main__':
    unittest.main()
