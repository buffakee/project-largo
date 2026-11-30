"""Native packaging/updater policy without host RPM installation or authentication."""
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import updates


def response(stdout='', code=0, stderr=''):
    return subprocess.CompletedProcess([], code, stdout, stderr)


class Updates(unittest.TestCase):
    def setUp(self):
        self.package = patch.object(updates, 'package_info', return_value={'name': 'project-largo'})
        self.package.start()
        self.addCleanup(self.package.stop)

    def test_source_install_never_queries_or_authenticates(self):
        with patch.object(updates, 'package_info', return_value=None), patch.object(updates, 'run') as run:
            result = updates.check()
        self.assertFalse(result['supported'])
        self.assertFalse(result['available'])
        run.assert_not_called()

    def test_missing_repository_is_not_up_to_date(self):
        with patch.object(updates, 'run', side_effect=[response('0.2.0-1.fc44'), response('')]):
            result = updates.check()
        self.assertFalse(result['available'])
        self.assertIn('No Largo package', result['detail'])
        self.assertNotIn('up to date', result['detail'])

    def test_available_upgrade_is_resolved_by_dnf(self):
        with patch.object(updates, 'run', side_effect=[response('0.2.0-1.fc44'),
             response('project-largo|0.2.1-1.fc44\n'), response('project-largo|0.2.1-1.fc44\n')]) as run:
            result = updates.check()
        self.assertTrue(result['available'])
        self.assertEqual(result['candidate'], '0.2.1-1.fc44')
        self.assertTrue(all(call.args[0][-1] == 'project-largo' for call in run.call_args_list))
        self.assertIn('--assumeno', run.call_args_list[1].args[0])

    def test_up_to_date_requires_available_repository_package(self):
        with patch.object(updates, 'run', side_effect=[response('0.2.0-1.fc44'),
             response('project-largo|0.2.0-1.fc44\n'), response('')]):
            result = updates.check()
        self.assertIn('up to date', result['detail'])

    def test_repository_error_is_actionable(self):
        with patch.object(updates, 'run', side_effect=[response('0.2.0-1'), response('', 1, 'repository unavailable')]):
            result = updates.check()
        self.assertFalse(result['available'])
        self.assertIn('repository unavailable', result['detail'])

    def process(self, code=0):
        process = Mock(stdout=io.StringIO('Updating Largo\n'))
        process.wait.return_value = code
        process.__enter__ = Mock(return_value=process)
        process.__exit__ = Mock(return_value=False)
        return process

    def test_update_targets_only_largo_and_verifies_new_rpm(self):
        before = dict(available=True, installed='0.2.0-1', detail='Available')
        with patch.object(updates, 'check', return_value=before), \
             patch.object(updates.subprocess, 'Popen', return_value=self.process()) as start, \
             patch.object(updates, 'run', return_value=response('0.2.1-1')):
            result = updates.install()
        self.assertTrue(result['ok'])
        self.assertTrue(result['restart'])
        self.assertEqual(start.call_args.args[0], ['/usr/bin/pkexec', '/usr/bin/dnf', '--assumeyes', '--refresh', 'upgrade', 'project-largo'])

    def test_noop_update_is_not_claimed_as_installed(self):
        with patch.object(updates, 'check', return_value=dict(available=True, installed='1', detail='')), \
             patch.object(updates.subprocess, 'Popen', return_value=self.process()), \
             patch.object(updates, 'run', return_value=response('1')):
            self.assertFalse(updates.install()['ok'])

    def test_cancelled_update_and_no_candidate_never_request_restart(self):
        with patch.object(updates, 'check', return_value=dict(available=True, installed='1', detail='')), \
             patch.object(updates.subprocess, 'Popen', return_value=self.process(126)):
            self.assertFalse(updates.install()['restart'])
        with patch.object(updates, 'check', return_value=dict(available=False, detail='No repository')), \
             patch.object(updates.subprocess, 'Popen') as start:
            self.assertFalse(updates.install()['ok'])
            start.assert_not_called()


class PackageEntry(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('largo_package_entry_test', ROOT / 'package_entry.py')
        self.entry = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.entry)

    def test_build_identity_drives_per_user_preparation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, home = Path(tmp) / 'package', Path(tmp) / 'home'
            root.mkdir()
            (root / 'package.json').write_text('{"build_id":"build-one"}')
            self.assertTrue(self.entry.needs_preparation(root, home))
            record = home / '.local/state/oma-theme/project-largo-install/provenance.json'
            record.parent.mkdir(parents=True)
            record.write_text('{"package":{"build_id":"build-one"}}')
            self.assertFalse(self.entry.needs_preparation(root, home))
            (root / 'package.json').write_text('{"build_id":"build-two"}')
            self.assertTrue(self.entry.needs_preparation(root, home))
            record.write_text('{broken metadata')
            self.assertTrue(self.entry.needs_preparation(root, home))

    def test_account_setup_is_refused_as_root(self):
        with patch.object(self.entry.os, 'geteuid', return_value=0):
            with self.assertRaisesRegex(SystemExit, 'desktop user'):
                self.entry.prepare()

    def test_rpm_has_no_privileged_account_scriptlets(self):
        spec = (ROOT / 'packaging/project-largo.spec.in').read_text()
        for name in ('%pre\n', '%post\n', '%preun\n', '%postun\n', '%trigger'):
            self.assertNotIn(name, spec)
        self.assertIn('LicenseRef-Largo-Unresolved-Assets', spec)

    def test_spec_uses_standard_dependency_set(self):
        spec = importlib.util.spec_from_file_location('largo_rpm_builder', ROOT / 'tools/build-rpm.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        with tempfile.TemporaryDirectory() as tmp:
            archive, generated, metadata = builder.prepare('3', Path(tmp))
            for name in (ROOT / 'requirements-fedora.txt').read_text().split():
                self.assertIn('Requires:       ' + name + '\n', generated.read_text())
            self.assertTrue(metadata['local_only'])
            self.assertTrue(metadata['publication_blockers'])
            self.assertNotIn('AGENTS.md', builder.sources())
            self.assertGreater(archive.stat().st_size, 0)
