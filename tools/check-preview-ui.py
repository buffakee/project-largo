#!/usr/bin/python3
"""Native picker preview, stale-selection, resize and read-only checks on Broadway."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def worker(output):
    sys.path.insert(0, str(Path.home() / '.config/oma-theme'))
    import picker
    from gi.repository import Gio, GLib, Gtk
    def files():
        return {str(p.relative_to(Path.home())): hashlib.sha256(p.read_bytes()).hexdigest()
                for base in (Path.home() / '.config', Path.home() / '.local/state')
                for p in base.rglob('*') if p.is_file()}
    before = files()
    app = picker.PalettePicker()
    app.set_flags(Gio.ApplicationFlags.NON_UNIQUE)
    app.register(None)
    app.activate()
    pane = app.preview
    def pump(predicate, seconds=30):
        deadline = time.monotonic() + seconds
        while not predicate() and time.monotonic() < deadline:
            GLib.MainContext.default().iteration(False)
            time.sleep(.01)
        assert predicate(), pane.status.get_label()
    def ready():
        return not pane.pending and pane.job is None and not pane.spinner.get_spinning()
    def select(name):
        row = app.list.get_first_child()
        while row:
            if row.palette == name:
                app.list.select_row(row)
                return
            row = row.get_next_sibling()
        raise AssertionError(name)
    pump(ready)
    assert not pane.retry.get_visible(), pane.status.get_label()
    select('oma Bubblegum')
    select('oma Nord')
    select('oma Largo')
    pump(ready)
    assert pane.name == 'oma Largo'
    assert all(p.get_paintable() is not None for p in pane.pictures.values())
    assert files() == before, 'Preview changed installed configuration/state'
    assert app.selection_label.get_label().startswith('Selected: Largo')
    def capture(name, width, height):
        app.window.set_default_size(width, height)
        deadline = time.monotonic() + .3
        while time.monotonic() < deadline:
            GLib.MainContext.default().iteration(False)
            time.sleep(.01)
        app.window.allocate(width, height, -1, None)
        # The breakpoint invalidates child layout during allocation. A private
        # Broadway display has no browser frame clock to perform the next pass.
        deadline = time.monotonic() + .3
        while time.monotonic() < deadline:
            GLib.MainContext.default().iteration(False)
            app.window.allocate(width, height, -1, None)
            time.sleep(.01)
        if width < 1000:
            assert pane.note.get_visible() is False, 'Compact breakpoint did not activate'
            assert pane.get_parent().get_parent().get_parent().get_orientation() == Gtk.Orientation.VERTICAL
        snapshot = Gtk.Snapshot()
        snapshot.render_background(app.window.get_style_context(), 0, 0, width, height)
        app.window.snapshot_child(app.window.get_first_child(), snapshot)
        texture = app.window.get_renderer().render_texture(snapshot.to_node(), None)
        texture.save_to_png(str(output / (name + '.png')))
    capture('picker-gtk-wide', 1180, 800)
    pane.stack.set_visible_child_name('qt')
    capture('picker-qt-wide', 1180, 800)
    pane.enlarge_button.emit('clicked')
    enlarged = [window for window in Gtk.Window.list_toplevels() if window.get_transient_for() is app.window]
    assert len(enlarged) == 1 and enlarged[0].get_modal()
    enlarged[0].close()
    capture('picker-compact', 700, 800)
    select('oma Bubblegum')
    pump(ready)
    capture('picker-bubblegum-compact', 700, 800)
    # Missing helper/errors keep Apply independent and Retry available.
    pane.finish(pane.generation, None, 'Synthetic unavailable component')
    assert pane.retry.get_visible() and app.button.get_sensitive()
    pane.retry.emit('clicked')
    pump(ready)
    assert not pane.retry.get_visible()
    assert files() == before
    select('oma Nord')
    app.window.close()
    pump(lambda: pane.closed)
    print('PASS: real picker native previews, latest selection, compact layout, retry, close; config/state unchanged')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--worker', action='store_true')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    args.output = args.output.resolve()
    if args.worker:
        return worker(args.output)
    with tempfile.TemporaryDirectory(prefix='largo-preview-ui-') as directory:
        root = Path(directory)
        home, runtime = root / 'home', root / 'runtime'
        home.mkdir()
        runtime.mkdir(mode=0o700)
        env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / '.config'),
                   XDG_DATA_HOME=str(home / '.local/share'), XDG_STATE_HOME=str(home / '.local/state'),
                   XDG_CACHE_HOME=str(home / '.cache'), XDG_RUNTIME_DIR=str(runtime),
                   GSETTINGS_BACKEND='memory', GTK_A11Y='none', GDK_BACKEND='broadway',
                   BROADWAY_DISPLAY=':0', GSK_RENDERER='cairo', DBUS_SESSION_BUS_ADDRESS='unix:path=/nonexistent',
                   PYTHONDONTWRITEBYTECODE='1')
        subprocess.run(['/usr/bin/python3', '-B', str(ROOT / 'install.py')], env=env,
                       check=True, capture_output=True, text=True)
        with subprocess.Popen(['/usr/bin/gtk4-broadwayd', '--unixsocket=' + str(root / 'http.socket'), ':0'],
                              env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) as server:
            try:
                for _ in range(200):
                    if list(runtime.glob('broadway*.socket')):
                        break
                    if server.poll() is not None:
                        raise RuntimeError(server.stderr.read().decode())
                    time.sleep(.01)
                subprocess.run(['/usr/bin/python3', '-B', __file__, '--worker', '--output', str(args.output)],
                               env=env, check=True, timeout=100)
            finally:
                server.terminate()
                server.wait(timeout=5)


if __name__ == '__main__':
    main()
