"""Native Zed palette planner; user appearance settings, never workspaces.

Preserves JSONC comments and unrelated overrides. Publication and conflict-aware
recovery belong to the caller's transaction, not a private engine import.
"""
import json
from pathlib import Path
import re
import runpy

_c = runpy.run_path(str(Path(__file__).with_name('common.py')))
NAMES = ('Project Largo Dark', 'Project Largo Light')
TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/|\s+|[^\s]', re.MULTILINE)


def tokens(text):
    return [m for m in TOKEN.finditer(text)
            if not m[0].isspace() and not m[0].startswith(('//', '/*'))]


def parse(text):
    ts = tokens(text)
    clean = ''.join(m[0] for i, m in enumerate(ts)
                    if not (m[0] == ',' and i + 1 < len(ts) and ts[i + 1][0] in ('}', ']')))
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSONC key: ' + key)
            result[key] = value
        return result
    return json.loads(clean, object_pairs_hook=unique)


def member(text, key, value=None, delete=False, value_text=None):
    """Change one top-level member without reserializing its neighbors."""
    before = parse(text)
    if not isinstance(before, dict):
        raise ValueError('Expected a settings object')
    if not delete and key in before and before[key] == value:
        return text
    ts = tokens(text)
    depth = 0
    found = None
    for i, tok in enumerate(ts):
        if depth == 1 and tok[0].startswith('"') and i + 1 < len(ts) and ts[i + 1][0] == ':' and json.loads(tok[0]) == key:
            end = i + 2
            nested = 0
            while end < len(ts):
                token = ts[end][0]
                if nested == 0 and token in (',', '}'):
                    break
                if token in ('{', '['):
                    nested += 1
                elif token in ('}', ']'):
                    nested -= 1
                end += 1
            found = (i, end)
            break
        if tok[0] in ('{', '['):
            depth += 1
        elif tok[0] in ('}', ']'):
            depth -= 1
    if found:
        i, end = found
        if delete:
            start, stop = ts[i].start(), ts[end - 1].end()
            if ts[end][0] == ',':
                stop = ts[end].end()
            elif i and ts[i - 1][0] == ',':
                start = ts[i - 1].start()
            updated = text[:start] + text[stop:]
        else:
            updated = text[:ts[i + 2].start()] + (value_text if value_text is not None else json.dumps(value, indent=2)) + text[ts[end - 1].end():]
    elif delete:
        return text
    else:
        pos = ts[-1].start()
        comma = ',' if before and ts[-2][0] != ',' else ''
        updated = text[:pos] + comma + '\n  ' + json.dumps(key) + ': ' + json.dumps(value, indent=2) + '\n' + text[pos:]
    expected = dict(before)
    if delete:
        expected.pop(key, None)
    else:
        expected[key] = value
    if parse(updated) != expected:
        raise ValueError('Unsafe JSONC merge; keeping original settings')
    return updated


def restore_members(text, before, after, merged):
    """Revert changed JSONC members while retaining unrelated nested comments."""
    for key in before.keys() | after.keys():
        if (key in before) == (key in after) and before.get(key) == after.get(key):
            continue
        current = parse(text)
        nested_text = None
        if all(isinstance(v, dict) for v in (before.get(key), after.get(key), current.get(key), merged.get(key))):
            ts, depth = tokens(text), 0
            for i, token in enumerate(ts):
                if depth == 1 and token[0].startswith('"') and json.loads(token[0]) == key and ts[i+1][0] == ':':
                    start, j, level = ts[i+2].start(), i+2, 0
                    while j < len(ts):
                        level += (ts[j][0] == '{') - (ts[j][0] == '}')
                        j += 1
                        if not level:
                            break
                    nested_text = restore_members(text[start:ts[j-1].end()], before[key], after[key], merged[key])
                    break
                depth += (token[0] in ('{', '[')) - (token[0] in ('}', ']'))
        text = member(text, key, merged.get(key), delete=key not in merged, value_text=nested_text)
    return text


def merge(text, theme, style=None):
    result = member(text, 'theme', theme)
    ts = tokens(result)
    if 'theme_overrides' in parse(result):
        depth = 0
        for i, token in enumerate(ts):
            if depth == 1 and token[0] == '"theme_overrides"' and ts[i + 1][0] == ':':
                start = ts[i + 2].start()
                j, level = i + 2, 0
                while j < len(ts):
                    level += (ts[j][0] == '{') - (ts[j][0] == '}')
                    j += 1
                    if level == 0:
                        break
                stop = ts[j - 1].end()
                overrides = result[start:stop]
                for name in NAMES:
                    overrides = member(overrides, name, style, delete=style is None)
                result = result[:start] + overrides + result[stop:]
                break
            depth += (token[0] in ('{', '[')) - (token[0] in ('}', ']'))
    elif style is not None:
        result = member(result, 'theme_overrides', {name: style for name in NAMES})
    expected = parse(text)
    expected['theme'] = theme
    overrides = dict(expected.get('theme_overrides', {}))
    for name in NAMES:
        if style is None:
            overrides.pop(name, None)
        else:
            overrides[name] = style
    if 'theme_overrides' in expected or style is not None:
        expected['theme_overrides'] = overrides
    if parse(result) != expected:
        raise ValueError('Unexpected settings mutation')
    return result


