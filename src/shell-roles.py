"""GNOME 50 chrome color roles, retaining native selectors, states and geometry.

Text, symbolic icons and CSS-painted markers share ink within chrome roots.
Popup actors outside these roots retain the application's content roles.
"""
import re

ROOTS = ('#panel', '#dash')
COLORS = re.compile(r'#[0-9a-fA-F]{6}\b|rgba\(\s*(\d+),\s*(\d+),\s*(\d+),\s*([\d.]+)\)|-st-accent-fg-color|-st-accent-color|\bwhite\b|\bblack\b')
COLOR_PROPERTIES = {'color', 'background', 'background-color', 'border', 'border-color',
                    'border-top-color', 'border-bottom-color', 'border-left-color',
                    'border-right-color', 'box-shadow', 'text-shadow', 'outline-color',
                    'selection-background-color', 'selected-color'}


def split(text, separator):
    """Split flat compiled CSS lists, respecting strings and function arguments."""
    depth = 0
    quote = None
    start = 0
    escaped = False
    for i, char in enumerate(text):
        if escaped:
            escaped = False
            continue
        if char == '\\':
            escaped = True
        elif quote:
            if char == quote:
                quote = None
        elif char in ('"', "'"):
            quote = char
        elif char == '(':
            depth += 1
        elif char == ')':
            depth -= 1
        elif char == separator and depth == 0:
            yield text[start:i]
            start = i + 1
    yield text[start:]


def rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, amount):
    return '#' + ''.join(f'{round(x * (1 - amount) + y * amount):02x}' for x, y in zip(rgb(a), rgb(b)))


def contrast(a, b):
    def luminance(value):
        channels = [c / 255 for c in rgb(value)]
        return sum(w * (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4)
                   for w, c in zip((.2126, .7152, .0722), channels))
    a, b = sorted((luminance(a), luminance(b)))
    return (b + .05) / (a + .05)


def render(stock, tokens, roles, fallback, roots=ROOTS):
    """Source-derived semantic overrides for every control in chrome roots."""
    if not isinstance(roles, dict) or set(roles) - {'background', 'foreground', 'dash_background'}:
        raise ValueError('Unsupported Shell chrome role')
    for key in ('background', 'foreground', *(['dash_background'] if 'dash_background' in roles else [])):
        value = roles.get(key)
        if not isinstance(value, str) or not re.fullmatch(r'#[\da-fA-F]{6}', value):
            raise ValueError('Missing or invalid Shell chrome ' + key)
    if 'dash_background' in roles:
        common = {key: roles[key] for key in ('background', 'foreground')}
        return ''.join(render(stock, tokens,
                              dict(common, background=roles['dash_background']) if root == '#dash' else common,
                              fallback, roots=(root,)) for root in roots)
    bg, fg = roles['background'], roles['foreground']
    if '#panel' in roots and contrast(bg, fg) < 4.5:
        raise ValueError('Shell chrome foreground/background contrast below 4.5:1')
    output = ['/* Project Largo shared Shell chrome roles; source-derived state rules. */',
              ', '.join(roots) + f' {{ color: {fg}; }}']
    if '#panel' in roots:
        output.append(f'#panel {{ background-color: {bg}; }}')
    clean = re.sub(r'/\*.*?\*/', '', stock, flags=re.S)
    rules = list(re.finditer(r'([^{}]+)\{([^{}]*)\}', clean))
    if len(rules) != clean.count('{') or clean.count('{') != clean.count('}'):
        raise ValueError('Shell chrome adapter expects flat compiled GNOME CSS')
    for rule in rules:
        selectors = [selector.strip() for selector in split(rule[1], ',')]
        selectors = [selector for selector in selectors if any(
            re.search(re.escape(root) + r'(?![\w-])', selector) for root in roots)]
        if not selectors:
            continue
        declarations = []
        for declaration in split(rule[2], ';'):
            prop, separator, value = declaration.partition(':')
            prop = prop.strip()
            if not separator or prop not in COLOR_PROPERTIES or not COLORS.search(value):
                continue
            def replace(match):
                original = match[0]
                if original == '-st-accent-fg-color':
                    return fg
                if original == '-st-accent-color':
                    for step in range(11):
                        candidate = mix(tokens['primary'], bg, step / 10)
                        if contrast(candidate, fg) >= 4.5:
                            return candidate
                    return bg
                alpha = None
                if original.startswith('rgba'):
                    original = '#' + ''.join(f'{int(match[i]):02x}' for i in (1, 2, 3))
                    alpha = match[4]
                original = {'white': '#ffffff', 'black': '#000000'}.get(original, original)
                channels = rgb(original)
                if max(channels) - min(channels) <= 30:
                    if max(channels) == 0 and prop in ('box-shadow', 'text-shadow'):
                        converted = '#000000'
                    else:
                        converted = fg if max(channels) >= 110 or prop in ('color', 'selected-color') else bg
                else:
                    converted = fallback(original)
                if alpha is not None:
                    return 'rgba(' + ', '.join(str(c) for c in rgb(converted)) + ', ' + alpha + ')'
                return converted
            declarations.append(prop + ':' + COLORS.sub(replace, value))
        if declarations:
            output.append(',\n'.join(selectors) + ' {\n' + ';\n'.join(declarations) + ';\n}')
    return '\n'.join(output) + '\n'
