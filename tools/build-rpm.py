#!/usr/bin/python3
"""Build unsigned local RPM/SRPM proofs from an explicit working-tree allowlist.

No commit, upload, repository enrollment or system installation occurs. This
prototype includes separately licensed artwork and incomplete attribution.
Default builds are local-only. Explicit GitHub betas retain their notices;
unrestricted/COPR eligibility remains a separate check, not a beta claim.
"""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
DIRECTORIES = ('src', 'assets/noctalia', 'assets/community', 'assets/appearance',
               'bin', 'desktop', 'packaging', 'LICENSES', 'extras')
FILES = ('install.py', 'package_entry.py', 'VERSION', 'LICENSE', 'README.md',
          'GETTING_STARTED.md', 'INSTALLING.md', 'INTEGRATIONS.md', 'RECOVERY.md', 'THIRD_PARTY.md',
          'PUBLISHING.md', 'DEVELOPMENT.md', 'RELEASE_VALIDATION.md', 'PHASE2_NOTES.md', 'PREVIEW_NOTES.md', 'BETA2_NOTES.md', 'BETA25_NOTES.md', 'CONSOLIDATION.md', 'REFERENCE.md',
         'CHANGELOG.md', 'BETA_NOTES.md', 'HOTFIX_NOTES.md', 'HOTFIX2_NOTES.md', 'requirements-fedora.txt', 'SOURCE_ORIGINS.json', 'UPSTREAM_SNAPSHOT.json')
BLOCKERS = ('Unrestricted/COPR distribution requires review of the separately licensed Valve artwork and remaining collection attribution.',
            'Community-template contribution licensing is recorded separately in THIRD_PARTY.md.')


def sources(root=ROOT):
    found = [root / name for name in FILES]
    found += [p for name in DIRECTORIES for p in sorted((root / name).rglob('*')) if p.is_file()]
    result = {}
    for path in found:
        if '__pycache__' in path.parts or path.suffix in ('.pyc', '.pyo'):
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError('Nonportable packaging source: ' + str(path))
        result[str(path.relative_to(root))] = path.read_bytes()
    return result


def prepare(release, destination, root=ROOT, github_beta=False):
    if not re.fullmatch(r'[1-9][0-9]*', release):
        raise ValueError('RPM release must be a positive integer')
    content = sources(root)
    display = content['VERSION'].decode().strip()
    if github_beta and not re.fullmatch(r'\d+\.\d+\.\d+-beta\.\d+(?:\.\d+)*', display):
        raise ValueError('GitHub beta builds require a beta VERSION')
    version = display.replace('-', '~')
    if not re.fullmatch(r'[0-9][A-Za-z0-9.~+]*', version):
        raise ValueError('Unsupported RPM version: ' + display)
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in sorted(content.items())}
    fingerprint = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    metadata = dict(schema_version=1, name='project-largo', version=display, rpm_version=version,
                    release=release, source_sha256=fingerprint, build_id=f'{version}-{release}:{fingerprint}',
                    local_only=not github_beta, channel='github-beta' if github_beta else 'local-proof',
                    user_asset_layout='system-v1',
                    publication_blockers=list(BLOCKERS))
    commit = subprocess.run(['git', '-C', str(root), 'rev-parse', 'HEAD'], capture_output=True, text=True)
    metadata['source_commit'] = commit.stdout.strip() if commit.returncode == 0 else None
    content['package.json'] = (json.dumps(metadata, indent=2) + '\n').encode()
    packages = content['requirements-fedora.txt'].decode().split()
    if any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9+_.-]*', package) for package in packages):
        raise ValueError('Invalid RPM dependency name')
    requires = '\n'.join('Requires:       ' + package for package in packages)
    spec = content['packaging/project-largo.spec.in'].decode().replace('@RPM_VERSION@', version).replace(
        '@RELEASE@', release).replace('@REQUIRES@', requires)
    if github_beta:
        spec = spec.replace('This is an unsigned, local packaging proof, not a public release artifact.',
                            'Experimental GitHub beta. Separate artwork terms are documented in THIRD_PARTY.md; this is not a COPR release.')
    destination.mkdir(parents=True, exist_ok=True)
    archive = destination / f'project-largo-{version}.tar.gz'
    with archive.open('wb') as file, gzip.GzipFile(fileobj=file, filename='', mode='wb', mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode='w') as tar:
            for name, data in sorted(content.items()):
                info = tarfile.TarInfo(f'project-largo-{version}/' + name)
                info.size, info.mtime = len(data), 0
                info.mode = 0o755 if name in ('packaging/rpm-launcher', 'packaging/rpm-user-launcher', 'bin/project-largo') else 0o644
                tar.addfile(info, io.BytesIO(data))
    spec_path = destination / 'project-largo.spec'
    spec_path.write_text(spec)
    return archive, spec_path, metadata