def style(p, ansi):
    _c['validate'](p)
    _c['validate'](ansi)
    bg, fg, panel, hover = (p[k] for k in ('background', 'foreground', 'lighter_background', 'hover'))
    ink = {k: _c['readable'](p[k], p) for k in ('foreground', 'muted', 'accent', 'secondary', 'tertiary', 'success', 'warning', 'error')}
    s = {}
    def put(keys, color):
        s.update({key: color for key in keys.split()})
    put('background editor.background editor.gutter.background terminal.background toolbar.background tab.active_background', bg)
    put('surface.background elevated_surface.background panel.background tab_bar.background tab.inactive_background editor.subheader.background element.background status_bar.background', panel)
    put('title_bar.background title_bar.inactive_background', p['shadow'])
    put('element.hover element.active element.selected ghost_element.hover ghost_element.active ghost_element.selected editor.active_line.background editor.highlighted_line.background', hover)
    put('element.disabled ghost_element.disabled', panel)
    put('border border.disabled scrollbar.thumb.border', p['outline'])
    put('border.variant scrollbar.track.border editor.wrap_guide editor.indent_guide', p['outline_variant'])
    put('border.focused border.selected panel.focused_border pane.focused_border', p['accent'])
    put('border.transparent ghost_element.background scrollbar.track.background', '#00000000')
    put('text icon editor.foreground editor.active_line_number editor.hover_line_number terminal.foreground terminal.bright_foreground', ink['foreground'])
    put('text.muted text.placeholder text.disabled icon.muted icon.placeholder icon.disabled editor.line_number editor.invisible terminal.dim_foreground', ink['muted'])
    put('text.accent icon.accent link_text.hover editor.active_wrap_guide editor.indent_guide_active', ink['accent'])
    put('scrollbar.thumb.background', p['outline_variant'])
    put('scrollbar.thumb.hover_background', p['outline'])
    put('drop_target.background search.match_background search.active_match_background editor.document_highlight.read_background editor.document_highlight.write_background', hover)
    for status, role in {'conflict':'warning', 'created':'success', 'deleted':'error', 'error':'error', 'hidden':'muted', 'hint':'secondary', 'ignored':'muted', 'info':'secondary', 'modified':'warning', 'predictive':'muted', 'renamed':'tertiary', 'success':'success', 'unreachable':'muted', 'warning':'warning'}.items():
        s[status] = ink[role]
        s[status + '.background'] = _c['mix'](bg, ink[role], .12)
        s[status + '.border'] = p['outline_variant']
    for status, role in {'added':'success', 'deleted':'error', 'modified':'warning'}.items():
        s['version_control.' + status] = ink[role]
    for name, role, amount in (('word_added', 'success', .20), ('word_deleted', 'error', .20),
                               ('conflict_marker.ours', 'success', .12), ('conflict_marker.theirs', 'secondary', .12)):
        s['version_control.' + name] = _c['mix'](bg, p[role], amount)
    for color in ('black','red','green','yellow','blue','magenta','cyan','white'):
        s['terminal.ansi.' + color] = ansi['normal_' + color]
        s['terminal.ansi.bright_' + color] = ansi['bright_' + color]
        s['terminal.ansi.dim_' + color] = _c['mix'](ansi['normal_' + color], bg, .25)
    roles = {'comment':'muted','comment.doc':'muted','constant':'warning','number':'tertiary','boolean':'tertiary','string':'success','string.escape':'warning','string.regex':'warning','keyword':'accent','operator':'secondary','function':'secondary','function.method':'secondary','type':'tertiary','constructor':'tertiary','attribute':'warning','property':'foreground','variable':'foreground','variable.special':'tertiary','punctuation':'muted','punctuation.bracket':'muted','punctuation.delimiter':'muted','tag':'accent','title':'accent','emphasis':'tertiary','emphasis.strong':'accent','link_text':'secondary','link_uri':'secondary','embedded':'foreground'}
    s['syntax'] = {name: {'color': ink[role]} for name, role in roles.items()}
    s['syntax']['comment']['font_style'] = 'italic'
    s['accents'] = [ink[k] for k in ('accent','secondary','tertiary','success','warning','error')]
    # Zed has no independent selection foreground; preserve readable body ink.
    s['players'] = [{'cursor': p['accent'], 'background': p['accent'], 'selection': hover}]
    return s


def plan(home, palette=None, ansi=None, vanilla=False, dark=False, *, mode=None, initialize=False):
    if not _c['installed'](('zed', 'zeditor')):
        return {}
    path = _c['target'](home, '.config/zed/settings.json')
    # Render staging uses a synthetic home: it must not manufacture preferences
    # that the engine would then publish over the actual user's settings. Only
    # the explicit journaled adapter opts into first-time file creation.
    if not path.is_file() and not initialize:
        return {}
    text = path.read_text() if path.is_file() else '{}\n'
    if vanilla:
        return {path: merge(text, 'One Dark' if dark else 'One Light').encode()}
    if ansi is None:
        raise ValueError('Pass rendered ANSI data explicitly; no implicit state-file reads')
    theme = {'mode': _c['mode'](palette, mode), 'light': NAMES[1], 'dark': NAMES[0]}
    appearance_style = style(palette, ansi)
    family = {'$schema': 'https://zed.dev/schema/themes/v0.2.0.json', 'name': 'Project Largo',
              'author': 'Project Largo', 'themes': [
                  {'name': NAMES[0], 'appearance': 'dark', 'style': appearance_style},
                  {'name': NAMES[1], 'appearance': 'light', 'style': appearance_style}]}
    return {_c['target'](home, '.config/zed/themes/project-largo.json'): _c['encode'](family),
            path: merge(text, theme, appearance_style).encode()}
