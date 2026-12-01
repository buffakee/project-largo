# Phase 2 — understandable results and recoverable palette changes

These changes are included in Beta 2. Earlier Beta 1 Hotfix 2 attachments remain
unchanged. See [Beta 2 notes](BETA2_NOTES.md) for installation and release scope.

## What the picker tells you

- **Selected** is the highlighted palette; **Applied** is the last committed
  desktop palette. Highlighting another row does not change your desktop.
- **Applied** means the desktop files/settings were committed successfully.
- **Applied · reopen apps to finish** lists the apps that need a fresh process.
- **Applied · some items need attention** lists apps requiring another action.
  Open **App theme status** for clear instructions and per-app controls.
- **Refresh status** checks existing app readiness without applying a palette or
  changing app profiles. **Retry app updates** retries unresolved owned targets only;
  already successful profiles and apps needing only reopening are not reconfigured.
- Backend identifiers, paths, backup IDs and detailed command errors are under
  **Details**, rather than appended to the main result message.

**Previous palette** reapplies the preceding preset. **Restore previous app
settings** undoes the selected app operation, newest-first; it is not another
palette switch. Both Vanilla presets remain reversible stock appearance modes.

## Interrupted changes

Largo records desktop publication under
`~/.local/state/oma-theme/palette-operation/`, with private, durable file preimages
and before/after settings. It persists intent before replacing a file or setting.

Before desktop commit, recovery validates all file targets, backup checksums and
current owned values before restoring any of them. A later user edit or changed
symlink blocks recovery rather than being overwritten. Unrelated settings remain
untouched. Configuration read during planning is checked again before publication;
a stale merge cannot replace an intervening edit. Setting restoration is verified
before the journal is retired, and already-restored values need no extra write.
Resuming a Vanilla override is covered by the same operation, including
its suspension metadata; an interrupted return to a custom palette does not lose
the saved Vanilla state.

After desktop commit, application updates are separate, best-effort operations.
If interrupted, recovery keeps the desktop palette and reports unfinished app
updates. It does not launch, stop or automatically restore applications.

The picker detects unfinished operations and offers **Recover interrupted
change**. New palette changes and app-setup mutations wait until recovery is
resolved. A currently running CLI operation is shown as running, not treated as
an abandoned change. Command-line equivalents:

```bash
project-largo status
project-largo recover
project-largo refresh-results
project-largo retry-failed
```

If recovery reports a conflict, preserve the journal and the reported file or
setting, resolve the conflicting edit deliberately, then retry recovery. Do not
delete the journal to bypass the conflict. Successful/restored operation histories
retain up to five completed journals; unrecognized or pending histories are not
pruned. Older appearance snapshots and installer/app journals remain separate.

Application adapters keep their own journals. An interrupted app operation is
reported with a **Restore previous app settings** action before another write
is attempted. App process/profile guards and selective restoration still apply.

## Largo updates its own colours

The picker reloads the generated palette into its own GTK CSS provider after
apply, recovery and result refresh. This is scoped to the Largo process and
updates existing Largo windows; it does not require a toolkit patch or a separate
watcher service. An in-process file monitor also notices CLI palette changes.
Stock/Vanilla colour definitions come from the installed libadwaita resource,
retaining native geometry and avoiding a hardcoded imitation of its neutral
palette. Provider-specific light/dark preferences are updated too. A malformed
replacement provider is rejected before replacing the previous valid appearance.

The extra Niri/Noctalia sentence has been removed from the picker header.
Niri's independent saved-selection behaviour remains a backend compatibility
feature; removing the label does not change it.

## Login screen — optional

**Login screen appearance…** is in the header's additional-settings menu,
separate from ordinary app themes. GNOME calls its sign-in manager **GDM**.
Largo's optional setup adds a theme helper/configuration to the existing GDM;
it does not install another login manager. It requires administrator
authentication because the pre-sign-in screen is system-wide. Users of other
login managers can leave this feature off.

The result says **Login-screen theme setup is complete**, and explains that it
appears the next time the login screen starts. Largo does not restart the desktop
or login manager. Backups and recovery commands remain available in technical
details. Login-screen appearance is distinct from the boot splash and lock screen.

## Verification scope

Tests exercise real process exits before/after publication, setting writes,
custom/Vanilla/resumption boundaries, result finalization and post-commit app
refresh. They check whole-plan conflict refusal, file modes, symlink targets,
backup corruption, preservation of user edits and targeted retries.

The private GTK checks cover plain-language results, selected/applied labels,
recovery gating, optional login-screen controls and mocked administrative flows.
`tools/check-picker-live.py` renders the same picker and existing dialog across
custom, light/dark, Vanilla and restored-failure transitions on private Broadway.
`tools/check-rpm-container.py OLD NEW --picker-live` repeats those native widget
pixel checks using installed candidate code and stock Fedora GTK4. Combining
`--picker-live --desktop-fixes` captures actual picker/dialog windows under the
private GNOME compositor, including the app-theme and optional login-screen
dialogs. Neither private snapshots nor headless captures establish physical
login/session behaviour or an every-app visual audit.
