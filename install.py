#!/usr/bin/python3
"""Install the current Project Largo snapshot into the calling user's home."""
import argparse
import contextlib
import fcntl
import functools
import hashlib
import json
import os
import re
import shutil
from pathlib import Path
import tempfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
import appearance

ROOT = Path(__file__).resolve().parent
HOME = Path.home()
BACKUP = HOME / '.local/state/oma-theme/project-largo-install'
_DIRECTORY_BATCH = None


def notify(progress, phase, message, current=0, total=0, item=''):
    if progress:
        try:
            progress(dict(phase=phase, message=message, current=current, total=total, item=item))
        except Exception:
            # A disappearing progress consumer must not compromise recovery.
            pass


def digest(data):
    return hashlib.sha256(data).hexdigest()


GTK4_MARKER = re.compile(rb'(?m)^/\* Project Largo GTK4 live reload: [0-9]+ \*/\r?\n?')


def gtk4_entry(record):
    # Destination is retained separately when the entry was already a symlink.
    entry = HOME / '.config/gtk-4.0/gtk.css'
    if 'destination' in record:
        return record['destination'] == str(entry)
    # Older manifests recorded only the resolved target of an entry symlink.
    return record['path'] == str(entry) or (entry.is_symlink() and record['path'] == str(entry.resolve()))


def check_owned(records, operation):
    """Read-only preflight, including records no longer present in the new kit."""
    for record in records:
        path = Path(record['path'])
        destination = Path(record.get('destination', record['path']))
        if destination.resolve() != path:
            raise SystemExit('Installed file target changed; preserve/review it before ' + operation + ': ' + str(destination))
        if not path.exists() and operation == 'uninstalling':
            continue
        if path.is_file():
            data = path.read_bytes()
            if digest(data) == record['installed_sha256']:
                continue
            if gtk4_entry(record):
                normalized, count = GTK4_MARKER.subn(b'', data)
                expected = record.get('gtk4_body_sha256', record['installed_sha256'])
                if digest(normalized) == expected:
                    continue
                # commit() adds a newline to an unterminated original entry.
                if count and normalized.endswith(b'\n') and digest(normalized[:-1]) == expected:
                    continue
        raise SystemExit('Installed file changed; preserve/review it before ' + operation + ': ' + str(path))


