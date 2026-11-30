#!/usr/bin/python3
"""Build native Qt probes and test journaled setup in temporary homes only.

Requires Qt5/Qt6 Widgets headers/libraries, C++, native Noctalia, and qt5ct/qt6ct
plugins. --package-root permits inspection of signature-verified extracted RPMs
without installing packages. No live application, profile, session or settings
are changed. Missing requested dependencies are failures, never silent passes.
"""
import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import qt_support
import qt_launch
import integrations
import integration_apps
from renderer import NoctaliaRenderer


def run(args, **kwargs):
    return subprocess.run(list(map(str, args)), check=True, capture_output=True, text=True, timeout=90, **kwargs).stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package-root', type=Path)
    args = parser.parse_args()
    root = args.package_root or Path('/')
    compiler = shutil.which('c++')
    if not compiler:
        raise SystemExit('Install a C++ compiler for native Qt checks')
    with tempfile.TemporaryDirectory(prefix='largo-native-qt-') as temporary:
        base = Path(temporary)
        for major in (5, 6):
            plugin = qt_support.plugin(major, (root / 'usr/lib64', root / 'usr/lib'))
            if plugin is None:
                raise SystemExit(f'Missing Qt{major} platform-theme plugin; install qt{major}ct')
            probe = base / ('probe' + str(major))
            headers = root / f'usr/include/qt{major}'
            if headers.is_dir():
                flags = [f'-I{headers}', *[f'-I{headers}/Qt{component}' for component in ('Widgets', 'Gui', 'Core')]]
                flags += [f'/usr/lib64/libQt{major}{component}.so.{major}' for component in ('Widgets', 'Gui', 'Core')]
            else:
                flags = shlex.split(run(['pkg-config', '--cflags', '--libs', f'Qt{major}Widgets']))
            run([compiler, '-std=c++17', '-fPIC', ROOT / 'tools/qt-probe.cpp', '-o', probe, *flags])
            if qt_support.qt_major(probe) != major:
                raise AssertionError('ELF application discovery failed')
            home = base / f'home{major}'
            home.mkdir()
            context = integrations.Context(home, processes=lambda names: [])
            helper = home / '.config/oma-theme/qt_launch.py'
            helper.parent.mkdir(parents=True)
            helper.write_bytes((ROOT / 'src/qt_launch.py').read_bytes())
            # Enroll a real ELF Widgets application's desktop entry, including
            # an action. The resulting Exec is what every native probe uses.
            entry = home / '.local/share/applications/largo-qt-probe.desktop'
            entry.parent.mkdir(parents=True)
            entry.write_text('[Desktop Entry]\nType=Application\nName=Probe\n'
                             f'Exec={probe}\nActions=new;\n\n[Desktop Action new]\nExec={probe}\n')
            env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / '.config'),
                       XDG_DATA_HOME=str(home / '.local/share'), XDG_CACHE_HOME=str(home / '.cache'),
                       XDG_STATE_HOME=str(home / '.local/state'), XDG_CURRENT_DESKTOP='GNOME',
                       QT_QPA_PLATFORM='offscreen', QT_PLUGIN_PATH=str(plugin.parent.parent),
                       LD_LIBRARY_PATH=str(root / 'usr/lib64'),
                       GSETTINGS_BACKEND='memory', DBUS_SESSION_BUS_ADDRESS='unix:path=/nonexistent')
            for name in ('QT_QPA_PLATFORMTHEME', 'QT_STYLE_OVERRIDE'):
                env.pop(name, None)
            original = entry.read_bytes()
            operations = []
            definitions = sorted((ROOT / 'assets/noctalia/palettes').glob('oma *.json'))
            for source in [*definitions, None, False]:
                if source is None or source is False:
                    selected = 'Vanilla Gnome' if source is None else 'Vanilla Gnome Dark'
                    colors = qt_support.neutral(source is False)
                else:
                    selected = source.stem
                    render_dir = base / ('render' + str(major))
                    render_dir.mkdir(exist_ok=True)
                    _, artifacts = NoctaliaRenderer().render(json.loads(source.read_text()),
                        [ROOT / 'assets/noctalia/templates/roles-zed-terminal.json'], render_dir)
                    colors = json.loads(artifacts[0])['palette']
                artifacts = {home / '.local/state/project-largo/rendered/zed-terminal.json':
                             json.dumps({'palette': colors}).encode()}
                # Isolate dependency/discovery and icon reads. Native plugin
                # loading, QSettings, Fusion and QPalette are not mocked.
                with patch.object(qt_support, 'plugin', return_value=plugin), \
                     patch.object(integration_apps.QtApplication, 'icon_theme', return_value='Adwaita'):
                    result = integrations.execute(context, 'setup' if not operations else 'apply',
                                                  app='qt' + str(major), enrolled_only=bool(operations),
                                                  artifacts=artifacts, palette=selected)
                if result['failed']:
                    raise AssertionError(result)
                operation = result['results'][0].get('operation')
                if operation and operation not in operations:
                    operations.append(operation)
                command = shlex.split(qt_support.parse(entry.read_text())['Desktop Entry']['Exec'])
                native = subprocess.run(command, env=env, capture_output=True, text=True, check=True, timeout=30)
                values = json.loads(native.stdout)
                expected = {'window': colors['background'], 'text': colors['foreground'],
                            'base': colors['background'], 'selection': colors['selection_background'],
                            'selected_text': colors['selection_foreground'], 'disabled_text': colors['muted']}
                if values['style'].lower() != 'fusion' or any(values[k] != v.lower() for k, v in expected.items()):
                    raise AssertionError((major, selected, values, expected, native.stderr))
                print(f'Qt{major}: {selected} PASS (native Fusion/QPalette through enrolled launcher)')
            for operation in reversed(operations):
                integrations.restore(context, operation)
            if entry.read_bytes() != original:
                raise AssertionError('Launcher restoration failed')
            niri = qt_launch.environment(dict(env, XDG_CURRENT_DESKTOP='niri'), major)
            if 'QT_QPA_PLATFORMTHEME' in niri or 'QT_STYLE_OVERRIDE' in niri:
                raise AssertionError('Non-GNOME launcher environment modified')
            print(f'Qt{major}: journal restoration and non-GNOME routing PASS')
    print('PASS: isolated native Qt5/Qt6 checks; no live desktop or Flatpak claim')


if __name__ == '__main__':
    main()
