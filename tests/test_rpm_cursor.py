"""Actual packaged prepare in disposable homes with memory-backed settings."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

CODE = r'''
import importlib.util, json, shutil, sys
from pathlib import Path
from gi.repository import Gio
root = Path(sys.argv[1]) / 'payload'
source = Path(sys.argv[2])
home = Path.home()
root.mkdir()
shutil.copytree(source / 'src', root / 'src', ignore=shutil.ignore_patterns('__pycache__'))
for name in ('assets', 'bin', 'desktop', 'packaging'):
    (root / name).symlink_to(source / name, target_is_directory=True)
for name in ('install.py', 'package_entry.py', 'VERSION', 'SOURCE_ORIGINS.json', 'UPSTREAM_SNAPSHOT.json'):
    shutil.copy2(source / name, root / name)
(root / 'package.json').write_text(json.dumps(dict(user_asset_layout='system-v1', build_id='fixture-package', version='fixture')))
sys.path.insert(0, str(root / 'src'))
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
entry = load('fixture_entry', root / 'package_entry.py')
obj = Gio.Settings.new('org.gnome.desktop.interface')
obj.set_string('cursor-theme', 'Adwaita')
obj.set_int('cursor-size', 48)
mode = sys.argv[3]
state = home / '.local/state/oma-theme/appearance-install.json'
manifest = state.parent / 'project-largo-install/files.json'
if mode != 'fresh':
    # Reproduce the released RPM's unconditional migration/adoption behaviour.
    installer = load('legacy_installer', root / 'install.py')
    installer.install(migrate_local=True, only_changed=True)
    saved = state.read_bytes()
    assert obj.get_string('cursor-theme') == 'Adwaita'
    if mode == 'personal':
        obj.set_string('cursor-theme', 'PersonalCursor')
    if mode == 'gtk-personal':
        gtk = home / '.config/gtk-4.0/settings.ini'
        gtk.parent.mkdir(parents=True, exist_ok=True)
        gtk.write_text('[Settings]\ngtk-cursor-theme-name=PersonalCursor\n'.replace('\\n', '\n'))
    if mode == 'pending':
        marker = state.with_name('package-cursor-repair.json')
        marker.write_text('{"version":1,"status":"pending"}')
        gtk = home / '.config/gtk-3.0/settings.ini'
        gtk.parent.mkdir(parents=True, exist_ok=True)
        gtk.write_text('[Settings]\ngtk-cursor-theme-name=Project-Largo-Bibata\n'.replace('\\n', '\n'))
entry.prepare(root)
expected = 'PersonalCursor' if mode == 'personal' else ('Adwaita' if mode == 'gtk-personal' else 'Project-Largo-Bibata')
assert obj.get_string('cursor-theme') == expected, (mode, obj.get_string('cursor-theme'))
assert obj.get_int('cursor-size') == 48
if mode != 'fresh':
    assert state.read_bytes() == saved, 'Do not mutate installer-owned legacy baseline'
else:
    assert not any(item['path'] == str(state) for item in json.loads(manifest.read_text()))
if mode in ('fresh', 'upgrade', 'pending'):
    import appearance
    for version in (3, 4):
        text = (home / f'.config/gtk-{version}.0/settings.ini').read_text()
        assert appearance.ini_value(text, 'gtk-cursor-theme-name') == 'Project-Largo-Bibata'
# Repeat preparation exercises ownership preflight after repair, not just selection.
entry.prepare(root)
assert obj.get_string('cursor-theme') == expected
if mode in ('fresh', 'upgrade', 'pending'):
    obj.set_string('cursor-theme', 'Adwaita')  # deliberate later choice
    entry.prepare(root)
    assert obj.get_string('cursor-theme') == 'Adwaita', 'Do not repeatedly re-enroll the cursor'
'''


class PackageCursor(unittest.TestCase):
    def test_fresh_and_legacy_default_enrollment_preserve_personal_choices(self):
        for mode in ('fresh', 'upgrade', 'personal', 'gtk-personal', 'pending'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temporary:
                home = Path(temporary) / 'home'
                home.mkdir()
                env = dict(os.environ, HOME=str(home), GSETTINGS_BACKEND='memory',
                           XDG_CONFIG_HOME=str(home / '.config'), XDG_DATA_HOME=str(home / '.local/share'),
                           XDG_STATE_HOME=str(home / '.local/state'), XDG_CACHE_HOME=str(home / '.cache'))
                result = subprocess.run([sys.executable, '-B', '-c', CODE, temporary, str(ROOT), mode],
                                        env=env, capture_output=True, text=True, timeout=60)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
