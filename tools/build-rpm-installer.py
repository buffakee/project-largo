#!/usr/bin/python3
"""Bundle one reviewed Largo RPM with a native graphical install/update launcher.

The ZIP preserves executable permissions. Extract it, then double-click Install
Project Largo. Build only; no package install, authentication or publishing.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def backend(root=ROOT):
    spec = importlib.util.spec_from_file_location('largo_rpm_installer', root / 'packaging/rpm_installer.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build(rpm, output, root=ROOT):
    rpm = rpm.resolve(strict=True)
    core = backend(root)
    identity = core.rpm_identity(rpm)
    if not identity['release'].endswith('.fc44'):
        raise ValueError('This installer targets Fedora 44 RPMs.')
    if platform.machine() != 'x86_64':
        raise ValueError('The native release launcher currently targets x86_64.')
    bundle = dict(schema_version=1, rpm_filename=rpm.name, sha256=core.checksum(rpm), identity=identity)
    program = ((root / 'packaging/rpm_installer.py').read_text() +
               '\nimport sys\nmain(' + repr(bundle) + ', sys.argv[1])\n').encode()
    # ELF avoids Files treating a Python/shell script as a text document. Python
    # runs isolated, with embedded code and no imports from the extracted folder.
    c_source = '''#include <unistd.h>
#include <stdio.h>
#include <limits.h>
static const char program[] = {%s,0};
int main(void) {
    char path[PATH_MAX + 1];
    ssize_t n = readlink("/proc/self/exe", path, PATH_MAX);
    if (n < 0) { perror("Cannot locate installer"); return 1; }
    path[n] = 0;
    execl("/usr/bin/python3", "python3", "-I", "-B", "-c", program, path, (char *)0);
    perror("Cannot open Python graphical installer");
    return 1;
}
''' % ','.join(map(str, program))
    output.mkdir(parents=True, exist_ok=True)
    name = rpm.stem.replace('~', '.') + '-installer-x86_64'
    archive = output / (name + '.zip')
    with tempfile.TemporaryDirectory(prefix='largo-installer-build-') as temporary:
        executable = Path(temporary) / 'Install Project Largo'
        subprocess.run(['/usr/bin/gcc', '-x', 'c', '-', '-O2', '-Wall', '-Wextra',
                        '-Werror', '-Wl,-z,relro,-z,now', '-o', str(executable)],
                       input=c_source, text=True, check=True)
        readme = ('Install Project Largo — Fedora 44 x86_64\n\n'
                  'Extract this entire ZIP, then double-click Install Project Largo.\n'
                  'Keep the RPM in the same extracted folder. Do not run from the archive viewer.\n'
                  'Click Install, Update or Reinstall and authenticate when Fedora asks.\n'
                  'After verification, click Open Project Largo for normal-user account setup.\n\n'
                  'This bypasses GNOME Software’s local-RPM details bug using Fedora DNF.\n'
                  'No GNOME Software plugin or authorization policy is changed.\n'
                  'Python3, PyGObject, GTK4 and libadwaita from Fedora Workstation are required.\n'
                  'This beta RPM is unsigned; review THIRD_PARTY.md for separate artwork terms.\n'
                  'Repository updates still require a configured Largo package repository.\n'
                  'For another GitHub release, download and extract its matching installer ZIP.\n')
        members = {'Install Project Largo': executable.read_bytes(),
                   'START-HERE.txt': readme.encode(),
                   'INSTALLER.json': (json.dumps(bundle, indent=2) + '\n').encode(),
                   'THIRD_PARTY.md': (root / 'THIRD_PARTY.md').read_bytes(),
                   'LICENSE': (root / 'LICENSE').read_bytes()}
        sums = {key: hashlib.sha256(value).hexdigest() for key, value in members.items()}
        sums[rpm.name] = bundle['sha256']
        members['SHA256SUMS'] = ''.join(f'{digest}  {key}\n' for key, digest in sorted(sums.items())).encode()
        with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as file:
            for key, data in members.items():
                info = zipfile.ZipInfo(name + '/' + key, date_time=(2026, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = (0o100755 if key == 'Install Project Largo' else 0o100644) << 16
                file.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)
            file.write(rpm, name + '/' + rpm.name)
    return archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rpm', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'dist/rpm')
    args = parser.parse_args()
    print(build(args.rpm, args.output))


if __name__ == '__main__':
    main()
