"""Data-only input for an explicitly verified OpenCode palette-aware runtime.

Does not patch or install the machine-local, version/hash-checked runtime shim.
Stock Desktop presence alone is insufficient: the caller must attest support.
"""
from pathlib import Path
import runpy

_c = runpy.run_path(str(Path(__file__).with_name('common.py')))
RELATIVE = '.local/state/noctalia/application-themes/opencode-desktop.json'


def plan(home, palette=None, vanilla=False, *, supported=False, mode=None):
    if not supported or not _c['installed'](('opencode-desktop', 'ai.opencode.desktop'),
                                          paths=('/opt/OpenCode/ai.opencode.desktop',)):
        return {}
    path = _c['target'](home, RELATIVE)
    if vanilla:
        return {path: _c['encode']({'enabled': False})}
    _c['validate'](palette)
    p = palette
    bg, fg, panel = p['background'], p['foreground'], p['lighter_background']
    text_accent = _c['readable'](p['accent'], p, ('background', 'lighter_background'))
    muted = _c['readable'](p['muted'], p, ('background', 'lighter_background'))
    overrides = {}
    def roles(names, color):
        overrides.update({name: color for name in names.split()})
    roles('background-base background-strong background-stronger surface-diff-unchanged-base', bg)
    roles('background-weak surface-raised-base surface-raised-strong surface-raised-stronger '
          'surface-raised-stronger-non-alpha surface-float-base surface-inset-base surface-inset-strong', panel)
    roles('surface-base-hover surface-base-active surface-raised-base-hover surface-raised-base-active '
          'surface-raised-strong-hover surface-raised-stronger-hover surface-float-base-hover '
          'surface-inset-base-hover surface-inset-strong-hover', p['hover'])
    roles('text-base text-strong icon-base icon-strong', fg)
    roles('text-weak text-weaker icon-weak', muted)
    roles('surface-brand-base surface-brand-hover', p['accent'])
    roles('text-on-brand-base icon-on-brand-base', p['on_accent'])
    roles('text-interactive-base icon-interactive-base border-interactive-base border-focus', text_accent)
    roles('border-base border-strong', p['outline'])
    roles('border-weak', p['outline_variant'])
    v2 = {}
    def vroles(names, color):
        v2.update({'v2-' + name: color for name in names.split()})
    vroles('background-bg-base', bg)
    vroles('background-bg-deep', p['shadow'])
    vroles('background-bg-layer-01 background-bg-layer-02 background-bg-button-neutral', panel)
    vroles('background-bg-layer-03 background-bg-layer-04', p['hover'])
    vroles('background-bg-accent background-bg-contrast', p['accent'])
    vroles('background-bg-inverse', fg)
    vroles('text-text-base icon-icon-base', fg)
    vroles('text-text-muted text-text-faint icon-icon-muted', muted)
    vroles('text-text-contrast icon-icon-contrast', p['on_accent'])
    vroles('text-text-inverse icon-icon-inverse', bg)
    vroles('text-text-accent text-text-accent-hover text-text-code-accent '
           'icon-icon-accent icon-icon-accent-hover border-border-focus', text_accent)
    vroles('border-border-base border-border-strong', p['outline'])
    vroles('border-border-muted', p['outline_variant'])
    variant = {'palette': dict(neutral=bg, ink=fg, primary=p['accent'],
               accent=p['tertiary'], success=p['success'], warning=p['warning'],
               error=p['error'], info=p['secondary'], interactive=p['accent'],
               diffAdd=p['success'], diffDelete=p['error']),
               'overrides': overrides, 'v2Overrides': v2}
    data = dict(enabled=True, mode=_c['mode'](p, mode), variant=variant,
                selection=p['selection_background'], selectionText=p['selection_foreground'])
    return {path: _c['encode'](data)}
