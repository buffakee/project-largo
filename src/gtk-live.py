#!/usr/bin/python3
"""Commit GTK4's entry stylesheet after CSS/settings publication.

GTK builds with user-CSS monitoring observe this entry, not its imports. Stock
GTK ignores the marker and loads styles on startup as before. No watcher or
patched GTK package is installed by this helper.
"""
import re
import time

MARKER = re.compile(r'(?m)^/\* Project Largo GTK4 live reload: [0-9]+ \*/\r?\n?')


def entry_path(engine):
    return engine.HOME / '.config/gtk-4.0/gtk.css'


def commit(engine):
    path = entry_path(engine)
    # Recovery may restore the pre-install state, where no entry existed.
    if not path.is_file():
        return False
    source = engine.planned_bytes(path) if hasattr(engine, 'planned_bytes') else path.read_bytes()
    body = MARKER.sub('', source.decode('utf-8'))
    if body and not body.endswith('\n'):
        body += '\n'
    return engine.atomic(path, body + f'/* Project Largo GTK4 live reload: {time.time_ns()} */\n')
