"""Read-only, exact-build advanced runtime enrollment; never execute app code.

Known bytes are a compatibility allowlist, not a vendor signature or live UI test.
Keep the historical protocol paths: adopting these runtimes requires no profile,
document, launcher, permission or palette-data copying. Recheck on each operation.
"""
import configparser
import copy
import hashlib
import json
import os
from pathlib import Path
import shlex

APPS = ('wordcraft', 'opencode-desktop')
SYSTEM_APPLICATIONS = (Path('/usr/local/share/applications'), Path('/usr/share/applications'))
WORDCRAFT = 'ai.storyteller.wordcraft'
WORDCRAFT_HASHES = {
    'wordcraft': '5fca7d71487fee395d88989eccac858a5f2a998d2d8c0974aad913518e24c4a4',
    'wordcraft-cli': '8b419dc27279e89eb897cc2fa09aad35555545c11ee7c9450c0a87776df9a771',
}
OPENCODE_HASHES = {
    'resources/app.asar': '509f014589de510a6262ac1fa0615e81fcdf877b824ec446be446f6210090650',
    'ai.opencode.desktop': '008c5cf72df686019c818d2cb0570df8137b49aa5dae64dcf017ea2656c5b7ac',
}
OPENCODE_ASAR = 'be47282f938347123ab2d3e117b3d2a0bd9de34b53b7057ceafe69e24d3f46a2'
OPENCODE_WRAPPER = '1c15d1fb899a0f6b9cc439e3eaf2aa8e20ced71d3e87b122fc9fa64f2dc1c6bc'
DATA_PATHS = {
    'wordcraft': '.var/app/ai.storyteller.wordcraft/config/wordcraft/project-largo.json',
    'opencode-desktop': '.local/state/noctalia/application-themes/opencode-desktop.json',
}


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def ini(path):
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str
    with Path(path).open() as stream:
        parser.read_file(stream)
    return parser


def desktop(home, name, data_roots):
    candidates = [home / '.local/share/applications' / name]
    candidates += [Path(root) / 'exports/share/applications' / name for root in data_roots]
    candidates += [root / name for root in SYSTEM_APPLICATIONS]
    for path in candidates:
        if path.exists() or path.is_symlink():
            section = ini(path)['Desktop Entry']
            require(section.get('Type') == 'Application' and
                    section.get('Hidden', 'false').lower() == 'false', 'Disabled/non-application desktop entry')
            require(not section.get('TryExec'), 'Unreviewed TryExec route')
            require(section.get('DBusActivatable', 'false').lower() == 'false', 'Unreviewed D-Bus launch route')
            return path, shlex.split(section['Exec'])
    raise ValueError('No desktop launch route')


def verify_opencode(home, source):
    runtime = home / '.local/share/opencode-largo/runtime'
    require(runtime.is_dir(), 'No existing OpenCode Largo runtime')
    for relative, expected in OPENCODE_HASHES.items():
        require(digest(source / relative) == expected, 'OpenCode package changed: ' + relative)
    require(digest(runtime / 'resources/app.asar') == OPENCODE_ASAR, 'OpenCode adapted ASAR changed')
    require(digest(runtime / 'ai.opencode.desktop') == OPENCODE_HASHES['ai.opencode.desktop'],
            'OpenCode runtime executable changed')
    require(os.access(runtime / 'ai.opencode.desktop', os.X_OK), 'OpenCode runtime is not executable')
    for item in source.iterdir():
        children = [p for p in item.iterdir() if p.name != 'app.asar'] if item.name == 'resources' else [item]
        for child in children:
            if child.name == 'ai.opencode.desktop':
                continue
            target = runtime / child.relative_to(source)
            require(target.is_symlink() and target.resolve(strict=True) == child.resolve(strict=True),
                    'OpenCode runtime support link changed: ' + str(target))
    wrapper = home / '.local/bin/opencode-desktop-largo'
    require(digest(wrapper) == OPENCODE_WRAPPER and os.access(wrapper, os.X_OK),
            'OpenCode launch wrapper is not the reviewed fallback wrapper')
    # The reviewed wrapper uses these exact paths and reads this manifest. Never
    # trust a locally supplied hash list as the compatibility authority.
    expected = {str(source / key): value for key, value in OPENCODE_HASHES.items()}
    require(json.loads((runtime.parent / 'source-hashes.json').read_text()) == expected,
            'OpenCode wrapper source-hashes disagree with reviewed package')
    path, args = desktop(home, 'ai.opencode.desktop.desktop', ())
    require(args == [str(wrapper), '%U'], 'OpenCode desktop does not select the verified wrapper')
    return dict(runtime=str(runtime), launcher=str(path), version='1.19.4', protocol='largo-desktop-v1')


