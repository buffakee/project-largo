"""Dependency installation uses mocked RPM/DNF; never authenticate or install."""
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import dependencies as deps


def report(missing=(), **kwargs):
    return dict(supported=True, installed=[p for p in deps.PACKAGES if p not in missing],
                missing=list(missing), can_install=True, reason='', **kwargs)


class Dependencies(unittest.TestCase):
    def process(self, output='', code=0):
        value = Mock(stdout=io.StringIO(output))
        value.wait.return_value = code
        value.__enter__ = Mock(return_value=value)
        value.__exit__ = Mock(return_value=False)
        return value

    def test_standard_package_manifest_matches_reviewed_set(self):
        self.assertEqual(tuple((ROOT / 'requirements-fedora.txt').read_text().split()), deps.PACKAGES)
        self.assertIn('procps-ng', deps.PACKAGES, 'Vanilla and native refresh hooks require /usr/bin/pkill')

    def test_rpm_inventory_detects_missing_with_fixed_locale(self):
        missing = ('qt5ct', 'qt6ct')
        output = '\n'.join(p if p not in missing else 'package ' + p + ' is not installed' for p in deps.PACKAGES)
        with patch.object(deps, 'distribution', return_value='fedora'), \
             patch.object(deps.os, 'access', return_value=True), \
             patch.object(deps.subprocess, 'run', return_value=subprocess.CompletedProcess([], len(missing), output, '')) as run:
            result = deps.check()
        self.assertEqual(result['missing'], list(missing))
        self.assertTrue(result['can_install'])
        self.assertEqual(run.call_args.kwargs['env']['LC_ALL'], 'C')
        self.assertEqual(run.call_args.args[0][0], '/usr/bin/rpm')

    def test_inventory_errors_do_not_offer_privileged_install(self):
        with patch.object(deps, 'distribution', return_value='fedora'), \
             patch.object(deps.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, '', 'database unavailable')):
            result = deps.check()
        self.assertFalse(result['can_install'])
        self.assertIn('Could not verify', result['reason'])

    def test_unsupported_distro_does_not_execute_rpm(self):
        with patch.object(deps, 'distribution', return_value='ubuntu'), patch.object(deps.subprocess, 'run') as run:
            result = deps.check()
        self.assertFalse(result['can_install'])
        run.assert_not_called()

    def test_distribution_parser_does_not_execute_shell(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'os-release'
            path.write_text('NAME="Fedora Linux"\nID=fedora\nOTHER="$(id)"\n')
            self.assertEqual(deps.distribution(path), 'fedora')

    def test_success_installs_only_missing_packages_then_rechecks(self):
        lines = []
        with patch.object(deps, 'check', side_effect=[report(('qt5ct', 'qt6ct')), report()]) as check, \
             patch.object(deps.subprocess, 'Popen', return_value=self.process('Downloaded\nInstalled\n')) as start:
            result = deps.install(progress=lines.append)
        self.assertTrue(result['ok'])
        self.assertEqual(check.call_count, 2)
        command = start.call_args.args[0]
        self.assertEqual(command[:2], ['/usr/bin/pkexec', '/usr/bin/dnf'])
        self.assertEqual(command[command.index('install') + 1:], ['qt5ct', 'qt6ct'])
        self.assertIn('--repo=fedora', command)
        self.assertIn('--repo=updates', command)
        self.assertNotIn('shell', start.call_args.kwargs)
        self.assertIn('Installed', lines)

    def test_no_missing_packages_never_prompts(self):
        with patch.object(deps, 'check', return_value=report()), patch.object(deps.subprocess, 'Popen') as start:
            self.assertTrue(deps.install()['ok'])
        start.assert_not_called()

    def test_authentication_cancel_and_denial_are_retryable(self):
        for code in (126, 127):
            with self.subTest(code=code), patch.object(deps, 'check', return_value=report(('qt6ct',))), \
                 patch.object(deps.subprocess, 'Popen', return_value=self.process('denied\n', code)):
                result = deps.install()
            self.assertFalse(result['ok'])
            self.assertTrue(result['cancelled'])

    def test_package_failure_returns_bounded_diagnostics(self):
        with patch.object(deps, 'check', return_value=report(('qt5ct',))), \
             patch.object(deps.subprocess, 'Popen', return_value=self.process('x' * 20000, 1)):
            result = deps.install()
        self.assertFalse(result['ok'])
        self.assertFalse(result['cancelled'])
        self.assertLess(len(result['detail']), 6500)

    def test_success_exit_is_not_trusted_without_verification(self):
        with patch.object(deps, 'check', side_effect=[report(('qt6ct',)), report(('qt6ct',))]), \
             patch.object(deps.subprocess, 'Popen', return_value=self.process()):
            result = deps.install()
        self.assertFalse(result['ok'])
        self.assertIn('still missing', result['detail'])

    def test_spawn_failure_does_not_raise_or_claim_success(self):
        with patch.object(deps, 'check', return_value=report(('qt6ct',))), \
             patch.object(deps.subprocess, 'Popen', side_effect=OSError('unavailable')):
            result = deps.install()
        self.assertFalse(result['ok'])
        self.assertIn('Could not start', result['detail'])

    def test_unreviewed_package_request_is_refused(self):
        with patch.object(deps, 'check', return_value=report(('--unreviewed',))), \
             patch.object(deps.subprocess, 'Popen') as start:
            with self.assertRaises(ValueError):
                deps.install()
        start.assert_not_called()
