"""Selection-driven preview pane; only the samples use the selected colours."""
import hashlib
import json
from pathlib import Path
import tempfile
import threading

from gi.repository import Gdk, GLib, Gtk
import preview


class PreviewPane(Gtk.Box):
    def __init__(self, engine):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10,
                         margin_start=12, margin_end=18, margin_bottom=18, hexpand=True)
        self.engine = engine
        self.storage = tempfile.TemporaryDirectory(prefix='largo-preview-')
        self.cache = {}
        self.job = None
        self.generation = 0
        self.pending = 0
        self.closed = False
        self.name = None
        self.title = Gtk.Label(label='Theme preview', xalign=0, css_classes=['title-3'])
        self.append(self.title)
        self.append(Gtk.Label(label='Preview only · your desktop changes when you Apply', wrap=True,
                              xalign=0, css_classes=['dim-label']))
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        switcher = Gtk.StackSwitcher(stack=self.stack, halign=Gtk.Align.CENTER)
        tools = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        tools.append(switcher)
        self.enlarge_button = Gtk.Button(icon_name='view-fullscreen-symbolic', tooltip_text='Enlarge selected toolkit preview', sensitive=False)
        self.enlarge_button.connect('clicked', lambda _: self.enlarge())
        tools.append(self.enlarge_button)
        self.append(tools)
        self.stack.connect('notify::visible-child-name', lambda *_: self.update_enlarge())
        self.wallpaper = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, can_shrink=True)
        overlay = Gtk.Overlay(child=self.wallpaper, height_request=300, vexpand=True,
                              css_classes=['card'])
        self.overlay = overlay
        overlay.set_overflow(Gtk.Overflow.HIDDEN)
        overlay.add_overlay(self.stack)
        self.pictures, self.errors = {}, {}
        for key, label in (('gtk', 'GTK4 / libadwaita'), ('qt', 'Qt6 Widgets')):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8,
                          margin_start=20, margin_end=20, margin_top=24, margin_bottom=24,
                          valign=Gtk.Align.CENTER)
            picture = Gtk.Picture(can_shrink=True, content_fit=Gtk.ContentFit.CONTAIN)
            error = Gtk.Label(wrap=True, selectable=True, visible=False)
            box.append(picture)
            box.append(error)
            self.pictures[key], self.errors[key] = picture, error
            self.stack.add_titled(box, key, label)
        self.append(overlay)
        footer = Gtk.Box(spacing=8)
        self.spinner = Gtk.Spinner()
        footer.append(self.spinner)
        self.status = Gtk.Label(label='Select a theme to preview.', xalign=0, wrap=True, hexpand=True)
        footer.append(self.status)
        self.retry = Gtk.Button(label='Retry', visible=False)
        self.retry.connect('clicked', lambda _: self.select(self.name, force=True))
        footer.append(self.retry)
        self.append(footer)
        self.note = Gtk.Label(label='Native-rendered visual samples. Individual apps may use custom styling.\n'
                              'Qt uses Largo’s Fusion palette; Vanilla Qt is neutral Fusion, not Adwaita.',
                              xalign=0, wrap=True, css_classes=['dim-label'])
        self.append(self.note)
        self.connect('notify::scale-factor', lambda *_: self.select(self.name) if self.name else None)

    def select(self, name, force=False):
        if self.closed or not name:
            return
        self.name = name
        self.generation += 1
        generation = self.generation
        if self.pending:
            GLib.source_remove(self.pending)
            self.pending = 0
        if self.job:
            self.job.cancel()
            self.job = None
        self.title.set_label('Preview · ' + name.removeprefix('oma '))
        self.wallpaper.set_paintable(None)
        for key in self.pictures:
            self.pictures[key].set_paintable(None)
            self.errors[key].set_visible(False)
        self.retry.set_visible(False)
        self.enlarge_button.set_sensitive(False)
        self.status.set_label('Rendering selected theme…')
        self.spinner.set_visible(True)
        self.spinner.start()
        try:
            data = preview.draft(self.engine, name)
            data['scale'] = min(3, max(1, self.get_scale_factor()))
            if data.get('wallpaper'):
                self.wallpaper.set_filename(data['wallpaper'])
            identity = dict(data)
            if data.get('wallpaper'):
                stat = Path(data['wallpaper']).stat()
                identity['wallpaper_stamp'] = [stat.st_mtime_ns, stat.st_size]
            key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
        except (ValueError, OSError, KeyError) as error:
            self.finish(generation, None, str(error))
            return
        if key in self.cache and not force:
            self.finish(generation, self.cache[key], None)
            return
        def launch():
            self.pending = 0
            directory = Path(self.storage.name) / str(generation)
            job = preview.Job(data, self.engine.NOCTALIA / 'templates', directory)
            self.job = job
            def work():
                try:
                    result = job.run()
                    if result is not None:
                        images = {k: Gdk.Texture.new_from_filename(str(directory / result[k]))
                                  for k in ('gtk', 'qt') if k in result}
                        value = dict(result=result, images=images)
                        GLib.idle_add(self.deliver, generation, key, value)
                except (OSError, ValueError, GLib.Error) as error:
                    GLib.idle_add(self.finish, generation, None, str(error))
                finally:
                    # Images are loaded; no rendered profiles or files are retained.
                    import shutil
                    shutil.rmtree(directory, ignore_errors=True)
            threading.Thread(target=work, daemon=True).start()
            return False
        self.pending = GLib.timeout_add(180, launch)

    def deliver(self, generation, key, value):
        if self.closed or generation != self.generation:
            return False
        if len(self.cache) >= 8:
            self.cache.pop(next(iter(self.cache)))
        # Failures are retryable and are not cached as successful previews.
        if len(value['images']) == 2:
            self.cache[key] = value
        return self.finish(generation, value, None)

    def finish(self, generation, value, error):
        if self.closed or generation != self.generation:
            return False
        self.spinner.stop()
        self.spinner.set_visible(False)
        self.job = None
        missing = []
        for key, picture in self.pictures.items():
            image = value['images'].get(key) if value else None
            picture.set_paintable(image)
            picture.set_visible(image is not None)
            message = error or (value['result'].get(key + '_error') if value else '')
            self.errors[key].set_label(message or '')
            self.errors[key].set_visible(image is None)
            if image is None:
                missing.append(key.upper())
        self.retry.set_visible(bool(missing))
        self.status.set_label(('Preview unavailable: ' + ', '.join(missing) + '. Retry or check app-theme components.')
                              if missing else 'Preview ready · no desktop settings changed')
        self.update_enlarge()
        return False

    def update_enlarge(self):
        key = self.stack.get_visible_child_name()
        if key in self.pictures:
            self.enlarge_button.set_sensitive(self.pictures[key].get_paintable() is not None)

    def enlarge(self):
        from gi.repository import Adw
        key = self.stack.get_visible_child_name()
        image = self.pictures[key].get_paintable()
        if image is None:
            return
        dialog = Adw.Window(transient_for=self.get_root(), modal=True,
                            title=self.title.get_label() + ' · ' + key.upper(),
                            default_width=820, default_height=660)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.append(Adw.HeaderBar())
        picture = Gtk.Picture(paintable=image, can_shrink=True, content_fit=Gtk.ContentFit.CONTAIN,
                              margin_start=24, margin_end=24, margin_top=24, margin_bottom=24,
                              vexpand=True, hexpand=True)
        root.append(picture)
        root.append(Gtk.Label(label='Native visual sample · preview only', margin_bottom=18))
        dialog.set_content(root)
        dialog.present()

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self.pending:
            GLib.source_remove(self.pending)
            self.pending = 0
        if self.job:
            self.job.cancel()
        self.cache.clear()
        self.storage.cleanup()
