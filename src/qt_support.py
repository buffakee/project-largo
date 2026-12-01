"""Native Qt Widgets enrollment; no global environment or sandbox overrides."""
import configparser
import os
from pathlib import Path
import re
import shlex
import shutil
import struct


def parse(text):
    obj = configparser.ConfigParser(interpolation=None, strict=True)
    obj.optionxform = str
    obj.read_string(text)
    return {section: dict(obj[section]) for section in obj.sections()}


def edit(text, section, values):
    """Edit owned INI members, retaining comments and unrelated keys."""
    parse(text)
    match = re.search(r'(?m)^\[' + re.escape(section) + r'\][ \t]*\r?$', text)
    if match is None:
        text = text.rstrip('\n') + ('\n\n' if text else '') + f'[{section}]\n'
        match = re.search(r'(?m)^\[' + re.escape(section) + r'\][ \t]*$', text)
    following = re.search(r'(?m)^\[', text[match.end():])
    stop = match.end() + following.start() if following else len(text)
    body = text[match.end():stop]
    for key, value in values.items():
        pattern = r'(?m)^[ \t]*' + re.escape(key) + r'[ \t]*=.*(?:\n|$)'
        line = '' if value is None else key + '=' + value + '\n'
        body, count = re.subn(pattern, lambda m: line, body)
        if not count and value is not None:
            body = body.rstrip('\n') + '\n' + line
    result = text[:match.end()] + body + text[stop:]
    parse(result)
    return result


def restore_ini(before, after, current):
    from integrations import merge_restore
    a, b, c = [parse(raw.decode()) for raw in (before or b'', after or b'', current or b'')]
    # INI groups are containers, not owned values. A group created by enrollment
    # may subsequently receive unrelated user settings that must survive.
    for section in a.keys() | b.keys() | c.keys():
        for value in (a, b, c):
            value.setdefault(section, {})
    restored = merge_restore(a, b, c)
    text = (current or b'').decode()
    for section in a.keys() | b.keys():
        values = {key: restored.get(section, {}).get(key)
                  for key in a.get(section, {}).keys() | b.get(section, {}).keys()
                  if a.get(section, {}).get(key) != b.get(section, {}).get(key)}
        if values:
            text = edit(text, section, values)
    return text.encode()


def plugin(major, roots=None):
    roots = roots if roots is not None else (Path('/usr/lib64'), Path('/usr/lib'))
    return next((root / f'qt{major}/plugins/platformthemes/libqt{major}ct.so'
                 for root in roots if (root / f'qt{major}/plugins/platformthemes/libqt{major}ct.so').is_file()), None)