def artifacts(build, version, release):
    """Ignore old versions left in a reused rpmbuild release directory."""
    prefix = f'project-largo-{version}-{release}.'
    result = []
    for directory, suffix in (('RPMS', '.noarch.rpm'), ('SRPMS', '.src.rpm')):
        matches = [path for path in (build / directory).rglob('*.rpm')
                   if path.name.startswith(prefix) and path.name.endswith(suffix)]
        if len(matches) != 1:
            raise ValueError(f'Expected exactly one current {directory} artifact, found {len(matches)}')
        result.append((directory, matches[0]))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', default='1')
    parser.add_argument('--publishable', action='store_true', help='Require publication eligibility (currently blocked)')
    parser.add_argument('--github-beta', action='store_true', help='Build the explicitly requested GitHub beta with separate artwork notices; not COPR eligibility')
    parser.add_argument('--with-installer', action='store_true', help='Also build the graphical installer ZIP (included automatically for GitHub-beta builds)')
    args = parser.parse_args()
    if args.publishable:
        raise SystemExit('Public RPM/SRPM builds are blocked:\n- ' + '\n- '.join(BLOCKERS))
    build = ROOT / 'build/rpm' / args.release
    archive, spec, metadata = prepare(args.release, build / 'SOURCES', github_beta=args.github_beta)
    result = subprocess.run(['/usr/bin/rpmbuild', '-ba', '--define', '_topdir ' + str(build), str(spec)],
                            capture_output=True, text=True)
    (build / 'build.log').write_text(result.stdout + result.stderr)
    if result.returncode:
        raise SystemExit('RPM build failed. Log: ' + str(build / 'build.log') + '\n' + (result.stdout + result.stderr)[-5000:])
    output = ROOT / 'dist/rpm'
    output.mkdir(parents=True, exist_ok=True)
    binary_rpms = []
    for directory, path in artifacts(build, metadata['rpm_version'], args.release):
        # GitHub normalizes '~' in asset names to '.'. The RPM header keeps
        # its correct prerelease ordering; download names stay predictable.
        name = path.name.replace('~', '.') if args.github_beta else path.name
        shutil.copy2(path, output / name)
        if directory == 'RPMS':
            binary_rpms.append(output / name)
    if args.github_beta or args.with_installer:
        if len(binary_rpms) != 1:
            raise SystemExit('Expected exactly one binary Largo RPM for the graphical installer.')
        subprocess.run([sys.executable, '-B', str(ROOT / 'tools/build-rpm-installer.py'),
                        str(binary_rpms[0]), '--output', str(output)], check=True)
    print('UNSIGNED GitHub beta; see BETA_NOTES.md and separate artwork terms.' if args.github_beta else
          'LOCAL-ONLY, UNSIGNED packaging proof. Do not upload RPM or SRPM.')
    print('Build:', metadata['build_id'])
    print('Artifacts:', output)


if __name__ == '__main__':
    main()