def verify_wordcraft(home, roots):
    path, args = desktop(home, WORDCRAFT + '.desktop', roots)
    require(len(args) > 2 and args[0] in ('flatpak', '/usr/bin/flatpak') and args[1] == 'run',
            'WordCraft requires a direct Flatpak launch route')
    require(WORDCRAFT in args[2:], 'WordCraft launcher identity mismatch')
    index = args.index(WORDCRAFT, 2)
    options = args[2:index]
    allowed = {'--file-forwarding', '--command=wordcraft', '--user', '--system'}
    require(all(a in allowed or a.startswith(('--branch=', '--arch=')) for a in options),
            'Unreviewed WordCraft launch options')
    require(len(options) == len(set(options)) and not {'--user', '--system'}.issubset(options),
            'Ambiguous WordCraft launch options')
    for prefix in ('--branch=', '--arch='):
        require(sum(a.startswith(prefix) for a in options) <= 1, 'Ambiguous WordCraft branch/architecture')
    branch = next((a.split('=', 1)[1] for a in options if a.startswith('--branch=')), None)
    arch = next((a.split('=', 1)[1] for a in options if a.startswith('--arch=')), 'x86_64')
    require(arch == 'x86_64', 'Unsupported WordCraft architecture')
    require(branch is None or (branch and all(c.isalnum() or c in '._-' for c in branch)),
            'Invalid WordCraft branch')
    # Preserve known MCP control/file-forwarding arguments, but do not attest
    # arbitrary document/profile/alternate binary arguments.
    suffix = args[index + 1:]
    if suffix[:2] == ['--control', '7981']:
        suffix = suffix[2:]
    require(suffix in ([], ['@@', '%F', '@@']), 'Unreviewed WordCraft application arguments')
    selected = list(roots)
    if '--user' in options:
        selected = selected[:1]
    elif '--system' in options:
        selected = selected[1:]
    deployment = None
    for root in selected:
        app = Path(root) / 'app' / WORDCRAFT
        candidate = app / arch / branch / 'active' if branch else app / 'current/active'
        if candidate.exists():
            deployment = candidate
            break  # A stock user install shadows a compatible system install.
    require(deployment is not None, 'No selected WordCraft Flatpak deployment')
    metadata = ini(deployment / 'metadata')
    app = metadata['Application']
    require(app['name'] == WORDCRAFT and app['command'] == 'wordcraft' and
            app['runtime'] == 'org.freedesktop.Platform/x86_64/26.08',
            'WordCraft deployment is not the reviewed Freedesktop 26.08 build')
    for name, expected in WORDCRAFT_HASHES.items():
        binary = deployment / 'files/bin' / name
        require(digest(binary) == expected and os.access(binary, os.X_OK),
                'WordCraft binary differs from the supported Largo build: ' + name)
    palette = '/var/config/wordcraft/project-largo.json'
    require(metadata.has_section('Environment') and
            dict(metadata['Environment']) == {'WORDCRAFT_PALETTE': palette},
            'WordCraft palette environment is missing')
    # Conservative: alternate sandbox environments need review. Read only
    # appearance-relevant override files, never Flatpak profiles or documents.
    for root in roots:
        for name in ('global', WORDCRAFT):
            override = Path(root) / 'overrides' / name
            if override.exists():
                data = ini(override)
                require(not data.has_section('Environment') or
                        dict(data['Environment']) in ({}, {'WORDCRAFT_PALETTE': palette}),
                        'WordCraft environment override requires review')
                require(not data.has_option('Context', 'unset-environment'),
                        'WordCraft unset-environment override requires review')
    return dict(runtime=str(deployment.resolve()), launcher=str(path), version='0.11.0',
                protocol='wordcraft-palette-v1')


def data_route(home, relative):
    target = home
    for part in Path(relative).parts:
        target /= part
        require(not target.is_symlink(), 'Redirected advanced palette data path: ' + str(target))
    require(not target.exists() or target.is_file(), 'Advanced palette target is not a regular file')


def detect(home=None, *, opencode_source=Path('/opt/OpenCode'), flatpak_roots=None):
    """Return independent fail-closed evidence without running apps or writing files.

    Explicit roots support distribution layouts and isolated tests. The OpenCode
    wrapper currently supports /opt/OpenCode only; alternate launchers need review.
    """
    home = Path.home() if home is None else Path(home)
    roots = tuple(map(Path, flatpak_roots)) if flatpak_roots is not None else (
        home / '.local/share/flatpak', Path('/var/lib/flatpak'))
    records = {}
    for name, verify in (('wordcraft', lambda: verify_wordcraft(home, roots)),
                         ('opencode-desktop', lambda: verify_opencode(home, Path(opencode_source)))):
        record = dict(verified=False, data_path=str(home / DATA_PATHS[name]),
                      data_migration='reuse-in-place', automatic_install=False)
        try:
            data_route(home, DATA_PATHS[name])
            record.update(verify(), verified=True)
        except (OSError, ValueError, KeyError, TypeError, configparser.Error) as error:
            record['reason'] = str(error)
        records[name] = record
    return records


def effective_config(home, config, **locations):
    """Context.config hook: overlay verified capabilities on a *copy* of config.

    Legacy caller flags for these two apps are revalidated, not inherited. Unknown
    entries and unrelated configuration survive. Explicit opt-out revokes both.
    No output data or enrollment journal is written by this read-only function.
    """
    result = copy.deepcopy(config)
    require(isinstance(result, dict), 'Integration configuration must be an object')
    flags = result.get('advanced_palette_capabilities', [])
    require(isinstance(flags, list) and all(isinstance(flag, str) for flag in flags),
            'advanced_palette_capabilities must be a string list')
    flags = [flag for flag in flags if flag not in APPS]
    if result.get('advanced_runtime_detection', True) is not False:
        flags += [name for name, record in detect(home, **locations).items() if record['verified']]
    result['advanced_palette_capabilities'] = flags
    return result
