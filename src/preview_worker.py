#!/usr/bin/python3
"""Disposable native widget renderer. Never launched against the user's display."""
import json
from pathlib import Path
import os
import subprocess
import sys
import time


def gtk(directory):
    import gi
    gi.require_version('Gtk', '4.0')
    gi.require_version('Adw', '1')
    from gi.repository import Adw, Gdk, GLib, Gtk
    from picker_appearance import stock_colors
    from gi.repository import Gio
    Adw.init()
    mode = json.loads((directory / 'request.json').read_text())['mode']
    Adw.StyleManager.get_default().set_color_scheme(
        Adw.ColorScheme.FORCE_DARK if mode == 'dark' else Adw.ColorScheme.FORCE_LIGHT)
    provider = Gtk.CssProvider()
    provider.set_property('prefers-color-scheme', Gtk.InterfaceColorScheme.DARK if mode == 'dark' else Gtk.InterfaceColorScheme.LIGHT)
    native = stock_colors(Gio.resources_lookup_data('/org/gnome/Adwaita/styles/gtk.css', 0).get_data().decode())
    errors = []
    provider.connect('parsing-error', lambda p, section, error: errors.append(str(error)))
    provider.load_from_string(native + '\n' + (directory / 'gtk.css').read_text())
    if errors:
        raise ValueError('Preview CSS: ' + errors[0])
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    window = Adw.Window(default_width=520, default_height=370)
    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
    header.set_title_widget(Gtk.Label(label='GTK · Files and preferences', css_classes=['title']))
    root.append(header)
    body = Gtk.Box(spacing=18, margin_start=18, margin_end=18, margin_top=18, margin_bottom=18)
    sidebar = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE, css_classes=['navigation-sidebar'], width_request=130)
    for text in ('Home', 'Documents', 'Pictures'):
        sidebar.append(Gtk.Label(label=text, xalign=0, margin_top=10, margin_bottom=10, margin_start=10, margin_end=10))
    sidebar.select_row(sidebar.get_row_at_index(1))
    body.append(sidebar)
    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, hexpand=True)
    content.append(Gtk.Label(label='Make yourself at home', xalign=0, css_classes=['title-3']))
    entry = Gtk.Entry(text='A little colour goes a long way')
    content.append(entry)
    content.append(Gtk.CheckButton(label='Keep everything coordinated', active=True))
    disabled = Gtk.CheckButton(label='Unavailable option', sensitive=False)
    content.append(disabled)
    scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
    scale.set_value(65)
    scale.set_draw_value(False)
    content.append(scale)
    progress = Gtk.ProgressBar(fraction=.65)
    content.append(progress)
    buttons = Gtk.Box(spacing=8)
    buttons.append(Gtk.Button(label='Cancel'))
    buttons.append(Gtk.Button(label='Save changes', css_classes=['suggested-action']))
    content.append(buttons)
    body.append(content)
    root.append(body)
    window.set_content(root)
    window.present()
    entry.grab_focus()
    deadline = time.monotonic() + .3
    while time.monotonic() < deadline:
        GLib.MainContext.default().iteration(False)
        time.sleep(.005)
    window.allocate(520, 370, -1, None)
    snapshot = Gtk.Snapshot()
    scale = json.loads((directory / 'request.json').read_text()).get('scale', 1)
    snapshot.scale(scale, scale)
    snapshot.render_background(window.get_style_context(), 0, 0, 520, 370)
    window.snapshot_child(window.get_first_child(), snapshot)
    node = snapshot.to_node()
    texture = window.get_renderer().render_texture(node, None)
    if not texture.save_to_png(str(directory / 'gtk.png')):
        raise ValueError('GTK could not save its preview')
    window.destroy()


