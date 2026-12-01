"""Largo-owned live CSS; no toolkit patch, session watcher or global setting."""
import re


def stock_colors(text):
    """Keep native named colours/root variables and media conditions, not geometry."""
    text = re.sub(r'/\*[\s\S]*?\*/', '', text)
    output, start, i = [], 0, 0
    while i < len(text):
        if text[i] == ';':
            declaration = text[start:i + 1].strip()
            if declaration.startswith('@define-color '):
                output.append(declaration)
            start = i + 1
        elif text[i] == '{':
            selector = text[start:i].strip()
            j, depth, quote, escaped = i + 1, 1, None, False
            while j < len(text) and depth:
                char = text[j]
                if quote:
                    if char == quote and not escaped:
                        quote = None
                    escaped = char == '\\' and not escaped
                elif char in ('"', "'"):
                    quote = char
                elif char == '{':
                    depth += 1
                elif char == '}':
                    depth -= 1
                j += 1
            if depth:
                raise ValueError('Native appearance resource contains an incomplete block')
            body = text[i + 1:j - 1]
            if selector.startswith('@media '):
                colors = stock_colors(body)
                if colors:
                    output.append(selector + '{' + colors + '}')
            elif selector and all(part.strip().startswith(':root') for part in selector.split(',')):
                variables = re.findall(r'(--[\w-]+\s*:[^;{}]+;)', body)
                if variables:
                    output.append(selector + '{' + ''.join(variables) + '}')
            i, start = j, j
            continue
        i += 1
    return '\n'.join(output)


class Appearance:
    def __init__(self, app, engine):
        from gi.repository import Adw, Gio
        self.app, self.engine, self.provider = app, engine, None
        # Loading the library registers its resources; no copied/hardcoded stock
        # palette is needed when libadwaita changes its neutral colours.
        Adw.get_major_version()
        source = Gio.resources_lookup_data('/org/gnome/Adwaita/styles/gtk.css', 0).get_data().decode()
        self.native = stock_colors(source)
        if '--window-bg-color' not in self.native or '@define-color window_bg_color' not in self.native:
            raise ValueError('Could not identify the native libadwaita colour definitions')
        self.accent = re.search(r'--accent-blue:\s*(#[0-9a-fA-F]{6})', self.native)
        if self.accent is None:
            raise ValueError('Could not identify the native default accent')

    def reload(self):
        from gi.repository import Adw, Gdk, Gtk
        e = self.engine
        record = e.applied_record()
        mode = e.palette_mode(record['palette']) if record and record['palette'] not in (
            'Vanilla Gnome', 'Vanilla Gnome Dark') else ('dark' if record and record['palette'] == 'Vanilla Gnome Dark' else 'light')
        css = self.native + '\n@define-color accent_bg_color ' + self.accent[1] + ';\n@define-color accent_fg_color white;\n'
        css += '''
@define-color theme_selected_bg_color @accent_bg_color;
@define-color theme_selected_fg_color @accent_fg_color;
@define-color theme_unfocused_fg_color @window_fg_color;
@define-color theme_unfocused_text_color @view_fg_color;
@define-color theme_unfocused_bg_color @window_bg_color;
@define-color theme_unfocused_base_color @view_bg_color;
@define-color theme_unfocused_selected_bg_color @accent_bg_color;
@define-color theme_unfocused_selected_fg_color @accent_fg_color;
'''
        if record and record['palette'] not in ('Vanilla Gnome', 'Vanilla Gnome Dark'):
            path = e.HOME / '.config/gtk-4.0/noctalia.css'
            content = e.applied_file(path)
            if content is not None:
                css += '\n' + content.decode()
        # Replace the only literal selector colours added by the light-palette
        # template, so cached user CSS cannot leave light link/focus ink behind.
        css += '\n*:link, link, button.link { color: var(--accent-color); }\n*:focus-visible { outline-color: var(--accent-color); }\n'
        css += '.largo-attention { color: @error_color; -gtk-icon-palette: warning @error_color, error @error_color; }\n'
        candidate, errors = Gtk.CssProvider(), []
        # GTK evaluates media conditions per provider. libadwaita configures its
        # own provider, but our application-owned copy needs the same preference.
        dark = mode == 'dark' if record else self.app.get_style_manager().get_dark()
        candidate.set_property('prefers-color-scheme', Gtk.InterfaceColorScheme.DARK if dark else Gtk.InterfaceColorScheme.LIGHT)
        candidate.connect('parsing-error', lambda provider, section, error: errors.append(str(error)))
        candidate.load_from_string(css)
        if errors:
            raise ValueError('Largo appearance could not be refreshed: ' + errors[0])
        display = Gdk.Display.get_default()
        # This display exists only in the Largo process. It overrides GTK's
        # stale startup user-CSS colour variables, without affecting other apps.
        Gtk.StyleContext.add_provider_for_display(display, candidate, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        if self.provider is not None:
            Gtk.StyleContext.remove_provider_for_display(display, self.provider)
        self.provider = candidate
        manager = self.app.get_style_manager()
        manager.set_color_scheme((Adw.ColorScheme.FORCE_DARK if mode == 'dark' else Adw.ColorScheme.FORCE_LIGHT)
                                 if record else Adw.ColorScheme.DEFAULT)
