#!/usr/bin/python3
"""Persistent Largo window/pixel checks on private GTK Broadway, no host display."""
import argparse
import base64
import contextlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def worker(args):
    sys.path.insert(0, '/usr/share/project-largo/src' if args.installed else str(Path.home() / '.config/oma-theme'))
    import gi
    gi.require_version('Gtk', '4.0')
    gi.require_version('Gsk', '4.0')
    from gi.repository import Gio, GLib, Gtk, Gsk
    from PIL import Image
    from unittest.mock import patch
    import picker
    import engine
    if not args.installed:
        # The standalone widget check must not signal ordinary host apps. The
        # installed/container path exercises the real helpers in its PID namespace.
        engine.refresh_apps = lambda *a, **kw: {}
        engine.refresh_integrations = lambda *a, **kw: {}
        original_loader = engine.load_module
        def isolated_loader(name, path):
            module = original_loader(name, path)
            if Path(path).name == 'vanilla.py':
                module.hook = lambda *a, **kw: dict(ok=True, detail='Isolated widget test')
            return module
        engine.load_module = isolated_loader
    with contextlib.redirect_stdout(io.StringIO()):
        engine.apply('oma Largo')
    app = picker.PalettePicker()
    app.set_flags(Gio.ApplicationFlags.NON_UNIQUE)
    app.register(None)
    app.activate()
    identity = app.window

    def pump(seconds=.5):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            GLib.MainContext.default().iteration(False)
            time.sleep(.01)

    # Create a second Largo window before switching, to check the display-scoped
    # provider updates both existing windows rather than only the main picker.
    dialog = picker.Adw.Window(application=app, title='Synthetic app-theme window', default_width=420, default_height=230)
    dialog.set_content(Gtk.Label(label='Existing dialog — palette probe'))
    dialog.present()
    native = re.findall(r'@define-color window_bg_color\s+(#[0-9a-fA-F]{6});', app.appearance.native)
    if len(native) != 2:
        raise RuntimeError('Native stock light/dark background definitions changed; review the pixel check')

    def capture(widget, label, expected):
        pump()
        path = args.output / (label + '.png')
        if args.native:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            title = json.dumps(widget.get_title())
            width, height = widget.get_default_size()
            x, y = (740, 80) if widget is dialog else (20, 40)
            script = """Main.overview.hide(); global.get_window_actors().map(a=>a.meta_window)
                .filter(w=>w.get_title()===TITLE).map(w=>{
                  w.unmaximize(); w.move_resize_frame(false,X,Y,WIDTH,HEIGHT);
                  w.activate(global.get_current_time());
                  const r=w.get_frame_rect(); return {x:r.x,y:r.y,width:r.width,height:r.height};})"""
            script = script.replace('TITLE', title).replace('WIDTH', str(width)).replace('HEIGHT', str(height)).replace('X', str(x)).replace('Y', str(y))
            ok, value = bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.gnome.Shell', 'Eval',
                                     GLib.Variant('(s)', (script,)), None, Gio.DBusCallFlags.NONE, 10000, None).unpack()
            if not ok or not json.loads(value):
                raise RuntimeError('Private GNOME could not identify the persistent picker')
            pump(.3)
            geometry = "global.get_window_actors().map(a=>a.meta_window).filter(w=>w.get_title()===" + title + ").map(w=>{const r=w.get_frame_rect();return {x:r.x,y:r.y,width:r.width,height:r.height};})"
            ok, value = bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.gnome.Shell', 'Eval',
                                     GLib.Variant('(s)', (geometry,)), None, Gio.DBusCallFlags.NONE, 10000, None).unpack()
            rect = json.loads(value)[0]
            path.unlink(missing_ok=True)
            success, _ = bus.call_sync('org.gnome.Shell.Screenshot', '/org/gnome/Shell/Screenshot',
                                      'org.gnome.Shell.Screenshot', 'ScreenshotArea',
                                      GLib.Variant('(iiiibs)', (rect['x'], rect['y'], rect['width'], rect['height'], False, str(path))),
                                      None, Gio.DBusCallFlags.NONE, 20000, None).unpack()
            if not success:
                raise RuntimeError('Private GNOME picker capture failed')
        else:
            width, height = widget.get_width(), widget.get_height()
            if not width or not height:
                width, height = widget.get_default_size()
            widget.allocate(width, height, -1, None)
            snapshot = Gtk.Snapshot()
            # Broadway without a browser has no presentation frame clock. Render
            # the existing, allocated widget tree through GTK's own snapshot API.
            snapshot.render_background(widget.get_style_context(), 0, 0, width, height)
            widget.snapshot_child(widget.get_first_child(), snapshot)
            node = snapshot.to_node()
            texture = widget.get_renderer().render_texture(node, None)
            texture.save_to_png(str(path))
        with Image.open(path) as image:
            pixels = list(image.convert('RGB').get_flattened_data())
            if len(set(pixels)) < 20:
                raise RuntimeError('Picker widget tree did not render: ' + label)
            matches = sum(1 for pixel in pixels if '#%02x%02x%02x' % pixel in expected)
            fraction = matches / (image.width * image.height)
        if fraction < .08:
            raise RuntimeError('Largo pixels did not update for ' + label + ': ' + str(fraction))
        print('LARGO-PASS: persistent picker pixels ' + label + ' (%.1f%% matched surfaces)' % (fraction * 100), flush=True)
        if args.installed:
            print('LARGO-SCREENSHOT: ' + label + ' ' + base64.b64encode(path.read_bytes()).decode(), flush=True)
        else:
            print('Screenshot:', path, flush=True)

    for name, label in (('oma Largo', 'picker-largo'), ('oma Bubblegum', 'picker-bubblegum'),
                        ('Vanilla Gnome', 'picker-vanilla-light'), ('Vanilla Gnome Dark', 'picker-vanilla-dark'),
                        ('oma Everforest', 'picker-everforest')):
        with contextlib.redirect_stdout(io.StringIO()):
            engine.apply(name)
        pump()  # let the existing app's state-file monitor reload its provider
        if app.window is not identity:
            raise RuntimeError('Picker was reopened rather than updating live')
        if name.startswith('oma '):
            tokens = json.loads((engine.HOME / '.local/state/project-largo/rendered/tokens.json').read_text())
            expected = {tokens[k].lower() for k in ('surface', 'surface_container', 'surface_container_high', 'shadow')}
        else:
            expected = {native[1 if name.endswith('Dark') else 0].lower()}
        capture(app.window, label, expected)
        # Named-colour lookup and actual pixels in another existing window.
        found, color = dialog.get_style_context().lookup_color('window_bg_color')
        if not found or '#%02x%02x%02x' % tuple(round(v * 255) for v in (color.red, color.green, color.blue)) not in expected:
            raise RuntimeError('Existing dialog did not receive the new appearance')
        if args.native:
            capture(dialog, label + '-dialog', expected)
    fixture = dict(palette='oma Everforest', failed=False, results=[
        dict(app='ptyxis', target='ptyxis:native:fixture', state='Ready', detail='Palette and settings verified'),
        dict(app='qt6', target='qt6:native:fixture', state='Setup needed', detail='Fixture: install required support')])
    check = contextlib.nullcontext() if args.native else patch.object(picker.subprocess, 'run',
        return_value=subprocess.CompletedProcess([], 2, json.dumps(fixture), ''))
    with check:
        app.integrations('status')
        deadline = time.monotonic() + 30
        while app.integration_busy:
            if time.monotonic() > deadline:
                raise RuntimeError('App-theme status dialog did not finish')
            pump(.1)
    capture(app.integration_window, 'picker-app-themes', expected)
    app.integration_window.close()
    if not args.native:
        popover = app.setup.get_ancestor(Gtk.Popover)
        popover.popup()
        capture(app.window, 'picker-menu-attention', expected)
        popover.popdown()
    if args.native:
        app.open_login_screen()
        deadline = time.monotonic() + 30
        while app.integration_busy:
            if time.monotonic() > deadline:
                raise RuntimeError('Optional login-screen status did not finish')
            pump(.1)
        capture(app.login_window, 'picker-login-screen', expected)
        app.login_window.close()
    with patch.object(engine, 'appearance', side_effect=ValueError('synthetic core publication failure')):
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                engine.apply('oma Bubblegum')
            except ValueError:
                pass
            else:
                raise RuntimeError('Injected failure was not observed')
    pump()
    capture(app.window, 'picker-restored', expected)
    dialog.destroy()
    app.window.destroy()
    print('LARGO-PASS: same picker/dialog across custom, light/dark, Vanilla and restored failure; no toolkit live-CSS patch required')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--installed', action='store_true')
    parser.add_argument('--worker', action='store_true')
    parser.add_argument('--native', action='store_true', help='Use the already isolated test GNOME session instead of Broadway')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.native:
        if not args.installed or Path.home() != Path('/home/largo-fresh') or not os.environ.get('WAYLAND_DISPLAY'):
            raise SystemExit('--native requires the private container GNOME session')
        args.output = args.output or Path.home() / '.cache/picker-native-captures'
    if args.worker or args.native:
        args.output.mkdir(parents=True, exist_ok=True)
        return worker(args)
    with tempfile.TemporaryDirectory(prefix='largo-picker-live-') as directory:
        root = Path(directory)
        home = Path.home() if args.installed else root / 'home'
        if args.installed and home != Path('/home/largo-fresh'):
            raise SystemExit('--installed is restricted to the disposable container account')
        home.mkdir(exist_ok=True)
        runtime = root / 'runtime'
        runtime.mkdir(mode=0o700)
        output = (args.output or root / 'screenshots').resolve()
        env = dict(os.environ, HOME=str(home), GSETTINGS_BACKEND='memory', GTK_A11Y='none',
                   XDG_CONFIG_HOME=str(home / '.config'), XDG_DATA_HOME=str(home / '.local/share'),
                   XDG_STATE_HOME=str(home / '.local/state'), XDG_CACHE_HOME=str(home / '.cache'),
                   XDG_RUNTIME_DIR=str(runtime), GDK_BACKEND='broadway', BROADWAY_DISPLAY=':9', GSK_RENDERER='cairo',
                   DBUS_SESSION_BUS_ADDRESS='unix:path=/nonexistent')
        if not args.installed:
            subprocess.run([sys.executable, '-B', str(ROOT / 'install.py')], env=env,
                           check=True, capture_output=True, text=True)
            # A private settings-only Shell schema keeps the standalone check
            # usable on a host with only a user-installed extension. Broadway
            # has no compositor; installed/container checks use the real schema.
            schemas = home / '.local/share/gnome-shell/extensions/user-theme@gnome-shell-extensions.gcampax.github.com/schemas'
            schemas.mkdir(parents=True)
            (schemas / 'org.gnome.shell.extensions.user-theme.gschema.xml').write_text(
                '<schemalist><schema id="org.gnome.shell.extensions.user-theme" path="/org/gnome/shell/extensions/user-theme/">'
                '<key name="name" type="s"><default>\'\'</default></key></schema></schemalist>')
            subprocess.run(['/usr/bin/glib-compile-schemas', str(schemas)], check=True)
        with subprocess.Popen(['/usr/bin/gtk4-broadwayd', '--address=127.0.0.1', '--port=0', ':9'],
                              env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) as server:
            try:
                deadline = time.monotonic() + 15
                while not list(runtime.glob('broadway*.socket')):
                    if server.poll() is not None or time.monotonic() > deadline:
                        detail = server.stderr.read().decode() if server.poll() is not None else repr(list(runtime.iterdir()))
                        raise RuntimeError('Private GTK display did not start: ' + detail)
                    time.sleep(.02)
                sockets = list(runtime.glob('broadway*.socket'))
                # GTK names the Unix socket with display-index + 1.
                env['BROADWAY_DISPLAY'] = ':' + str(int(re.fullmatch(r'broadway(\d+)\.socket', sockets[0].name)[1]) - 1)
                command = [sys.executable, '-B', str(Path(__file__).resolve()), '--worker', '--output', str(output)]
                if args.installed:
                    command.append('--installed')
                subprocess.run(command, env=env, check=True, timeout=180)
            finally:
                server.terminate()
                server.wait(timeout=10)


if __name__ == '__main__':
    main()
