#!/usr/bin/python3
"""Open the working-tree preview without installing Largo or applying a theme."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Adw, Gio, Gtk
import engine
from preview_ui import PreviewPane


def activate(app):
    engine.NOCTALIA = ROOT / 'assets/noctalia'
    window = Adw.ApplicationWindow(application=app, title='Project Largo · Preview development',
                                   default_width=760, default_height=720)
    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    root.append(Adw.HeaderBar())
    names = list(engine.presets())
    selector = Gtk.DropDown.new_from_strings([name.removeprefix('oma ') for name in names])
    selector.set_margin_start(18)
    selector.set_margin_end(18)
    root.append(selector)
    pane = PreviewPane(engine)
    root.append(Gtk.ScrolledWindow(child=pane, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
    selector.connect('notify::selected', lambda *_: pane.select(names[selector.get_selected()]))
    window.connect('destroy', lambda *_: pane.close())
    window.connect('close-request', lambda *_: (pane.close(), False)[1])
    window.set_content(root)
    window.present()
    selector.set_selected(names.index('oma Largo'))
    pane.select(names[selector.get_selected()])


app = Adw.Application(application_id='io.github.buff.LargoPreviewDevelopment', flags=Gio.ApplicationFlags.NON_UNIQUE)
app.connect('activate', activate)
app.run(sys.argv)
