"""Read-only preview inputs and cancellable, private native renderer jobs.

Drafts are plain data, independent of preset names and the desktop apply engine.
All generated inputs, GTK settings and images live in a disposable directory.
"""
import json
import os
from pathlib import Path
import signal
import subprocess
import threading
from urllib.parse import unquote, urlparse

from renderer import NoctaliaRenderer, gtk_css
import qt_support


def draft(engine, name):
    """Resolve an existing preset without applying it or saving wallpaper memory."""
    presets = engine.presets()
    if name not in presets:
        raise ValueError('Unknown preview preset: ' + name)
    definition = json.loads(presets[name].read_text()) if presets[name] else None
    mode = definition.get('_mode', 'dark') if definition else ('dark' if name.endswith(' Dark') else 'light')
    wallpaper = None
    memory = engine.STATE / 'wallpapers.json'
    if memory.is_file():
        entry = json.loads(memory.read_text()).get('themes', {}).get(name, {})
        uri = entry.get('picture-uri-dark' if mode == 'dark' else 'picture-uri', '')
        parsed = urlparse(uri)
        if parsed.scheme == 'file' and parsed.netloc in ('', 'localhost'):
            candidate = Path(unquote(parsed.path))
            if candidate.is_file():
                wallpaper = str(candidate)
    if not wallpaper:
        import appearance
        roots = [appearance.shared_assets(), engine.HOME / '.local/share/project-largo',
                 engine.ROOT.parent / 'assets/appearance']
        for root in filter(None, roots):
            manifest = Path(root) / 'manifest.json'
            if not manifest.is_file():
                continue
            relative = json.loads(manifest.read_text())['themes'].get(name, {}).get('default')
            if relative:
                image = Path(root) / relative
                if image.resolve().is_relative_to(Path(root).resolve()) and image.is_file():
                    wallpaper = str(image)
                    break
    return dict(definition=definition, mode=mode, wallpaper=wallpaper)


def prepare(data, templates, directory):
    """Render an unsaved palette; no integration registry or desktop writes."""
    directory = Path(directory)
    mode = data['mode']
    if mode not in ('light', 'dark'):
        raise ValueError('Preview mode must be light or dark')
    definition = data.get('definition')
    if definition is not None:
        if definition.get('_mode', 'dark') != mode:
            raise ValueError('Preview mode does not match palette')
        tokens, artifacts = NoctaliaRenderer().render(definition, [
            templates / 'roles-gtk4.css', templates / 'application-palette.json'], directory)
        css = gtk_css(artifacts[0].decode(), tokens, mode)
        qt = json.loads(artifacts[1])
    else:
        css, qt = '', qt_support.neutral(mode == 'dark')
    (directory / 'gtk.css').write_text(css)
    (directory / 'qt.conf').write_bytes(qt_support.palette(qt, 6))
    scale = data.get('scale', 1)
    if not isinstance(scale, int) or not 1 <= scale <= 3:
        raise ValueError('Preview scale must be an integer from 1 to 3')
    (directory / 'request.json').write_text(json.dumps(dict(mode=mode, scale=scale)))


def environment(directory):
    """Do not inherit desktop palette overrides, display or live profile paths."""
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(('GTK_', 'QT_', 'GDK_', 'XDG_', 'DBUS_'))
           and key not in ('DISPLAY', 'WAYLAND_DISPLAY', 'HOME')}
    directory = Path(directory)
    for name in ('home', 'config', 'cache', 'data', 'runtime'):
        path = directory / name
        path.mkdir(mode=0o700, exist_ok=True)
    env.update(HOME=str(directory / 'home'), XDG_CONFIG_HOME=str(directory / 'config'),
               XDG_CACHE_HOME=str(directory / 'cache'), XDG_DATA_HOME=str(directory / 'data'),
               XDG_STATE_HOME=str(directory / 'state'), DBUS_SESSION_BUS_ADDRESS='unix:path=/nonexistent',
               XDG_RUNTIME_DIR=str(directory / 'runtime'), XDG_DATA_DIRS='/usr/local/share:/usr/share',
               GSETTINGS_BACKEND='memory', GTK_A11Y='none', GSK_RENDERER='cairo',
               PYTHONDONTWRITEBYTECODE='1',
               QT_QPA_PLATFORM='offscreen', QT_STYLE_OVERRIDE='Fusion', QT_SCALE_FACTOR='1')
    return env


class Job:
    """One process group owns all workers; cancellation also stops Broadway."""
    def __init__(self, request, templates, directory):
        self.lock = threading.Lock()
        self.cancelled = False
        self.process = None
        self.request, self.templates, self.directory = request, templates, Path(directory)

    def cancel(self):
        with self.lock:
            self.cancelled = True
            if self.process is not None and self.process.poll() is None:
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def run(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        request = self.directory / 'draft.json'
        request.write_text(json.dumps(self.request))
        command = ['/usr/bin/python3', '-B', str(Path(__file__).with_name('preview_worker.py')),
                   str(self.directory), str(self.templates)]
        with self.lock:
            if self.cancelled:
                return None
            self.process = subprocess.Popen(command, env=environment(self.directory),
                                            start_new_session=True, stdout=subprocess.PIPE,
                                            stderr=subprocess.PIPE, text=True)
        try:
            stdout, stderr = self.process.communicate(timeout=45)
            if self.cancelled:
                return None
            if self.process.returncode:
                raise ValueError((stderr or stdout).strip()[-1500:] or 'Native preview renderer failed')
            return json.loads((self.directory / 'result.json').read_text())
        except subprocess.TimeoutExpired:
            self.cancel()
            self.process.communicate()
            raise ValueError('Preview rendering timed out. Try again.')
