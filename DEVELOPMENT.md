# Developing Project Largo

## Source layout

- `src/engine.py`: rendering, GNOME settings, application refresh hooks, transactions and CLI.
- `src/picker.py`: GTK4/libadwaita theme picker.
- `src/picker_appearance.py`: process-local live picker CSS and native Vanilla colour definitions.
- `src/preview.py`, `src/preview_worker.py`, `src/preview_ui.py`: draft-based isolated native GTK4/Qt6 preview rendering and selection-driven picker pane. See [preview notes](PREVIEW_NOTES.md).
- `src/palette_operations.py`: durable core publication and conflict-aware interrupted-operation recovery.
- `src/palette_results.py`: plain-language outcome classification shared by UI and CLI.
- `src/vanilla.py`: stock Light/Dark and reversible suspension of custom overrides.
- `src/wallpaper.py`: per-preset memory and event-driven GNOME listener.
- `src/appearance.py`: bundled asset validation, one-time cursor/icon enrollment, selective restoration and default wallpapers.
- `src/renderer.py`: Largo-owned renderer API; the native Noctalia backend returns tokens/artifacts without profile publication.
- `src/integrations.py`: shared setup/status/repair CLI, enrollment, private journals, conflict-aware restoration and serialization.
- `src/integration_apps.py`: guarded LibreOffice, Zen, Obsidian, native Zotero, native Zed/Ptyxis/Text Editor, optional GDM and capability-gated advanced data adapters.
- `src/shell-roles.py`: source-derived GNOME panel/dash color roles and state rules.
- `src/gtk-live.py`: GTK4 entry-file commit marker; requires a separately patched toolkit for live CSS reload.
- `src/gdm_{client,admin}.py`: user data publisher and standalone root-owned GDM installer/publisher/recovery tool.
- `src/validate-css.py`: native GTK/Shell stylesheet parser checks.
- `assets/noctalia/`: existing palette sources, templates and integration helpers.
- `assets/community/`: existing Noctalia LibreOffice helper/static extension files and Steam template.
- `assets/appearance/`: associated wallpapers, portable manifest, compressed icon/cursor sources and matching Bibata build source.
- `extras/spotify/`: existing Spicetify/Ziro color overlay, installed separately.
- `extras/advanced/` and `tools/setup-advanced.py`: pinned GTK4, WordCraft and OpenCode desktop recipes and read-only checks; no automatic runtime installation or capability attestation.
- `install.py`: read-only ownership preflight, durable publication journal, source provenance and guarded reinstall/removal.
- `package_entry.py`, `packaging/`, `tools/build-rpm.py`: native RPM payload, first-account preparation and local build policy. No root per-user package scriptlets.
- `packaging/rpm_installer.py`, `tools/build-rpm-installer.py`: release-companion graphical install/update UI and native launcher bundle; only fixed-path Fedora DNF is elevated. The expected RPM identity and hash are embedded in the launcher.
- `src/updates.py`: package-manager update discovery/transaction verification; source installations and missing repositories are reported explicitly.
- `desktop/`: desktop/service templates; the installer fills the user's home path.
- `tests/`: isolated packaging, recovery and color-role tests.
- `SOURCE_ORIGINS.json`: allowlisted source origins and hashes at preservation time, before packaging edits.

All Markdown files here are project documentation. Machine-specific preservation reports and private snapshots stay outside the repository.

## Checks

Beta 2's palette-operation behaviour is documented in [PHASE2_NOTES.md](PHASE2_NOTES.md).
Focused checks are `tests/test_palette_operations.py`, `tests/test_palette_flow.py`
and `tests/test_phase2_results.py`. `tools/check-picker.py` covers the readable UI
and recovery gating without real administrator operations. Run
`python3 -B tools/check-picker-live.py --output build/picker-live` for a persistent
private GTK widget/pixel check; container `--picker-live` verifies stock GTK4.

