#!/usr/bin/python3
"""Exercise GTK controls on disposable Broadway, never the user's display."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def worker():
    sys.path.insert(0, str(Path.home() / '.config/oma-theme'))
    import picker
    from gi.repository import Gio, GLib, Gtk
    from unittest.mock import patch
    app = picker.PalettePicker()
    app.set_flags(Gio.ApplicationFlags.NON_UNIQUE)
    app.register(None)
    app.activate()
    assert app.setup.get_label() == 'Set up app themes'
    assert len(app.window.get_title()) > 0
    states = ['Ready', 'Not installed', 'Setup needed', 'Open app once', 'Restart required',
              'Close app and retry', 'Administrator setup required', 'Failed']
    payload = dict(palette='oma Gruvbox', failed=True,
        results=[dict(app='fixture' + str(i), target='fixture:' + str(i), state=state,
                      detail='Verification detail', operation='123' if i == 0 else None)
                 for i, state in enumerate(states)])
    def command(args, **kwargs):
        assert args[-2:] == ['setup', '--json']
        return subprocess.CompletedProcess(args, 1, json.dumps(payload), '')
    with patch.object(picker.dependencies, 'check', return_value=dict(missing=[], can_install=True, reason='')), \
         patch.object(picker.subprocess, 'run', side_effect=command):
        app.setup.emit('clicked')
        deadline = time.monotonic() + 10
        while app.integration_busy and time.monotonic() < deadline:
            GLib.MainContext.default().iteration(False)
            time.sleep(0.01)
        assert not app.integration_busy
    assert not getattr(app, 'integration_window', None), 'Menu setup unexpectedly opened a status window'
    assert app.setup.get_ancestor(Gtk.Popover) is not None, 'Setup is still prominent outside the menu'
    assert app.menu_badge.get_visible() and app.status_badge.get_visible()
    assert 'App theme status' in app.message.get_label()
    clean = dict(palette=payload['palette'], failed=False, results=[
        dict(app='zed', target='zed:fixture', state='Restart required', detail='Reopen'),
        dict(app='zen', target='zen:fixture', state='Not installed', detail='Optional')])
    with patch.object(picker.dependencies, 'check', return_value=dict(missing=[], can_install=True, reason='')), \
         patch.object(picker.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, json.dumps(clean), '')):
        app.setup.emit('clicked')
        deadline = time.monotonic() + 10
        while app.integration_busy and time.monotonic() < deadline:
            GLib.MainContext.default().iteration(False)
            time.sleep(.01)
    assert not getattr(app, 'integration_window', None)
    assert not app.menu_badge.get_visible() and not app.status_badge.get_visible(), 'Reopen/optional skips were marked as errors'
    def texts(widget):
        found = [widget.get_label()] if isinstance(widget, Gtk.Label) else []
        child = widget.get_first_child()
        while child:
            found += texts(child)
            child = child.get_next_sibling()
        return found
    with patch.object(picker.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, json.dumps(payload), '')):
        app.integrations('status')
        deadline = time.monotonic() + 10
        while app.integration_busy and time.monotonic() < deadline:
            GLib.MainContext.default().iteration(False)
            time.sleep(.01)
    labels = texts(app.integration_rows)
    assert all(any(picker.palette_results.friendly_state(state) in label for label in labels) for state in states)
    assert any('GTK 3' in label for label in labels) and any('GTK 4' in label for label in labels)
    assert app.setup.get_sensitive()
    assert app.integration_controls[-1].get_label() == 'Set up app themes'
    def pump(predicate):
        deadline = time.monotonic() + 10
        while not predicate() and time.monotonic() < deadline:
            GLib.MainContext.default().iteration(False)
            time.sleep(0.01)
        assert predicate(), 'Dependency setup did not complete'

    missing = dict(missing=['qt5ct', 'qt6ct'], can_install=True, reason='')
    app.integration_window.close()
    with patch.object(picker.dependencies, 'check', return_value=missing), \
         patch.object(picker.subprocess, 'run', side_effect=command) as run, \
         patch.object(picker.dependencies, 'install') as install:
        # Cancelling the offer does not authenticate or modify integration state.
        app.setup.emit('clicked')
        pump(lambda: getattr(app, 'dependency_dialog', None) is not None)
        assert not getattr(app, 'integration_window', None)
        assert app.dependency_dialog.get_transient_for() is app.window
        app.dependency_dialog.response('cancel')
        pump(lambda: not app.integration_busy)
        install.assert_not_called()
        run.assert_not_called()
        assert 'cancelled' in app.integration_message.get_label()

        # Cancelled authentication and package-manager failures never run setup.
        for detail in ('Authentication cancelled', 'Package manager failed'):
            install.return_value = dict(ok=False, cancelled='cancelled' in detail, detail=detail)
            app.integrations('setup')
            pump(lambda: getattr(app, 'dependency_dialog', None) is not None)
            app.dependency_dialog.response('install')
            pump(lambda: not app.integration_busy)
            assert detail in app.integration_message.get_label()
            assert app.setup.get_sensitive()
            run.assert_not_called()

        # Verified success resumes the original integration operation once.
        install.return_value = dict(ok=True, cancelled=False, detail='Verified')
        app.integrations('setup')
        pump(lambda: getattr(app, 'dependency_dialog', None) is not None)
        app.dependency_dialog.response('install')
        pump(lambda: not app.integration_busy)
        assert run.call_count == 1

        # Users may keep existing components and proceed without authentication.
        calls = install.call_count
        app.integrations('setup')
        pump(lambda: getattr(app, 'dependency_dialog', None) is not None)
        app.dependency_dialog.response('continue')
        pump(lambda: not app.integration_busy)
        assert install.call_count == calls
        assert run.call_count == 2
    app.integration_window.close()
    assert app.integration_window is None
    # Human-readable footer, explicit selected/applied distinction and recovery
    # gating. The fake operation has no desktop writes and never changes an app.
    record = dict(palette='oma Everforest', desktop='gnome', shell_extension={'active': True}, hooks={
        'integration:zed:native:/private/profile': dict(ok=True, state='Restart required'),
        'integration:zen:flatpak:/private/profile': dict(ok=True, state='Close app and retry'),
        'integration:gdm:system:/private': dict(ok=True, state='Administrator setup required'),
        'spotify': dict(ok=False, detail='Synthetic refresh failure')})
    picker.engine.atomic(picker.engine.STATE / 'gnome.json', json.dumps(record))
    app.show_result()
    assert 'Everforest' in app.message.get_label()
    assert 'Zed' in app.result_lines.get_label() and 'Zen' in app.result_lines.get_label()
    assert '/private' not in app.result_lines.get_label() and 'integration:' not in app.result_lines.get_label()
    assert 'Applied: Everforest' in app.selection_label.get_label()
    assert 'header menu' in app.result_lines.get_label()
    empty = dict(palette='oma Everforest', failed=False, results=[])
    with patch.object(picker.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, json.dumps(empty), '')):
        app.integrations('status')
        pump(lambda: not app.integration_busy)
    assert any('Spotify' in label for label in texts(app.integration_rows))
    app.integration_window.close()
    operation = picker.engine.palette_operations.Operation(picker.engine.STATE, 'oma Bubblegum', 'gnome', lambda *a: None, lambda *a: None)
    app.show_result()
    assert app.recover_button.get_visible()
    assert not app.button.get_sensitive() and not app.setup.get_sensitive()
    def recovery(args, **kwargs):
        assert args[-1] == 'recover'
        return subprocess.CompletedProcess(args, 0, json.dumps(operation.recover()), '')
    with patch.object(picker.subprocess, 'run', side_effect=recovery):
        app.recover_button.emit('clicked')
        pump(lambda: not app.apply_busy)
    assert not app.recover_button.get_visible() and app.button.get_sensitive()
    # Login-screen support is separate, optional, and explained without IDs in
    # normal status. Commands/authentication remain mocked in this GTK check.
    login = dict(palette='oma Everforest', failed=False, results=[dict(app='gdm', target='gdm:system:/private',
        state='Administrator setup required', detail='Technical fixture')])
    with patch.object(picker.subprocess, 'run', return_value=subprocess.CompletedProcess([], 2, json.dumps(login), '')):
        app.open_login_screen()
        pump(lambda: not app.integration_busy)
    assert 'optional' in app.login_window.get_title()
    assert 'administrator' in app.login_message.get_label()
    complete = dict(palette='oma Everforest', failed=False, results=[], admin_operation='123456',
        message='Login-screen theme setup is complete. It appears the next time the login screen starts.',
        technical_details='Restore operation: 123456')
    with patch.object(picker.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, json.dumps(complete), '')):
        app.login_command('admin-setup')
        pump(lambda: not app.integration_busy)
    assert 'setup is complete' in app.login_message.get_label()
    assert '123456' not in app.login_message.get_label()
    assert app.login_controls[2].get_sensitive()
    app.login_window.close()
    assert app.login_window is None
    with patch.object(picker.updates, 'check', return_value=dict(available=True, supported=True,
            installed='0.2.0-1', candidate='0.2.1-1', detail='Available')), \
         patch.object(picker.updates, 'install', return_value=dict(ok=False, restart=False, detail='Cancelled')) as install:
        app.open_updates()
        pump(lambda: not app.update_busy)
        assert app.update_install.get_sensitive()
        assert '0.2.1-1' in app.update_message.get_label()
        app.update_install.emit('clicked')
        pump(lambda: not app.update_busy)
        assert 'Cancelled' in app.update_message.get_label()
        assert not app.update_restart.get_visible()
        app.update_check.emit('clicked')
        pump(lambda: not app.update_busy)
        install.return_value = dict(ok=True, restart=True, detail='Installed; reopen Largo')
        app.update_install.emit('clicked')
        pump(lambda: not app.update_busy)
        assert app.update_restart.get_visible()
        assert not app.update_install.get_sensitive()
        assert not app.setup.get_sensitive()
        app.update_check.emit('clicked')
        pump(lambda: not app.update_busy)
        assert app.update_restart.get_visible(), 'A second check lost the required restart'
        app.update_window.close()
        assert app.update_window is None
        app.open_updates()
        pump(lambda: not app.update_busy)
        assert app.update_restart.get_visible()
    app.update_window.destroy()
    # Exercise first-account progress with real GTK widgets and a harmless fake
    # child stream. No account installer or package transaction is started here.
    import runpy
    from gi.repository import Gtk
    entry = runpy.run_path(str(ROOT / 'package_entry.py'))
    class ProgressChild:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        @property
        def stdout(self):
            for current in (2, 4):
                yield 'LARGO_PREPARE ' + json.dumps(dict(message='Installing account configuration…', current=current, total=4)) + '\n'
                time.sleep(0.2)
        def wait(self):
            return 0
    seen = []
    def inspect_progress():
        for window in Gtk.Window.list_toplevels():
            if window.get_title() != 'Project Largo setup':
                continue
            child = window.get_content().get_first_child()
            while child:
                if isinstance(child, Gtk.ProgressBar) and child.get_text() in ('2 of 4', '4 of 4'):
                    seen.append(child.get_text())
                child = child.get_next_sibling()
        return True
    timer = GLib.timeout_add(20, inspect_progress)
    try:
        with patch.object(subprocess, 'Popen', return_value=ProgressChild()):
            assert entry['graphical_preparation']()
        assert seen, 'First-account progress was never displayed'
    finally:
        GLib.source_remove(timer)
    app.window.destroy()
    print('PASS: readable GTK results, recovery gating, optional login-screen controls, setup/update and progress; no real package installation')


if __name__ == '__main__':
    if sys.argv[1:] == ['--worker']:
        worker()
    else:
        server = Path('/usr/bin/gtk4-broadwayd')
        if not server.is_file():
            raise SystemExit('GTK4 Broadway is required for this optional headless picker check')
        with tempfile.TemporaryDirectory(prefix='largo-picker-') as temporary:
            home = Path(temporary)
            runtime = home / 'runtime'
            runtime.mkdir(mode=0o700)
            env = dict(os.environ, HOME=str(home), XDG_RUNTIME_DIR=str(runtime),
                       GSETTINGS_BACKEND='memory', GDK_BACKEND='broadway', BROADWAY_DISPLAY=':7')
            subprocess.run([sys.executable, str(ROOT / 'install.py')], env=env, check=True, capture_output=True)
            with subprocess.Popen([str(server), '--address=127.0.0.1', '--port=0', ':7'],
                                  env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) as process:
                try:
                    deadline = time.monotonic() + 10
                    while not list(runtime.glob('broadway*.socket')) and time.monotonic() < deadline:
                        if process.poll() is not None:
                            raise RuntimeError(process.stderr.read().decode())
                        time.sleep(0.02)
                    if not list(runtime.glob('broadway*.socket')):
                        raise RuntimeError('Private GTK display socket did not appear')
                    subprocess.run([sys.executable, str(Path(__file__).resolve()), '--worker'], env=env,
                                   check=True, timeout=30)
                finally:
                    process.terminate()
                    process.wait(timeout=10)
