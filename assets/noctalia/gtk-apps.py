#!/usr/bin/python3
"""Optional native GTK application planning and narrowly scoped settings hooks.

No Flatpak permissions, base-theme copies, root themes or profile creation.
Call plan() with rendered artifacts, journal/publish them, snapshot keys() for
settings_objects(), then apply(). Recovery must restore the saved user values.
"""
from pathlib import Path
import re
import runpy

TEXT_EDITOR = 'org.gnome.TextEditor'
PROFILE = 'org.gnome.Ptyxis.Profile'
_c = runpy.run_path(str(Path(__file__).with_name('application-themes') / 'common.py'))


def settings_objects(installed=None):
    from gi.repository import Gio
    source = Gio.SettingsSchemaSource.get_default()
    installed = _c['installed'] if installed is None else installed
    result = {}
    if source is None:
        return result
    editor = source.lookup(TEXT_EDITOR, True)
    terminal = source.lookup('org.gnome.Ptyxis', True)
    profile = source.lookup(PROFILE, True)
    if (installed(('gnome-text-editor',)) and editor and editor.has_key('style-scheme')):
        result[TEXT_EDITOR] = Gio.Settings.new(TEXT_EDITOR)
    if (installed(('ptyxis',)) and terminal and terminal.has_key('profile-uuids')
            and profile and profile.has_key('palette')):
        uuids = Gio.Settings.new('org.gnome.Ptyxis').get_strv('profile-uuids')
        for uuid in uuids:
            if not re.fullmatch(r'[a-zA-Z0-9-]+', uuid):
                continue
            path = '/org/gnome/Ptyxis/Profiles/' + uuid + '/'
            result[PROFILE + ':' + path] = Gio.Settings.new_with_path(PROFILE, path)
    return result


def keys(name):
    if name == TEXT_EDITOR:
        return ['style-scheme']
    if name.startswith(PROFILE + ':'):
        return ['palette']
    raise ValueError('Unknown GTK application settings: ' + name)


def plan(home, ptyxis=None, gtksource=None, *, objects=None):
    """Return only assets needed by detected native applications/profiles."""
    objects = settings_objects() if objects is None else objects
    outputs = {}
    if TEXT_EDITOR in objects and gtksource is not None:
        for version in (4, 5):
            outputs[_c['target'](home, f'.local/share/gtksourceview-{version}/styles/project-largo.xml')] = gtksource
    if any(name.startswith(PROFILE + ':') for name in objects) and ptyxis is not None:
        for slot in ('a', 'b'):
            outputs[_c['target'](home, f'.local/share/org.gnome.Ptyxis/palettes/project-largo-{slot}.palette')] = ptyxis
    for data in outputs.values():
        if not isinstance(data, bytes) or b'{{' in data:
            raise ValueError('Pass fully rendered GTK application artifacts as bytes')
    return outputs


def apply(vanilla=False, *, home=None, objects=None):
    from gi.repository import Gio
    home = Path.home() if home is None else Path(home)
    objects = settings_objects() if objects is None else objects
    # Check all assets before changing settings. Never select a missing scheme.
    changes = []
    for name, obj in objects.items():
        key = keys(name)[0]
        if vanilla:
            managed = ('project-largo',) if name == TEXT_EDITOR else ('project-largo-a', 'project-largo-b')
            if obj.get_string(key) in managed:
                changes.append((obj, key, None))
        elif name == TEXT_EDITOR:
            path = _c['target'](home, '.local/share/gtksourceview-5/styles/project-largo.xml')
            if not path.is_file():
                raise ValueError('Publish Text Editor scheme before selecting it')
            changes.append((obj, key, 'project-largo'))
        else:
            value = 'project-largo-b' if obj.get_string(key) == 'project-largo-a' else 'project-largo-a'
            path = _c['target'](home, f'.local/share/org.gnome.Ptyxis/palettes/{value}.palette')
            if not path.is_file():
                raise ValueError('Publish Ptyxis palettes before selecting them')
            changes.append((obj, key, value))
    for obj, key, value in changes:
        if value is None:
            obj.reset(key)
        elif not obj.set_string(key, value):
            raise RuntimeError('Could not set GTK application key: ' + key)
    Gio.Settings.sync()