`src/dependencies.py` performs read-only Fedora/RPM detection and invokes only
fixed-path DNF through pkexec for a reviewed package list. It never elevates a
Largo Python script. Keep `PACKAGES` and `requirements-fedora.txt` synchronized.
Default tests mock RPM and authenticated installation; `tools/check-picker.py`
uses a disposable Broadway display to exercise offer/cancel/auth failure/package
failure/success/continue paths. Those UI tests never install real system packages.

Beta 2 combined source candidate: **238 tests passed, no skips**, with
`LARGO_NATIVE_PARITY=1 LARGO_NATIVE_CORE_CHECK=1`, plus the isolated picker and
21-preset native preview/UI checks. Published Hotfix 2 baseline: **208 tests**, with
`LARGO_NATIVE_PARITY=1 LARGO_NATIVE_CORE_CHECK=1`, plus
**38 native GDM stylesheet checks**. GTK sandbox tests use disposable overrides. The
current inventory is 19 custom palettes / 21 presets / 55 wallpapers / 18 defaults.
See [CONSOLIDATION.md](CONSOLIDATION.md) for coverage boundaries and remaining work.

### Native RPM proof

The public RPM reference acceptance command is `python3 -B tools/check-release.py`.
It verifies pinned downloaded artifacts and runs isolated lifecycle and clean
Fedora checks against installed release code. See [release validation](RELEASE_VALIDATION.md)
for evidence locations, scope and the separate interactive GNOME acceptance matrix.

Candidate desktop regressions can additionally use
`tools/check-rpm-container.py OLD NEW --desktop-fixes --log PATH`.
It checks fresh GSettings cursor enrollment and decoded system Xcursor pixels,
42 native Qt5/Qt6 combinations against installed candidate code, and real QDirStat
under a private headless GNOME 50 compositor with stock GTK4. Optional
`--zed-runtime /path/to/zed.app` mounts only that native runtime read-only and
checks native Zed enrollment without preferences, restart notices and actual
dark/light palette loading after reopening. Generated screenshots are saved beside the log. The private bus,
system logind and synthetic test keyring are all container-owned; no host session,
keyring, profile or display is mounted. This is not a physical VM/login test.

The startup hotfix uses metadata `user_asset_layout=system-v1`: immutable assets
stay in package-owned directories and account plans are constrained below 200
files. `tests/test_startup_hotfix.py` guards that budget, checks progress semantics
and ensures legacy transaction cleanup batches directory flushes without dropping
preimage durability or concurrent-edit checks. `tools/check-picker.py` exercises
actual progress-bar updates with a harmless child stream.

`tools/check-rpm.sh OLD NEW --interrupt-first /tmp` additionally interrupts the
actual Beta 1 installer at item 2753 and upgrades/retries it with the hotfix. A
persistent test parent can be supplied with `--gui` to measure real first-account
preparation outside tmpfs. Do not interpret that as testing the user's live VM.

See [PUBLISHING.md](PUBLISHING.md) for builds, namespace lifecycle checks and the
rootless clean-Fedora repository test. The latter resolves actual dependencies,
checks updates as a normal user and upgrades through DNF in a disposable local
repository. No host package or repository is changed. Production signing and
interactive GNOME Software installation are separate release checks.

The fixed system payload is authoritative. Build-ID tracking synchronizes a
guarded per-user compatibility/helper deployment at first launch after upgrade;
unchanged files are skipped. Keep source edits conflict-aware and never invoke
the account installer as a privileged RPM scriptlet.

### Native Qt checks

`src/qt_support.py` owns native Qt profile/palette/launcher planning and semantic
INI recovery; `src/qt_launch.py` scopes plugin selection to GNOME child processes.
The application adapters handle enrollment, normal apply and Vanilla through the
same journals. Do not reintroduce competing Qt writes into `vanilla.py`.

```bash
python3 tools/check-qt.py
```

This optional check requires a C++ compiler, Qt5/Qt6 Widgets development packages,
the native renderer and matching qtct plugins. It compiles disposable probes,
performs real setup and enrolled-only palette updates, checks native Fusion and
QPalette roles through desktop commands, and restores journals. **42 combinations
passed** (19 custom + 2 Vanilla modes, both Qt versions). Missing dependencies fail
explicitly. `--package-root PATH` supports testing signature-verified extracted
packages without installing them; package signature checks occur before extraction.
No regular Qt profile, session environment or application is changed by the check.

