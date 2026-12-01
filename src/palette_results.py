"""Plain-language presentation shared by picker results and diagnostic CLI."""
NAMES = {'libreoffice': 'LibreOffice', 'zen': 'Zen', 'obsidian': 'Obsidian', 'zotero': 'Zotero',
         'zed': 'Zed', 'ptyxis': 'Terminal', 'text-editor': 'Text Editor', 'qt5': 'Qt 5 apps',
         'qt6': 'Qt 6 apps', 'gtk-support': 'Flatpak app appearance', 'gnome-launchers': 'App launchers',
         'wordcraft': 'WordCraft', 'opencode-desktop': 'OpenCode', 'gdm': 'Login screen',
         'icons': 'Icons', 'kitty': 'Kitty', 'codex': 'Codex', 'spotify': 'Spotify', 'btop': 'btop',
         'refresh': 'App theme updates'}


def app_name(key):
    return NAMES.get(key, key.replace('-', ' ').capitalize())


def toolkit_groups(rows):
    """Keep per-target recovery while presenting toolkits, not adapter internals."""
    names = ('GTK 3', 'GTK 4', 'Qt 5', 'Qt 6', 'App-specific themes', 'Desktop appearance')
    groups = {name: [] for name in names}
    for row in rows:
        if row['app'] == 'gdm':
            continue
        group = {'gtk-support': 'GTK 3', 'gnome-launchers': 'GTK 3',
                 'ptyxis': 'GTK 4', 'text-editor': 'GTK 4', 'qt5': 'Qt 5', 'qt6': 'Qt 6',
                 'icons': 'Desktop appearance'}.get(row['app'], 'App-specific themes')
        groups[group].append(row)
    return [dict(name=name, rows=groups[name], attention=sum(
        row['state'] not in ('Ready', 'Not installed', 'Restart required') for row in groups[name]))
        for name in names if groups[name] or name in ('GTK 3', 'GTK 4')]


def palette_name(name):
    return {'Vanilla Gnome': 'GNOME default (light)', 'Vanilla Gnome Dark': 'GNOME default (dark)'}.get(name, name.removeprefix('oma '))


def friendly_state(state):
    return {'Not installed': 'Not installed — skipped', 'Setup needed': 'Setup needed',
            'Open app once': 'Open this app first', 'Restart required': 'Reopen this app',
            'Close app and retry': 'Close this app, then retry',
            'Administrator setup required': 'Optional administrator setup',
            'Failed': 'Could not finish', 'Ready': 'Up to date'}.get(state, state)


def summary(record):
    reopen, attention, rows = [], [], []
    for key, hook in record.get('hooks', {}).items():
        identifier = hook.get('app') or (key.split(':', 2)[1] if key.startswith('integration:') else key)
        state = hook.get('state') or ('Failed' if not hook.get('ok', True) else
                                     'Close app and retry' if hook.get('pending') else 'Ready')
        row = dict(app=identifier, name=app_name(identifier), state=state,
                   target=hook.get('target', key.removeprefix('integration:')), detail=hook.get('detail', ''),
                   legacy=not key.startswith('integration:'))
        rows.append(row)
        if state == 'Restart required':
            reopen.append(row['name'])
        elif state not in ('Ready', 'Not installed'):
            attention.append(row['name'])
    if (record.get('desktop') == 'gnome' and record.get('palette') not in ('Vanilla Gnome', 'Vanilla Gnome Dark')
            and not record.get('shell_extension', {}).get('active', True)):
        attention.append('GNOME desktop theme')
    reopen, attention = sorted(set(reopen)), sorted(set(attention))
    refreshing = record.get('operation_state') == 'refreshing'
    title = ('Applied · app updates unfinished' if refreshing else 'Applied · some items need attention' if attention
             else 'Applied · reopen apps to finish' if reopen else 'Applied')
    return dict(title=title, palette=palette_name(record.get('palette', '')),
                reopen=reopen, attention=attention, rows=rows, refreshing=refreshing)


def app_instruction(row):
    name, state = app_name(row['app']), row['state']
    return {
        'Ready': 'The current appearance files and settings are in place.',
        'Not installed': 'This optional app is not installed. No action is needed.',
        'Open app once': f'Open {name} and finish its initial setup. Close it, then try again.',
        'Restart required': f'Fully quit {name}, then open it again to load the new colours.',
        'Close app and retry': f'Close {name}, then choose Retry to finish its theme setup.',
        'Administrator setup required': ('Login-screen theming is optional and needs administrator setup.'
                                          if row['app'] == 'gdm' else 'An additional system component is needed. Open Details for installation instructions.'),
        'Setup needed': ('The login-screen update has not been confirmed yet. Refresh its status or review details.'
                         if row['app'] == 'gdm' else
                         'Qt appearance support is not ready. Use Set up app themes to check required components, then reopen your Qt apps.'
                         if row['app'] in ('qt5', 'qt6') else
                         'Some appearance settings are missing or out of date. Choose Retry to check them.'),
        'Failed': 'This update could not finish. Review Details, then retry after resolving the reported issue.',
    }.get(state, row.get('detail', ''))
