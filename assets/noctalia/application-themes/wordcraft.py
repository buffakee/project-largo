"""Optional WordCraft display input, requiring a verified palette-aware runtime.

Stock WordCraft does not implement this local protocol. supported=True is an
explicit caller capability attestation, NOT inferred from installed app files.
No documents, launchers, permissions or application binaries are modified.
"""
from pathlib import Path
import runpy

_c = runpy.run_path(str(Path(__file__).with_name('common.py')))
RELATIVE = '.var/app/ai.storyteller.wordcraft/config/wordcraft/project-largo.json'


def plan(home, palette=None, vanilla=False, *, supported=False, mode=None):
    if not supported or not _c['installed'](flatpak='ai.storyteller.wordcraft'):
        return {}
    path = _c['target'](home, RELATIVE)
    if not path.parent.is_dir():
        return {}
    record = {'enabled': False}
    if not vanilla:
        _c['validate'](palette)
        colors = dict(palette)
        for role in ('secondary', 'success', 'warning', 'error', 'muted'):
            colors[role] = _c['readable'](colors[role], colors)
        record = {'enabled': True, 'dark': _c['mode'](colors, mode) == 'dark', 'colors': colors}
    return {path: _c['encode'](record)}
