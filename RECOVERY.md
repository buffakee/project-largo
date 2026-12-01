# Recovery and removal

## Interrupted palette changes (Phase 2 development)

Use **Recover interrupted change** in the picker, or run
`project-largo recover`. Before desktop commit, the durable palette-operation
journal checks all target paths, preimages and owned setting values before
restoring them. Later edits or changed links block recovery for review. After
desktop commit, recovery retains the applied palette and reports unfinished app
updates instead of undoing a successfully changed desktop. **Retry app updates** or
`project-largo retry-failed` retries unresolved owned app targets without applying
the desktop palette again. **Refresh status** / `project-largo refresh-results`
checks readiness without changing app profiles.

Do not remove a pending `~/.local/state/oma-theme/palette-operation/` directory to
bypass a conflict. App setup/repair waits while core recovery is outstanding.
Interrupted app journals have their own restore action; close the affected app
and restore its operation before retrying. See [Phase 2 notes](PHASE2_NOTES.md)
for the transaction boundaries and the distinction between Previous, Vanilla
and app-setting restoration. These controls are development changes, not a
retroactive update to older public RPMs.

## Interrupted Beta 1 preparation

The startup hotfix validates and recovers the existing transaction format before
preparing the smaller account deployment. It syncs restored directory entries
once per directory before retiring the journal; restored file preimages remain
individually durable. Any unrecognized concurrent edit still blocks recovery.
Do not delete a pending journal or start two preparation runs. A worker in kernel
I/O wait must finish/stop before the new process can acquire the account lock.

## Qt integration recovery

Native `qt5`/`qt6` integration operations include configuration, generated palettes
and user desktop overrides. Restore their operation IDs newest-first with
`project-largo integrations restore OPERATION`, then reopen affected applications.
Largo restores only owned INI keys and preserves unrelated later settings. A
conflicting edit to an owned key blocks restoration for review. Restore launcher
operations before uninstalling Largo so they do not point at a removed helper.
Vanilla uses neutral light/dark Fusion palettes through the same adapters; it is
not a full undo of enrollment. No global session environment needs undoing.
The GNOME Xwayland frame route is implemented by the same installed Qt helper;
restoring launcher operations removes that route too. Explicit platform backends
remain respected. Stock GTK4's shared Mutter frame helper can retain old colours
until a fresh GNOME session; Largo does not kill it to force a CSS refresh.

## RPM cursor enrollment correction

Fresh package preparation now runs one-time Bibata enrollment instead of adopting
an unconfigured default as a migrated installation. On upgrades from the older
RPM, an installer-owned adoption baseline and unchanged Adwaita selections are
required before automatic correction. Deliberately changed GSettings or GTK cursor
choices are retained; cursor size is never reset. A private
`~/.local/state/oma-theme/package-cursor-repair.json` records repair completion.
The original appearance baseline is kept byte-identical for ownership checks and
selective removal. A pending repair can retry without replacing a later personal
cursor selection.

Largo keeps appearance snapshots and integration journals. A previous-palette
switch, restoring an integration operation and uninstalling source files are
different actions.

## Return to stock GNOME appearance

Use the picker to apply **Vanilla Gnome** or **Vanilla Gnome Dark**, or run:

```bash
~/.local/bin/project-largo apply "Vanilla Gnome"
```

Close apps whose profile changes are deferred and retry application if needed.
Vanilla reversibly suspends custom overrides and keeps your cursor selection.
Returning to a custom palette restores the coordinated appearance.

## Return to the previous preset

```bash
~/.local/bin/project-largo rollback
```

This reapplies the previous preset. It is not a complete restoration of all
historical configuration edits.

## Diagnose or restore an application integration

```bash
~/.local/bin/project-largo integrations status --json
~/.local/bin/project-largo integrations repair --app libreoffice
~/.local/bin/project-largo integrations restore OPERATION
```

Use the actual operation ID printed by setup/status. Fully close the relevant
application before restoration. Restore operations **newest-first**; a restored
update returns the previous enrollment record. The private journals live under
`~/.local/state/project-largo/integrations/operations/`.

Restoration preserves unrelated later settings and browser tabs where a selective
merge is possible. Conflicting owned edits or changed extension-manager storage
are preserved for review instead of overwritten. A retained backup after a
blocked/failed operation remains available when the app is closed.

Full details: [integration backups and restoration](INTEGRATIONS.md#backups-and-restoration).

## Restore optional GDM system setup

Use the separate administrator operation ID printed by GDM setup:

```bash
~/.local/bin/project-largo integrations admin-restore ADMIN_OPERATION
```

Root backups are under `/var/lib/project-largo-gdm-backup/`. Setup failures print
the retained root-owned recovery helper command. This restores Largo's system
configuration without restarting the desktop session or login manager. Existing
greeter processes can retain already-loaded resources until a later startup.

## Installer preflight and interrupted publication

From the retained checkout:

```bash
python3 install.py --dry-run
```

This performs a read-only ownership preflight and installation plan. It neither
repairs an interrupted transaction nor tests live GNOME behavior. Reinstall checks
every committed file, including paths no longer in the new kit, and refuses
changed contents or redirected symlink targets before publishing. The known
GTK4 live-reload marker is tolerated; arbitrary GTK CSS edits are not ignored.
Uninstall permits already-missing owned files but still rejects changed targets.

Installation publication is recorded under
`~/.local/state/oma-theme/project-largo-install/transaction/`. Its durable journal
contains preimages and before/after hashes and modes; write intent is saved before
each atomic file replacement. Source provenance is recorded in `provenance.json`,
and the committed ownership record `files.json` is published last. The original
pre-install backups survive subsequent reinstalls.

On a publication exception, rollback is attempted automatically. After an
interruption, rerunning `python3 install.py` or `python3 install.py --uninstall`
first recovers pending publication, then continues the requested operation.
Dry-run instead reports that recovery is required. Recovery checks all targets
and backup hashes before restoring attempted writes in reverse order. A
concurrent edit or changed target blocks it rather than discarding the edit.
Preserve/review the reported file and retained transaction before retrying;
do not delete the journal to bypass the conflict.

This is a file-publication transaction, not a whole-system rollback. Initial
cursor/icon enrollment runs after it commits and uses its own appearance record.
Uninstall restoration is sequential, not journaled; palette snapshots and app
integration operations have separate recovery mechanisms. Empty directories may
remain after publication recovery.

## Optional advanced runtime recovery

Restoring an integration operation restores palette data/settings, not a patched
toolkit or application binary. Follow the [advanced recipes](extras/advanced/README.md)
to restore the saved GTK package, WordCraft bundle or OpenCode launch route/runtime.
Remove only the affected `advanced_palette_capabilities` entry after replacing
an advanced app runtime, until compatibility has been verified again. GTK has no
such capability entry. Keep application documents, profiles and conversations.

## Remove the user-local installation

Restore any desired app integration operations and optional GDM system setup
before removing the installed sources. Then, from the retained Alpha directory:

```bash
~/.local/bin/project-largo apply "Vanilla Gnome"
systemctl --user disable --now oma-wallpaper-memory.service
python3 install.py --uninstall
systemctl --user daemon-reload
```

The installer restores its backed-up files and previous appearance selections
when they still belong to this installation, preserving later third-party
choices. It refuses to discard later edits to installed source files. Generated
application state, wallpaper memory and journals are retained; removal is not
an application/profile data purge.

Installer records: `~/.local/state/oma-theme/project-largo-install/`.
Initial cursor/icon choices: `~/.local/state/oma-theme/appearance-install.json`.