def provenance(files):
    sources = {}
    for directory in ('src', 'assets', 'bin', 'desktop'):
        for path in sorted((ROOT / directory).rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts and path.suffix != '.pyc':
                sources[str(path.relative_to(ROOT))] = digest(path.read_bytes())
    for name in ('install.py', 'VERSION', 'SOURCE_ORIGINS.json', 'UPSTREAM_SNAPSHOT.json'):
        path = ROOT / name
        if path.is_file():
            sources[name] = digest(path.read_bytes())
    result = {'schema_version': 1, 'version': (ROOT / 'VERSION').read_text().strip(),
              'source_sha256': digest(json.dumps(sources, sort_keys=True).encode()),
              'sources': sources, 'planned_files': len(files)}
    package = ROOT / 'package.json'
    if package.is_file():
        result['package'] = json.loads(package.read_text())
    return result


def plan(home=HOME):
    files = {}
    for source_dir, destination in (
        (ROOT / 'src', home / '.config/oma-theme'),
        (ROOT / 'assets/noctalia', home / '.config/noctalia'),
        (ROOT / 'assets/community', home / '.local/state/noctalia/community-templates'),
    ):
        for source in sorted(source_dir.rglob('*')):
            if source.is_file() and '__pycache__' not in source.parts and source.suffix != '.pyc':
                files[destination / source.relative_to(source_dir)] = (source.read_bytes(), 0o644)
    packaged = (ROOT / 'package.json').is_file()
    launcher = (ROOT / ('packaging/rpm-user-launcher' if packaged else 'bin/project-largo')).read_bytes()
    for name in ('project-largo', 'oma-theme'):
        files[home / '.local/bin' / name] = (launcher, 0o755)
    # Keep existing technical IDs so upgrades do not duplicate launchers or memory.
    for template, destination in (
        ('oma-themes.desktop.in', '.local/share/applications/oma-themes.desktop'),
        ('oma-theme-gnome.desktop.in', '.config/autostart/oma-theme-gnome.desktop'),
        ('oma-wallpaper-memory.service.in', '.config/systemd/user/oma-wallpaper-memory.service'),
    ):
        text = (ROOT / 'desktop' / template).read_text().replace('@HOME@', str(home))
        if packaged and destination.endswith('.desktop'):
            text += '\nTryExec=/usr/bin/project-largo\n'
        if packaged and destination.endswith('.service'):
            text = text.replace('[Unit]\n', '[Unit]\nConditionPathExists=/usr/share/project-largo/package.json\n', 1)
        files[home / destination] = (text.encode(), 0o644)
    for version in (3, 4):
        path = home / f'.config/gtk-{version}.0/gtk.css'
        text = path.read_text() if path.exists() else ''
        if 'noctalia.css' not in text:
            text += '\n/* Project Largo palette colors */\n@import url("noctalia.css");\n'
        files[path] = (text.encode(), 0o644)
    shared = packaged and json.loads((ROOT / 'package.json').read_text()).get('user_asset_layout') == 'system-v1'
    files.update(appearance.asset_files(ROOT / 'assets/appearance', home, shared=shared))
    return files


UNCHECKED = object()


def write(path, data, mode, *, expected=UNCHECKED, destination=None):
    if path.is_symlink():
        if expected is not UNCHECKED:
            raise SystemExit('Installer transaction target became a symlink: ' + str(path))
        path = path.resolve(strict=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if expected is not UNCHECKED:
            if ((destination is not None and destination.resolve() != path)
                    or file_state(path) != expected):
                raise SystemExit('File changed before installer replacement: ' + str(path))
        os.replace(name, path)
        sync_directory(path.parent)
    finally:
        Path(name).unlink(missing_ok=True)


def sync_directory(path):
    if _DIRECTORY_BATCH is not None:
        _DIRECTORY_BATCH.add(Path(path))
        return
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextlib.contextmanager
def batch_directory_sync():
    """Recovery preimages remain durable; sync each restored directory once.

    An interrupted rollback accepts either preimage or installed bytes, so it
    can safely repeat these operations. Flush before retiring its durable journal.
    """
    global _DIRECTORY_BATCH
    if _DIRECTORY_BATCH is not None:
        yield
        return
    pending = set()
    _DIRECTORY_BATCH = pending
    try:
        yield
    finally:
        _DIRECTORY_BATCH = None
        for path in sorted(pending):
            sync_directory(path)


def file_state(path):
    if path.is_symlink():
        raise SystemExit('Installer transaction target became a symlink: ' + str(path))
    if not path.exists():
        return None
    return {'sha256': digest(path.read_bytes()), 'mode': path.stat().st_mode & 0o777}


def retire_transaction(directory):
    # Atomic retirement also makes interruption during cleanup harmless.
    retired = Path(tempfile.mkdtemp(prefix='completed-', dir=BACKUP))
    retired.rmdir()
    directory.rename(retired)
    sync_directory(BACKUP)
    shutil.rmtree(retired)


def recover_transaction(dry_run=False, progress=None):
    directory = BACKUP / 'transaction'
    if not directory.exists():
        return
    if dry_run:
        raise SystemExit('Interrupted installer transaction found; rerun install or uninstall to recover it first.')
    notify(progress, 'recover', 'Checking interrupted setup…')
    journal = directory / 'journal.json'
    if not journal.exists():
        # Preparation never publishes until the complete journal is durable.
        retire_transaction(directory)
        return
    entries = json.loads(journal.read_text())
    progress_file = directory / 'progress.json'
    attempted = json.loads(progress_file.read_text()) if progress_file.exists() else -1

    def validate(i, entry):
        path = Path(entry['path'])
        if Path(entry['destination']).resolve() != path:
            raise SystemExit('Transaction recovery blocked by changed target: ' + entry['destination'])
        current = file_state(path)
        allowed = [entry['before']]
        if i <= attempted:
            allowed.append(entry['after'])
        if current not in allowed:
            raise SystemExit('Transaction recovery blocked by concurrent edit; preserve/review file and retry: ' + str(path))
        return current

    # Refuse before rollback writes if any file has an unrecognized edit.
    for i, entry in enumerate(entries):
        validate(i, entry)
        if entry['before'] is not None:
            data = (directory / str(i)).read_bytes()
            if digest(data) != entry['before']['sha256']:
                raise SystemExit('Installer transaction backup checksum mismatch: ' + str(i))
        if i % 64 == 0 or i + 1 == len(entries):
            notify(progress, 'recover-check', 'Checking interrupted setup…', i + 1, len(entries))
    with batch_directory_sync():
        for done, i in enumerate(range(attempted, -1, -1), 1):
            entry = entries[i]
            if validate(i, entry) != entry['before']:
                path = Path(entry['path'])
                if entry['before'] is None:
                    path.unlink()
                    sync_directory(path.parent)
                else:
                    write(path, (directory / str(i)).read_bytes(), entry['before']['mode'],
                          expected=entry['after'], destination=Path(entry['destination']))
            if done % 32 == 0 or done == attempted + 1:
                notify(progress, 'recover', 'Recovering interrupted setup…', done, attempted + 1)
    retire_transaction(directory)
    print('Recovered interrupted installer publication; previous installation restored.')


def publish_transaction(files, committed=(), progress=None):
    directory = BACKUP / 'transaction'
    directory.mkdir(mode=0o700)
    sync_directory(BACKUP)
    entries = []
    notify(progress, 'prepare', 'Preparing recoverable configuration changes…', total=len(files))
    try:
        for i, (destination, (data, mode)) in enumerate(files.items()):
            path = destination.resolve()
            before = file_state(path)
            if before is not None:
                original = path.read_bytes()
                if digest(original) != before['sha256']:
                    raise SystemExit('File changed during transaction preparation: ' + str(path))
                write(directory / str(i), original, 0o600)
            entries.append({'path': str(path), 'destination': str(destination), 'before': before,
                             'after': {'sha256': digest(data), 'mode': mode}})
            if i % 32 == 0 or i + 1 == len(files):
                notify(progress, 'prepare', 'Preparing recoverable configuration changes…', i + 1, len(files))
        write(directory / 'journal.json', json.dumps(entries).encode(), 0o600)
        check_owned(committed, 'reinstalling')
        for i, ((destination, (data, mode)), entry) in enumerate(zip(files.items(), entries)):
            notify(progress, 'publish', 'Installing account configuration…', i, len(files), destination.name)
            path = Path(entry['path'])
            if destination.resolve() != path or file_state(path) != entry['before']:
                raise SystemExit('File changed during installer publication: ' + str(destination))
            # Persist intent before publication: recovery accepts old OR new bytes.
            write(directory / 'progress.json', json.dumps(i).encode(), 0o600)
            write(path, data, mode, expected=entry['before'], destination=destination)
        notify(progress, 'verify', 'Verifying account configuration…', total=len(entries))
        # Recheck every published file before treating the manifest as committed.
        for i, entry in enumerate(entries):
            if Path(entry['destination']).resolve() != Path(entry['path']) or file_state(Path(entry['path'])) != entry['after']:
                raise SystemExit('File changed before installer commit: ' + entry['destination'])
            if i % 32 == 0 or i + 1 == len(entries):
                notify(progress, 'verify', 'Verifying account configuration…', i + 1, len(entries))
        retire_transaction(directory)
    except (Exception, SystemExit):
        recover_transaction(progress=progress)
        raise


def installer_lock(function):
    @functools.wraps(function)
    def locked(*args, **kwargs):
        # Lock an existing directory: refusal/dry-run need not create a lock file.
        fd = os.open(HOME, os.O_RDONLY | os.O_DIRECTORY)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise SystemExit('Another installer operation is running for this home.')
            return function(*args, **kwargs)
        finally:
            os.close(fd)
    return locked


@installer_lock
def install(dry_run=False, migrate_local=False, only_changed=False, progress=None):
    notify(progress, 'check', 'Checking your account and previous setup…')
    recover_transaction(dry_run, progress=progress)
    manifest = BACKUP / 'files.json'
    records = json.loads(manifest.read_text()) if manifest.exists() else []
    committed = json.loads(json.dumps(records))
    check_owned(records, 'reinstalling')
    notify(progress, 'assets', 'Checking packaged resources…')
    files = plan()
    if migrate_local:
        # A pre-installer installation already owns the user's appearance.
        # Adopt its selections rather than repeating fresh-install defaults.
        from gi.repository import Gio
        obj = Gio.Settings.new(appearance.SCHEMA)
        state = HOME / '.local/state/oma-theme/appearance-install.json'
        if not state.exists():
            record = {'version': 1,
                      'settings': {key: obj.get_user_value(key).print_(True)
                                   if obj.get_user_value(key) is not None else None
                                   for key in ('cursor-theme', 'icon-theme')},
                      'gtk': {str(v): {key: appearance.ini_value(
                          (HOME / f'.config/gtk-{v}.0/settings.ini').read_text()
                          if (HOME / f'.config/gtk-{v}.0/settings.ini').exists() else '', key)
                          for key in ('gtk-cursor-theme-name', 'gtk-icon-theme-name')}
                          for v in (3, 4)}}
            files[state] = ((json.dumps(record, indent=2) + '\n').encode(), 0o600)
    if dry_run:
        print(f'Project Largo: {len(files)} source/configuration files would be installed under {HOME}')
        print('No files, GNOME settings, services or application profiles were changed.')
        return
    source_record = provenance(files)
    BACKUP.mkdir(parents=True, exist_ok=True, mode=0o700)
    BACKUP.chmod(0o700)
    known = {record['path']: record for record in records}
    publication = {}
    # Capture every previous file before publishing any installation files.
    for path, (data, mode) in files.items():
        target = path.resolve()
        if str(target) not in known:
            record = {'path': str(target), 'exists': target.is_file(), 'file': str(len(records)),
                      'mode': target.stat().st_mode & 0o777 if target.exists() else mode}
            if record['exists']:
                publication[BACKUP / record['file']] = (target.read_bytes(), 0o600)
            records.append(record)
            known[str(target)] = record
        known[str(target)]['installed_sha256'] = digest(data)
        known[str(target)]['destination'] = str(path)
        if gtk4_entry(known[str(target)]):
            known[str(target)]['gtk4_body_sha256'] = digest(GTK4_MARKER.sub(b'', data))
    # These are mutable runtime outputs, not installer-owned source files.
    # Seed absent outputs before publishing their imports; never replace a palette.
    for version in (3, 4):
        css = HOME / f'.config/gtk-{version}.0/noctalia.css'
        if not css.exists():
            publication[css] = (b'/* Project Largo colors are generated when a custom palette is applied. */\n', 0o644)
    publication.update(files)
    publication[BACKUP / 'provenance.json'] = ((json.dumps(source_record, indent=2) + '\n').encode(), 0o600)
    # The committed ownership record is published last and itself rollback-protected.
    publication[manifest] = ((json.dumps(records, indent=2) + '\n').encode(), 0o600)
    if only_changed:
        # Package upgrades need not republish thousands of unchanged icon files.
        # Ownership preflight and transaction checks still cover existing records.
        publication = {path: (data, mode) for path, (data, mode) in publication.items()
                       if file_state(path.resolve()) != {'sha256': digest(data), 'mode': mode}}
        if not publication:
            print('Project Largo user deployment already matches this package.')
            return
    publish_transaction(publication, committed, progress=progress)
    notify(progress, 'finish', 'Finishing account setup…')
    enrolled = appearance.setup(HOME, write)
    print('Installed Project Largo, associated wallpapers, Bibata Modern Ice and YAMIS icons.')
    print('Selected Bibata/YAMIS for initial appearance setup.' if enrolled else 'Existing appearance enrollment retained; selections preserved.')
    print('No color palette was applied and no service was started.')
    print('Enable GNOME User Themes, then launch ~/.local/bin/project-largo pick.')
    print('To enable immediate wallpaper saving:')
    print('  systemctl --user daemon-reload')
    print('  systemctl --user enable --now oma-wallpaper-memory.service')
    print('Installer rollback manifest:', manifest)


@installer_lock
def uninstall():
    recover_transaction()
    manifest = BACKUP / 'files.json'
    if not manifest.is_file():
        raise SystemExit('No Project Largo installation manifest found.')
    state = HOME / '.local/state/oma-theme/gnome.json'
    if state.exists() and json.loads(state.read_text()).get('palette') not in ('Vanilla Gnome', 'Vanilla Gnome Dark'):
        raise SystemExit('Apply Vanilla Gnome first, then disable the wallpaper service before uninstalling. See README.')
    records = json.loads(manifest.read_text())
    # Source edits should not be silently discarded during removal.
    check_owned(records, 'uninstalling')
    appearance.restore_setup(HOME, write)
    for record in reversed(records):
        path = Path(record['path'])
        if record['exists']:
            write(path, (BACKUP / record['file']).read_bytes(), record['mode'])
        else:
            path.unlink(missing_ok=True)
    # Retire ownership after restoration so a later fresh install captures a new baseline.
    manifest.unlink()
    print('Restored installer-owned files. Runtime memories and recovery snapshots remain under ~/.local/state/oma-theme.')
    print('Run systemctl --user daemon-reload after removal.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--dry-run', action='store_true')
    group.add_argument('--uninstall', action='store_true')
    parser.add_argument('--migrate-local', action='store_true',
                        help='Adopt an existing local Largo installation without resetting appearance selections')
    args = parser.parse_args()
    if os.geteuid() == 0:
        raise SystemExit('Run as your desktop user, without sudo.')
    if args.uninstall and args.migrate_local:
        parser.error('--migrate-local cannot be combined with --uninstall')
    uninstall() if args.uninstall else install(args.dry_run, args.migrate_local)


if __name__ == '__main__':
    main()
