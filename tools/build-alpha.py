#!/usr/bin/python3
"""Build the versioned Alpha source kit from a clean, committed Git tree."""
import argparse
import gzip
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import tarfile
import io
import json

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, check=True, capture_output=True).stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'dist')
    args = parser.parse_args()
    if git('status', '--porcelain=v1', '-z'):
        raise SystemExit('Commit/review the candidate first; source kits require a clean Git tree.')
    version = (ROOT / 'VERSION').read_text().strip()
    match = re.fullmatch(r'\d+\.\d+\.\d+-(alpha|beta)\.\d+(?:\.\d+)*', version)
    if not match:
        raise SystemExit('VERSION must identify an Alpha or Beta prerelease')
    commit = git('rev-parse', 'HEAD').decode().strip()
    series = match[1]
    prefix = f'project-largo-{series}-{version}'
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    archive = output / (prefix + '.tar.gz')
    fd = tempfile.NamedTemporaryFile(prefix='.alpha-', suffix='.tmp', dir=output, delete=False)
    temporary = Path(fd.name)
    try:
        raw = git('-c', 'tar.umask=0022', '-c', 'core.attributesFile=/dev/null',
                  'archive', '--format=tar', '--prefix=' + prefix + '/', 'HEAD')
        with fd, gzip.GzipFile(fileobj=fd, mode='wb', filename='', mtime=0) as compressed:
            with tarfile.open(fileobj=io.BytesIO(raw)) as incoming, tarfile.open(fileobj=compressed, mode='w') as outgoing:
                hashes = {}
                for member in incoming.getmembers():
                    data = incoming.extractfile(member).read() if member.isfile() else None
                    outgoing.addfile(member, io.BytesIO(data) if data is not None else None)
                    if data is not None:
                        hashes[member.name[len(prefix) + 1:]] = hashlib.sha256(data).hexdigest()
                if series == 'beta':
                    manifest = (json.dumps(dict(version=version, commit=commit, files=hashes), sort_keys=True, indent=2) + '\n').encode()
                    entry = tarfile.TarInfo(prefix + '/SOURCEKIT-MANIFEST.json')
                    entry.size, entry.mode, entry.mtime = len(manifest), 0o644, 0
                    outgoing.addfile(entry, io.BytesIO(manifest))
        temporary.replace(archive)
    finally:
        temporary.unlink(missing_ok=True)
    h = hashlib.sha256()
    with archive.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    (output / 'SHA256SUMS').write_text(h.hexdigest() + '  ' + archive.name + '\n')
    print(series.title() + ':', version)
    print('Commit:', commit)
    print('Source kit:', archive)
    print('SHA256:', h.hexdigest())


if __name__ == '__main__':
    main()
