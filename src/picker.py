#!/usr/bin/python3
"""A native, single-instance GNOME picker for the shared Oma palettes."""
import json
from pathlib import Path
import subprocess
import threading
import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Adw, Gio, GLib, Gtk
import engine
import dependencies
import updates
import os
import palette_results
from picker_appearance import Appearance
from preview_ui import PreviewPane


class PalettePicker(Adw.Application):
    def __init__(self):
        Gtk.init()
        super().__init__(application_id='io.github.buff.OmaThemes', flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.window = None
        self.recovery_pending = None
        self.error_details = ''

    def do_activate(self):
        if self.window:
            self.window.present()
            return
        self.window = Adw.ApplicationWindow(application=self, title='Project Largo', default_width=1180, default_height=800)
        self.window.set_size_request(600, 600)
        self.window.connect('close-request', self.close_picker)
        layout = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        header = Adw.HeaderBar()
        self.update_button = Gtk.Button(label='Updates')
        self.update_button.connect('clicked', lambda _: self.open_updates())
        header.pack_start(self.update_button)
        self.undo = Gtk.Button(label='Previous palette')
        self.undo.connect('clicked', lambda _: self.apply('rollback'))
        self.undo.set_tooltip_text('Reapply the previous palette. This does not undo every app setting or restore a backup.')
        header.pack_start(self.undo)
        self.button = Gtk.Button(label='Apply theme', css_classes=['suggested-action'])
        self.button.connect('clicked', lambda _: self.apply('apply'))
        header.pack_end(self.button)
        menu = Gtk.MenuButton(icon_name='open-menu-symbolic', tooltip_text='More appearance settings')
        menu_content = Gtk.Box(spacing=4)
        menu_content.append(Gtk.Image(icon_name='open-menu-symbolic'))
        self.menu_badge = Gtk.Image(icon_name='dialog-warning-symbolic', css_classes=['largo-attention'], visible=False,
                                    tooltip_text='Appearance setup needs attention')
        menu_content.append(self.menu_badge)
        menu.set_child(menu_content)
        popover = Gtk.Popover()
        optional = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_start=8, margin_end=8, margin_top=8, margin_bottom=8)
        login = Gtk.Button(label='Login screen appearance…')
        self.login_menu_item = login
        login.connect('clicked', lambda _: (popover.popdown(), self.open_login_screen()))
        login_row = Gtk.Box(spacing=6)
        login.set_hexpand(True)
        login_row.append(login)
        self.login_badge = Gtk.Image(icon_name='dialog-warning-symbolic', css_classes=['largo-attention'], visible=False)
        login_row.append(self.login_badge)
        optional.append(login_row)
        self.error_menu_item = Gtk.Button(label='Last error details…', visible=False)
        self.error_menu_item.connect('clicked', lambda _: (popover.popdown(), self.show_error_details()))
        optional.append(self.error_menu_item)
        popover.set_child(optional)
        menu.set_popover(popover)
        header.pack_end(menu)
        layout.append(header)
        provenance = engine.HOME / '.local/state/oma-theme/project-largo-install/provenance.json'
        installation = json.loads(provenance.read_text()) if provenance.exists() else {}
        version = installation.get('version', 'development')
        if installation.get('package', {}).get('local_only'):
            version += ' · local RPM proof'
        explanation = Gtk.Label(label=f'Project Largo {version} · GNOME · GTK + Qt',
                                margin_top=12, margin_bottom=12, wrap=True)
        layout.append(explanation)
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE, css_classes=['boxed-list'],
                                margin_start=18, margin_end=18, margin_bottom=18)
        current = engine.selection()['palette']
        for name, path in engine.presets().items():
            row = Gtk.ListBoxRow()
            row.palette = name
            box = Gtk.Box(spacing=16, margin_start=16, margin_end=16, margin_top=13, margin_bottom=13)
            box.append(Gtk.Label(label=palette_results.palette_name(name), xalign=0, hexpand=True))
            palette = json.loads(path.read_text())['dark'] if path else {}
            if path is None:
                mode = 'Dark' if name == 'Vanilla Gnome Dark' else 'Light'
                box.append(Gtk.Label(label=f'Stock GNOME · {mode} · Adwaita icons\nKeeps your cursor',
                                     xalign=1, css_classes=['dim-label']))
            for key in (('mSurface', 'mSurfaceVariant', 'mOnSurface', 'mPrimary', 'mSecondary', 'mTertiary') if path else ()):
                role = {'mSurface': 'Background', 'mSurfaceVariant': 'Panels', 'mOnSurface': 'Text',
                        'mPrimary': 'Primary accent', 'mSecondary': 'Secondary accent', 'mTertiary': 'Extra accent'}[key]
                area = Gtk.DrawingArea(content_width=22, content_height=22, tooltip_text=role + ': ' + palette[key])
                color = tuple(channel / 255 for channel in engine.rgb(palette[key]))
                def draw(_area, context, width, height, color=color):
                    context.set_source_rgb(*color)
                    context.arc(width / 2, height / 2, min(width, height) / 2 - 1, 0, 6.283185)
                    context.fill()
                area.set_draw_func(draw)
                box.append(area)
            row.set_child(box)
            self.list.append(row)
            if name == current:
                self.list.select_row(row)
        scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER, child=self.list)
        content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6, vexpand=True)
        scroll.set_hexpand(True)
        content.append(scroll)
        self.preview = PreviewPane(engine)
        preview_scroll = Gtk.ScrolledWindow(vexpand=True, hexpand=True, min_content_width=300,
                                           hscrollbar_policy=Gtk.PolicyType.NEVER, child=self.preview)
        content.append(preview_scroll)
        layout.append(content)
        breakpoint = Adw.Breakpoint.new(Adw.BreakpointCondition.parse('max-width: 1000sp'))
        breakpoint.add_setter(content, 'orientation', Gtk.Orientation.VERTICAL)
        breakpoint.add_setter(self.preview.overlay, 'height-request', 180)
        breakpoint.add_setter(self.preview.note, 'visible', False)
        self.window.add_breakpoint(breakpoint)
        self.window.connect('destroy', lambda *_: self.preview.close())
        self.setup = Gtk.Button(label='Set up app themes')
        self.setup.connect('clicked', lambda _: (popover.popdown(), self.integrations('setup', background=True)))
        optional.prepend(self.setup)
        self.integration_controls = []
        self.row_controls = []
        self.integration_message = Gtk.Label(wrap=True, xalign=0)
        self.selection_label = Gtk.Label(wrap=True, margin_start=18, margin_end=18, margin_top=8)
        layout.append(self.selection_label)
        self.list.connect('row-selected', lambda *_: self.update_selection_label())
        self.list.connect('row-selected', lambda _, row: self.preview.select(row.palette) if row else None)
        if self.list.get_selected_row():
            self.preview.select(self.list.get_selected_row().palette)
        self.message = Gtk.Label(wrap=True, margin_start=18, margin_end=18, margin_top=8)
        layout.append(self.message)
        self.result_lines = Gtk.Label(wrap=True, margin_start=18, margin_end=18, margin_top=4, margin_bottom=14)
        layout.append(self.result_lines)
        actions = Gtk.Box(spacing=6, margin_start=18, margin_end=18, margin_top=8, margin_bottom=14, halign=Gtk.Align.CENTER)
        self.refresh_button = Gtk.Button(label='Recheck app theme status')
        self.retry_button = Gtk.Button(label='Retry app updates')
        self.details_button = Gtk.Button(label='App theme status')
        self.recover_button = Gtk.Button(label='Recover interrupted change', visible=False)
        self.refresh_button.connect('clicked', lambda _: (popover.popdown(), self.integrations('status', background=True)))
        self.retry_button.connect('clicked', lambda _: (popover.popdown(), self.apply('retry-failed')))
        self.details_button.connect('clicked', lambda _: (popover.popdown(), self.integrations('status')))
        self.recover_button.connect('clicked', lambda _: self.apply('recover'))
        for button in (self.details_button, self.refresh_button, self.retry_button):
            if button is self.details_button:
                status_row = Gtk.Box(spacing=6)
                button.set_hexpand(True)
                status_row.append(button)
                self.status_badge = Gtk.Image(icon_name='dialog-warning-symbolic', css_classes=['largo-attention'], visible=False)
                status_row.append(self.status_badge)
                optional.append(status_row)
            else:
                optional.append(button)
        actions.append(self.recover_button)
        actions.set_visible(False)
        self.recovery_actions = actions
        layout.append(actions)
        self.window.set_content(layout)
        self.appearance = Appearance(self, engine)
        self.show_result()
        try:
            self.result_monitor = Gio.File.new_for_path(str(engine.STATE)).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
            self.result_monitor.connect('changed', self.state_changed)
        except GLib.Error:
            self.result_monitor = None
        self.window.present()

    def close_picker(self, window):
        if any(getattr(self, name, False) for name in ('integration_busy', 'update_busy', 'apply_busy')):
            return True
        self.preview.close()
        return False

    def state_changed(self, monitor, file, other, event):
        names = {item.get_basename() for item in (file, other) if item is not None}
        if not names.intersection({'gnome.json', 'palette-operation'}):
            return
        if any(getattr(self, name, False) for name in ('apply_busy', 'integration_busy', 'update_busy')):
            return
        if not getattr(self, 'result_refresh_queued', False):
            self.result_refresh_queued = True
            GLib.idle_add(self.state_refresh)

    def state_refresh(self):
        self.result_refresh_queued = False
        self.show_result()
        return False

    def update_selection_label(self):
        row = self.list.get_selected_row()
        record = engine.applied_record()
        selected = palette_results.palette_name(row.palette) if row else 'None'
        applied = palette_results.palette_name(record['palette']) if record else 'None yet'
        self.selection_label.set_label('Selected: ' + selected + '   ·   Applied: ' + applied)

    def sync_controls(self):
        busy = any(getattr(self, key, False) for key in ('apply_busy', 'integration_busy', 'update_busy'))
        blocked = busy or bool(self.recovery_pending) or getattr(self, 'update_restart_pending', False)
        for button in (self.button, self.undo, self.setup, self.retry_button):
            button.set_sensitive(not blocked)
        self.list.set_sensitive(not blocked)
        self.retry_button.set_visible(not bool(self.recovery_pending))
        self.retry_button.set_sensitive(not blocked and getattr(self, 'result_has_issues', False))
        self.refresh_button.set_sensitive(not busy and not getattr(self, 'update_restart_pending', False)
                                          and (getattr(self, 'has_applied_record', False) or bool(self.recovery_pending)))
        self.details_button.set_sensitive(not busy)
        self.error_menu_item.set_visible(bool(self.error_details))
        self.error_menu_item.set_sensitive(not busy)
        self.recover_button.set_visible(bool(self.recovery_pending))
        self.recovery_actions.set_visible(bool(self.recovery_pending))
        self.recover_button.set_sensitive(not busy and not (self.recovery_pending or {}).get('busy', False))
        if getattr(self, 'integration_controls', None):
            for button in self.integration_controls + getattr(self, 'row_controls', []):
                button.set_sensitive(not busy and not (self.recovery_pending and button.get_label() != 'Refresh status'))
        for button in getattr(self, 'login_controls', []):
            button.set_sensitive(not blocked)
        if len(getattr(self, 'login_controls', [])) == 3:
            self.login_controls[1].set_sensitive(not blocked and not getattr(self, 'login_unavailable', False))
            self.login_controls[2].set_sensitive(not blocked and bool(getattr(self, 'login_restore_operation', None)))

    def show_result(self):
        try:
            self.recovery_pending = engine.operation_status()
            record = engine.applied_record()
            self.update_selection_label()
        except (ValueError, OSError) as error:
            self.recovery_pending = dict(phase='unknown', busy=False)
            record = None
            self.error_details = str(error)
        self.has_applied_record = record is not None
        self.result_has_issues = False
        if self.recovery_pending:
            self.message.set_label('A palette change is still running.' if self.recovery_pending.get('busy') else
                                   'An interrupted palette change needs recovery.')
            self.result_lines.set_label('Recover before changing another theme. Your saved appearance and app backups are retained.')
        elif record:
            result = palette_results.summary(record)
            suffix = (' App updates are unfinished.' if result['refreshing'] else
                      ' Some items need attention.' if result['attention'] else
                      ' Reopen apps to finish.' if result['reopen'] else '')
            self.message.set_label(result['palette'] + ' applied.' + suffix)
            self.result_has_issues = any(row['app'] != 'gdm' and row['state'] not in ('Ready', 'Not installed', 'Restart required') for row in result['rows'])
            lines = []
            if result['reopen']:
                lines.append('Reopen to finish: ' + ', '.join(result['reopen']) + '.')
            apps = [name for name in result['attention'] if name != 'Login screen']
            if apps:
                lines.append('Needs attention: ' + ', '.join(apps) + '. Open App theme status for the next steps.')
            if 'Login screen' in result['attention']:
                lines.append('Login-screen theme needs attention. Open Login screen appearance from the header menu.')
            self.result_lines.set_label('\n'.join(lines))
            self.result_lines.set_label(self.result_lines.get_label() +
                ('\n' if lines else '') + 'For the most consistent results, sign out and sign back in. Some apps keep running after their windows close.')
        else:
            self.message.set_label('Choose a theme, then select Apply theme.')
            self.result_lines.set_label('First time? Open the menu → Set up app themes. Then select a theme and Apply.')
        try:
            self.appearance.reload()
        except (ValueError, OSError) as error:
            self.error_details = str(error)
            self.result_lines.set_label('Largo could not refresh its own colours. Your desktop result is shown above; open Last error details from the header menu.')
        self.update_attention(record)
        self.sync_controls()

    def update_attention(self, record=None):
        summary = palette_results.summary(record or {})
        rows = summary.get('rows', [])
        desktop_issue = 'GNOME desktop theme' in summary['attention']
        login_enrolled = any(row['app'] == 'gdm' for row in rows)
        try:
            registry = engine.HOME / '.local/state/project-largo/integrations/enrolled.json'
            if registry.is_file():
                login_enrolled = login_enrolled or any(entry.get('app') == 'gdm' for entry in json.loads(registry.read_text()).values())
            candidates = [engine.HOME / '.local/state/project-largo/integrations/last-results.json',
                          engine.STATE / 'app-theme-observed-status.json',
                          engine.STATE / 'login-screen-observed-status.json']
            existing = [path for path in candidates if path.is_file()]
            by_target = {row['target']: row for row in rows}
            for path in sorted(existing, key=lambda path: path.stat().st_mtime):
                report = json.loads(path.read_text())
                if report.get('palette') == (record or engine.selection()).get('palette'):
                    # Targeted reports must not erase unrelated failures.
                    if report.get('full_scan'):
                        by_target = {key: row for key, row in by_target.items() if row.get('legacy')}
                    absent = {row['app'] for row in report.get('results', []) if row['state'] == 'Not installed'}
                    by_target = {key: row for key, row in by_target.items() if row['app'] not in absent}
                    by_target.update({row['target']: row for row in report.get('results', [])})
            rows = list(by_target.values())
        except (ValueError, OSError) as error:
            self.error_details = str(error)
        issues = [row for row in rows if row['state'] not in ('Ready', 'Not installed', 'Restart required')
                  and not (row['app'] == 'gdm' and row['state'] == 'Administrator setup required' and not login_enrolled)]
        setup_error = (engine.STATE / 'app-theme-setup-error.json').is_file()
        app_issues = desktop_issue or setup_error or any(row['app'] != 'gdm' for row in issues)
        login_issues = any(row['app'] == 'gdm' for row in issues)
        self.menu_badge.set_visible(bool(app_issues or login_issues or self.error_details or self.recovery_pending))
        self.status_badge.set_visible(bool(app_issues))
        self.login_badge.set_visible(bool(login_issues))
        self.result_has_issues = self.result_has_issues or bool(app_issues)

    def apply(self, action):
        if any(getattr(self, name, False) for name in ('update_busy', 'integration_busy', 'apply_busy', 'update_restart_pending')):
            return
        if self.recovery_pending and action != 'recover':
            self.show_result()
            return
        row = self.list.get_selected_row()
        if row is None and action in ('apply', 'rollback'):
            return
        self.apply_busy = True
        self.error_details = ''
        try:
            self.before_action_record = engine.applied_record()
        except (ValueError, OSError):
            self.before_action_record = None
        self.button.set_sensitive(False)
        self.undo.set_sensitive(False)
        self.list.set_sensitive(False)
        self.setup.set_sensitive(False)
        self.sync_controls()
        self.message.set_label({'recover': 'Recovering the interrupted change…', 'retry-failed': 'Retrying items that need attention…',
                                'refresh-results': 'Checking current app status…'}.get(action, 'Applying palette…'))
        command = ['/usr/bin/python3', str(Path(__file__).with_name('engine.py')), action]
        if action == 'apply':
            command.append(row.palette)
        def worker():
            try:
                result = subprocess.run(command, capture_output=True, text=True)
            except OSError as error:
                result = subprocess.CompletedProcess(command, 1, '', str(error))
            GLib.idle_add(self.finished, result, action)
        threading.Thread(target=worker, daemon=True).start()

    def finished(self, result, action='apply'):
        self.apply_busy = False
        self.button.set_sensitive(True)
        self.undo.set_sensitive(True)
        self.list.set_sensitive(True)
        self.setup.set_sensitive(True)
        self.show_result()
        if result.returncode:
            self.error_details = result.stderr or result.stdout
            try:
                current = engine.applied_record()
            except (ValueError, OSError):
                current = None
            if self.recovery_pending:
                text = ('The palette was applied, but app updates need recovery.' if self.recovery_pending.get('core_applied') else
                        'The change could not finish. Recovery is needed.')
            elif action in ('apply', 'rollback') and current and current != self.before_action_record:
                text = 'The palette was applied, but another step could not finish.'
            else:
                text = 'The change could not finish. Your previous desktop appearance was retained.'
            self.message.set_label(text)
            self.show_error_details()
            self.sync_controls()
        elif action == 'recover':
            self.message.set_label('Recovery complete. Review the current appearance and app status below.')
        elif action == 'retry-failed' and getattr(self, 'integration_window', None):
            self.integrations('status')

    def show_error_details(self):
        dialog = Adw.MessageDialog(transient_for=self.window, heading='The change could not finish',
            body='Your saved appearance and recovery information are retained. Review the details before retrying.')
        details = Gtk.Expander(label='Technical details')
        details.set_child(Gtk.Label(label=self.error_details[-5000:], selectable=True, wrap=True))
        dialog.set_extra_child(details)
        dialog.add_response('close', 'Close')
        dialog.present()

    def integrations(self, action, app=None, target=None, operation=None, background=False):
        if any(getattr(self, name, False) for name in ('integration_busy', 'update_busy', 'apply_busy', 'update_restart_pending')):
            return
        if self.recovery_pending and action != 'status':
            return
        self.background_integration = background
        if not background and not getattr(self, 'integration_window', None):
            window = Adw.Window(transient_for=self.window, title='App themes',
                                default_width=760, default_height=620, modal=True)
            self.integration_window = window
            window.connect('close-request', self.integration_closed)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            box.append(Adw.HeaderBar())
            self.integration_message = Gtk.Label(wrap=True, xalign=0, margin_start=18, margin_end=18)
            box.append(self.integration_message)
            self.integration_rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                                            margin_start=18, margin_end=18, margin_bottom=18)
            box.append(Gtk.ScrolledWindow(vexpand=True, child=self.integration_rows,
                                          hscrollbar_policy=Gtk.PolicyType.NEVER))
            controls = Gtk.Box(spacing=12, margin_start=18, margin_end=18, margin_bottom=18)
            self.integration_controls = []
            for label, command in (('Refresh status', 'status'), ('Set up app themes', 'setup')):
                button = Gtk.Button(label=label)
                button.connect('clicked', lambda _, command=command: self.integrations(command))
                controls.append(button)
                self.integration_controls.append(button)
            box.append(controls)
            window.set_content(box)
        if not background:
            self.integration_window.present()
        self.integration_request = dict(app=app, target=target, operation=operation)
        self.integration_busy = True
        self.integration_message.set_label('Checking app themes…' if action == 'status' else 'Updating app themes… Some apps may need closing first.')
        if background:
            self.message.set_label('Checking app themes…' if action == 'status' else 'Setting up app themes…')
        for button in self.integration_controls + [self.setup, self.button, self.undo]:
            button.set_sensitive(False)
        self.sync_controls()
        if action == 'setup' and app is None:
            self.integration_message.set_label('Checking required GTK and Qt components…')
            def check_worker():
                try:
                    report = dependencies.check()
                except Exception as error:
                    report = dict(missing=[], can_install=False, reason=str(error))
                GLib.idle_add(self.dependencies_checked, report)
            threading.Thread(target=check_worker, daemon=True).start()
        else:
            self.run_integrations(action)

    def dependencies_checked(self, report):
        if not report['missing'] and not report.get('reason'):
            self.run_integrations('setup')
            return
        available = report['can_install']
        dialog = Adw.MessageDialog(transient_for=getattr(self, 'integration_window', None) or self.window,
            heading='Install required components?' if available else 'Check required components',
            body=('Largo needs additional components for GTK and Qt support. Install them with your normal '
                  'administrator authentication, then continue setup automatically. '
                  'Only the system package manager runs as administrator.' if available else report['reason']))
        details = Gtk.Expander(label='Package details')
        details.set_child(Gtk.Label(label='\n'.join(report['missing']), xalign=0, selectable=True, wrap=True))
        dialog.set_extra_child(details)
        dialog.add_response('cancel', 'Cancel')
        dialog.add_response('continue', 'Continue without installing')
        if available:
            dialog.add_response('install', 'Install and continue')
            dialog.set_response_appearance('install', Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response('install' if available else 'continue')
        dialog.set_close_response('cancel')
        dialog.connect('response', self.dependency_response)
        self.dependency_dialog = dialog
        dialog.present()

    def dependency_response(self, dialog, response):
        self.dependency_dialog = None
        if response == 'continue':
            self.run_integrations('setup')
        elif response == 'install':
            self.integration_message.set_label('Waiting for administrator authentication…')
            def worker():
                try:
                    result = dependencies.install(progress=lambda text: GLib.idle_add(self.dependency_progress, text))
                except Exception as error:
                    result = dict(ok=False, cancelled=False, detail=str(error))
                GLib.idle_add(self.dependencies_installed, result)
            threading.Thread(target=worker, daemon=True).start()
        else:
            self.setup_stopped('App theme setup cancelled. Your existing settings have been kept. You can try again at any time.')

    def dependency_progress(self, text):
        if text:
            self.integration_message.set_label('Installing required components…\n' + text[-1500:])
            if getattr(self, 'background_integration', False):
                self.message.set_label('Installing required components…\n' + text[-500:])
        return False

    def dependencies_installed(self, result):
        if result['ok']:
            self.run_integrations('setup')
        else:
            self.setup_stopped(result['detail'] + '\nApplication integration setup was not run. Open App theme status for details.', failed=True)

    def setup_stopped(self, detail, failed=False):
        self.integration_busy = False
        self.integration_message.set_label(detail)
        if failed:
            engine.atomic(engine.STATE / 'app-theme-setup-error.json', json.dumps({'detail': detail}))
            self.error_details = detail
        self.show_result()
        self.message.set_label(detail)
        for button in self.integration_controls + [self.setup, self.button, self.undo]:
            button.set_sensitive(True)
        self.sync_controls()

    def run_integrations(self, action):
        self.integration_message.set_label('Checking applications…' if action == 'status' else
            'Updating app themes… Apps you do not have are skipped.')
        command = ['/usr/bin/python3', str(Path(__file__).with_name('engine.py')), 'integrations', action]
        request = self.integration_request
        if action == 'restore':
            command.append(request['operation'])
        else:
            if request.get('app'):
                command += ['--app', request['app']]
            if request.get('target'):
                command += ['--target', request['target']]
        command += ['--json']
        def worker():
            try:
                process = subprocess.run(command, capture_output=True, text=True)
            except OSError as error:
                process = subprocess.CompletedProcess(command, 1, '', str(error))
            GLib.idle_add(self.integrations_finished, process, action)
        threading.Thread(target=worker, daemon=True).start()

    def integration_closed(self, window):
        if any(getattr(self, name, False) for name in ('integration_busy', 'apply_busy')):
            return True
        self.integration_window = None
        self.integration_controls = []
        self.row_controls = []
        return False

    def integrations_finished(self, process, action):
        self.integration_busy = False
        for button in self.integration_controls + [self.setup, self.button, self.undo]:
            button.set_sensitive(True)
        if not getattr(self, 'background_integration', False):
            while self.integration_rows.get_first_child():
                self.integration_rows.remove(self.integration_rows.get_first_child())
        try:
            report = json.loads(process.stdout)
        except (ValueError, TypeError):
            self.error_details = process.stderr or process.stdout
            self.integration_message.set_label('Could not check app themes. Open error details for more information.')
            if getattr(self, 'background_integration', False):
                self.setup_stopped('App theme setup could not finish. Open App theme status from the menu.\n' + self.error_details, failed=True)
            else:
                self.show_error_details()
            self.sync_controls()
            return
        observed = dict(report, full_scan=not any(self.integration_request.get(key) for key in ('app', 'target', 'operation')))
        engine.atomic(engine.STATE / 'app-theme-observed-status.json', json.dumps(observed))
        if action in ('setup', 'repair'):
            if (engine.STATE / 'app-theme-setup-error.json').is_file():
                self.error_details = ''
            (engine.STATE / 'app-theme-setup-error.json').unlink(missing_ok=True)
        if getattr(self, 'background_integration', False):
            # Backend writes the same durable report used by the details view.
            self.show_result()
            issues = any(row['app'] != 'gdm' and row['state'] not in ('Ready', 'Not installed', 'Restart required')
                         for row in report['results'])
            self.message.set_label('Some app themes need attention. Open App theme status from the menu.' if issues else
                                   'App themes are set up. Future theme changes update them automatically when you Apply.' if action == 'setup' else
                                   'App theme status checked.')
            if action == 'setup' and not issues:
                self.result_lines.set_label('Select a theme and click Apply theme. For the most consistent results, sign out and sign back in afterward.')
            return
        self.row_controls = []
        failure = engine.STATE / 'app-theme-setup-error.json'
        if failure.is_file():
            self.integration_rows.append(Gtk.Label(label=json.loads(failure.read_text())['detail'],
                                                   wrap=True, xalign=0, selectable=True, css_classes=['error']))
        self.integration_message.set_label('Previous app settings restored. Refresh status to review them.' if action == 'restore' else
            'Theme: ' + palette_results.palette_name(report['palette']) + ' · Review the next step for each app.')
        try:
            saved = engine.applied_record()
        except (ValueError, OSError):
            saved = None
        if (saved and saved.get('desktop') == 'gnome' and saved['palette'] not in ('Vanilla Gnome', 'Vanilla Gnome Dark')
                and not saved.get('shell_extension', {}).get('active', True)):
            self.integration_message.set_label(self.integration_message.get_label() +
                '\nTo colour GNOME’s top bar, enable User Themes in the Extensions app. A fresh sign-in may be needed after installing it.')
        rows = list(report['results'])
        if saved:
            for item in palette_results.summary(saved)['rows']:
                if item['legacy'] and item['state'] not in ('Ready', 'Not installed'):
                    rows.append(dict(app=item['app'], state=item['state'], target='hook:' + item['app'],
                                     detail=item['detail'], legacy_hook=True))
        installed = {row['app'] for row in rows if row['state'] != 'Not installed'}
        counts = {name: sum(1 for row in rows if row['app'] == name and row['state'] != 'Not installed') for name in installed}
        absent_shown = set()
        group_boxes = {}
        for group in palette_results.toolkit_groups(rows):
            count = group['attention']
            title = group['name'] + (f" — {count} " + ('item needs attention' if count == 1 else 'items need attention') if count else '')
            section = Gtk.Expander(label=title, expanded=bool(group['attention']))
            children = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_start=12, margin_top=8)
            if group['name'] in ('GTK 3', 'GTK 4'):
                children.append(Gtk.Label(label='Shared toolkit colours are applied with the desktop theme. '
                    'Some apps keep running after their windows close. Fully quit and reopen them, '
                    'or sign out and sign back in for the most consistent results.', wrap=True, xalign=0))
                if group['name'] == 'GTK 3':
                    children.append(Gtk.Label(label='Sandbox access below exposes both GTK 3 and GTK 4 configuration to supported Flatpaks.',
                                              wrap=True, xalign=0, css_classes=['dim-label']))
            section.set_child(children)
            self.integration_rows.append(section)
            for row in group['rows']:
                group_boxes[id(row)] = children
        for row in rows:
            if row['app'] == 'gdm' or (row['state'] == 'Not installed' and row['app'] in installed):
                continue
            if row['state'] == 'Not installed':
                if row['app'] in absent_shown:
                    continue
                absent_shown.add(row['app'])
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_bottom=12)
            box.append(Gtk.Label(label=palette_results.app_name(row['app']) + ' — ' + palette_results.friendly_state(row['state']),
                                 wrap=True, xalign=0, css_classes=['heading']))
            parts = row['target'].split(':', 2)
            if row['app'] == 'obsidian' and len(parts) == 3:
                box.append(Gtk.Label(label='Vault: ' + Path(parts[2]).parent.name, xalign=0, wrap=True, css_classes=['dim-label']))
            elif counts.get(row['app'], 0) > 1 and row['app'] in ('zen', 'zotero', 'libreoffice') and len(parts) == 3:
                import re
                profile = re.sub(r'^[a-z0-9]{8}\.', '', Path(parts[2]).name, flags=re.I)
                box.append(Gtk.Label(label='Profile: ' + profile, xalign=0, wrap=True, css_classes=['dim-label']))
            box.append(Gtk.Label(label=palette_results.app_instruction(row), wrap=True, xalign=0))
            details = Gtk.Expander(label='Details')
            technical = row['detail'] + '\n\nTarget: ' + row['target']
            if row.get('operation'):
                technical += '\nBackup: ' + row['operation']
            details.set_child(Gtk.Label(label=technical, wrap=True, xalign=0, selectable=True))
            box.append(details)
            controls = Gtk.Box(spacing=6)
            if row['state'] in ('Failed', 'Setup needed', 'Close app and retry', 'Open app once') and not row.get('recovery_required'):
                retry = Gtk.Button(label='Retry app updates' if row.get('legacy_hook') else 'Retry')
                if row.get('legacy_hook'):
                    retry.connect('clicked', lambda _: self.retry_from_details())
                else:
                    retry.connect('clicked', lambda _, row=row: self.integrations('repair', row['app'], row['target']))
                controls.append(retry)
                self.row_controls.append(retry)
            if row.get('operation'):
                restore = Gtk.Button(label='Restore previous app settings…')
                restore.connect('clicked', lambda _, row=row: self.confirm_restore(row))
                controls.append(restore)
                self.row_controls.append(restore)
            box.append(controls)
            group_boxes[id(row)].append(box)
        self.show_result()

    def retry_from_details(self):
        self.integration_message.set_label('Retrying unresolved app updates. Successful app settings are left alone…')
        self.apply('retry-failed')

    def confirm_restore(self, row):
        dialog = Adw.MessageDialog(transient_for=self.integration_window, heading='Restore previous app settings?',
            body='This undoes the selected app-theme update, not the desktop palette. Close ' +
                 palette_results.app_name(row['app']) + ' first. Unrelated later settings are preserved where possible.')
        dialog.add_response('cancel', 'Cancel')
        dialog.add_response('restore', 'Restore app settings')
        dialog.set_close_response('cancel')
        dialog.connect('response', lambda _, response: self.integrations('restore', operation=row['operation']) if response == 'restore' else None)
        dialog.present()

    def open_login_screen(self):
        if any(getattr(self, name, False) for name in ('integration_busy', 'apply_busy', 'update_busy')):
            return
        if not getattr(self, 'login_window', None):
            self.login_window = Adw.Window(transient_for=self.window, modal=True, title='Login screen appearance — optional',
                                           default_width=570, default_height=390)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
            box.append(Adw.HeaderBar())
            box.append(Gtk.Label(label='Match GNOME’s login screen to your palette', wrap=True, css_classes=['title-3'], margin_start=20, margin_end=20))
            box.append(Gtk.Label(label='This is the screen shown before you sign in. GNOME calls it GDM. '
                'Largo adds theme support to the existing login screen; it does not install a new login manager. '
                'Initial setup needs administrator authentication. Once configured, Apply theme updates it automatically without another password prompt. '
                'If you use a different login screen, leave this feature off.', wrap=True, xalign=0, margin_start=20, margin_end=20))
            self.login_message = Gtk.Label(wrap=True, xalign=0, margin_start=20, margin_end=20)
            box.append(self.login_message)
            self.login_details = Gtk.Expander(label='Technical details', margin_start=20, margin_end=20)
            self.login_technical = Gtk.Label(wrap=True, xalign=0, selectable=True)
            self.login_details.set_child(self.login_technical)
            box.append(self.login_details)
            controls = Gtk.Box(spacing=6, margin_start=20, margin_end=20, margin_bottom=20)
            self.login_controls = []
            for label, action in (('Refresh status', 'status'), ('Match login screen…', 'admin-setup'), ('Restore previous settings…', 'admin-restore')):
                button = Gtk.Button(label=label)
                button.connect('clicked', lambda _, action=action: self.run_login_screen(action))
                controls.append(button)
                self.login_controls.append(button)
            box.append(controls)
            self.login_window.set_content(box)
            self.login_window.connect('close-request', self.login_closed)
        self.login_window.present()
        self.run_login_screen('status')

    def login_closed(self, window):
        if getattr(self, 'integration_busy', False):
            return True
        self.login_window = None
        self.login_controls = []
        return False

    def run_login_screen(self, action):
        if getattr(self, 'integration_busy', False) or (self.recovery_pending and action != 'status'):
            return
        if action == 'admin-restore' and not getattr(self, 'login_restore_operation', None):
            return
        if action == 'admin-setup':
            if not getattr(self, 'login_needs_admin', True):
                self.login_command(action)
                return
            dialog = Adw.MessageDialog(transient_for=self.login_window, heading='Match the login screen?',
                body='Largo will request administrator authentication to install or update system-wide login-screen theme support. '
                     'The change appears the next time the login screen starts. Your desktop will not be restarted.')
            dialog.add_response('cancel', 'Cancel')
            dialog.add_response('setup', 'Continue')
            dialog.set_close_response('cancel')
            dialog.connect('response', lambda _, response: self.login_command(action) if response == 'setup' else None)
            dialog.present()
        elif action == 'admin-restore':
            dialog = Adw.MessageDialog(transient_for=self.login_window, heading='Restore the previous login-screen settings?',
                body='Administrator authentication is required. Your current desktop session will not be restarted.')
            dialog.add_response('cancel', 'Cancel')
            dialog.add_response('restore', 'Restore settings')
            dialog.set_close_response('cancel')
            dialog.connect('response', lambda _, response: self.login_command(action) if response == 'restore' else None)
            dialog.present()
        else:
            self.login_command(action)

    def login_command(self, action):
        self.integration_busy = True
        self.sync_controls()
        self.login_message.set_label('Checking login-screen settings…' if action == 'status' else 'Updating login-screen appearance…')
        command = ['/usr/bin/python3', str(Path(__file__).with_name('engine.py')), 'integrations', action]
        command += ['--app', 'gdm'] if action == 'status' else ['gdm'] if action == 'admin-setup' else [self.login_restore_operation]
        command += ['--json']
        def worker():
            try:
                result = subprocess.run(command, capture_output=True, text=True)
            except OSError as error:
                result = subprocess.CompletedProcess(command, 1, '', str(error))
            GLib.idle_add(self.login_finished, result)
        threading.Thread(target=worker, daemon=True).start()

    def login_finished(self, process):
        self.integration_busy = False
        row = None
        try:
            report = json.loads(process.stdout)
            rows = report.get('results', [])
            row = rows[0] if rows else None
            self.login_needs_admin = bool(row and row['state'] == 'Administrator setup required')
            engine.atomic(engine.STATE / 'login-screen-observed-status.json', json.dumps(report))
            self.login_restore_operation = report.get('admin_operation') or (row or {}).get('admin_operation')
            message = report.get('message') or (palette_results.app_instruction(row) if row else 'No login-screen changes were made.')
            if row and row['state'] == 'Ready':
                message = 'Login-screen theme settings are up to date. They appear the next time the login screen starts.'
            if row and row['state'] == 'Not installed':
                message = 'The GNOME login screen (GDM) is not installed. This optional feature is unavailable.'
            self.login_unavailable = bool(row and row['state'] == 'Not installed')
            self.login_message.set_label(message)
            self.login_technical.set_label(report.get('technical_details') or json.dumps(report, indent=2))
        except (ValueError, TypeError):
            self.login_message.set_label('Login-screen setup could not finish. Review Technical details before retrying.')
            self.login_technical.set_label((process.stderr or process.stdout)[-5000:])
            engine.atomic(engine.STATE / 'login-screen-observed-status.json', json.dumps(dict(
                palette=engine.selection()['palette'], results=[dict(app='gdm', target='gdm:system:' + str(engine.HOME),
                state='Failed', detail=self.login_technical.get_label())])))
        self.show_result()
        if row and row['state'] == 'Not installed':
            self.login_controls[1].set_sensitive(False)
        self.login_controls[2].set_sensitive(bool(getattr(self, 'login_restore_operation', None)) and not self.recovery_pending)

    def open_updates(self):
        if any(getattr(self, name, False) for name in ('integration_busy', 'apply_busy')):
            return
        if not getattr(self, 'update_window', None):
            self.update_window = Adw.Window(transient_for=self.window, modal=True,
                                            title='Project Largo updates', default_width=560, default_height=280)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
            box.append(Adw.HeaderBar())
            self.update_message = Gtk.Label(wrap=True, selectable=True, xalign=0,
                                            margin_start=20, margin_end=20)
            box.append(self.update_message)
            box.append(Gtk.LinkButton(uri='https://github.com/buffakee/project-largo/releases', label='Release notes'))
            buttons = Gtk.Box(spacing=12, margin_start=20, margin_end=20, margin_bottom=20)
            self.update_check = Gtk.Button(label='Check for updates')
            self.update_install = Gtk.Button(label='Update Largo', sensitive=False)
            self.update_restart = Gtk.Button(label='Reopen Largo', visible=False)
            self.update_check.connect('clicked', lambda _: self.run_update(False))
            self.update_install.connect('clicked', lambda _: self.run_update(True))
            self.update_restart.connect('clicked', lambda _: os.execv('/usr/bin/project-largo', ['/usr/bin/project-largo', 'pick']))
            for button in (self.update_check, self.update_install, self.update_restart):
                buttons.append(button)
            box.append(buttons)
            self.update_window.set_content(box)
            self.update_window.connect('close-request', self.updates_closed)
        self.update_window.present()
        if not getattr(self, 'update_busy', False):
            self.run_update(False)

    def updates_closed(self, window):
        if getattr(self, 'update_busy', False):
            return True
        self.update_window = None
        return False

    def run_update(self, install):
        if any(getattr(self, name, False) for name in ('update_busy', 'integration_busy', 'apply_busy')):
            return
        self.update_busy = True
        self.sync_controls()
        for button in (self.update_check, self.update_install, self.update_restart, self.setup, self.button, self.undo):
            button.set_sensitive(False)
        self.update_message.set_label('Updating Project Largo…' if install else 'Checking package updates…')
        def progress(text):
            GLib.idle_add(self.update_progress, text)
        def worker():
            try:
                report = updates.install(progress) if install else updates.check()
            except Exception as error:
                report = dict(available=False, ok=False, restart=False, detail=str(error))
            GLib.idle_add(self.update_finished, report, install)
        threading.Thread(target=worker, daemon=True).start()

    def update_progress(self, text):
        self.update_message.set_label(text[-2000:])
        return False

    def update_finished(self, report, install):
        self.update_busy = False
        self.update_restart_pending = getattr(self, 'update_restart_pending', False) or report.get('restart', False)
        for button in (self.update_check, self.update_restart):
            button.set_sensitive(True)
        for button in (self.setup, self.button, self.undo):
            button.set_sensitive(not self.update_restart_pending)
        self.update_install.set_sensitive(not install and report.get('available', False))
        self.update_restart.set_visible(self.update_restart_pending)
        versions = ('Installed: ' + report['installed'] + '\n') if report.get('installed') else ''
        if report.get('candidate'):
            versions += 'Available: ' + report['candidate'] + '\n'
        detail = report['detail']
        if self.update_restart_pending and 'reopen' not in detail.lower():
            detail += '\nReopen Largo to load the installed version before changing appearance settings.'
        self.update_message.set_label(versions + detail)
        self.sync_controls()
        return False


if __name__ == '__main__':
    raise SystemExit(PalettePicker().run())