```bash
python3 -m unittest discover -s tests -v
```

The default tests use temporary homes and the in-memory GSettings backend. They do not apply colors to the real desktop. With the native Noctalia renderer and GTK/Shell dependencies installed, run the render checks too:

```bash
python3 tools/check-render.py
python3 tools/check-appearance.py
```

This installs into a temporary home, renders every palette and runs the native CSS parsers. It does not apply the output. The Shell parser currently uses the Fedora GNOME 50 / Mutter 18 library paths.

`check-appearance.py` uses a temporary home and in-memory GSettings. It exercises native rendering/publication, initial cursor/icon setup, every supplied wallpaper default, two palette-colored icon slots, personal wallpaper memory, Vanilla Light/Dark/custom recovery, reinstall preservation and uninstall restoration. Shell status and unrelated app refreshes are isolated; the icon helper's GSettings CLI is bridged to the same in-process memory backend. It does not establish live compositor visuals or login behavior.

On a configured GNOME test desktop, use `project-largo verify --output /tmp/project-largo-validation` to check that installation's integrations. Live switching, actual login/logout and application visuals are separate checks; passing an isolated render does not establish their behavior.

## Packaging changes from the preserved baseline

- Renamed the visible picker and launcher to Project Largo.
- Replaced the original machine-specific runtime-backup dependency with a state-directory baseline.
- Allowed absent Niri/Steam configuration and absent Codex/LibreOffice client profiles.
- Look up User Themes schemas in user/system extension locations.
- Added a user-local source installer, installer file backups and documentation.
- Removed the author-specific absolute wallpaper source path from the Largo palette metadata.
- Treat an absent Noctalia settings file as empty optional compatibility input for both wallpaper pairings and integration selections; read template selections from their top-level table.
- Seed missing generated GTK CSS with comment-only runtime placeholders before adding imports, without overwriting existing colors or tracking mutable output as installer-owned source.
- Check required renderer/resource prerequisites before rendering and document Fedora's `glib2-devel` package for `gresource`.

Consolidation adds light-mode propagation, Bubblegum, shared Shell chrome roles,
native app adapters and GTK4 entry commits to the Alpha base. The renderer
boundary and guarded setup remain; see [INTEGRATIONS.md](INTEGRATIONS.md).
No theme editor, import UI or wallpaper gallery has been added.

### Installer transaction boundary

Install/uninstall serialize using an advisory lock on the existing home directory.
Dry-run creates no lock file or state directory. Ownership preflight checks all
committed records before planning a reinstall, including removed-from-kit paths;
it rejects changed contents or destination targets. Only the known GTK4 commit
marker (and its added terminal newline) is normalized for the GTK entry check.

Publication saves preimages, hashes and modes in a durable journal, persists each
write's intent before atomic replacement, then verifies every resulting file.
Initial backups, absent GTK output seeds, source files, provenance and the final
ownership manifest are in that transaction. Exceptions trigger recovery;
interruption leaves it for the next normal invocation. Recovery validates all
entries and backup hashes before rolling attempted writes back in reverse order.
Concurrent edits block recovery. This is recoverable multi-file publication,
not one atomic swap of the whole installation.

`appearance.setup()` runs after publication commits, outside that journal.
Uninstall performs ownership preflight and restores files sequentially; it is
not itself a journaled removal transaction. Application operation journals and
palette snapshots are separate. See [RECOVERY.md](RECOVERY.md).

## Historical support evidence

The dated counts and results below describe the earlier private baseline, not
the current consolidation test run or a clean-machine parity certification.

Before packaging, the working desktop passed native Light/Dark/custom switching, separate wallpaper memories, custom same-theme reapply, startup restore command, listener restart, cursor preservation and Niri isolation checks. All 18 custom Shell stylesheets parsed; tested top-bar text contrast was at least 8.72:1.

