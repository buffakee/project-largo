"""Exact-byte discovery fixtures; no app processes, real homes or Flatpak calls."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('runtime_capabilities', ROOT / 'src/runtime_capabilities.py')
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='advanced home ')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.source = self.home / 'package'
        self.roots = (self.home / '.local/share/flatpak', self.home / 'system-flatpak')
        self.locations = dict(opencode_source=self.source, flatpak_roots=self.roots)
        self.guard('SYSTEM_APPLICATIONS', ())

    def write(self, path, raw, executable=False):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw if isinstance(raw, bytes) else raw.encode())
        if executable:
            path.chmod(0o755)
        return path

    def guard(self, name, value):
        mocked = patch.object(runtime, name, value)
        mocked.start()
        self.addCleanup(mocked.stop)

    def opencode(self):
        for name in runtime.OPENCODE_HASHES:
            self.write(self.source / name, 'stock ' + name, executable=True)
        hashes = {name: runtime.digest(self.source / name) for name in runtime.OPENCODE_HASHES}
        self.guard('OPENCODE_HASHES', hashes)
        deployed = self.home / '.local/share/opencode-largo/runtime'
        self.write(deployed / 'ai.opencode.desktop', (self.source / 'ai.opencode.desktop').read_bytes(), True)
        asar = self.write(deployed / 'resources/app.asar', 'adapted reviewed bytes')
        self.guard('OPENCODE_ASAR', runtime.digest(asar))
        support = self.write(self.source / 'resources/support', 'support')
        (deployed / 'resources/support').symlink_to(support)
        wrapper = self.write(self.home / '.local/bin/opencode-desktop-largo', 'fixture never executed', True)
        self.guard('OPENCODE_WRAPPER', runtime.digest(wrapper))
        self.write(deployed.parent / 'source-hashes.json', json.dumps({str(self.source / k): v for k, v in hashes.items()}))
        self.launcher('ai.opencode.desktop.desktop', '"' + str(wrapper) + '" %U')
        return deployed

    def launcher(self, name, command):
        return self.write(self.home / '.local/share/applications' / name,
                          '[Desktop Entry]\nType=Application\nName=Fixture\nExec=' + command + '\n')

    def wordcraft(self, root=None):
        root = root or self.roots[0]
        deployed = root / 'app' / runtime.WORDCRAFT / 'x86_64/stable/commit'
        hashes = {}
        for name in runtime.WORDCRAFT_HASHES:
            binary = self.write(deployed / 'files/bin' / name, 'patched ' + name, True)
            hashes[name] = runtime.digest(binary)
        self.guard('WORDCRAFT_HASHES', hashes)
        self.write(deployed / 'metadata', '[Application]\nname=' + runtime.WORDCRAFT +
                   '\ncommand=wordcraft\nruntime=org.freedesktop.Platform/x86_64/26.08\n'
                   '[Environment]\nWORDCRAFT_PALETTE=/var/config/wordcraft/project-largo.json\n')
        (deployed.parent / 'active').symlink_to(deployed.name)
        self.launcher(runtime.WORDCRAFT + '.desktop', '/usr/bin/flatpak run --branch=stable --arch=x86_64 '
                      '--command=wordcraft --file-forwarding ' + runtime.WORDCRAFT + ' --control 7981 @@ %F @@')
        return deployed

    def detect(self):
        return runtime.detect(self.home, **self.locations)

    def test_missing_apps_are_read_only_and_independent(self):
        before = list(self.home.rglob('*'))
        records = self.detect()
        self.assertTrue(all(not r['verified'] for r in records.values()))
        self.assertEqual(before, list(self.home.rglob('*')))

    def test_both_verified_overlay_preserves_unknown_config_and_data(self):
        self.opencode()
        self.wordcraft()
        for relative in runtime.DATA_PATHS.values():
            self.write(self.home / relative, b'{"enabled":false}\n')
        config = {'advanced_palette_capabilities': ['future-app', 'wordcraft'], 'unrelated': {'nested': 42}}
        original = copy.deepcopy(config)
        before = {p: p.read_bytes() for p in self.home.rglob('*') if p.is_file()}
        updated = runtime.effective_config(self.home, config, **self.locations)
        self.assertEqual(updated['advanced_palette_capabilities'], ['future-app', 'wordcraft', 'opencode-desktop'])
        self.assertEqual(config, original)
        self.assertEqual(before, {p: p.read_bytes() for p in self.home.rglob('*') if p.is_file()})
        self.assertTrue(all(record['verified'] for record in self.detect().values()))

    def test_stale_caller_flags_revoked_and_explicit_opt_out(self):
        config = {'advanced_palette_capabilities': ['wordcraft', 'opencode-desktop', 'future']}
        self.assertEqual(runtime.effective_config(self.home, config, **self.locations)
                         ['advanced_palette_capabilities'], ['future'])
        self.opencode()
        config['advanced_runtime_detection'] = False
        with patch.object(runtime, 'detect', side_effect=AssertionError('opt-out must not probe')):
            self.assertEqual(runtime.effective_config(self.home, config)['advanced_palette_capabilities'], ['future'])

    def test_invalid_flags_fail_without_mutation(self):
        for value in ('wordcraft', [42], None):
            with self.assertRaises(ValueError):
                runtime.effective_config(self.home, {'advanced_palette_capabilities': value}, **self.locations)

    def test_opencode_update_tamper_and_stale_manifest_fail_closed(self):
        deployed = self.opencode()
        targets = [self.source / 'resources/app.asar', self.source / 'ai.opencode.desktop',
                   deployed / 'resources/app.asar', deployed / 'ai.opencode.desktop',
                   self.home / '.local/bin/opencode-desktop-largo', deployed.parent / 'source-hashes.json']
        for path in targets:
            with self.subTest(path=path):
                before = path.read_bytes()
                path.write_bytes(b'changed')
                self.assertFalse(self.detect()['opencode-desktop']['verified'])
                path.write_bytes(before)
        self.assertTrue(self.detect()['opencode-desktop']['verified'])

    def test_opencode_support_link_and_stock_launcher_rejected(self):
        deployed = self.opencode()
        link = deployed / 'resources/support'
        link.unlink()
        link.write_bytes(b'support')
        self.assertFalse(self.detect()['opencode-desktop']['verified'])
        link.unlink()
        link.symlink_to(self.source / 'resources/support')
        self.launcher('ai.opencode.desktop.desktop', str(self.source / 'ai.opencode.desktop') + ' %U')
        self.assertFalse(self.detect()['opencode-desktop']['verified'])

    def test_hidden_and_dbus_desktop_routes_are_not_attested(self):
        self.opencode()
        launcher = self.home / '.local/share/applications/ai.opencode.desktop.desktop'
        original = launcher.read_text()
        for flag in ('Hidden=true', 'DBusActivatable=true', 'TryExec=unreviewed'):
            launcher.write_text(original + flag + '\n')
            self.assertFalse(self.detect()['opencode-desktop']['verified'])
        launcher.write_text(original)
        self.assertTrue(self.detect()['opencode-desktop']['verified'])

    def test_wordcraft_stock_replacement_and_environment_override_rejected(self):
        deployed = self.wordcraft()
        metadata = deployed / 'metadata'
        original = metadata.read_text()
        for raw in (original.replace('26.08', '25.08'), original.replace('WORDCRAFT_PALETTE=', 'OTHER=')):
            metadata.write_text(raw)
            self.assertFalse(self.detect()['wordcraft']['verified'])
        metadata.write_text(original)
        override = self.write(self.roots[0] / 'overrides' / runtime.WORDCRAFT,
                              '[Environment]\nWORDCRAFT_PALETTE=/tmp/elsewhere\n')
        self.assertFalse(self.detect()['wordcraft']['verified'])
        override.write_text('[Context]\nshared=network;\n')
        self.assertTrue(self.detect()['wordcraft']['verified'])
        (deployed / 'files/bin/wordcraft').write_bytes(b'stock')
        self.assertFalse(self.detect()['wordcraft']['verified'])

    def test_wordcraft_launcher_branch_and_custom_options_not_guessed(self):
        self.wordcraft()
        launcher = self.home / '.local/share/applications' / (runtime.WORDCRAFT + '.desktop')
        original = launcher.read_text()
        for raw in (original.replace('--branch=stable', '--branch=master'),
                    original.replace('--arch=x86_64', '--arch=arm64'),
                    original.replace('--command=wordcraft', '--command=sh'),
                    original.replace('--command=wordcraft', '--env=WORDCRAFT_PALETTE=/tmp/other'),
                    original.replace('--control 7981', '--profile /tmp/custom'),
                    original.replace('--branch=stable', '--branch=stable --branch=other')):
            launcher.write_text(raw)
            self.assertFalse(self.detect()['wordcraft']['verified'])
        launcher.write_text(original)
        self.assertTrue(self.detect()['wordcraft']['verified'])

    def test_user_stock_shadows_compatible_system_deployment(self):
        self.wordcraft(self.roots[1])
        self.assertTrue(self.detect()['wordcraft']['verified'])
        self.write(self.roots[0] / 'app' / runtime.WORDCRAFT / 'x86_64/stable/active/metadata',
                   '[Application]\nname=stock\ncommand=wordcraft\nruntime=old\n')
        self.assertFalse(self.detect()['wordcraft']['verified'])

    def test_redirected_data_is_not_enrolled(self):
        self.opencode()
        path = self.home / runtime.DATA_PATHS['opencode-desktop']
        path.parent.mkdir(parents=True)
        path.symlink_to(self.source / 'resources/app.asar')
        self.assertFalse(self.detect()['opencode-desktop']['verified'])


if __name__ == '__main__':
    unittest.main()
