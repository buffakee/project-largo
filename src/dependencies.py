"""Fedora component installation: only DNF runs privileged, never Largo code."""
from collections import deque
import os
from pathlib import Path
import shlex
import subprocess

# Reviewed base set, kept in sync with requirements-fedora.txt. No package names
# or command fragments come from a profile, dialog, or administrator helper.
PACKAGES = ('python3', 'python3-gobject', 'python3-pyqt6-base', 'gtk3', 'gtk4', 'libadwaita', 'gnome-shell',
            'gnome-extensions-app', 'glib2-devel', 'adw-gtk3-theme', 'git', 'zip',
            'noctalia', 'qt5ct', 'qt6ct', 'qt5-qtwayland', 'qt6-qtwayland', 'procps-ng',
            'xorg-x11-server-Xwayland')


def distribution(path=Path('/etc/os-release')):
    values = {}
    for line in path.read_text().splitlines():
        if '=' in line and not line.startswith('#'):
            key, value = line.split('=', 1)
            words = shlex.split(value)
            values[key] = words[0] if len(words) == 1 else value
    return values.get('ID')


def check():
    try:
        supported = distribution() == 'fedora'
    except (OSError, ValueError):
        supported = False
    report = dict(supported=supported, installed=[], missing=list(PACKAGES),
                  can_install=False, reason='')
    if not supported:
        report['reason'] = 'Automatic component installation currently supports Fedora. You can continue with existing components.'
        return report
    env = dict(os.environ, LC_ALL='C')
    try:
        result = subprocess.run(['/usr/bin/rpm', '-q', '--qf', '%{NAME}\n', *PACKAGES],
                                capture_output=True, text=True, timeout=30, env=env)
        if result.returncode < 0:
            raise ValueError((result.stderr or result.stdout).strip()[-1500:])
        lines = set(result.stdout.splitlines())
        installed = [name for name in PACKAGES if name in lines]
        missing = [name for name in PACKAGES if name not in installed]
        diagnostic = result.stdout + result.stderr
        if any('package ' + name + ' is not installed' not in diagnostic for name in missing):
            raise ValueError('The RPM database did not return a complete package inventory.')
        if result.returncode and not missing:
            raise ValueError((result.stderr or result.stdout).strip()[-1500:])
        report.update(installed=installed, missing=missing)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        report['reason'] = 'Could not verify installed components: ' + str(error)
        return report
    report['can_install'] = all(os.access(path, os.X_OK) for path in ('/usr/bin/pkexec', '/usr/bin/dnf'))
    if missing and not report['can_install']:
        report['reason'] = 'Automatic installation needs Fedora DNF and Polkit (pkexec).'
    return report


def install(progress=None):
    """Recheck, authenticate via Polkit, install fixed missing packages, verify.

    No user-level files are modified here. A failed/cancelled transaction never
    triggers integration setup. Successful package installation is not undone if
    a later application adapter needs attention.
    """
    before = check()
    if not before['missing']:
        return dict(ok=True, cancelled=False, detail='Required components are already installed.', check=before)
    if not before['can_install']:
        return dict(ok=False, cancelled=False, detail=before['reason'], check=before)
    missing = before['missing']
    if any(name not in PACKAGES for name in missing):
        raise ValueError('Unreviewed dependency request')
    # Fedora repositories only: do not accept keys from unrelated third-party
    # repositories while installing this fixed standard dependency set.
    command = ['/usr/bin/pkexec', '/usr/bin/dnf', '--repo=fedora', '--repo=updates',
               '--assumeyes', 'install', *missing]
    if progress:
        progress('Waiting for administrator authentication, then installing required components…')
    lines = deque(maxlen=100)
    try:
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, errors='replace') as process:
            while True:
                line = process.stdout.readline(4096)
                if not line:
                    break
                lines.append(line)
                if progress:
                    progress(line.strip())
            code = process.wait()
    except OSError as error:
        return dict(ok=False, cancelled=False, detail='Could not start package installation: ' + str(error), check=before)
    if code:
        cancelled = code in (126, 127)
        return dict(ok=False, cancelled=cancelled,
                    detail=('Administrator authentication was cancelled or denied.' if cancelled else
                            'Package installation failed (exit ' + str(code) + ').') + '\n' + ''.join(lines)[-6000:],
                    check=before)
    after = check()
    if after['missing']:
        return dict(ok=False, cancelled=False, check=after,
                    detail='Installation finished but required components are still missing: ' + ', '.join(after['missing'])
                           + ('\n' + after['reason'] if after['reason'] else ''))
    return dict(ok=True, cancelled=False, detail='Required components installed and verified.', check=after)
