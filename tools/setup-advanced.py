#!/usr/bin/env python3
"""Plans, exact-runtime detection and optional configuration-only migration.

Never installs, runs applications, launches builds or downloads. Only the explicit
migrate action writes enrollment config, with a preimage backup. Runtime data and
application profiles stay at their original paths.
"""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import runpy
import stat
import tempfile

ROOT = Path(__file__).resolve().parents[1] / 'extras/advanced'
CAPABILITIES = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'src/runtime_capabilities.py'))


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def manifest(root=ROOT):
    data = json.loads((root / 'manifest.json').read_text())
    if data.get('schema') != 1:
        raise ValueError('Unknown recipe manifest schema')
    for relative, expected in data['payloads'].items():
        path = root / relative
        if path.is_symlink() or root.resolve() not in path.resolve().parents or digest(path) != expected:
            raise ValueError('Recipe checksum mismatch: ' + relative)
    return data


def check_source(name, source, data):
    recipe = data['recipes'][name]
    if name == 'gtk4':
        if digest(source) != recipe['source_sha256']:
            raise ValueError('Expected the exact GTK 4.22.5 source tarball')
    elif name == 'wordcraft':
        if digest(source / 'Cargo.lock') != recipe['lock_sha256']:
            raise ValueError('WordCraft lockfile differs from v0.11.0')
        for relative, expected in recipe['preimage_git_blobs'].items():
            raw = (source / relative).read_bytes()
            actual = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
            if actual != expected:
                raise ValueError('WordCraft patch preimage mismatch: ' + relative)
        new = source / 'crates/ui-egui/src/largo.rs'
        if new.exists() or new.is_symlink():
            raise ValueError('WordCraft already patched or conflicting largo.rs')
    else:
        for relative, expected in recipe['source_sha256'].items():
            if digest(source / relative) != expected:
                raise ValueError('Unreviewed OpenCode payload: ' + relative)


@contextlib.contextmanager
def home_lock(home):
    descriptor = os.open(home, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)


def migrate(home):
    """Persist the same verified overlay Context uses, without publishing data.

    Lock the existing home (same lock domain as the installer). Save an immutable
    content-addressed preimage before atomic replacement. A repeat is a no-op.
    """
    home = home.resolve(strict=True)
    path = home / '.config/project-largo/integrations.json'
    with home_lock(home):
        for item in (home / '.config', path.parent, path):
            if item.is_symlink():
                raise ValueError('Refusing redirected migration path: ' + str(item))
        original = path.read_bytes() if path.exists() else None
        config = json.loads(original) if original is not None else {}
        updated = CAPABILITIES['effective_config'](home, config)
        flags = updated['advanced_palette_capabilities']
        if updated == config or (original is None and not flags):
            return dict(changed=False, capability_flags_written=[], config=str(path))
        mode = stat.S_IMODE(path.stat().st_mode) if original is not None else 0o600
        encoded = (json.dumps(updated, indent=2) + '\n').encode()
        path.parent.mkdir(parents=True, exist_ok=True)
        backup = None
        if original is not None:
            backup = path.with_name('integrations.before-advanced-' + hashlib.sha256(original).hexdigest() + '.json')
            try:
                with backup.open('xb') as stream:
                    os.fchmod(stream.fileno(), 0o600)
                    stream.write(original)
                    stream.flush()
                    os.fsync(stream.fileno())
            except FileExistsError:
                if backup.is_symlink() or backup.read_bytes() != original:
                    raise ValueError('Conflicting migration backup')
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.advanced-', delete=False) as stream:
                temporary = Path(stream.name)
                os.fchmod(stream.fileno(), mode)
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            if path.is_symlink() or (path.read_bytes() if path.exists() else None) != original:
                raise ValueError('Integration configuration changed during migration')
            os.replace(temporary, path)
            descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        return dict(changed=True, capability_flags_written=[name for name in flags if name in ('wordcraft', 'opencode-desktop')],
                    config=str(path), backup=str(backup) if backup else None,
                    data_migration='reuse-in-place; no palette/profile files written')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('plan', 'check', 'check-source', 'check-runtime', 'detect', 'migrate'))
    parser.add_argument('--recipe', choices=('gtk4', 'wordcraft', 'opencode-desktop'))
    parser.add_argument('--source', type=Path)
    parser.add_argument('--runtime', type=Path)
    parser.add_argument('--home', type=Path, help='Detection home; required explicitly for migrate')
    args = parser.parse_args(argv)
    if args.action in ('check-source', 'check-runtime') and (not args.recipe or not args.source):
        parser.error('--recipe and --source are required')
    if args.action == 'check-runtime' and not args.runtime:
        parser.error('--runtime is required')
    if args.action == 'migrate' and args.home is None:
        parser.error('migrate requires an explicit --home')
    try:
        data = manifest()
        if args.action in ('detect', 'migrate'):
            if args.recipe or args.source or args.runtime:
                parser.error('detect/migrate check both installed runtimes; do not use recipe/source/runtime options')
            records = (CAPABILITIES['detect'](args.home) if args.action == 'detect' else migrate(args.home))
            print(json.dumps(records, indent=2))
            return 0
        names = [args.recipe] if args.recipe else list(data['recipes'])
        records = []
        for name in names:
            record = dict(recipe=name, recipe_available=True, automatic_install=False,
                          installed_runtime_verified=False, capability_flags_written=[],
                          instructions=str(ROOT / 'README.md'))
            if args.action in ('check-source', 'check-runtime'):
                check_source(name, args.source, data)
                record['source_inputs_verified'] = True
            if args.action == 'check-runtime':
                if name != 'opencode-desktop':
                    raise ValueError('No portable binary provenance/live probe for ' + name +
                                     '; follow the manual validation recipe. Capability remains unset.')
                module = runpy.run_path(str(ROOT / 'opencode/archive.py'))
                module['verify_runtime'](args.source, args.runtime)
                record['runtime_payload_verified'] = True
                record['remaining'] = 'Verify actual launch route and live dark/light/disabled transitions manually.'
            if args.action == 'plan':
                record['recipe_details'] = data['recipes'][name]
            records.append(record)
        print(json.dumps(records, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps(dict(error=str(error), capability_flags_written=[])))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
