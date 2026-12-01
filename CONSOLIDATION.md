# Consolidation implementation and remaining parity

## Base and scope

The [GitHub Alpha 1 release](https://github.com/buffakee/project-largo-alpha/releases/tag/v0.1.0-alpha.1)
remains the distribution base. This checkout consolidates selected later local
features into that first-run implementation. It retains the original installation
experience, commands, application IDs and paths; no replacement release is
published or implied. Version `0.2.0-dev` identifies the unified development build,
not a public release. `UPSTREAM_SNAPSHOT.json` and `SOURCE_ORIGINS.json` describe historical
inputs rather than a hash manifest of every current modification.

Current inventory: **19 custom palettes**, **21 presets** including Vanilla
Light/Dark, **55 wallpapers**, **18 supplied defaults**. Bubblegum is light;
Solarized retains the current background. Existing wallpaper memory takes priority.

## Consolidation matrix

“Local feature” identifies the implementation being consolidated, not evidence
that a new clean installation has reproduced the original configured desktop.

| Area / local feature | Implementation in this checkout | Remaining parity or verification boundary |
| --- | --- | --- |
| GitHub Alpha installation | Original prerequisites, download/clone routes, user-local installer, picker and integration workflow retained. | Released archive/tag remains the older base; consolidation is unreleased. |
| Bubblegum and light-mode propagation | Palette, wallpaper/default, mode-aware render/settings and app data; 19 custom / 21 total presets. | Physical cross-application light/dark acceptance on a clean GNOME installation pending. |
| GNOME Shell chrome | Source-derived panel/dash roles, separate dock surface and contrast validation in `src/shell-roles.py`; native geometry retained. | GNOME 50 scope; physical Shell state/overview checks are not established by unit fixtures. |
| YAMIS refinements | Symbolic aliases and palette-driven icon generation in the shared helper. | Full physical tray/application icon coverage pending. |
| Native Zed | Watched appearance files, JSONC-preserving overrides, terminal roles, Vanilla and selective restoration. | Native initialized settings only; no Flatpak enrollment or project/workspace setup. |
| Native Ptyxis | Generated A/B palettes, registered profile GSettings, per-profile refresh tracking and recovery. | No profile creation; terminal palette support does not make GTK window CSS live. |
| Native Text Editor | GtkSourceView 4/5 schemes and native style-scheme setting, with restoration. | Running clients can cache a same-ID scheme; reopen if needed. No document editing. |
| Native Qt5 / Qt6 Widgets | Journaled qtct/Fusion setup, full palettes, same-ID launcher/action enrollment and GNOME-scoped `qt-run`; custom and neutral Vanilla modes. | Reopen apps. Flatpak/QML/custom/private-runtime and unsupported launcher cases are not inferred; standard qtct profiles remain user-wide. 42 native palette/mode checks passed. |
| GTK4 live CSS | Entry-file marker committed after publication/recovery; exact-source manual monitor patch recipe. | Patched GTK is not built/installed automatically. Host patch does not modify Flatpak GTK; physical library/transition checks required. |
| Existing guarded app setup | Alpha LibreOffice, Zen, Obsidian and native Zotero enrollment retained through shared renderer/journals. | Real sandbox activation and fresh-profile visuals remain separate checks; Zotero Flatpak excluded. |
| GDM mode support | Validated light/dark request data and mode-aware wallpaper preparation; separate authenticated publisher and stock Vanilla resources. | 38 native stylesheet checks are not an actual login/greeter test. No automatic restart or login-manager selection. |
| WordCraft local adaptation | Opt-in palette-data adapter; exact v0.11.0 Rust patch and manual Flatpak build recipe. | No custom runtime auto deployment, binary attestation or automatic capability enablement. Compatible Flatpak and actual launch/live behavior must be verified separately. |
| OpenCode desktop local adaptation | Opt-in data adapter; exact-input 1.19.4 hooks, guarded manual staging and read-only payload verification. | No launcher/runtime auto deployment. Verify launch route/live behavior; updated inputs require review and stock fallback. OpenCode TUI is separate. |
| Installer upgrade/recovery | Read-only ownership preflight, durable publication journal, provenance and guarded rollback. | Appearance enrollment is post-commit; uninstall is sequential, not journaled. Not a whole-system migration manager. |
| Native RPM and app updates | Local RPM/SRPM build, dependency declarations, AppStream/same-ID desktop entry, unprivileged first-account migration and DNF-backed Updates/Reopen interface. Namespace and clean rootless Fedora repository proofs passed. | Current artifacts are unsigned/local-only due to recorded asset provenance. Public signed repository/enrollment and GNOME Software click-through remain release tasks. |
| In-app component installation | Setup detects missing standard Fedora packages, offers Install and continue, authenticates only DNF via Polkit, verifies installation and resumes user setup. | Python/PyGObject/GTK4/libadwaita must already launch the app. User Themes and optional administrator/app-specific work remain separate. Real package transactions were not triggered by tests. |
| Flatpak permissions and base theme | `gtk-support` copies installed light/dark adw-gtk3 themes and journals per-application read-only GTK/icon/theme access for supported installed Flatpaks. | User/global denials and unmanaged themes require review; sandbox visuals need reopening and physical validation. No global grants or root GTK changes. |
| Root GTK appearance | No automatic privileged GTK configuration. | Local root GTK links/setup are not consolidated into first-run installation. |
| Chromium / Spotify launchers | `gnome-launchers` enrolls direct Flatpak launchers, GNOME-only X11/GTK routing and guarded Chromium GTK/frame preferences. Existing metadata and unrelated profile settings are retained. | Custom wrappers, custom data directories and installed PWA-to-URL conversion require review; native frame/window identity visuals unverified. Spotify Spicetify remains a separate prerequisite. |
| Physical clean GNOME verification | Isolated tests and native resource checks are available. | Full fresh installation, application reopening, visual switching, logout/login and greeter behavior remain pending. |
| Licensing/provenance | Existing notices and historical origin records retained; advanced recipes pin reviewed input bytes. | Wallpaper artist/license provenance, community-template license status and GTK patch upstream attribution remain unresolved. Hashes are not a license grant. |

## Native setup versus advanced capabilities

Ordinary **Set up / Refresh integrations** now includes native `zed`, `ptyxis`
and `text-editor`, plus `gtk-support` and `gnome-launchers`, alongside the Alpha adapters. It does not install those apps.
Zed requires initialized settings; Ptyxis requires registered profiles; GTK app
schemas must be available. GDM remains a separate administrator action.

`wordcraft` and `opencode-desktop` join default setup when runtime bytes, palette
data paths and launch routes match a supported build. Manual capability flags
cannot bypass this check. Compatible existing runtimes are adopted automatically;
stock and incompatible applications remain untouched.

`tools/setup-advanced.py plan` and `check` are read-only. Source checks validate
reviewed inputs; OpenCode runtime checks compare staged payloads without launching
the app. `detect` verifies supported existing deployments; explicit `migrate`
records verified capabilities with a backup. No command downloads or deploys app
binaries. GTK patch deployment remains manual. The separate OpenCode
staging utility writes only an explicitly requested new staging directory and
does not install a launcher. See [advanced recipes](extras/advanced/README.md) and
[integration gates](INTEGRATIONS.md#optional-advanced-runtime-gates).

## Installer guarantees and limits

`python3 install.py --dry-run` checks ownership and plans without creating files,
changing settings or starting services. Install/uninstall take an advisory lock
on the existing home directory. Reinstall checks all committed records, even
files no longer present in the new kit, before publication. Content changes or
redirected destinations require review; only the known GTK4 entry marker is
normalized. Removed-from-kit files remain recorded, not silently pruned.

Publication journals preimages/hashes/modes, records each attempted write before
atomic replacement and verifies all published results. Original backups,
missing-only GTK output seeds, source files, provenance and the final ownership
manifest are covered. On failure it attempts rollback; a pending transaction is
recovered before a normal install/uninstall proceeds. Dry-run refuses it. Recovery
validates targets and backup checksums first, then restores attempted writes in
reverse order. Concurrent edits block recovery rather than being overwritten.

This is recoverable multi-file publication, not a single atomic directory swap.
Initial cursor/icon enrollment runs afterward with a separate record. Uninstall
preflights ownership but restores files sequentially without its own publication
journal. App journals, palette snapshots and privileged GDM recovery are separate.
See [RECOVERY.md](RECOVERY.md) before removing sources or resolving a conflict.

## Verification record

The combined consolidation suite passed **197 tests with no skips**, with
`LARGO_NATIVE_PARITY=1 LARGO_NATIVE_CORE_CHECK=1`. This includes installed-source
setup/apply/Vanilla/recovery and native rendering of all 19 palettes. Separately,
**38 native GDM stylesheet checks** and exact Vanilla resource equality passed.
GTK/Flatpak enrollment has also completed on the migrated reference desktop.
Native Qt5/Qt6 checks also passed **42 actual Fusion/QPalette combinations**,
using enrolled launchers, followed by journal restoration and non-GNOME routing.
Code paths and native parsers are not proof of physical application pixels.
Dependency tests mock privileged transactions; the disposable native GTK picker
check exercises offer/cancel/authentication failure/install failure/success/skip
and automatic continuation. Installed RPM inventory and Fedora package availability
were checked read-only on the reference host; no root package transaction was run.

Earlier private Alpha evidence — 50 tests, 18 palette checks, 36 GDM parses and
the other dated checks — remains explicitly historical in
[ALPHA_NOTES.md](ALPHA_NOTES.md) and [DEVELOPMENT.md](DEVELOPMENT.md). It must not be
presented as testing of every consolidation addition. Original-desktop screenshots
are illustrative, not clean-install evidence.

## Distribution and provenance boundary

This is not complete full parity and is not a publication approval. Preserve
existing notices and resolve the gaps listed in [THIRD_PARTY.md](THIRD_PARTY.md),
the [appearance notes](assets/appearance/README.md) and the
[advanced provenance section](extras/advanced/README.md#provenance-licensing-and-limits)
before redistributing affected material. Historical asset-count prose in retained
provenance records describes the base; the current inventory above includes
Bubblegum. Neither checksum manifests nor palette attribution establish image
redistribution rights. No private reports, deployment backups, profiles or
authentication data are needed to follow these project instructions.
