#!/usr/bin/python3
"""Unprivileged account checks called by check-rpm.sh; no root RPM commands."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import tempfile


def run(args, **kwargs):
    result = subprocess.run(list(map(str, args)), text=True, capture_output=True, timeout=180, **kwargs)
    if result.returncode:
        raise RuntimeError('Account check failed:\n' + result.stdout + result.stderr)
    return result.stdout


def main():
    phase, root, home = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    payload = root / 'usr/share/project-largo'
    entry = payload / 'package_entry.py'
    env = dict(os.environ, HOME=str(home), GSETTINGS_BACKEND='memory',
               XDG_CONFIG_HOME=str(home / '.config'), XDG_DATA_HOME=str(home / '.local/share'),
               XDG_STATE_HOME=str(home / '.local/state'), XDG_CACHE_HOME=str(home / '.cache'),
               DBUS_SESSION_BUS_ADDRESS='unix:path=/nonexistent')
    state = home / '.local/state/oma-theme/gnome.json'
    original = '{"palette":"oma Catppuccin","previous_palette":"oma Largo"}\n'
    personal = home / '.config/qt6ct/qt6ct.conf'
    provenance = home / '.local/state/oma-theme/project-largo-install/provenance.json'
    if phase in ('first', 'interrupted'):
        started = time.monotonic()
        assert list(home.iterdir()) == [], 'RPM transaction modified account'
        assert (root / 'usr/bin/project-largo').is_file()
        state.parent.mkdir(parents=True)
        state.write_text(original)
        state.with_name('wallpapers.json').write_text('{"personal-memory":"preserve"}\n')
        personal.parent.mkdir(parents=True)
        personal.write_text('[Fonts]\ngeneral=Personal font\n')
        if phase == 'interrupted':
            code = '''import importlib.util, json, os, pathlib
p = pathlib.Path(''' + repr(str(payload / 'install.py')) + ''')
s = importlib.util.spec_from_file_location("interrupted_beta1", p)
m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
original = m.write
def stop_after_intent(path, data, mode, **kwargs):
    original(path, data, mode, **kwargs)
    if path.name == "progress.json" and path.parent.name == "transaction" and json.loads(data) == 2752:
        os._exit(77)
m.write = stop_after_intent
m.install(migrate_local=True, only_changed=True)
'''
            stopped = subprocess.run([sys.executable, '-B', '-c', code], env=env,
                                     capture_output=True, text=True, timeout=180)
            assert stopped.returncode == 77, stopped.stdout + stopped.stderr
            transaction = provenance.parent / 'transaction'
            assert json.loads((transaction / 'progress.json').read_text()) == 2752
            assert len(json.loads((transaction / 'journal.json').read_text())) > 6000
            (home / 'first-build.json').write_text(json.dumps({'package': json.loads((payload / 'package.json').read_text())}))
            print('PASS: retained actual Beta 1 transaction interrupted at item 2753')
            return
        if sys.argv[4:] == ['--gui']:
            display_directory = tempfile.TemporaryDirectory(prefix='largo-rpm-display-')
            runtime = Path(display_directory.name)
            gui_env = dict(env, GDK_BACKEND='broadway', BROADWAY_DISPLAY=':31',
                           XDG_RUNTIME_DIR=str(runtime), GTK_USE_PORTAL='0', GTK_A11Y='none')
            with subprocess.Popen(['/usr/bin/gtk4-broadwayd', '--address=127.0.0.1', '--port=0', ':31'],
                                  env=gui_env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) as server:
                try:
                    deadline = time.monotonic() + 15
                    while not list(runtime.glob('broadway*.socket')):
                        if server.poll() is not None:
                            raise RuntimeError('Private GTK display failed: ' + server.stderr.read().decode())
                        if time.monotonic() > deadline:
                            raise RuntimeError('Private GTK socket did not appear: ' + repr(list(runtime.iterdir())))
                        time.sleep(0.02)
                    code = 'import runpy; m=runpy.run_path(' + repr(str(entry)) + '); assert m["graphical_preparation"]()'
                    run([sys.executable, '-B', '-c', code], env=gui_env)
                finally:
                    server.terminate()
                    server.wait(timeout=10)
                    display_directory.cleanup()
        else:
            run([sys.executable, '-B', entry, '--prepare-user'], env=env)
        (home / 'first-build.json').write_text(provenance.read_text())
        print('First-account preparation seconds:', round(time.monotonic() - started, 3))
    elif phase == 'upgrade':
        before = json.loads((home / 'first-build.json').read_text())
        assert json.loads((payload / 'package.json').read_text())['build_id'] != before['package']['build_id']
        cached = home / '.config/oma-theme/picker.py'
        data = cached.read_bytes()
        cached.write_bytes(data + b'\n# personal source edit\n')
        rejected = subprocess.run([sys.executable, '-B', entry, '--prepare-user'], env=env,
                                  text=True, capture_output=True, timeout=180)
        assert rejected.returncode != 0
        assert b'personal source edit' in cached.read_bytes()
        cached.write_bytes(data)
        run([sys.executable, '-B', entry, '--prepare-user'], env=env)
        assert json.loads(provenance.read_text())['package']['build_id'] == json.loads((payload / 'package.json').read_text())['build_id']
        (home / '.config/oma-theme/engine.py').write_text('raise RuntimeError("stale cached engine executed")\n')
    elif phase == 'removed':
        assert not entry.exists()
        assert not (root / 'usr/bin/project-largo').exists()
        assert 'TryExec=/usr/bin/project-largo' in (home / '.local/share/applications/oma-themes.desktop').read_text()
        removed = subprocess.run([sys.executable, '-B', home / '.local/bin/project-largo', 'list'],
                                 env=env, text=True, capture_output=True, timeout=30)
        assert removed.returncode != 0 and 'RPM has been removed' in removed.stderr
    else:
        raise SystemExit('Unknown check phase')
    if phase != 'removed':
        assert len(run([sys.executable, '-B', entry, 'list'], env=env).splitlines()) == 21
        if json.loads((payload / 'package.json').read_text()).get('user_asset_layout') == 'system-v1':
            count = json.loads(provenance.read_text())['planned_files']
            assert count < 200, ('First-account write budget regressed', count)
            assert (root / 'usr/share/icons/Project-Largo-YAMIS/index.theme').is_file()
            assert (root / 'usr/share/icons/Project-Largo-Bibata/cursors/left_ptr').is_file()
            if phase == 'first':
                assert not (home / '.local/share/icons/yet-another-monochrome-icon-set').exists()
                assert not (home / '.local/share/project-largo/wallpapers').exists()
            print('Shared asset layout: account plan', count, 'files (budget <200)')
    assert state.read_text() == original
    assert 'Personal font' in personal.read_text()
    assert 'preserve' in state.with_name('wallpapers.json').read_text()
    print('PASS:', phase, 'account preparation, authoritative runtime and preserved settings')


if __name__ == '__main__':
    main()
