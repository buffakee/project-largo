"""Durable desktop publication, separate from optional application operations.

Before core commit, interruption restores owned files/settings after a whole-plan
conflict check. After core commit, recovery retains the palette and reports an
unfinished application refresh. No application is launched, stopped or repaired
by recovery.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import time


class RecoveryRequired(ValueError):
    pass


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def durable_write(path, data, mode=0o600):
    path = Path(path)
    if path.is_symlink():
        raise ValueError('Review changed file target: ' + str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    if data is None:
        path.unlink(missing_ok=True)
        sync_directory(path.parent)
        return
    fd, temporary = tempfile.mkstemp(prefix='.largo-', dir=path.parent)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        sync_directory(path.parent)
    finally:
        Path(temporary).unlink(missing_ok=True)


def encoded(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode()


def file_state(path):
    if path.is_symlink():
        raise ValueError('Review changed file target: ' + str(path))
    if not path.exists():
        return None
    if not path.is_file():
        raise ValueError('Expected a regular file: ' + str(path))
    return dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(), mode=path.stat().st_mode & 0o777)


def load(state):
    directory = Path(state) / 'palette-operation'
    if not directory.exists() and not directory.is_symlink():
        return None
    if directory.is_symlink() or not (directory / 'operation.json').is_file():
        raise RecoveryRequired('Palette recovery record needs review: ' + str(directory))
    data = json.loads((directory / 'operation.json').read_text())
    if (data.get('version') != 1 or not str(data.get('id', '')).isdecimal()
            or data.get('phase') not in ('core', 'refreshing', 'finalizing', 'complete', 'restored')):
        raise RecoveryRequired('Unrecognized palette recovery record; preserve ' + str(directory))
    return data


def status(state):
    data = load(state)
    if data is None:
        return None
    return dict(id=data['id'], palette=data['palette'], phase=data['phase'],
                core_applied=data['phase'] in ('refreshing', 'finalizing', 'complete'),
                detail=data.get('error', ''))


def previous_file(state, destination):
    """Read a validated preimage for the picker's last-committed presentation."""
    data = load(state)
    if data is None or data['phase'] != 'core':
        return False, None
    item = next((r for r in data['files'] if str(Path(destination).absolute()) in r['destinations']), None)
    if item is None:
        return False, None
    if item['before'] is None:
        return True, None
    if not item['backup'].isdecimal():
        raise RecoveryRequired('Invalid palette backup identifier')
    content = (Path(state) / 'palette-operation' / (item['backup'] + '.before')).read_bytes()
    if hashlib.sha256(content).hexdigest() != item['before']['sha256']:
        raise RecoveryRequired('Palette backup checksum mismatch')
    return True, content


