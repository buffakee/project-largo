#!/usr/bin/python3
"""Validate pinned public RPMs, never a working-tree rebuild or host install."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
RELEASES = (
    ('v0.2.0-beta.1', 'project-largo-0.2.0.beta.1-2.fc44.noarch.rpm',
     '1e6e9f73c9e3efbe8422b153538512895d56fe913d9f893fc572fc425513cc4b'),
    ('v0.2.0-beta.1.1', 'project-largo-0.2.0.beta.1.1-1.fc44.noarch.rpm',
     'e197e5d7afedf82bb5520e07e915149ed57259afec0c884e01655239d3f37da9'),
)
IMAGE = 'registry.fedoraproject.org/fedora@sha256:fbec2479939b96898d70269f6d4362e82f052829920c259e3abe81dad46562f3'


def verified_artifact(directory, release):
    tag, name, expected = release
    base = f'https://github.com/buffakee/project-largo/releases/download/{tag}/'
    request = urllib.request.Request(base + 'SHA256SUMS', headers={'User-Agent': 'Project-Largo-release-check'})
    with urllib.request.urlopen(request, timeout=60) as response:
        sums = response.read(65536).decode()
    matches = [line.split() for line in sums.splitlines() if len(line.split()) == 2
               and line.split()[1] == name]
    if matches != [[expected, name]]:
        raise ValueError('Public checksum manifest does not match pinned release: ' + tag)
    (directory / (tag + '-SHA256SUMS')).write_text(sums)
    path = directory / name
    if not path.exists():
        temporary = path.with_suffix('.partial')
        try:
            request = urllib.request.Request(base + name, headers={'User-Agent': 'Project-Largo-release-check'})
            with urllib.request.urlopen(request, timeout=120) as response, temporary.open('wb') as stream:
                while chunk := response.read(1024 * 1024):
                    stream.write(chunk)
            with temporary.open('rb') as stream:
                actual = hashlib.file_digest(stream, 'sha256').hexdigest()
            if actual != expected:
                raise ValueError('Downloaded RPM checksum mismatch: ' + name)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    with path.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    if actual != expected:
        raise ValueError('Cached RPM checksum mismatch: ' + name)
    return dict(tag=tag, name=name, sha256=actual, url=base + name, path=str(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='New evidence directory (must not exist)')
    parser.add_argument('--image', default=IMAGE, help='Fedora container image pinned by sha256 digest')
    args = parser.parse_args()
    if os.geteuid() == 0:
        parser.error('Run as a normal user; isolated tools create their own disposable roots.')
    if '@sha256:' not in args.image:
        parser.error('Reference image must be digest-pinned')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    output = (args.output or ROOT / 'build/release-check' / stamp).resolve()
    output.mkdir(parents=True, exist_ok=False)
    artifacts = output / 'artifacts'
    artifacts.mkdir()
    receipt = dict(started=stamp, status='running', image=args.image, artifacts=[], checks=[],
                   scope='Published RPMs; isolated lifecycle and clean Fedora headless checks.',
                   interactive_gnome='NOT TESTED: Software, actual login, physical visuals and app reopen acceptance')
    receipt['checker_commit'] = subprocess.run(['/usr/bin/git', 'rev-parse', 'HEAD'], cwd=ROOT,
                                               capture_output=True, text=True, check=True).stdout.strip()
    receipt['checker_worktree'] = subprocess.run(['/usr/bin/git', 'status', '--short'], cwd=ROOT,
                                                 capture_output=True, text=True, check=True).stdout
    def save():
        (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    def check(name, command, timeout):
        record = dict(name=name, command=list(map(str, command)), status='running')
        receipt['checks'].append(record)
        save()
        print('Running:', name, flush=True)
        try:
            with (output / (name + '.log')).open('w') as log:
                result = subprocess.run(record['command'], cwd=ROOT, stdout=log,
                                        stderr=subprocess.STDOUT, timeout=timeout)
        except (Exception, KeyboardInterrupt) as error:
            record.update(status='failed', error=str(error) or type(error).__name__)
            save()
            raise
        record.update(status='passed' if result.returncode == 0 else 'failed', returncode=result.returncode)
        save()
        if result.returncode:
            raise RuntimeError(name + ' failed; see ' + str(output / (name + '.log')))
    save()
    try:
        for release in RELEASES:
            receipt['artifacts'].append(verified_artifact(artifacts, release))
            save()
        old, new = [Path(item['path']) for item in receipt['artifacts']]
        # Persistent workspace parent, not /tmp tmpfs: useful setup timing without
        # confusing it with the user's VM or an actual GNOME desktop session.
        check('rpm-gui-preparation', ['/usr/bin/bash', ROOT / 'tools/check-rpm.sh', old, new, '--gui', output], 900)
        check('rpm-interrupted-upgrade', ['/usr/bin/bash', ROOT / 'tools/check-rpm.sh', old, new, '--interrupt-first', output], 900)
        check('fedora-lifecycle', [sys.executable, '-B', ROOT / 'tools/check-rpm-container.py', old, new,
                                  '--image', args.image, '--log', output / 'fedora-full.log'], 1900)
        findings = [line for line in (output / 'fedora-lifecycle.log').read_text().splitlines()
                    if line.startswith('LARGO-FINDING:')]
        receipt['known_findings'] = findings
        receipt['status'] = 'passed-with-known-findings' if findings else 'passed'
    except (Exception, KeyboardInterrupt) as error:
        receipt.update(status='failed', error=str(error) or type(error).__name__)
        raise
    finally:
        receipt['finished'] = datetime.now(timezone.utc).isoformat()
        save()
        print('Release-check evidence:', output, flush=True)


if __name__ == '__main__':
    main()