def qt(directory):
    os.environ['QT_SCALE_FACTOR'] = str(json.loads((directory / 'request.json').read_text()).get('scale', 1))
    try:
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QColor, QPalette
        from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                                    QLabel, QListWidget, QLineEdit, QCheckBox,
                                    QSlider, QProgressBar, QPushButton, QGroupBox)
    except ImportError as error:
        raise ValueError('Qt preview needs python3-pyqt6-base. Use Set up app themes to install preview components.') from error
    import qt_support
    app = QApplication([])
    app.setStyle('Fusion')
    palette = QPalette()
    groups = qt_support.parse((directory / 'qt.conf').read_text())['ColorScheme']
    for name, group in (('active', QPalette.ColorGroup.Active), ('inactive', QPalette.ColorGroup.Inactive),
                        ('disabled', QPalette.ColorGroup.Disabled)):
        for index, color in enumerate(groups[name + '_colors'].split(', ')):
            palette.setColor(group, QPalette.ColorRole(index), QColor(color))
    app.setPalette(palette)
    window = QWidget()
    window.resize(520, 370)
    root = QVBoxLayout(window)
    title = QLabel('Qt · Files and preferences')
    title.setAlignment(Qt.AlignmentFlag.AlignCenter)
    root.addWidget(title)
    body = QHBoxLayout()
    sidebar = QListWidget()
    sidebar.addItems(['Home', 'Documents', 'Pictures'])
    sidebar.setCurrentRow(1)
    sidebar.setFixedWidth(135)
    body.addWidget(sidebar)
    group = QGroupBox('Make yourself at home')
    content = QVBoxLayout(group)
    entry = QLineEdit('A little colour goes a long way')
    content.addWidget(entry)
    check = QCheckBox('Keep everything coordinated')
    check.setChecked(True)
    content.addWidget(check)
    disabled = QCheckBox('Unavailable option')
    disabled.setEnabled(False)
    content.addWidget(disabled)
    slider = QSlider(Qt.Orientation.Horizontal)
    slider.setValue(65)
    content.addWidget(slider)
    progress = QProgressBar()
    progress.setValue(65)
    content.addWidget(progress)
    buttons = QHBoxLayout()
    buttons.addWidget(QPushButton('Cancel'))
    save = QPushButton('Save changes')
    save.setDefault(True)
    buttons.addWidget(save)
    content.addLayout(buttons)
    body.addWidget(group)
    root.addLayout(body)
    window.show()
    entry.setFocus()
    app.processEvents()
    if not window.grab().save(str(directory / 'qt.png')):
        raise ValueError('Qt could not save its preview')
    window.close()


def main():
    directory = Path(sys.argv[1])
    if len(sys.argv) == 3 and sys.argv[2] in ('gtk', 'qt'):
        (gtk if sys.argv[2] == 'gtk' else qt)(directory)
        return
    from preview import prepare
    prepare(json.loads((directory / 'draft.json').read_text()), Path(sys.argv[2]), directory)
    result = {}
    # GTK needs a display connection, but no user compositor or visible window.
    # Broadway's HTTP side uses a private Unix socket, not a network listener.
    server = None
    try:
        server = subprocess.Popen(['/usr/bin/gtk4-broadwayd', '--unixsocket=' + str(directory / 'http.socket'), ':0'],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        socket = Path(os.environ['XDG_RUNTIME_DIR']) / 'broadway1.socket'
        for _ in range(100):
            if socket.exists() or server.poll() is not None:
                break
            time.sleep(.02)
        env = dict(os.environ, GDK_BACKEND='broadway', BROADWAY_DISPLAY=':0')
        outcome = subprocess.run(['/usr/bin/python3', '-B', __file__, str(directory), 'gtk'], env=env,
                                 capture_output=True, text=True, timeout=15)
        if outcome.returncode:
            raise ValueError(outcome.stderr.strip()[-1200:])
        result['gtk'] = 'gtk.png'
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        result['gtk_error'] = str(error)
    finally:
        if server is not None:
            server.terminate()
            try:
                server.communicate(timeout=3)
            except subprocess.TimeoutExpired:
                server.kill()
                server.communicate()
    try:
        outcome = subprocess.run(['/usr/bin/python3', '-B', __file__, str(directory), 'qt'],
                                 capture_output=True, text=True, timeout=15)
        if outcome.returncode:
            raise ValueError(outcome.stderr.strip()[-1200:])
        result['qt'] = 'qt.png'
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        result['qt_error'] = str(error)
    (directory / 'result.json').write_text(json.dumps(result))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
