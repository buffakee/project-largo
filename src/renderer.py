"""Largo renderer boundary. Noctalia is a backend, not the integration registry."""
import json
from pathlib import Path
import re
import subprocess


def gtk_css(text, tokens, mode, major=4):
    """Finish the same GTK artifact for publication and isolated previews."""
    if mode == 'light':
        text += f'''\n/* Light-palette ink accents; retain pastel filled actions. */
@define-color accent_color {tokens['terminal_normal_magenta']};
@define-color link_color {tokens['terminal_normal_magenta']};
@define-color visited_link_color {tokens['terminal_normal_blue']};
@define-color theme_selected_bg_color {tokens['primary']};
*:link, link, button.link {{ color: {tokens['terminal_normal_magenta']}; }}
*:visited {{ color: {tokens['terminal_normal_blue']}; }}
*:{'focus' if major == 3 else 'focus-visible'} {{ outline-color: {tokens['outline']}; }}
'''
        if major == 4:
            text += f":root {{ --accent-color: {tokens['terminal_normal_magenta']}; }}\n"
    return text


class NoctaliaRenderer:
    def render(self, definition, templates, directory):
        """Return (tokens, artifacts keyed by template index); never publish files."""
        mode = definition.get('_mode', 'dark')
        if mode not in ('dark', 'light'):
            raise ValueError('Palette _mode must be dark or light')
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        source = directory / 'input.json'
        source.write_text(json.dumps({'dark': definition['dark'], 'light': definition['dark']}))
        command = ['/usr/bin/noctalia', 'theme', '--theme-json', str(source),
                   '--' + mode, '--default-mode', mode]
        tokens = json.loads(subprocess.run(command, check=True, capture_output=True,
                                           text=True, timeout=120).stdout)
        if not all(isinstance(v, str) and re.fullmatch(r'#[\da-fA-F]{6}', v) for v in tokens.values()):
            raise ValueError('Renderer returned invalid palette tokens')
        for index, template in enumerate(templates):
            command += ['--render', f'{template}:{directory}/{index}-{Path(template).name}']
        subprocess.run(command, check=True, capture_output=True, text=True, timeout=120)
        artifacts = {i: (directory / f'{i}-{Path(t).name}').read_bytes() for i, t in enumerate(templates)}
        if any(b'{{' in value for value in artifacts.values()):
            raise ValueError('Renderer left unresolved template variables')
        return tokens, artifacts
