"""Standalone release installer. Only Fedora DNF runs privileged, never this UI.

The builder embeds this source and the reviewed RPM identity/checksum in a native
launcher. It needs no installed Largo code and never imports adjacent Python files.
"""
from collections import deque
import hashlib
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import threading

RPM = '/usr/bin/rpm'
DNF = '/usr/bin/dnf'
PKEXEC = '/usr/bin/pkexec'
QUERY = '%{NAME}\n%{EPOCHNUM}\n%{VERSION}\n%{RELEASE}\n%{ARCH}\n'


def rpm_identity(path=None):
    args = [RPM, '-qp' if path else '-q', '--qf', QUERY,
            str(path) if path else 'project-largo']
    result = subprocess.run(args, capture_output=True, text=True, timeout=30,
                            env=dict(os.environ, LC_ALL='C'))
    if result.returncode:
        if path is None and result.returncode == 1 and 'is not installed' in result.stdout:
            return None
        raise ValueError('Could not read package information: ' + (result.stderr or result.stdout)[-2000:])
    parts = result.stdout.splitlines()
    if len(parts) != 5:
        raise ValueError('Expected one package identity from RPM.')
    info = dict(zip(('name', 'epoch', 'version', 'release', 'arch'), parts))
    if (info['name'] != 'project-largo' or info['arch'] != 'noarch'
            or not info['epoch'].isdigit()
            or any(not re.fullmatch(r'[A-Za-z0-9._+~^\-]+', info[key]) for key in ('version', 'release'))):
        raise ValueError('This installer only accepts Project Largo noarch RPMs.')
    return info


def checksum(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def compare(candidate, installed):
    """Use RPM's version ordering, including prerelease ~ and epoch semantics."""
    if candidate['epoch'] != installed['epoch']:
        return 1 if int(candidate['epoch']) > int(installed['epoch']) else -1
    for key in ('version', 'release'):
        # rpm_identity validates the strings before they reach the Lua expression.
        for value in (candidate[key], installed[key]):
            if not re.fullmatch(r'[A-Za-z0-9._+~^\-]+', value):
                raise ValueError('Invalid RPM version')
        expression = '%{lua:print(rpm.vercmp("' + candidate[key] + '","' + installed[key] + '"))}'
        result = subprocess.run([RPM, '--eval', expression], capture_output=True,
                                text=True, check=True, timeout=10)
        order = int(result.stdout.strip())
        if order:
            return order
    return 0


def inspect_bundle(bundle, directory, os_release=Path('/etc/os-release')):
    values = {}
    for line in os_release.read_text().splitlines():
        if '=' in line and not line.startswith('#'):
            key, value = line.split('=', 1)
            words = shlex.split(value)
            values[key] = words[0] if len(words) == 1 else value
    if values.get('ID') != 'fedora' or values.get('VERSION_ID') != '44':
        raise ValueError('This release installer supports Fedora 44. No packages were changed.')
    if any(not os.access(p, os.X_OK) for p in (RPM, DNF, PKEXEC)):
        raise ValueError('Fedora RPM, DNF and Polkit (pkexec) are required.')
    name = bundle['rpm_filename']
    if Path(name).name != name or not name.endswith('.noarch.rpm'):
        raise ValueError('Invalid bundled RPM filename.')
    path = directory / name
    if path.is_symlink() or not path.is_file():
        raise ValueError('Keep the supplied RPM beside Install Project Largo in the extracted folder.')
    if checksum(path) != bundle['sha256']:
        raise ValueError('The RPM does not match this installer. Extract a fresh copy of the complete download.')
    candidate = rpm_identity(path)
    if candidate != bundle['identity']:
        raise ValueError('The RPM identity does not match this release.')
    installed = rpm_identity()
    order = compare(candidate, installed) if installed else 1
    if order < 0:
        raise ValueError('A newer Project Largo is already installed. This installer will not downgrade it.')
    action = 'reinstall' if installed and order == 0 else 'install'
    return dict(path=path, candidate=candidate, installed=installed, action=action,
                label='Reinstall Project Largo' if action == 'reinstall' else
                      'Update Project Largo' if installed else 'Install Project Largo')


def install_bundle(bundle, directory, progress=lambda text: None):
    """Recheck immediately before authentication; verify the installed RPM after DNF."""
    report = inspect_bundle(bundle, directory)
    state = Path(os.environ.get('XDG_STATE_HOME', Path.home() / '.local/state')) / 'project-largo/installer'
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, log_name = tempfile.mkstemp(prefix='install-', suffix='.log', dir=state)
    recent = deque(maxlen=80)
    with os.fdopen(fd, 'w') as log:
        command = [PKEXEC, DNF, '--repo=fedora', '--repo=updates', '--assumeyes',
                   report['action'], '--', str(report['path'].absolute())]
        log.write(shlex.join(command) + '\n')
        log.flush()
        progress('Waiting for administrator authentication, then DNF will install the package…')
        try:
            with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, errors='replace') as process:
                while True:
                    line = process.stdout.readline(4096)
                    if not line:
                        break
                    log.write(line)
                    log.flush()
                    recent.append(line)
                    progress(line.rstrip())
                code = process.wait()
        except OSError as error:
            raise ValueError('Could not start DNF: ' + str(error) + '\nLog: ' + log_name) from error
    if code:
        message = ('Administrator authentication was cancelled or denied.' if code in (126, 127)
                   else 'DNF could not finish installation (exit ' + str(code) + ').')
        raise ValueError(message + '\n' + ''.join(recent)[-6000:] + '\nLog: ' + log_name)
    if rpm_identity() != report['candidate']:
        raise ValueError('DNF finished, but the expected Largo version was not verified.\nLog: ' + log_name)
    return log_name


