#!/usr/bin/python3
"""Expand immutable icon/cursor assets into the RPM buildroot, never an account."""
import hashlib
import json
from pathlib import Path
import sys
import tarfile

ROOT = Path(__file__).resolve().parent.parent
NAMES = {'Bibata-Modern-Ice': 'Project-Largo-Bibata',
         'yet-another-monochrome-icon-set': 'Project-Largo-YAMIS'}


def install(destination, source=ROOT / 'assets/appearance'):
    manifest = json.loads((source / 'manifest.json').read_text())
    archive_path = source / manifest['icon_archive']
    if hashlib.sha256(archive_path.read_bytes()).hexdigest() != manifest['files'][manifest['icon_archive']]['sha256']:
        raise ValueError('Icon archive checksum mismatch')
    with tarfile.open(archive_path, 'r:xz') as archive:
        for member in archive:
            path = Path(member.name)
            if not member.isfile() or path.is_absolute() or '..' in path.parts or path.parts[0] not in NAMES:
                raise ValueError('Invalid icon archive member: ' + member.name)
            target = destination / NAMES[path.parts[0]] / Path(*path.parts[1:])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.extractfile(member).read())
            target.chmod(0o644)


if __name__ == '__main__':
    install(Path(sys.argv[1]))
