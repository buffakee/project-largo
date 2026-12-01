"""Targeted retries preserve successful apps and never reapply the desktop."""
import contextlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import engine
import integrations


class Results(unittest.TestCase):
    def test_retry_only_unresolved_targets_and_failed_legacy_hooks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / 'state'
            state.mkdir()
            hooks = {
                'kitty': dict(ok=True), 'spotify': dict(ok=False, detail='failed'),
                'integration:zen:bad': dict(ok=False, state='Failed', app='zen', target='zen:bad'),
                'integration:zed:good': dict(ok=True, state='Restart required', app='zed', target='zed:good'),
                'integration:qt6:good': dict(ok=True, state='Ready', app='qt6', target='qt6:good')}
            (state / 'gnome.json').write_text(json.dumps(dict(palette='oma Largo', desktop='gnome', hooks=hooks)))
            observations = {key: dict(value) for key, value in hooks.items() if key.startswith('integration:')}
            observations['integration:zen:bad'].update(state='Setup needed', ok=True)
            observations['integration:zed:good']['state'] = 'Ready'
            repaired = {'integration:zen:bad': dict(ok=True, state='Restart required', app='zen', target='zen:bad')}
            with patch.object(engine, 'HOME', root), patch.object(engine, 'STATE', state), \
                 patch.object(engine, 'integration_observations', return_value=observations), \
                 patch.object(engine, 'refresh_integrations', return_value=repaired) as retry, \
                 patch.object(engine, 'refresh_apps', return_value={'spotify': dict(ok=True)}) as legacy, \
                 patch.object(engine, 'shell_status', return_value={'active': True}), \
                 patch.object(engine, 'palette_mode', return_value='dark'), \
                 patch.object(engine, 'apply') as apply:
                report = engine.refresh_results(retry=True)
            retry.assert_called_once_with('oma Largo', target_keys={'zen:bad'})
            legacy.assert_called_once_with(mode='dark', only={'spotify'})
            apply.assert_not_called()
            self.assertEqual(report['palette'], 'oma Largo')
            self.assertEqual(report['hooks']['kitty'], {'ok': True})
            self.assertEqual(report['hooks']['integration:zed:good']['state'], 'Ready')
            self.assertEqual(report['result']['reopen'], ['Zen'])

    def test_status_refresh_never_runs_mutating_hooks(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            (state / 'gnome.json').write_text('{"palette":"oma Largo","hooks":{}}')
            with patch.object(engine, 'STATE', state), \
                 patch.object(engine, 'integration_observations', return_value={}), \
                 patch.object(engine, 'refresh_integrations') as retry, patch.object(engine, 'refresh_apps') as hooks, \
                 patch.object(engine, 'shell_status', return_value={'active': True}):
                engine.refresh_results()
            retry.assert_not_called()
            hooks.assert_not_called()


class TargetFiltering(unittest.TestCase):
    def test_actual_dispatch_skips_other_profiles_and_blocks_pending_journal(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            context = integrations.Context(home, processes=lambda _: [])
            targets = [dict(key='zen:' + name, profile=str(home / name), backend='native') for name in ('bad', 'good')]
            registry = {t['key']: dict(app='zen', target=t, palette='oma Largo') for t in targets}
            integrations.atomic(context.state / 'enrolled.json', integrations.json_bytes(registry))
            touched = []
            class Adapter:
                name, names, restart_required = 'zen', (), False
                discover = lambda self: targets
                guard = lambda self, target: None
                profile_lock = lambda self, target: contextlib.nullcontext()
                restart_signature = lambda self, target: None
                activation_ready = lambda self, target: True
                def inspect(self, target, artifacts, palette):
                    return integrations.result('zen', target['key'], 'Ready' if Path(target['profile']).is_file() else 'Setup needed', 'fixture')
                def enroll(self, target, tx, artifacts, palette):
                    touched.append(target['key'])
                    tx.write(Path(target['profile']), b'palette')
            with patch('integration_apps.adapters', return_value=[Adapter()]):
                result = integrations.execute(context, 'apply', palette='oma Largo', target_keys={'zen:bad'}, enrolled_only=True)
            self.assertFalse(result['failed'], result)
            self.assertEqual(touched, ['zen:bad'])
            self.assertFalse((home / 'good').exists())
            self.assertEqual(context.registry()['zen:good'], registry['zen:good'])
            pending = context.state / 'operations/9999999999999999999/manifest.json'
            integrations.atomic(pending, integrations.json_bytes(dict(key='zen:bad', status='pending',
                                files=[{'fixture': 'interrupted'}], trees=[], settings=[])))
            with patch('integration_apps.adapters', return_value=[Adapter()]):
                result = integrations.execute(context, 'apply', palette='oma Largo', target_keys={'zen:bad'}, enrolled_only=True)
            self.assertTrue(result['failed'])
            self.assertTrue(result['results'][0]['recovery_required'])
            self.assertEqual(touched, ['zen:bad'])