def main(bundle, executable):
    import gi
    gi.require_version('Gtk', '4.0')
    gi.require_version('Adw', '1')
    from gi.repository import Adw, GLib, Gtk

    directory = Path(executable).resolve().parent

    class Installer(Adw.Application):
        def __init__(self):
            super().__init__(application_id='io.github.buff.ProjectLargoInstaller')
            self.busy = False
            self.window = None
            self.lines = deque(maxlen=80)

        def do_activate(self):
            if self.window:
                self.window.present()
                return
            self.window = Adw.ApplicationWindow(application=self, title='Install Project Largo',
                                               default_width=650, default_height=520)
            self.window.connect('close-request', self.close_request)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16,
                          margin_top=20, margin_bottom=20, margin_start=24, margin_end=24)
            box.append(Gtk.Label(label='Project Largo', css_classes=['title-1'], xalign=0))
            identity = bundle['identity']
            box.append(Gtk.Label(label='Fedora 44 • ' + identity['version'].replace('~', '-') +
                                 ' • RPM release ' + identity['release'], xalign=0))
            box.append(Gtk.Label(label='Installs or updates Largo and its required packages through Fedora DNF. '
                                 'Administrator authentication is handled by Fedora. '
                                 'Your palette and application setup run as your normal user after opening Largo.',
                                 wrap=True, xalign=0))
            box.append(Gtk.Label(label='GitHub beta: the supplied RPM is unsigned. Its SHA256 checksum is pinned '
                                 'in this installer. Separate artwork terms are included with the download.',
                                 wrap=True, xalign=0, css_classes=['dim-label']))
            self.status = Gtk.Label(label='Checking the supplied RPM…', wrap=True, xalign=0, selectable=True)
            box.append(self.status)
            self.spinner = Gtk.Spinner()
            box.append(self.spinner)
            self.output = Gtk.TextView(editable=False, cursor_visible=False, monospace=True,
                                       wrap_mode=Gtk.WrapMode.WORD_CHAR)
            scroll = Gtk.ScrolledWindow(vexpand=True, min_content_height=140)
            scroll.set_child(self.output)
            box.append(scroll)
            buttons = Gtk.Box(spacing=12, halign=Gtk.Align.END)
            self.close_button = Gtk.Button(label='Close')
            self.close_button.connect('clicked', lambda button: self.window.close())
            buttons.append(self.close_button)
            self.action = Gtk.Button(label='Checking…', sensitive=False, css_classes=['suggested-action'])
            self.window.set_default_widget(self.action)
            self.action.connect('clicked', self.start)
            buttons.append(self.action)
            box.append(buttons)
            self.window.set_content(box)
            self.window.present()
            self.check()

        def close_request(self, window):
            if self.busy:
                self.status.set_label('DNF is still running. Keep this window open until it finishes. '
                                      'You can cancel in Fedora’s authentication dialog.')
            return self.busy

        def work(self, operation, done):
            self.busy = True
            self.spinner.start()
            self.action.set_sensitive(False)
            self.close_button.set_sensitive(False)

            def worker():
                try:
                    result, error = operation(), None
                except Exception as exc:
                    result, error = None, str(exc)
                GLib.idle_add(self.finished, done, result, error)
            threading.Thread(target=worker, daemon=True).start()

        def finished(self, done, result, error):
            self.busy = False
            self.spinner.stop()
            self.close_button.set_sensitive(True)
            done(result, error)
            return GLib.SOURCE_REMOVE

        def check(self):
            def done(report, error):
                self.status.set_label(error or 'Package checksum and identity verified. Ready to continue.')
                if report:
                    self.action.set_label(report['label'])
                    self.action.set_sensitive(True)
                else:
                    self.action.set_label('Check again')
                    self.action.set_sensitive(True)
                self.action.grab_focus()
            self.work(lambda: inspect_bundle(bundle, directory), done)

        def append_output(self, text):
            self.lines.append(text)
            self.output.get_buffer().set_text('\n'.join(self.lines)[-12000:])
            return GLib.SOURCE_REMOVE

        def start(self, button):
            if button.get_label() == 'Open Project Largo':
                try:
                    subprocess.Popen(['/usr/bin/project-largo'], start_new_session=True)
                except OSError as error:
                    self.status.set_label('Could not open Largo: ' + str(error))
                    return
                self.window.close()
                return
            if button.get_label() == 'Check again':
                self.check()
                return
            self.status.set_label('Installing through DNF. Complete Fedora’s authentication prompt if shown.')

            def done(log, error):
                self.status.set_label(error or 'Project Largo was installed and verified. Open it to prepare '
                                      'your account.\nInstallation log: ' + log)
                self.action.set_label('Check again' if error else 'Open Project Largo')
                self.action.set_sensitive(True)
                self.action.grab_focus()
            self.work(lambda: install_bundle(bundle, directory,
                      lambda text: GLib.idle_add(self.append_output, text)), done)

    if os.geteuid() == 0:
        raise SystemExit('Open this installer as your normal desktop user, not root.')
    Installer().run([])