These checks describe the original configured machine. The package's independent checks are documented above. A clean-machine interactive installation, other GNOME major versions and full application-profile enrollment remain unverified.

### Clean-install regression checks (2026-10-20)

The nine isolated tests cover absent Noctalia user settings, GNOME appearance changes with in-memory settings and a mocked Shell theme selection, unchanged wallpaper without optional pairings, existing favorite/memory precedence, actionable missing-`gresource` errors, first-run GTK placeholders and preservation of generated colors through reinstall/removal, alongside the existing recovery checks. All 18 palettes also rendered in a fresh temporary home and passed native GTK/Shell CSS parsing. These checks do not establish full interactive VM or login behavior.

### Complete appearance setup checks (2026-10-20)

The suite now has 11 tests, including one-time appearance enrollment/selective recovery and comment-preserving GTK setting edits. Native isolated appearance switching additionally passed cursor file magic/size preservation, image-header loading for all 54 wallpapers, all 17 default associations, exact Largo/Nord foreground colors in generated icon files and markers, Light/Dark/custom recovery, user wallpaper-memory precedence, reinstall preservation and previous-selection restoration on removal. All 18 palettes passed native CSS parsing again with the bundled assets installed. Interactive VM visuals and login remain separate checks.

### Zen UI palette coverage (2026-10-20)

The bundled Zen chrome/content templates now include the subsequent native UI coverage work: expanded URL popup, shared confirmation and input prompts, menus/tooltips, site/bookmark/permission panels, settings subdialogs and print controls. The content template explicitly selects browser-owned `chrome://` documents rather than arbitrary content pages.

The configured Fedora machine passed 18 paired palette renders, 36 native Zen CSS parses, five text/background contrast pairs per palette (minimum 4.97:1), representative isolated native popup/dialog/input/print checks and an unrelated-content isolation check. Earlier URL-popup, confirmation-control, native-radius and gradient-role checks also passed. Individual uncommon dialogs have not each been visually checked. Machine-specific test profiles, evidence and selective rollback snapshots remain outside this repository.

The templates continue to use the existing engine deployment path. Fully quit and reopen Zen after changing palettes; the browser loads these styles at startup.

## Contributing

### First-run enrollment checks

The expanded suite covers fresh/later installation, stale uninstalled profiles,
native/Flatpak command discovery, verified registration rather than exit-code
trust, per-target failures, profile locks/concurrent edits, note-access guards,
repeat setup, ordinary updates and conflict-aware restoration. The GDM system
transaction test substitutes a synthetic system root and mocked service commands.
It does not install root files on the development machine.
On 2026-10-20, all **50 unit tests**, all 18 native palette/CSS checks, isolated
appearance switching/recovery and the three optional checks below passed locally.

Additional optional checks on the documented Fedora dependencies:

```bash
python3 tools/check-picker.py
python3 tools/check-gdm.py
python3 tools/check-office.py
```

The picker check uses a private GTK4 Broadway display and non-unique app identity,
with fixture backend results. The GDM check parses 36 real stylesheets and checks
Vanilla stock equality without root installation. The office check uses real
native unopkg with both HOME/XDG paths and UserInstallation isolated in a temporary
directory, verifies deployed colors/registration/idempotence and restores the
profile/launchers; it never opens the regular suite or touches its default profile.
Its process guard is scoped to the exclusively owned disposable profile, so live
instances using different profiles do not prevent this isolated check.
It also verifies that setup artifacts match ordinary application artifacts and
that malformed unrelated Fastfetch/Starship settings do not block setup rendering.

Flatpak extension installation/activation and clean-VM interactive application
visuals remain separate from fixture and native tests. Status readiness is a
configuration/registration claim, not proof of every application's live pixels.

Keep patches focused, preserve unrelated user configuration, and describe which environment you tested. Application integration changes should identify their owned configuration fields and how to undo them. Add tests for meaningful recovery, input-validation or cross-theme behavior changes.

Potential next iterations: theme import, per-theme wallpaper galleries, a theme editor, and further individually verified adapters. These are ideas, not release promises.