class Operation:
    def __init__(self, state, palette, desktop, get_setting, put_setting):
        self.state = Path(state)
        self.directory = self.state / 'palette-operation'
        self.get_setting, self.put_setting = get_setting, put_setting
        if load(state) is not None:
            raise RecoveryRequired('An unfinished palette change needs recovery before another change.')
        self.state.mkdir(parents=True, exist_ok=True)
        self.data = dict(version=1, id=str(time.time_ns()), palette=palette, desktop=desktop,
                         phase='core', files=[], settings=[], result_paths=[], inputs={})
        # Publish a complete initial journal before any user target can change.
        temporary = Path(tempfile.mkdtemp(prefix='.palette-operation-', dir=self.state))
        try:
            durable_write(temporary / 'operation.json', encoded(self.data))
            os.replace(temporary, self.directory)
            sync_directory(self.state)
        finally:
            if temporary.exists():
                shutil.rmtree(temporary)

    @classmethod
    def pending(cls, state, get_setting, put_setting):
        data = load(state)
        if data is None:
            return None
        obj = cls.__new__(cls)
        obj.state, obj.directory, obj.data = Path(state), Path(state) / 'palette-operation', data
        obj.get_setting, obj.put_setting = get_setting, put_setting
        return obj

    def save(self):
        durable_write(self.directory / 'operation.json', encoded(self.data))

    def expect_file(self, destination):
        destination = Path(destination).absolute()
        target = destination.resolve(strict=destination.is_symlink())
        current = file_state(target)
        record = next((r for r in self.data['files'] if r['target'] == str(target)), None)
        if record is not None:
            if current != record['after']:
                raise ValueError('Configuration changed during this palette operation: ' + str(destination))
            return
        expected = self.data.setdefault('inputs', {}).setdefault(str(destination), dict(target=str(target), state=current))
        if str(target) != expected['target'] or current != expected['state']:
            raise ValueError('Configuration changed since planning: ' + str(destination))

    def write(self, destination, data, mode=None):
        destination = Path(destination).absolute()
        if data is None and destination.is_symlink():
            raise ValueError('Review symlink before removing an override: ' + str(destination))
        target = destination.resolve(strict=destination.is_symlink())
        before = file_state(target)
        mode = mode if mode is not None else (before['mode'] if before else 0o644)
        after = None if data is None else dict(sha256=hashlib.sha256(data).hexdigest(), mode=mode)
        if before == after:
            return False
        record = next((r for r in self.data['files'] if r['target'] == str(target)), None)
        expected = self.data.get('inputs', {}).get(str(destination))
        if record is not None and before != record['after']:
            raise ValueError('Configuration changed during this palette operation: ' + str(destination))
        if record is None and expected is not None and (str(target) != expected['target'] or before != expected['state']):
            raise ValueError('Configuration changed since planning: ' + str(destination))
        if record is None:
            index = len(self.data['files'])
            record = dict(target=str(target), destinations=[], before=before, backup=str(index))
            if before is not None:
                original = target.read_bytes()
                if hashlib.sha256(original).hexdigest() != before['sha256']:
                    raise ValueError('File changed while preparing: ' + str(destination))
                durable_write(self.directory / (str(index) + '.before'), original)
            self.data['files'].append(record)
        if str(destination) not in record['destinations']:
            record['destinations'].append(str(destination))
        record.update(previous=before, after=after)
        self.save()  # durable intent precedes replacement/deletion
        self.check_target(record)
        if file_state(target) != before:
            raise ValueError('File changed during palette publication: ' + str(destination))
        durable_write(target, data, mode)
        return True

    def setting(self, schema, key, value):
        before = self.get_setting(schema, key)
        if before == value:
            return
        record = next((r for r in self.data['settings'] if (r['schema'], r['key']) == (schema, key)), None)
        if record is not None and before != record['after']:
            raise ValueError('Desktop setting changed during this palette operation: ' + schema + ':' + key)
        if record is None:
            record = dict(schema=schema, key=key, before=before)
            self.data['settings'].append(record)
        record.update(previous=before, after=value)
        self.save()
        if self.get_setting(schema, key) != before:
            raise ValueError('Desktop setting changed during publication: ' + schema + ':' + key)
        self.put_setting(schema, key, value)
        if self.get_setting(schema, key) != value:
            raise ValueError('Desktop setting did not verify: ' + schema + ':' + key)

    @staticmethod
    def check_target(record):
        target = Path(record['target'])
        if not target.is_absolute() or target.is_symlink():
            raise RecoveryRequired('File target changed; preserve ' + str(target))
        if any(Path(p).resolve() != target for p in record['destinations']):
            raise RecoveryRequired('File link changed; preserve ' + str(target))

    def commit_core(self, record, result_paths):
        for item in self.data['files']:
            self.check_target(item)
            if file_state(Path(item['target'])) != item['after']:
                raise ValueError('Core publication did not verify: ' + item['target'])
        for item in self.data['settings']:
            if self.get_setting(item['schema'], item['key']) != item['after']:
                raise ValueError('Desktop setting changed before commit: ' + item['key'])
        self.data.update(phase='refreshing', record=record,
                         result_paths=[str(Path(p).absolute()) for p in result_paths])
        self.save()

    def complete(self, record):
        self.data.update(phase='finalizing', record=record)
        self.save()
        self.finish_results()

    def finish_results(self):
        data = encoded(self.data['record'])
        updates = []
        # Validate all result destinations before writing any of them. Other
        # desktop/app files may legitimately change after core commit.
        for destination in self.data['result_paths']:
            item = next((r for r in self.data['files'] if destination in r['destinations']), None)
            if item is None:
                raise RecoveryRequired('Result publication record is incomplete')
            self.check_target(item)
            target = Path(item['target'])
            final = dict(sha256=hashlib.sha256(data).hexdigest(), mode=item['after']['mode'])
            current = file_state(target)
            if current not in (item['after'], final):
                raise RecoveryRequired('Saved palette result changed; preserve ' + str(target))
            updates.append((target, current, final['mode']))
        for target, expected, mode in updates:
            if file_state(target) != expected:
                raise RecoveryRequired('Saved palette result changed during recovery: ' + str(target))
            if expected != dict(sha256=hashlib.sha256(data).hexdigest(), mode=mode):
                durable_write(target, data, mode)
        self.data['phase'] = 'complete'
        self.save()
        self.archive()

    def archive(self):
        history = self.state / 'palette-operations'
        history.mkdir(exist_ok=True, mode=0o700)
        os.replace(self.directory, history / self.data['id'])
        sync_directory(history)
        sync_directory(self.state)
        # Only retire recognized, completed histories. Pending/conflicting
        # recovery is never pruned. Legacy palette snapshots remain separate.
        finished = []
        for path in sorted(history.iterdir()):
            if path.name.isdecimal() and path.is_dir() and not path.is_symlink():
                manifest = path / 'operation.json'
                try:
                    if manifest.is_file() and json.loads(manifest.read_text()).get('phase') in ('complete', 'restored'):
                        finished.append(path)
                except (OSError, ValueError):
                    continue  # preserve an unfamiliar/damaged history for review
        for path in finished[:-5]:
            try:
                shutil.rmtree(path)
            except OSError:
                pass  # backup retention must not turn a committed change into failure
        sync_directory(history)

    def recover(self):
        phase = self.data['phase']
        if phase in ('complete', 'restored'):
            self.archive()
            return dict(action='retired', palette=self.data['palette'])
        if phase == 'finalizing':
            self.finish_results()
            return dict(action='kept-applied', palette=self.data['palette'])
        if phase == 'refreshing':
            record = dict(self.data['record'], operation_state='complete', refresh_interrupted=True,
                          hooks={'refresh': dict(ok=False, state='Failed', pending=True,
                              detail='The desktop palette was applied, but app updates were interrupted. Retry app updates.')})
            self.complete(record)
            return dict(action='kept-applied', palette=self.data['palette'])
        files, settings = [], []
        # Whole-journal validation, including every preimage, before restoration.
        for item in self.data['files']:
            self.check_target(item)
            target = Path(item['target'])
            current = file_state(target)
            if current not in (item['before'], item['previous'], item['after']):
                raise RecoveryRequired('A later edit prevents recovery; preserve ' + str(target))
            original = None
            if item['before'] is not None:
                if not item['backup'].isdecimal():
                    raise RecoveryRequired('Invalid palette backup identifier')
                original = (self.directory / (item['backup'] + '.before')).read_bytes()
                if hashlib.sha256(original).hexdigest() != item['before']['sha256']:
                    raise RecoveryRequired('Palette backup checksum mismatch: ' + str(target))
            files.append((item, current, original))
        for item in self.data['settings']:
            current = self.get_setting(item['schema'], item['key'])
            if current not in (item['before'], item['previous'], item['after']):
                raise RecoveryRequired('A later desktop setting prevents recovery: ' + item['schema'] + ':' + item['key'])
            settings.append((item, current))
        for item, expected, original in reversed(files):
            self.check_target(item)
            target = Path(item['target'])
            if file_state(target) != expected:
                raise RecoveryRequired('Concurrent edit during recovery: ' + str(target))
            if expected != item['before']:
                durable_write(target, original, item['before']['mode'] if item['before'] else 0o600)
        for item, expected in reversed(settings):
            if self.get_setting(item['schema'], item['key']) != expected:
                raise RecoveryRequired('Concurrent desktop setting during recovery: ' + item['key'])
            if expected != item['before']:
                self.put_setting(item['schema'], item['key'], item['before'])
                if self.get_setting(item['schema'], item['key']) != item['before']:
                    raise RecoveryRequired('Desktop setting could not be restored; recovery retained: ' + item['schema'] + ':' + item['key'])
        self.data['phase'] = 'restored'
        self.save()
        self.archive()
        return dict(action='restored', palette=self.data['palette'])
