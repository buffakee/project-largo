"""Targeted retries preserve successful apps and never reapply the desktop."""
import contextlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import io
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import engine
import integrations


class Results(unittest.TestCase):
    def test_apply_retries_unresolved_targets_once_without_touching_ready_or_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            context = integrations.Context(home)
            integrations.atomic(context.state / 'enrolled.json', b'{"ptyxis:one":{"app":"ptyxis"}}')
            rows = [integrations.result(app, key, state, 'fixture', **extra) for app, key, state, extra in (
                ('ptyxis', 'ptyxis:one', 'Setup needed', {}),
                ('zed', 'zed:ready', 'Ready', {}),
                ('zen', 'zen:locked', 'Close app and retry', {}),
                ('gdm', 'gdm:one', 'Setup needed', {}),
                ('zotero', 'zotero:recovery', 'Failed', {'recovery_required': True}))]
            first = dict(results=rows, failed=True)
            second = dict(results=[integrations.result('ptyxis', 'ptyxis:one', 'Ready', 'repaired')], failed=False)
            with patch.object(engine, 'HOME', home), patch.object(integrations, 'execute', side_effect=[first, second]) as execute:
                result = engine.refresh_integrations('oma Largo')
            self.assertEqual(execute.call_count, 2)
            self.assertEqual(execute.call_args.kwargs['target_keys'], {'ptyxis:one'})
            self.assertTrue(execute.call_args.kwargs['published'])
            self.assertEqual(result['integration:ptyxis:one']['state'], 'Ready')
            self.assertEqual(result['integration:zotero:recovery']['state'], 'Failed')

    def test_apply_does_not_loop_on_persistent_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            context = integrations.Context(home)
            integrations.atomic(context.state / 'enrolled.json', b'{"ptyxis:one":{"app":"ptyxis"}}')
            report = dict(results=[integrations.result('ptyxis', 'ptyxis:one', 'Failed', 'persistent')], failed=True)
            with patch.object(engine, 'HOME', home), patch.object(integrations, 'execute', return_value=report) as execute:
                result = engine.refresh_integrations('oma Largo')
            self.assertEqual(execute.call_count, 2)
            self.assertEqual(result['integration:ptyxis:one']['state'], 'Failed')

    def test_existing_login_screen_match_never_authenticates(self):
        import integration_apps
        import gdm_client
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            context = integrations.Context(home)
            key = 'gdm:system:' + str(home)
            integrations.atomic(context.state / 'enrolled.json', integrations.json_bytes({key:dict(app='gdm', admin_operation='123')}))
            args = SimpleNamespace(action='admin-setup', app='gdm', json=True)
            e = SimpleNamespace(selection=lambda: {'palette':'Vanilla Gnome'})
            output = io.StringIO()
            with patch.object(integration_apps.GDM, 'discover', return_value=[dict(key=key)]), \
                 patch.object(integration_apps.GDM, 'inspect', return_value={'state':'Ready'}), \
                 patch.object(gdm_client, 'request', return_value=({'palette':'Vanilla Gnome'}, None)), \
                 patch.object(context, 'runner', side_effect=AssertionError('No privileged command allowed')) as runner, \
                 contextlib.redirect_stdout(output):
                self.assertEqual(integrations.dispatch(args, context, e), 0)
            runner.assert_not_called()
            self.assertIn('No administrator authentication', json.loads(output.getvalue())['message'])
            self.assertEqual(context.registry()[key]['admin_operation'], '123')
            self.assertEqual(json.loads((home / '.local/state/project-largo/gdm/request.json').read_text())['palette'], 'Vanilla Gnome')

    def test_missing_login_screen_helper_still_requires_authenticated_install(self):
        import integration_apps
        import gdm_client
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            context = integrations.Context(home)
            key = 'gdm:system:' + str(home)
            args = SimpleNamespace(action='admin-setup', app='gdm', json=True)
            e = SimpleNamespace(selection=lambda: {'palette':'Vanilla Gnome'})
            with patch.object(integration_apps.GDM, 'discover', return_value=[dict(key=key)]), \
                 patch.object(integration_apps.GDM, 'inspect', return_value={'state':'Administrator setup required'}), \
                 patch.object(gdm_client, 'request', return_value=({'palette':'Vanilla Gnome'}, None)), \
                 patch.object(context, 'runner', side_effect=PermissionError('fixture: authentication denied')) as runner:
                with self.assertRaises(PermissionError):
                    integrations.dispatch(args, context, e)
            self.assertEqual(runner.call_args.args[0][0], '/usr/bin/pkexec')
            self.assertFalse((home / '.local/state/project-largo/gdm/request.json').exists())
            self.assertEqual(context.registry(), {})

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
