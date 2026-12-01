"""Release installer boundary tests. Package installation/authentication are mocked."""
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


core = load('rpm_installer_test_core', ROOT / 'packaging/rpm_installer.py')
builder = load('rpm_installer_test_builder', ROOT / 'tools/build-rpm-installer.py')
rpm_builder = load('rpm_installer_test_rpm_builder', ROOT / 'tools/build-rpm.py')
IDENTITY = dict(name='project-largo', epoch='0', version='0.2.0~beta.1.2', release='1.fc44', arch='noarch')


class RpmInstaller(unittest.TestCase):
    def setUp(self):
        # Fedora executable availability is a fixture here; transactions are
        # mocked and these boundary tests also run on the Ubuntu CI runner.
        tools = patch.object(core.os, 'access', return_value=True)
        tools.start()
        self.addCleanup(tools.stop)
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.rpm = self.root / 'project-largo-test.noarch.rpm'
        self.rpm.write_bytes(b'reviewed package fixture')
        self.os_release = self.root / 'os-release'
        self.os_release.write_text('ID=fedora\nVERSION_ID="44"\n')
        self.bundle = dict(rpm_filename=self.rpm.name, sha256=core.checksum(self.rpm), identity=IDENTITY)

    def inspect(self, installed=None):
        with patch.object(core, 'rpm_identity', side_effect=[IDENTITY, installed]):
            return core.inspect_bundle(self.bundle, self.root, self.os_release)

    def process(self, code=0, text='Installed\n'):
        process = Mock(stdout=io.StringIO(text))
        process.wait.return_value = code
        process.__enter__ = Mock(return_value=process)
        process.__exit__ = Mock(return_value=False)
        return process

    def test_install_update_reinstall_and_native_prerelease_ordering(self):
        self.assertEqual(self.inspect()['label'], 'Install Project Largo')
        self.assertEqual(self.inspect(dict(IDENTITY))['action'], 'reinstall')
        older = dict(IDENTITY, version='0.2.0~beta.1.1')
        self.assertEqual(self.inspect(older)['label'], 'Update Project Largo')
        for newer in (dict(IDENTITY, version='0.2.0'), dict(IDENTITY, epoch='1'),
                      dict(IDENTITY, release='2.fc44')):
            with self.subTest(newer=newer), self.assertRaisesRegex(ValueError, 'will not downgrade'):
                self.inspect(newer)

    def test_modified_package_stops_before_metadata_or_authentication(self):
        self.rpm.write_bytes(b'modified')
        with patch.object(core, 'rpm_identity') as query, patch.object(core.subprocess, 'Popen') as start:
            with self.assertRaisesRegex(ValueError, 'does not match'):
                core.inspect_bundle(self.bundle, self.root, self.os_release)
        query.assert_not_called()
        start.assert_not_called()

    def test_missing_symlink_and_traversal_are_rejected(self):
        self.rpm.unlink()
        with self.assertRaisesRegex(ValueError, 'Keep the supplied RPM'):
            self.inspect()
        self.rpm.symlink_to(self.os_release)
        with self.assertRaisesRegex(ValueError, 'Keep the supplied RPM'):
            self.inspect()
        self.bundle['rpm_filename'] = '../other.noarch.rpm'
        with self.assertRaisesRegex(ValueError, 'Invalid bundled'):
            self.inspect()

    def test_unsupported_distribution_does_not_query_or_install(self):
        self.os_release.write_text('ID=fedora\nVERSION_ID=45\n')
        with patch.object(core, 'rpm_identity') as query:
            with self.assertRaisesRegex(ValueError, 'supports Fedora 44'):
                core.inspect_bundle(self.bundle, self.root, self.os_release)
        query.assert_not_called()

    def test_metadata_mismatch_is_not_trusted(self):
        with patch.object(core, 'rpm_identity', return_value=dict(IDENTITY, version='9.0')):
            with self.assertRaisesRegex(ValueError, 'identity does not match'):
                core.inspect_bundle(self.bundle, self.root, self.os_release)

    def test_multiple_or_unexpected_rpm_identities_are_rejected(self):
        for data in ('other\n0\n1\n1.fc44\nnoarch\n',
                     'project-largo\n0\n1\n1.fc44\nx86_64\n',
                     'project-largo\n0\n1\n1.fc44\nnoarch\nextra\n'):
            with patch.object(core.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, data, '')):
                with self.assertRaises(ValueError):
                    core.rpm_identity(self.rpm)

    def install(self, process, verified=IDENTITY):
        report = dict(path=self.rpm, candidate=IDENTITY, action='install')
        with patch.dict(os.environ, XDG_STATE_HOME=str(self.root / 'state')), \
             patch.object(core, 'inspect_bundle', return_value=report), \
             patch.object(core, 'rpm_identity', return_value=verified), \
             patch.object(core.subprocess, 'Popen', return_value=process) as start:
            result = core.install_bundle(self.bundle, self.root)
        return result, start.call_args.args[0]

    def test_dnf_is_only_privileged_process_and_success_is_verified(self):
        log, command = self.install(self.process())
        self.assertEqual(command[:2], ['/usr/bin/pkexec', '/usr/bin/dnf'])
        self.assertEqual(command[-3:], ['install', '--', str(self.rpm)])
        self.assertIn('--repo=fedora', command)
        self.assertIn('--repo=updates', command)
        self.assertNotIn('--nogpgcheck', command)
        self.assertIn('Installed', Path(log).read_text())
        self.assertEqual(Path(log).stat().st_mode & 0o777, 0o600)

    def test_zero_exit_without_expected_rpm_is_failure(self):
        with self.assertRaisesRegex(ValueError, 'not verified'):
            self.install(self.process(), verified=None)

    def test_authentication_cancel_and_package_failure_preserve_bounded_log(self):
        for code in (126, 127, 1):
            with self.subTest(code=code), self.assertRaises(ValueError) as caught:
                self.install(self.process(code, 'x' * 25000))
            self.assertIn('Log:', str(caught.exception))
            self.assertLess(len(str(caught.exception)), 6500)
            if code in (126, 127):
                self.assertIn('cancelled or denied', str(caught.exception))

    def test_bundle_has_native_executable_exact_rpm_and_matching_checksums(self):
        # Real compiler/archive, synthetic RPM metadata; no GTK or authentication.
        fake_backend = Mock()
        fake_backend.rpm_identity.return_value = IDENTITY
        fake_backend.checksum.return_value = core.checksum(self.rpm)
        with patch.object(builder, 'backend', return_value=fake_backend):
            archive = builder.build(self.rpm, self.root / 'output')
        with zipfile.ZipFile(archive) as file:
            prefix = archive.stem + '/'
            info = file.getinfo(prefix + 'Install Project Largo')
            self.assertEqual((info.external_attr >> 16) & 0o777, 0o755)
            self.assertTrue(file.read(info).startswith(b'\x7fELF'))
            metadata = json.loads(file.read(prefix + 'INSTALLER.json'))
            self.assertEqual(metadata['sha256'], core.checksum(self.rpm))
            self.assertEqual(file.read(prefix + self.rpm.name), self.rpm.read_bytes())
            for line in file.read(prefix + 'SHA256SUMS').decode().splitlines():
                expected, name = line.split('  ', 1)
                self.assertEqual(expected, core.hashlib.sha256(file.read(prefix + name)).hexdigest())

    def test_reused_build_directory_excludes_stale_release_artifacts(self):
        binary = self.root / 'RPMS/noarch'
        source = self.root / 'SRPMS'
        binary.mkdir(parents=True)
        source.mkdir()
        for version in ('0.2.0~beta.1.1', '0.2.0~beta.1.2'):
            (binary / f'project-largo-{version}-6.fc44.noarch.rpm').touch()
            (source / f'project-largo-{version}-6.fc44.src.rpm').touch()
        selected = rpm_builder.artifacts(self.root, '0.2.0~beta.1.2', '6')
        self.assertEqual(len(selected), 2)
        self.assertTrue(all('beta.1.2-6.' in str(path) for directory, path in selected))
        with self.assertRaisesRegex(ValueError, 'found 0'):
            rpm_builder.artifacts(self.root, '0.2.0~beta.9', '6')
