"""Exercise real apply/recover wrappers across process exits, with a fake dconf."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

WORKER = r'''
import contextlib, io, json, os, sys, types
from pathlib import Path
from unittest.mock import patch
from gi.repository import Gio, GLib
import engine as e
root, phase = Path(sys.argv[1]), sys.argv[2]
e.HOME, e.STATE = root, root / 'state'
e.INSTALL = e.STATE / 'baseline'
e.NOCTALIA = e.ROOT.parent / 'assets/noctalia'
store = root / 'fake-dconf.json'
if not store.exists(): store.write_text('{}')
class Settings:
    def __init__(self, schema):
        self.schema = schema
        self.native = Gio.Settings.new(schema) if schema != 'org.gnome.shell.extensions.user-theme' else None
        self.props = self.native.props if self.native else None
    def get_user_value(self, key):
        value = json.loads(store.read_text()).get(self.schema, {}).get(key)
        return GLib.Variant.parse(None, value, None, None) if value is not None else None
    def get_value(self, key):
        return self.get_user_value(key) or (self.native.get_default_value(key) if self.native else GLib.Variant('s', ''))
    def get_string(self, key): return self.get_value(key).unpack()
    def set_value(self, key, value):
        data = json.loads(store.read_text()); data.setdefault(self.schema, {})[key] = value.print_(True)
        e.palette_operations.durable_write(store, e.palette_operations.encoded(data)); return True
    def reset(self, key):
        data = json.loads(store.read_text()); data.setdefault(self.schema, {}).pop(key, None)
        e.palette_operations.durable_write(store, e.palette_operations.encoded(data))
objects = {schema:Settings(schema) for schema in (e.SCHEMA, 'org.gnome.desktop.background', 'org.gnome.shell.extensions.user-theme')}
e.settings_objects = lambda: objects
load = e.load_module
def module(name, path):
    result = load(name, path)
    if Path(path).name == 'wallpaper.py': result.settings = lambda: objects['org.gnome.desktop.background']
    return result
e.load_module = module
css = root / '.config/gtk-4.0/noctalia.css'
entry = css.with_name('gtk.css')
if not entry.exists():
    entry.parent.mkdir(parents=True); entry.write_text('@import url("noctalia.css");\n')
def stage(name, directory, desktop='gnome'):
    Path(directory).mkdir(parents=True, exist_ok=True)
    (Path(directory)/'gnome-shell.css').write_text('/* synthetic shell palette */')
    outputs = {css: ('/* '+name+' */').encode()}
    if phase == 'planning' and name == 'oma Bubblegum':
        config = root / 'personal-config.json'
        text = e.planned_text(config)
        config.write_text('{"personal":"concurrent edit"}')
        outputs[config] = text.encode()
    return outputs, {'primary':'#91ad85'}, {'text':7}
e.stage_palette, e.validate_css = stage, lambda *a, **kw: None
e.shell_status = lambda: {'active':True}
e.refresh_apps, e.refresh_integrations = lambda *a, **kw: {}, lambda *a, **kw: {}
with contextlib.redirect_stdout(io.StringIO()):
    if phase == 'recover':
        assert not e.operation_status()['busy']
        result = e.recover_palette()
    else:
        e.apply('oma Largo')
        if phase == 'resume': e.apply('Vanilla Gnome Dark')
        expected = dict(selection=json.loads((e.STATE/'gnome.json').read_text()),
                        settings=json.loads(store.read_text()), css=css.read_text(),
                        suspended=(e.STATE/'vanilla-suspended/applied.json').exists())
        (root/'expected.json').write_text(json.dumps(expected))
        if phase == 'planning':
            (root/'personal-config.json').write_text('{"personal":"original"}')
            try: e.apply('oma Bubblegum')
            except ValueError as error: assert 'since planning' in str(error), error
            else: raise AssertionError('Stale configuration plan was accepted')
            assert e.operation_status() is None
            assert json.loads((root/'personal-config.json').read_text()) == {'personal':'concurrent edit'}
            result = {'action':'restored'}
        elif phase == 'failure':
            appearance = e.appearance
            def fail(*a): appearance(*a); raise ValueError('injected after desktop settings')
            with patch.object(e, 'appearance', fail):
                try: e.apply('oma Bubblegum')
                except ValueError: pass
                else: raise AssertionError('Expected failure')
            assert e.operation_status() is None
            result = {'action':'restored'}
        else:
            atomic, remove = e.atomic, e.remove
            def write(path, value, *a, **kw):
                changed = atomic(path, value, *a, **kw)
                if phase == 'custom' and Path(path) == css: os._exit(77)
                if phase == 'vanilla' and Path(path) == e.STATE/'vanilla-suspended/applied.json': os._exit(77)
                return changed
            def delete(path):
                changed = remove(path)
                if phase == 'resume' and Path(path) == e.STATE/'vanilla-suspended/applied.json': os._exit(77)
                return changed
            e.atomic, e.remove = write, delete
            if phase == 'refresh': e.refresh_integrations = lambda *a, **kw: os._exit(77)
            e.apply('Vanilla Gnome' if phase == 'vanilla' else 'oma Bubblegum')
            raise AssertionError('Expected process exit')
print(json.dumps(result))
'''


class PaletteFlow(unittest.TestCase):
    def run_worker(self, root, phase):
        return subprocess.run([sys.executable, '-B', '-c', WORKER, str(root), phase],
                              env=dict(os.environ, GSETTINGS_BACKEND='memory', PYTHONPATH=str(ROOT / 'src')),
                              capture_output=True, text=True, timeout=60)

    def test_custom_vanilla_resume_and_post_commit_crash(self):
        for phase in ('custom', 'vanilla', 'resume', 'refresh', 'failure', 'planning'):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                first = self.run_worker(root, phase)
                self.assertEqual(first.returncode, 0 if phase in ('failure', 'planning') else 77, first.stdout + first.stderr)
                expected = json.loads((root / 'expected.json').read_text())
                if phase not in ('failure', 'planning'):
                    second = self.run_worker(root, 'recover')
                    self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
                    self.assertEqual(json.loads(second.stdout)['action'], 'kept-applied' if phase == 'refresh' else 'restored')
                saved = json.loads((root / 'state/gnome.json').read_text())
                if phase == 'refresh':
                    self.assertEqual(saved['palette'], 'oma Bubblegum')
                    self.assertTrue(saved['refresh_interrupted'])
                else:
                    self.assertEqual(saved, expected['selection'])
                    # Compare backend semantics, retaining unrelated empty schema containers.
                    actual = json.loads((root / 'fake-dconf.json').read_text())
                    self.assertEqual({k:v for k,v in actual.items() if v}, {k:v for k,v in expected['settings'].items() if v})
                    self.assertEqual((root / '.config/gtk-4.0/noctalia.css').read_text(), expected['css'])
                    self.assertEqual((root / 'state/vanilla-suspended/applied.json').exists(), expected['suspended'])
                self.assertFalse((root / 'state/palette-operation').exists())
