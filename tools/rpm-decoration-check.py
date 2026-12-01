#!/usr/bin/python3
"""Private headless GNOME + real QDirStat, run only inside the test container."""
import base64
import contextlib
import io
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import time


def main():
    home = Path.home()
    if os.geteuid() == 0 or home != Path('/home/largo-fresh'):
        raise RuntimeError('Run only as the disposable container account')
    if os.environ.get('GSETTINGS_BACKEND') != 'memory' or not os.environ.get('DBUS_SESSION_BUS_ADDRESS'):
        raise RuntimeError('Use private dbus-run-session and memory-backed settings')
    sys.path.insert(0, '/usr/share/project-largo/src')
    import engine
    import integrations
    import qt_support
    from gi.repository import Gio, GLib
    from PIL import Image

    has_zed = Path('/usr/local/bin/zed').is_file()
    if has_zed:
        settings = home / '.config/zed/settings.json'
        if settings.exists():
            raise RuntimeError('Zed default-settings reproduction requires absent preferences')
        with contextlib.redirect_stdout(io.StringIO()):
            code = integrations.main(['setup', '--app', 'zed', '--json'], engine)
        if code != 0 or not settings.is_file():
            raise RuntimeError('Native Zed without settings.json did not enroll')
        zed_module = integrations.Context(home).app_module('zed')
        settings.write_text(zed_module['member'](settings.read_text(), 'buffer_font_size', 17))
        print('LARGO-PASS: real native Zed discovery/enrollment with absent settings.json')

    major = qt_support.qt_major('/usr/bin/qdirstat')
    if major not in (5, 6):
        raise RuntimeError('Native QDirStat Widgets executable not found')
    with contextlib.redirect_stdout(io.StringIO()):
        code = integrations.main(['setup', '--app', f'qt{major}', '--json'], engine)
        if code not in (0, 2):
            raise RuntimeError('QDirStat launcher enrollment failed')
        engine.apply('oma Largo')
    if has_zed and zed_module['parse'](settings.read_text()).get('buffer_font_size') != 17:
        raise RuntimeError('Render staging replaced unrelated native Zed settings')
    runtime = home / '.cache/private-gnome-desktop'
    runtime.mkdir(mode=0o700)
    env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime), XDG_SESSION_TYPE='wayland',
               XDG_CURRENT_DESKTOP='GNOME', LIBGL_ALWAYS_SOFTWARE='1', GTK_A11Y='none')
    for name in ('DISPLAY', 'WAYLAND_DISPLAY', 'QT_QPA_PLATFORM', 'QT_QPA_PLATFORMTHEME', 'QT_STYLE_OVERRIDE'):
        env.pop(name, None)
    log = home / '.cache/private-gnome.log'
    children = []
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)

    def evaluate(script):
        ok, value = bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.gnome.Shell',
                                 'Eval', GLib.Variant('(s)', (script,)), None,
                                 Gio.DBusCallFlags.NONE, 10000, None).unpack()
        if not ok:
            raise RuntimeError('Private Shell evaluation failed: ' + value)
        return json.loads(value) if value else None

    try:
        if has_zed:
            # Initialize PAM-style login before GNOME/portals can auto-start a
            # keyring daemon without a login collection. All data and the fixed
            # synthetic password belong solely to this disposable test account.
            login = subprocess.run(['/usr/bin/gnome-keyring-daemon', '--login'], input='largo-disposable-test',
                                   text=True, capture_output=True, env=env, timeout=15, check=True)
            for line in login.stdout.splitlines():
                if line.startswith('GNOME_KEYRING_CONTROL='):
                    env['GNOME_KEYRING_CONTROL'] = line.split('=', 1)[1]
            subprocess.run(['/usr/bin/gnome-keyring-daemon', '--start', '--components=secrets'],
                           text=True, capture_output=True, env=env, timeout=15, check=True)
            collection, = bus.call_sync('org.freedesktop.secrets', '/org/freedesktop/secrets',
                                       'org.freedesktop.Secret.Service', 'ReadAlias',
                                       GLib.Variant('(s)', ('default',)), None,
                                       Gio.DBusCallFlags.NONE, 10000, None).unpack()
            if collection == '/':
                raise RuntimeError('Disposable login keyring was not initialized')
        with log.open('w') as stream:
            shell = subprocess.Popen(['/usr/bin/gnome-shell', '--headless', '--wayland',
                                      '--virtual-monitor', '1280x800', '--unsafe-mode'],
                                     env=env, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
            children.append(shell)
        deadline = time.monotonic() + 45
        while True:
            if shell.poll() is not None:
                raise RuntimeError('Private GNOME exited: ' + log.read_text()[-6000:])
            try:
                evaluate('global.get_window_actors().length')
                break
            except GLib.Error:
                if time.monotonic() > deadline:
                    raise RuntimeError('Private Shell did not start: ' + log.read_text()[-6000:])
                time.sleep(.2)
        # GNOME normally starts in Activities overview. Window geometry there
        # describes the unscaled window, not its thumbnail on the screenshot.
        evaluate('Main.overview.hide(); true')
        sockets = sorted(Path('/tmp/.X11-unix').glob('X*'), key=lambda p: int(p.name[1:]))
        auth = sorted(runtime.glob('.mutter-Xwaylandauth.*'))
        # Mutter 50 reserves a second X11 socket for its managed frame helper.
        if not sockets or len(auth) != 1:
            raise RuntimeError('Unexpected private Xwayland display/auth layout: ' + repr((sockets, auth)))
        env.update(DISPLAY=':' + sockets[0].name[1:], XAUTHORITY=str(auth[0]))
        entry = home / '.local/share/applications/qdirstat.desktop'
        if not entry.is_file():
            matches = [p for p in (home / '.local/share/applications').glob('*.desktop')
                       if 'qdirstat' in qt_support.parse(p.read_text()).get('Desktop Entry', {}).get('Exec', '')]
            if len(matches) != 1:
                raise RuntimeError('Cannot uniquely identify enrolled QDirStat launcher')
            entry = matches[0]
        command = shlex.split(qt_support.parse(entry.read_text())['Desktop Entry']['Exec'])
        command = [arg for arg in command if arg not in ('%f', '%F', '%u', '%U')]
        tree = home / '.cache/qdirstat-fixture'
        tree.mkdir()
        (tree / 'example.txt').write_text('Synthetic disk usage probe\n')
        command.append(str(tree))
        with log.open('a') as stream:
            app = subprocess.Popen(command, env=env, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
            children.append(app)
        deadline = time.monotonic() + 30
        script = '''global.get_window_actors().map(a => a.meta_window).filter(w =>
            (w.get_wm_class() || '').toLowerCase().includes('qdirstat')).map(w => ({
                title:w.get_title(), x11:w.get_client_type() === imports.gi.Meta.WindowClientType.X11,
            decorated:w.decorated, rect:(r => ({x:r.x,y:r.y,width:r.width,height:r.height}))(w.get_frame_rect())}))'''
        while True:
            windows = evaluate(script)
            if windows:
                break
            if app.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError('QDirStat window did not appear: ' + log.read_text()[-6000:])
            time.sleep(.2)
        window = windows[0]
        evaluate("global.get_window_actors().map(a => a.meta_window).filter(w => (w.get_wm_class() || '').toLowerCase().includes('qdirstat')).forEach(w => w.activate(global.get_current_time())); true")
        if not window['x11'] or not window['decorated']:
            raise RuntimeError('QDirStat is not using GNOME server-side frames: ' + repr(window))
        frames = []
        for process in Path('/proc').iterdir():
            try:
                if process.name.isdecimal() and 'mutter-x11-fram' in (process / 'comm').read_text():
                    if 'libgtk-4.so' in (process / 'maps').read_text():
                        frames.append(process.name)
            except (FileNotFoundError, PermissionError, ProcessLookupError):
                continue
        if not frames:
            raise RuntimeError('No native GTK4 Mutter X11 frame helper was observed')
        time.sleep(1)
        window = evaluate(script)[0]
        screenshot = home / '.cache/qdirstat-gnome-frames.png'
        success, _ = bus.call_sync('org.gnome.Shell.Screenshot', '/org/gnome/Shell/Screenshot',
                                  'org.gnome.Shell.Screenshot', 'Screenshot',
                                  GLib.Variant('(bbs)', (False, False, str(screenshot))), None,
                                  Gio.DBusCallFlags.NONE, 20000, None).unpack()
        if not success:
            raise RuntimeError('Private desktop screenshot failed')
        print('LARGO-SCREENSHOT: qdirstat ' + base64.b64encode(screenshot.read_bytes()).decode(), flush=True)
        rect = window['rect']
        with Image.open(screenshot) as image:
            pixel = image.convert('RGB').getpixel((rect['x'] + 35, rect['y'] + 15))
        actual = '#%02x%02x%02x' % pixel
        tokens = json.loads((home / '.local/state/project-largo/rendered/tokens.json').read_text())
        allowed = {tokens[key].lower() for key in ('surface', 'surface_container', 'surface_container_high', 'shadow')}
        if actual not in allowed:
            raise RuntimeError('QDirStat title bar is not a Largo surface: ' + repr((actual, allowed, window)))
        print('LARGO-PASS: actual QDirStat Qt%d X11 window, native GTK4 Mutter frame, title-bar pixel %s' % (major, actual))
        if has_zed:
            app.terminate()
            app.wait(timeout=10)
            wayland = [p for p in runtime.glob('wayland-*') if p.is_socket()]
            if len(wayland) != 1:
                raise RuntimeError('Cannot identify private Wayland socket for Zed')
            zed_env = dict(env, WAYLAND_DISPLAY=wayland[0].name, ZED_ALLOW_EMULATED_GPU='1')
            with log.open('a') as stream:
                zed = subprocess.Popen(['/usr/local/bin/zed', '--foreground', '--new'],
                                       env=zed_env, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
                children.append(zed)
            deadline = time.monotonic() + 60
            zed_windows = '''global.get_window_actors().map(a => a.meta_window).filter(w =>
                (w.get_wm_class() || '').toLowerCase().includes('zed'))'''
            while True:
                count = evaluate(zed_windows + '.length')
                if count:
                    break
                if zed.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError('Native Zed did not open: ' + log.read_text()[-6000:])
                time.sleep(.2)
            evaluate(zed_windows + '.forEach(w => {w.maximize(); w.activate(global.get_current_time());})')
            time.sleep(3)
            screenshot = home / '.cache/zed-largo.png'
            success, _ = bus.call_sync('org.gnome.Shell.Screenshot', '/org/gnome/Shell/Screenshot',
                                      'org.gnome.Shell.Screenshot', 'Screenshot',
                                      GLib.Variant('(bbs)', (False, False, str(screenshot))), None,
                                      Gio.DBusCallFlags.NONE, 20000, None).unpack()
            if not success:
                raise RuntimeError('Native Zed screenshot failed')
            print('LARGO-SCREENSHOT: zed ' + base64.b64encode(screenshot.read_bytes()).decode(), flush=True)
            with Image.open(screenshot) as image:
                colors = image.convert('RGB').get_flattened_data()
                matching = sum(1 for pixel in colors if '#%02x%02x%02x' % pixel in allowed)
                fraction = matching / (image.width * image.height)
            if fraction < .35:
                raise RuntimeError('Native Zed did not render Largo surfaces: fraction=' + str(fraction))
            print('LARGO-PASS: actual native Zed rendered Largo surfaces (%.1f%% of private desktop)' % (fraction * 100))
            for name, label in (('oma Bubblegum', 'zed-bubblegum'), ('oma Largo', 'zed-largo-resumed')):
                with contextlib.redirect_stdout(io.StringIO()):
                    engine.apply(name)
                if zed_module['parse'](settings.read_text()).get('buffer_font_size') != 17:
                    raise RuntimeError('Palette switch lost unrelated native Zed preferences')
                failed = {key: value for key, value in engine.selection().get('hooks', {}).items()
                          if not value.get('ok')}
                if failed:
                    raise RuntimeError('Native palette switch hooks failed: ' + json.dumps(failed))
                notices = [value for key, value in engine.selection().get('hooks', {}).items()
                           if key.startswith('integration:zed:')]
                if not notices or not all(value.get('state') == 'Restart required' for value in notices):
                    raise RuntimeError('Running native Zed update did not report Restart required')
                os.killpg(zed.pid, signal.SIGTERM)
                zed.wait(timeout=10)
                deadline = time.monotonic() + 10
                while evaluate(zed_windows + '.length'):
                    if time.monotonic() > deadline:
                        raise RuntimeError('Disposable Zed window did not close')
                    time.sleep(.1)
                with log.open('a') as stream:
                    zed = subprocess.Popen(['/usr/local/bin/zed', '--foreground', '--new'],
                                           env=zed_env, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
                    children.append(zed)
                deadline = time.monotonic() + 30
                while not evaluate(zed_windows + '.length'):
                    if zed.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError('Disposable native Zed did not reopen')
                    time.sleep(.2)
                evaluate(zed_windows + '.forEach(w => {w.maximize(); w.activate(global.get_current_time());})')
                screenshot = home / '.cache' / (label + '.png')
                tokens = json.loads((home / '.local/state/project-largo/rendered/tokens.json').read_text())
                allowed = {tokens[key].lower() for key in ('surface', 'surface_container', 'surface_container_high', 'shadow')}
                deadline = time.monotonic() + 20
                while True:
                    time.sleep(1)
                    screenshot.unlink(missing_ok=True)
                    success, _ = bus.call_sync('org.gnome.Shell.Screenshot', '/org/gnome/Shell/Screenshot',
                                              'org.gnome.Shell.Screenshot', 'Screenshot',
                                              GLib.Variant('(bbs)', (False, False, str(screenshot))), None,
                                              Gio.DBusCallFlags.NONE, 20000, None).unpack()
                    if not success:
                        raise RuntimeError('Live Zed screenshot failed')
                    with Image.open(screenshot) as image:
                        matching = sum(1 for pixel in image.convert('RGB').get_flattened_data()
                                       if '#%02x%02x%02x' % pixel in allowed)
                        fraction = matching / (image.width * image.height)
                    if fraction >= .35 or time.monotonic() > deadline or zed.poll() is not None:
                        break
                print('LARGO-SCREENSHOT: ' + label + ' ' + base64.b64encode(screenshot.read_bytes()).decode(), flush=True)
                if fraction < .35 or zed.poll() is not None:
                    print('Native settings selection:', zed_module['parse'](settings.read_text()).get('theme'), flush=True)
                    print('Native family backgrounds:', [t['style'].get('background') for t in json.loads(
                        (settings.parent / 'themes/project-largo.json').read_text())['themes']], flush=True)
                    application_log = home / '.local/share/zed/logs/Zed.log'
                    if application_log.is_file():
                        print(application_log.read_text()[-8000:], file=sys.stderr)
                    raise RuntimeError('Reopened native Zed did not follow ' + name + ': ' + str(fraction))
                status = integrations.execute(integrations.Context(home), 'status', app='zed', palette=name)
                if status['results'][0]['state'] != 'Ready':
                    raise RuntimeError('Fresh native Zed process did not establish readiness: ' + json.dumps(status))
                print('LARGO-PASS: native Zed restart notice and verified reopen to %s (%.1f%% palette surfaces)' % (name, fraction * 100))
        if os.environ.get('PICKER_LIVE') == '1':
            wayland = [p for p in runtime.glob('wayland-*') if p.is_socket()]
            if len(wayland) != 1:
                raise RuntimeError('Cannot identify private Wayland socket for Largo')
            picker_env = dict(env, WAYLAND_DISPLAY=wayland[0].name, GDK_BACKEND='wayland', GSK_RENDERER='cairo')
            subprocess.run(['/usr/bin/python3', '-B', '/checks/check-picker-live.py', '--installed', '--native'],
                           env=picker_env, check=True, timeout=180)
    except Exception:
        if log.exists():
            print(log.read_text()[-8000:], file=sys.stderr)
        raise
    finally:
        for child in reversed(children):
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait()


if __name__ == '__main__':
    main()
