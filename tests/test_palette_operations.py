"""Crash boundaries and conflict refusal; synthetic files/settings only."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import palette_operations as operations
import palette_results
from picker_appearance import stock_colors


WORKER = r'''
import json, os, sys
from pathlib import Path
import palette_operations as p
root, stage = Path(sys.argv[1]), sys.argv[2]
settings = root / 'desktop.json'
def get(schema, key): return json.loads(settings.read_text()).get(key)
def put(schema, key, value):
    data = json.loads(settings.read_text()); data[key] = value
    p.durable_write(settings, p.encoded(data))
op = p.Operation(root / 'state', 'oma New', 'gnome', get, put)
original = p.durable_write
def write(path, data, *args):
    if stage == 'intent' and Path(path).name == 'target.css': os._exit(77)
    original(path, data, *args)
    if stage == 'file' and Path(path).name == 'target.css': os._exit(77)
p.durable_write = write
op.write(root / 'target.css', b'new')
op.write(root / 'created.css', b'created')
op.setting('interface', 'theme', "'new'")
if stage == 'setting': os._exit(77)
record = dict(palette='oma New', desktop='gnome', core_applied=True, operation_state='refreshing', hooks={})
paths = [root / 'state/gnome.json', root / 'state/last-application.json']
for path in paths: op.write(path, p.encoded(record))
op.commit_core(record, paths)
if stage == 'committed': os._exit(77)
def finish(path, data, *args):
    original(path, data, *args)
    if Path(path) == paths[0]: os._exit(77)
p.durable_write = finish
op.complete(dict(record, operation_state='complete', hooks={'zen':dict(ok=True, state='Restart required')}))
'''


class PaletteOperations(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root / 'state'
        self.settings = self.root / 'desktop.json'
        self.settings.write_text('{"theme":null,"unrelated":"keep"}')
        self.target = self.root / 'target.css'
        self.target.write_bytes(b'original')
        self.target.chmod(0o640)

    def get(self, schema, key):
        return json.loads(self.settings.read_text()).get(key)

    def put(self, schema, key, value):
        data = json.loads(self.settings.read_text())
        data[key] = value
        operations.durable_write(self.settings, operations.encoded(data))

    def operation(self):
        return operations.Operation(self.state, 'oma New', 'gnome', self.get, self.put)

    def recover(self):
        return operations.Operation.pending(self.state, self.get, self.put).recover()

    def test_process_exit_before_and_after_writes_and_core_commit(self):
        for stage in ('intent', 'file', 'setting', 'committed', 'finalizing'):
            with self.subTest(stage=stage), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / 'desktop.json').write_text('{"theme":null,"unrelated":"keep"}')
                (root / 'target.css').write_bytes(b'original')
                def get(schema, key): return json.loads((root / 'desktop.json').read_text()).get(key)
                def put(schema, key, value):
                    data = json.loads((root / 'desktop.json').read_text())
                    data[key] = value
                    operations.durable_write(root / 'desktop.json', operations.encoded(data))
                result = subprocess.run([sys.executable, '-B', '-c', WORKER, directory, stage],
                                        env=dict(os.environ, PYTHONPATH=str(ROOT / 'src')), capture_output=True, text=True)
                self.assertEqual(result.returncode, 77, result.stderr)
                pending = operations.Operation.pending(root / 'state', get, put)
                if stage == 'committed':
                    (root / 'target.css').write_bytes(b'personal edit after desktop commit')
                recovered = pending.recover()
                self.assertIsNone(operations.status(root / 'state'))
                if stage in ('intent', 'file', 'setting'):
                    self.assertEqual(recovered['action'], 'restored')
                    self.assertEqual((root / 'target.css').read_bytes(), b'original')
                    self.assertFalse((root / 'created.css').exists())
                    self.assertIsNone(get('interface', 'theme'))
                else:
                    self.assertEqual(recovered['action'], 'kept-applied')
                    saved = json.loads((root / 'state/gnome.json').read_text())
                    self.assertEqual(saved['palette'], 'oma New')
                    self.assertEqual(saved['operation_state'], 'complete')
                    self.assertEqual((root / 'state/gnome.json').read_bytes(), (root / 'state/last-application.json').read_bytes())
                    if stage == 'committed':
                        self.assertTrue(saved['refresh_interrupted'])
                        self.assertEqual((root / 'target.css').read_bytes(), b'personal edit after desktop commit')
                    else:
                        self.assertEqual(saved['hooks']['zen']['state'], 'Restart required')

    def test_whole_plan_refuses_later_file_edit_before_any_rollback(self):
        op = self.operation()
        op.write(self.target, b'first')
        other = self.root / 'other.css'
        op.write(other, b'ours')
        op.setting('interface', 'theme', "'new'")
        other.write_bytes(b'personal')
        with self.assertRaisesRegex(operations.RecoveryRequired, 'later edit'):
            self.recover()
        self.assertEqual(self.target.read_bytes(), b'first')
        self.assertEqual(other.read_bytes(), b'personal')
        self.assertEqual(self.get('interface', 'theme'), "'new'")

    def test_settings_conflict_and_damaged_backup_preflight(self):
        op = self.operation()
        op.write(self.target, b'new')
        op.setting('interface', 'theme', "'new'")
        self.put('interface', 'theme', "'personal'")
        with self.assertRaisesRegex(operations.RecoveryRequired, 'later desktop setting'):
            self.recover()
        self.assertEqual(self.target.read_bytes(), b'new')
        self.put('interface', 'theme', "'new'")
        (op.directory / '0.before').write_bytes(b'damaged backup')
        with self.assertRaisesRegex(operations.RecoveryRequired, 'checksum'):
            self.recover()
        self.assertEqual(self.target.read_bytes(), b'new')

    def test_repeated_writes_modes_and_symlink_target_guard(self):
        link = self.root / 'entry.css'
        link.symlink_to(self.target)
        op = self.operation()
        op.write(link, b'first')
        op.write(link, b'second')
        op.setting('interface', 'theme', "'first'")
        op.setting('interface', 'theme', "'second'")
        saved, before = operations.previous_file(self.state, link)
        self.assertTrue(saved)
        self.assertEqual(before, b'original')
        new_target = self.root / 'personal.css'
        new_target.write_bytes(b'personal')
        link.unlink()
        link.symlink_to(new_target)
        with self.assertRaisesRegex(operations.RecoveryRequired, 'link changed'):
            self.recover()
        self.assertEqual(self.target.read_bytes(), b'second')
        link.unlink()
        link.symlink_to(self.target)
        self.recover()
        self.assertTrue(link.is_symlink())
        self.assertEqual(self.target.read_bytes(), b'original')
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o640)
        self.assertIsNone(self.get('interface', 'theme'))

    def test_post_commit_result_conflict_preserves_user_metadata(self):
        op = self.operation()
        record = dict(palette='oma New', desktop='gnome', hooks={})
        path = self.state / 'gnome.json'
        op.write(path, operations.encoded(record))
        op.commit_core(record, [path])
        path.write_text('{"personal":"edit"}')
        with self.assertRaisesRegex(operations.RecoveryRequired, 'result changed'):
            op.complete(dict(record, operation_state='complete'))
        self.assertEqual(json.loads(path.read_text()), {'personal': 'edit'})
        self.assertEqual(operations.status(self.state)['phase'], 'finalizing')

    def test_recovery_does_not_rewrite_an_unchanged_locked_setting(self):
        op = self.operation()
        with patch.object(op, 'put_setting', side_effect=ValueError('locked')):
            with self.assertRaisesRegex(ValueError, 'locked'):
                op.setting('interface', 'theme', "'new'")
            # Intent was saved, but the backend never changed. Recovery should
            # not require write permission to restore a value already in place.
            self.assertEqual(op.recover()['action'], 'restored')

    def test_planning_edit_is_preserved_and_between_write_edit_blocks_recovery(self):
        op = self.operation()
        op.expect_file(self.target)
        self.target.write_bytes(b'personal edit while rendering')
        with self.assertRaisesRegex(ValueError, 'since planning'):
            op.write(self.target, b'stale planned result')
        op.recover()
        self.assertEqual(self.target.read_bytes(), b'personal edit while rendering')
        op = self.operation()
        op.write(self.target, b'first write')
        self.target.write_bytes(b'personal edit between writes')
        with self.assertRaisesRegex(ValueError, 'during this palette operation'):
            op.write(self.target, b'second write')
        with self.assertRaisesRegex(operations.RecoveryRequired, 'later edit'):
            op.recover()
        self.assertEqual(self.target.read_bytes(), b'personal edit between writes')

    def test_failed_backend_reset_does_not_retire_recovery(self):
        op = self.operation()
        op.setting('interface', 'theme', "'new'")
        with patch.object(op, 'put_setting', return_value=None):
            with self.assertRaisesRegex(operations.RecoveryRequired, 'could not be restored'):
                op.recover()
        self.assertEqual(operations.status(self.state)['phase'], 'core')
        self.recover()
        self.assertIsNone(self.get('interface', 'theme'))


class Presentation(unittest.TestCase):
    def test_summary_distinguishes_reopening_attention_and_optional_absence(self):
        record = dict(palette='oma Everforest', hooks={
            'integration:zed:native:/private/profile': dict(ok=True, state='Restart required'),
            'integration:zen:flatpak:/private/profile': dict(ok=True, state='Close app and retry'),
            'integration:gdm:system:/private': dict(ok=True, state='Setup needed'),
            'integration:obsidian:native': dict(ok=True, state='Not installed')})
        result = palette_results.summary(record)
        self.assertEqual(result['palette'], 'Everforest')
        self.assertEqual(result['reopen'], ['Zed'])
        self.assertEqual(result['attention'], ['Login screen', 'Zen'])
        self.assertNotIn('/private', result['title'])
        self.assertIn('some items need attention', result['title'])

    def test_native_colour_filter_preserves_conditions_and_removes_geometry(self):
        source = '''@define-color window_bg_color #fafafa;
        :root { --window-bg-color: @window_bg_color; padding: 10px; }
        button { padding: 90px; color: red; }
        @media (prefers-color-scheme: dark) {
          @define-color window_bg_color #242424;
          :root { --shade-color: rgb(0 0 0 / 20%); } label { margin: 7px; }
        }'''
        result = stock_colors(source)
        self.assertIn('prefers-color-scheme: dark', result)
        self.assertIn('--window-bg-color', result)
        self.assertIn('#242424', result)
        for forbidden in ('padding', 'button', 'label', 'margin'):
            self.assertNotIn(forbidden, result)

    def test_deferred_legacy_hook_requires_retry_instead_of_false_reopen_only(self):
        result = palette_results.summary(dict(palette='oma Largo', hooks={
            'spotify': dict(ok=True, pending=True, detail='Deferred until the app is closed')}))
        self.assertEqual(result['reopen'], [])
        self.assertEqual(result['attention'], ['Spotify'])
        self.assertEqual(result['rows'][0]['state'], 'Close app and retry')
        self.assertTrue(result['rows'][0]['legacy'])
