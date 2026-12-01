#!/usr/bin/python3
"""Exercise INSTALLED package code in an isolated container account, not the host.

Real native rendering/CSS parsers and in-memory GSettings; no running compositor.
This is deliberately separate from the RPM payload being tested.
"""
import contextlib
import ctypes
import ctypes.util
import hashlib
import io
import json
import os
from pathlib import Path
import sys


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    require(os.geteuid() != 0, 'Palette checks must run as a disposable normal user')
    require(os.environ.get('GSETTINGS_BACKEND') == 'memory', 'Use isolated in-memory GSettings')
    payload = Path('/usr/share/project-largo')
    sys.path.insert(0, str(payload / 'src'))
    import engine
    import integrations
    from gi.repository import Gio

    home = Path.home()
    if sys.argv[1:] == ['--cursor']:
        require(home == Path('/home/largo-cursor'), 'Use only the dedicated cursor probe account')
        import runpy
        import appearance
        settings = Gio.Settings.new(engine.SCHEMA)
        size = settings.get_int('cursor-size')
        with contextlib.redirect_stdout(io.StringIO()):
            runpy.run_path(str(payload / 'package_entry.py'))['prepare']()
        require(settings.get_string('cursor-theme') == appearance.PACKAGE_CURSOR, 'Fresh RPM did not select Bibata')
        require(settings.get_int('cursor-size') == size, 'Cursor enrollment changed size')
        # Resolve through the actual system cursor search path, not merely file
        # existence. Compare decoded image pixels against the packaged file.
        class CursorImage(ctypes.Structure):
            _fields_ = [(key, ctypes.c_uint) for key in ('version', 'size', 'width', 'height', 'xhot', 'yhot', 'delay')] + [('pixels', ctypes.POINTER(ctypes.c_uint32))]
        class CursorImages(ctypes.Structure):
            _fields_ = [('nimage', ctypes.c_int), ('images', ctypes.POINTER(ctypes.POINTER(CursorImage))), ('name', ctypes.c_char_p)]
        library = ctypes.CDLL(ctypes.util.find_library('Xcursor'))
        pointer = ctypes.POINTER(CursorImages)
        for name in ('XcursorLibraryLoadImages', 'XcursorFilenameLoadImages'):
            getattr(library, name).restype = pointer
        library.XcursorLibraryLoadImages.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
        library.XcursorFilenameLoadImages.argtypes = [ctypes.c_char_p, ctypes.c_int]
        library.XcursorImagesDestroy.argtypes = [pointer]
        themed = library.XcursorLibraryLoadImages(b'left_ptr', appearance.PACKAGE_CURSOR.encode(), size)
        direct = library.XcursorFilenameLoadImages(b'/usr/share/icons/Project-Largo-Bibata/cursors/left_ptr', size)
        def pixels(images):
            require(bool(images) and images.contents.nimage > 0, 'System Bibata cursor cannot be decoded')
            return [(img.width, img.height, hashlib.sha256(ctypes.string_at(img.pixels, img.width * img.height * 4)).hexdigest())
                    for img in (images.contents.images[i].contents for i in range(images.contents.nimage))]
        try:
            require(pixels(themed) == pixels(direct), 'Theme lookup did not resolve packaged Bibata pixels')
        finally:
            if themed:
                library.XcursorImagesDestroy(themed)
            if direct:
                library.XcursorImagesDestroy(direct)
        print('LARGO-PASS: fresh packaged Bibata selection, preserved size and native system Xcursor pixel lookup')
        return
    require(home == Path('/home/largo-fresh'), 'Use only the dedicated fresh container account')
    require(engine.ROOT == payload / 'src', 'Probe must import the system package, not source copies')
    if sys.argv[1:] == ['--process-tools']:
        require(not Path('/usr/bin/pkill').exists(), 'Dependency reproduction requires absent procps-ng')
        with contextlib.redirect_stdout(io.StringIO()):
            engine.apply('Vanilla Gnome')
        hook = engine.selection()['hooks']['kitty']
        require(not hook['ok'] and '/usr/bin/pkill' in hook['detail'], 'Expected released dependency gap not reproduced')
        print('LARGO-FINDING: published hotfix lacks procps-ng dependency; Vanilla reports failed Kitty hook without pkill')
        return
    context = integrations.Context(home)
    # Exercise setup through the public CLI dispatcher in the same process so
    # memory-backed selections persist across subsequent palette operations.
    with contextlib.redirect_stdout(io.StringIO()):
        code = integrations.main(['setup', '--app', 'qt6', '--json'], engine)
    require(code in (0, 2), 'Qt setup failed')
    require(bool(context.registry()), 'Qt integration was not enrolled')
    settings = Gio.Settings.new(engine.SCHEMA)
    cursor = settings.get_string('cursor-theme')
    personal = home / '.config/qt6ct/qt6ct.conf'
    personal.write_text(personal.read_text() + '\n[Fonts]\ngeneral=Release check personal font\n')
    # All custom presets, real native CSS validation and enrolled palette refresh.
    for name in engine.presets():
        with contextlib.redirect_stdout(io.StringIO()):
            engine.apply(name)
        record = engine.selection()
        require(record['palette'] == name, 'Selection was not committed: ' + name)
        require(settings.get_string('cursor-theme') == cursor, 'Palette replaced cursor choice')
        require('Release check personal font' in personal.read_text(), 'Qt update lost unrelated setting')
        failed = {key: value for key, value in record.get('hooks', {}).items() if not value.get('ok')}
        require(not failed, 'Application hook failed: ' + json.dumps(failed))
        if name.startswith('oma '):
            mode = engine.palette_mode(name)
            require(settings.get_string('color-scheme') == 'prefer-' + mode, 'Incorrect light/dark preference')
            require(record['minimum_contrast'] >= 4.5, 'Contrast regression')
        print('LARGO-PASS: installed RPM palette', name, flush=True)

    # Custom -> light custom -> Previous -> Vanilla -> custom resume, and saved
    # wallpaper pairs in one memory-backed session, without any mocked engine.
    background = Gio.Settings.new('org.gnome.desktop.background')
    for name in ('oma Largo', 'oma Bubblegum'):
        with contextlib.redirect_stdout(io.StringIO()):
            engine.apply(name)
        background.set_string('picture-uri', 'file:///release-check-' + name.split()[-1] + '.png')
        engine.remember_wallpaper(name)
    sys.argv = ['project-largo', 'rollback']
    with contextlib.redirect_stdout(io.StringIO()):
        engine.main()
    require(engine.selection()['palette'] == 'oma Largo', 'Previous did not restore Largo')
    require(background.get_string('picture-uri') == 'file:///release-check-Largo.png', 'Wallpaper memory lost')
    for name in ('Vanilla Gnome', 'Vanilla Gnome Dark', 'oma Largo'):
        with contextlib.redirect_stdout(io.StringIO()):
            engine.apply(name)
        require(engine.selection()['palette'] == name, 'Vanilla/custom transition failed')
    key = 'qt6:native:' + str(home)
    while key in context.registry():
        operation = context.registry()[key]['operation']
        integrations.restore(context, operation)
        manifest = context.state / 'operations' / operation / 'manifest.json'
        require(json.loads(manifest.read_text())['status'] == 'restored', 'Integration restore failed')
    require('Release check personal font' in personal.read_text(), 'Restore lost unrelated Qt font')
    print('LARGO-PASS: Previous, wallpaper memory, Vanilla/custom resume and selective Qt restoration')
    print('LARGO-SCOPE: palette matrix uses in-memory GSettings; optional compositor checks are separate; no interactive GNOME Software tested')


if __name__ == '__main__':
    main()
