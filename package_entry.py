#!/usr/bin/python3
"""Native package entry; all account preparation runs as the calling user."""
import importlib.util
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import time
from collections import deque

ROOT = Path(__file__).resolve().parent


def package_info(root=ROOT):
    return json.loads((root / 'package.json').read_text())


def needs_preparation(root=ROOT, home=None):
    home = Path.home() if home is None else Path(home)
    record = home / '.local/state/oma-theme/project-largo-install/provenance.json'
    if not record.is_file():
        return True
    try:
        current = json.loads(record.read_text())
        build = current.get('package', {}).get('build_id')
    except (OSError, ValueError, AttributeError):
        return True
    return build != package_info(root)['build_id']


def prepare(root=ROOT):
    if os.geteuid() == 0:
        raise SystemExit('Run Project Largo as your desktop user, not as administrator.')
    spec = importlib.util.spec_from_file_location('largo_package_installer', root / 'install.py')
    installer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(installer)
    home = Path.home()
    deployment = home / '.local/state/oma-theme/project-largo-install'
    provenance = deployment / 'provenance.json'
    previous = json.loads(provenance.read_text()) if provenance.is_file() else {}
    # Fresh accounts need appearance.setup(), not the migration adoption record
    # that deliberately suppresses initial cursor/icon selection. An interrupted
    # first install's partial engine is not an existing source installation.
    migrate = provenance.is_file() or ((home / '.config/oma-theme/engine.py').is_file()
                                      and not (deployment / 'transaction').exists())
    # The packaged application runs directly from the system payload. Its
    # per-user source copies are legacy/helper compatibility deployments only.
    # One package build controls both; user edits block rather than being lost.
    def progress(event):
        print('LARGO_PREPARE ' + json.dumps(event), flush=True)
    installer.install(migrate_local=migrate, only_changed=True, progress=progress)
    if previous.get('package'):
        installer.appearance.repair_package_cursor(home, installer.write)


def graphical_preparation(root=ROOT):
    import threading
    import gi
    gi.require_version('Gtk', '4.0')
    gi.require_version('Adw', '1')
    from gi.repository import Adw, GLib, Gtk
    Gtk.init()
    Adw.init()
    window = Adw.Window(title='Project Largo setup', default_width=520, default_height=220)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16,
                  margin_start=24, margin_end=24, margin_top=24, margin_bottom=24)
    spinner = Gtk.Spinner(spinning=True)
    box.append(spinner)
    label = Gtk.Label(label='Preparing Project Largo for your account…\nExisting appearance selections are preserved.', wrap=True)
    box.append(label)
    bar = Gtk.ProgressBar(show_text=True)
    box.append(bar)
    close = Gtk.Button(label='Close', visible=False)
    box.append(close)
    window.set_content(box)
    loop = GLib.MainLoop()
    result = {'busy': True, 'ok': False, 'last_event': time.monotonic(),
              'message': 'Checking your account…'}
    window.connect('close-request', lambda _: True if result['busy'] else (loop.quit() or False))
    close.connect('clicked', lambda _: loop.quit())
    def update(event):
        message = event.get('message', 'Preparing your account…')
        current, total = event.get('current', 0), event.get('total', 0)
        if total:
            bar.set_fraction(min(1.0, current / total))
            bar.set_text(f'{current} of {total}')
        else:
            bar.set_fraction(0)
            bar.set_text(message)
        if event.get('item'):
            message += '\n' + event['item']
        result.update(last_event=time.monotonic(), message=message)
        label.set_label(message)
        return False
    def heartbeat():
        if result['busy']:
            if time.monotonic() - result['last_event'] > 15:
                label.set_label(result['message'] + '\nStill waiting on this step. Setup has not finished.')
            if bar.get_fraction() == 0:
                bar.pulse()
        return True
    def finish(code, detail):
        result.update(busy=False, ok=code == 0)
        spinner.stop()
        if code == 0:
            loop.quit()
        else:
            label.set_label('Could not prepare this account. Existing files were preserved or transaction recovery retained.\n'
                            + detail[-2200:] + '\nRun /usr/bin/project-largo --prepare-user for diagnostics.')
            close.set_visible(True)
        return False
    def worker():
        try:
            tail = deque(maxlen=80)
            with subprocess.Popen(['/usr/bin/python3', str(root / 'package_entry.py'), '--prepare-user'],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace') as process:
                for line in process.stdout:
                    if line.startswith('LARGO_PREPARE '):
                        try:
                            GLib.idle_add(update, json.loads(line[len('LARGO_PREPARE '):]))
                        except ValueError:
                            tail.append(line)
                    else:
                        tail.append(line)
                code = process.wait()
            GLib.idle_add(finish, code, ''.join(tail))
        except OSError as error:
            GLib.idle_add(finish, 1, str(error))
    window.present()
    timer = GLib.timeout_add_seconds(1, heartbeat)
    threading.Thread(target=worker, daemon=True).start()
    loop.run()
    GLib.source_remove(timer)
    window.destroy()
    return result['ok']


def main(argv=None):
    args = sys.argv[1:] if argv is None else list(argv)
    if os.geteuid() == 0:
        raise SystemExit('Run Project Largo as your desktop user, not as administrator.')
    if args == ['--package-info']:
        print(json.dumps(package_info(), indent=2))
        return
    if args == ['--prepare-user']:
        prepare()
        return
    args = args or ['pick']
    if needs_preparation():
        if args == ['pick']:
            if not graphical_preparation():
                raise SystemExit(1)
        else:
            prepare()
    sys.path.insert(0, str(ROOT / 'src'))
    sys.argv = ['/usr/bin/project-largo', *args]
    runpy.run_path(str(ROOT / 'src/engine.py'), run_name='__main__')


if __name__ == '__main__':
    main()