def palette(data, major):
    p = data
    output = '[ColorScheme]\n'
    for state in ('active', 'inactive', 'disabled'):
        text = p['muted'] if state == 'disabled' else p['foreground']
        # QPalette enum ordering; Qt 5.15 has 21 roles, Qt 6.6+ adds Accent.
        values = [text, p['lighter_background'], p['hover'], p['lighter_background'],
                  p['background'], p['outline'], text, p['foreground'], text,
                  p['background'], p['background'], p['shadow'], p['selection_background'],
                  p['selection_foreground'], p['accent'], p['tertiary'], p['lighter_background'],
                  p['background'], p['lighter_background'], p['foreground'], p['muted']]
        if major == 6:
            values.append(p['accent'])
        if any(not isinstance(v, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', v) for v in values):
            raise ValueError('Invalid Qt palette role')
        output += state + '_colors=' + ', '.join(values) + '\n'
    return output.encode()


def neutral(dark):
    # Neutral Fusion colors for Vanilla, not a claim of pixel-identical Adwaita.
    bg, panel, fg = ('#242424', '#303030', '#ffffff') if dark else ('#fafafa', '#eeeeee', '#202020')
    return dict(background=bg, lighter_background=panel, foreground=fg,
                muted='#a0a0a0' if dark else '#666666', hover='#454545' if dark else '#dedede',
                outline='#666666' if dark else '#b0b0b0', shadow='#101010' if dark else '#cccccc',
                selection_background='#3584e4', selection_foreground='#ffffff', accent='#3584e4',
                tertiary='#b583df' if dark else '#613583')


def qt_major(path):
    """Read ELF DT_NEEDED without executing the app (unlike ldd)."""
    try:
        raw = Path(path).read_bytes()
        if raw[:4] != b'\x7fELF' or raw[4] not in (1, 2) or raw[5] not in (1, 2):
            return None
        endian = '<' if raw[5] == 1 else '>'
        wide = raw[4] == 2
        header = struct.unpack_from(endian + ('HHIQQQIHHHHHH' if wide else 'HHIIIIIHHHHHH'), raw, 16)
        offset, size, count = header[5], header[10], header[11]
        if count > 65535 or offset + size * count > len(raw):
            return None
        sections = [struct.unpack_from(endian + ('IIQQQQIIQQ' if wide else 'IIIIIIIIII'), raw, offset + i * size)
                    for i in range(count)]
        needed = []
        for section in sections:
            if section[1] != 6:
                continue
            strings = sections[section[6]]
            table = raw[strings[4]:strings[4] + strings[5]]
            entry_size = 16 if wide else 8
            for pos in range(section[4], section[4] + section[5], entry_size):
                tag, value = struct.unpack_from(endian + ('qQ' if wide else 'iI'), raw, pos)
                if tag == 1:
                    needed.append(table[value:].split(b'\0', 1)[0])
        return next((major for major in (5, 6) if f'libQt{major}Widgets.so'.encode() in
                     b' '.join(needed)), None)
    except (OSError, ValueError, IndexError, struct.error):
        return None


def original_args(value, helper, major):
    args = shlex.split(value)
    prefix = ['/usr/bin/python3', str(helper), '--major', str(major), '--']
    if args[:len(prefix)] == prefix:
        args = args[len(prefix):]
    if not args or args[0] in ('env', '/usr/bin/env', 'flatpak', '/usr/bin/flatpak') or '%' in args[0]:
        raise ValueError('Qt custom wrappers and Flatpak launchers need separate support')
    return args


def desktop(raw, helper, major, executable):
    from gnome_launchers import quote
    text = raw.decode()
    sections = parse(text)
    entry = sections['Desktop Entry']
    if entry.get('DBusActivatable', 'false').lower() == 'true':
        raise ValueError('D-Bus-activated Qt launchers need separate support')
    names = ['Desktop Entry'] + ['Desktop Action ' + action for action in entry.get('Actions', '').split(';') if action]
    for section in names:
        args = original_args(sections[section]['Exec'], helper, major)
        if any(arg in ('-platformtheme', '--platformtheme', '-style', '--style', '-platform', '--platform') or
               arg.startswith(('-platformtheme=', '--platformtheme=', '-style=', '--style=', '-platform=', '--platform=')) for arg in args[1:]):
            raise ValueError('Qt launcher explicitly selects its own theme/style/platform')
        if Path(shutil.which(args[0]) or args[0]).resolve() != Path(executable).resolve():
            raise ValueError('Qt desktop action uses a different executable')
        value = ' '.join(quote(a) for a in ['/usr/bin/python3', str(helper), '--major', str(major), '--'] + args)
        text = edit(text, section, {'Exec': value})
    return text.encode()


def launchers(home, major, directories=None, observed=None):
    home = Path(home)
    helper = home / '.config/oma-theme/qt_launch.py'
    directories = directories if directories is not None else (
        Path('/usr/local/share/applications'), Path('/usr/share/applications'), home / '.local/share/applications')
    # User desktop files override package entries with the same ID.
    candidates = {}
    for directory in directories:
        candidates.update({path.name: path for path in directory.glob('*.desktop')})
    outputs, unsupported = {}, []
    for name, source in sorted(candidates.items()):
        try:
            raw = source.read_bytes()
            entry = parse(raw.decode()).get('Desktop Entry', {})
            if entry.get('Type') != 'Application' or entry.get('Hidden', 'false') == 'true':
                continue
            args = original_args(entry.get('Exec', ''), helper, major)
            executable = shutil.which(args[0])
            if not executable or qt_major(executable) != major:
                continue
            try:
                result = desktop(raw, helper, major, executable)
            except ValueError as error:
                unsupported.append(name + ': ' + str(error))
                continue
            destination = home / '.local/share/applications' / name
            if observed is not None:
                observed[destination] = raw if source == destination else None
            outputs[destination] = result
        except (OSError, UnicodeDecodeError, ValueError, configparser.Error, KeyError):
            continue
    return outputs, unsupported
