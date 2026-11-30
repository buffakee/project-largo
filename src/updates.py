"""Package-managed Largo updates; never download or execute release scripts."""
from collections import deque
import json
from pathlib import Path
import subprocess

PACKAGE = 'project-largo'


def package_info():
    path = Path(__file__).resolve().parent.parent / 'package.json'
    return json.loads(path.read_text()) if path.is_file() else None


def run(command):
    return subprocess.run(command, capture_output=True, text=True, timeout=120)


def check():
    info = package_info()
    result = dict(available=False, supported=bool(info), installed='', candidate='', detail='')
    if not info:
        result['detail'] = 'This is a source installation. RPM-managed updates become available after migration to the native package.'
        return result
    try:
        installed = run(['/usr/bin/rpm', '-q', '--qf', '%{EVR}', PACKAGE])
        if installed.returncode:
            raise ValueError('The native Largo package is not registered in the RPM database.')
        result['installed'] = installed.stdout.strip()
        prefix = ['/usr/bin/dnf', '--quiet', '--assumeno', '--refresh', 'repoquery']
        # Availability is checked separately: an absent/disabled repository must
        # not be presented as "up to date" merely because no upgrades were found.
        available = run([*prefix, '--available', '--latest-limit=1', '--queryformat', '%{name}|%{evr}', PACKAGE])
        if available.returncode:
            raise ValueError((available.stderr or available.stdout).strip()[-2500:])
        if not any(line.startswith(PACKAGE + '|') for line in available.stdout.splitlines()):
            result['detail'] = ('No Largo package is available from enabled repositories. Enable the official Largo '
                                'update repository once published; a standalone RPM does not create an update source.')
            return result
        candidate = run([*prefix, '--upgrades', '--latest-limit=1', '--queryformat', '%{name}|%{evr}', PACKAGE])
        if candidate.returncode:
            raise ValueError((candidate.stderr or candidate.stdout).strip()[-2500:])
        versions = [line.split('|', 1)[1] for line in candidate.stdout.splitlines() if line.startswith(PACKAGE + '|')]
        if versions:
            result.update(available=True, candidate=versions[0], detail='A package update is available. Fedora will resolve any required dependencies.')
        else:
            result['detail'] = 'Project Largo is up to date in the enabled repositories.'
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        result['detail'] = 'Could not check updates: ' + str(error)
    return result


def install(progress=None):
    before = check()
    if not before['available']:
        return dict(ok=False, restart=False, detail=before['detail'])
    command = ['/usr/bin/pkexec', '/usr/bin/dnf', '--assumeyes', '--refresh', 'upgrade', PACKAGE]
    lines = deque(maxlen=100)
    try:
        if progress:
            progress('Waiting for administrator authentication…')
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, errors='replace') as process:
            for line in iter(lambda: process.stdout.readline(4096), ''):
                lines.append(line)
                if progress:
                    progress(line.strip())
            code = process.wait()
        if code:
            return dict(ok=False, restart=False, detail='Update cancelled, denied or failed.\n' + ''.join(lines)[-5000:])
        installed = run(['/usr/bin/rpm', '-q', '--qf', '%{EVR}', PACKAGE])
        if installed.returncode or installed.stdout.strip() == before['installed']:
            return dict(ok=False, restart=False, detail='The package manager finished but a new installed version could not be verified. Check again.')
        return dict(ok=True, restart=True,
                    detail='Project Largo ' + installed.stdout.strip() + ' is installed. Reopen Largo to prepare your account for this version.')
    except (OSError, subprocess.TimeoutExpired) as error:
        return dict(ok=False, restart=False, detail='Could not update Largo: ' + str(error))
