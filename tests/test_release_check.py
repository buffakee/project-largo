"""Release reference refuses changed public/cached artifacts without executing them."""
import hashlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('release_check', ROOT / 'tools/check-release.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class ReleaseArtifacts(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.data = b'fixture RPM, never executed'
        self.digest = hashlib.sha256(self.data).hexdigest()
        self.item = ('v-fixture', 'fixture.rpm', self.digest)

    def sums(self, digest=None):
        return io.BytesIO(((digest or self.digest) + '  fixture.rpm\n').encode())

    def test_verified_download_and_verified_cache(self):
        with patch.object(release.urllib.request, 'urlopen', side_effect=[self.sums(), io.BytesIO(self.data)]):
            record = release.verified_artifact(self.directory, self.item)
        self.assertEqual(record['sha256'], self.digest)
        self.assertEqual((self.directory / 'fixture.rpm').read_bytes(), self.data)
        with patch.object(release.urllib.request, 'urlopen', return_value=self.sums()) as network:
            release.verified_artifact(self.directory, self.item)
        self.assertEqual(network.call_count, 1, 'Revalidate public manifest even for cached RPM')

    def test_changed_public_manifest_rejected_before_download(self):
        with patch.object(release.urllib.request, 'urlopen', return_value=self.sums('0' * 64)) as network:
            with self.assertRaisesRegex(ValueError, 'pinned release'):
                release.verified_artifact(self.directory, self.item)
        self.assertEqual(network.call_count, 1)
        self.assertFalse((self.directory / 'fixture.rpm').exists())

    def test_bad_download_is_not_published_or_left_as_partial(self):
        with patch.object(release.urllib.request, 'urlopen', side_effect=[self.sums(), io.BytesIO(b'corrupted')]):
            with self.assertRaisesRegex(ValueError, 'Downloaded RPM checksum mismatch'):
                release.verified_artifact(self.directory, self.item)
        self.assertFalse((self.directory / 'fixture.rpm').exists())
        self.assertFalse((self.directory / 'fixture.partial').exists())

    def test_changed_cache_is_preserved_and_rejected(self):
        path = self.directory / 'fixture.rpm'
        path.write_bytes(b'changed')
        with patch.object(release.urllib.request, 'urlopen', return_value=self.sums()):
            with self.assertRaisesRegex(ValueError, 'Cached RPM checksum mismatch'):
                release.verified_artifact(self.directory, self.item)
        self.assertEqual(path.read_bytes(), b'changed')
