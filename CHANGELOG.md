# Changelog

## 0.2.0-beta.2.5 — Beta 2.5 — 2026-12-01

- Move setup/status/recheck/retry into the header menu. Run setup directly without
  opening the status window; retain required-component installation decisions.
- Add persistent, error-coloured attention indicators and toolkit-grouped
  diagnostics. Do not classify optional absent apps or reopen notices as errors.
- Explain that some apps keep GTK processes alive after their windows close;
  recommend signing out/in for the most consistent desktop-wide refresh.
- Retry eligible unresolved app updates once during Apply, inherit native GTK
  profile enrollment within an already configured app, and add the missing
  palette-coloured Ptyxis icon alias. Preserve profile locks and recovery journals.
- Make repeated login-screen matching reuse a verified configured publisher
  without authentication; retain administrator setup for installation/migration.
- Preserve Beta 2 previews, recovery and graphical installer. See
  [Beta 2.5 notes](BETA25_NOTES.md) for updating and remaining verification limits.

## 0.2.0-beta.2 — Beta 2 — 2026-12-01

- Preview the selected preset with isolated native GTK4/libadwaita and Qt6/Fusion
  widget samples before applying it; enlarge samples and adapt to narrow windows.
  Include the Fedora PyQt6 runtime dependency. Preview does not change the desktop.
- Add a graphical installer ZIP containing the matching RPM and native launcher,
  with pinned checksum/identity, normal Fedora DNF authentication, update/reinstall
  detection and installation verification. This avoids the external GNOME Software
  local-RPM authorization regression without modifying GNOME Software or polkit.

- Journal desktop file/settings intent and core commit durably; recover interrupted
  custom, Vanilla and resumption changes without overwriting later user edits.
- Keep a committed desktop palette when optional app refresh fails/interruption
  occurs, and offer targeted retries, readiness refresh and retained-journal recovery.
- Distinguish selected/applied presets and show friendly app names/next actions;
  put backend paths, identifiers and backup commands under Details.
- Explain optional login-screen support separately from app theme setup; correct
  the misleading GDM installation message and expose recoverable structured results.
- Reload Largo's own process-local CSS provider live, including native stock
  light/dark colours, and remove the extra Niri/Noctalia header sentence.
- Retain all Beta 1 hotfixes and add a shared parallel-work/release handoff protocol.
  See [BETA2_NOTES.md](BETA2_NOTES.md) for upgrading and the verification boundaries.
- Keep standalone wallpaper restoration independent of the User Themes extension;
  palette operations still journal wallpaper setting writes for recovery.

## 0.2.0-beta.1.2 — Beta 1 Hotfix 2 — 2026-12-01

- Run initial Bibata enrollment for a genuinely fresh RPM account instead of
  adopting its unconfigured cursor as an existing installation. Preserve size
  and later personal choices; repair eligible unchanged-default old RPM accounts
  without altering their installer-owned appearance baseline.
- Enroll native Zed when its default settings have not produced `settings.json`.
  Journal the newly created file, preserve JSONC edits and selectively restore it.
  Keep settings creation out of renderer staging, publish self-contained native
  theme definitions, and report Restart required instead of assuming repeated
  file-watch updates are visible. Verify readiness after a fresh process.
- Route supported GNOME Qt launchers through Xwayland/GTK4 Mutter title bars when
  an X display is available; preserve explicit backend choices and other desktops.
  Stock GTK4 frame-helper CSS caching remains documented separately.
- Declare `procps-ng` and Xwayland runtime requirements. Add actual cursor lookup,
  Qt palette and private GNOME/QDirStat/native Zed rendering checks to the
  released-RPM reference workflow. Earlier release attachments are unchanged.

## 0.2.0-beta.1.1 — Beta 1 Hotfix 1 — 2026-12-01

- Keep immutable wallpapers in the system RPM payload and install icon/cursor
  bases as uniquely named system themes. Native first-account planning no longer
  expands and durably copies more than 6,000 static assets into each account.
- Stream preparation/recovery/verification progress into a progress bar; show
  when a step has stopped reporting progress rather than displaying only a spinner.
- Recover interrupted Beta 1 copies with one flush per restored directory,
  retaining durable file preimages, whole-journal validation and conflict checks.
- Keep source/manual asset deployment compatible. Palette-colored icon slots
  remain user-owned and are generated from the read-only packaged base.
- Add a regression budget of fewer than 200 planned account files. The published
  Beta 1 release and tag are not rewritten by this repository hotfix.

## 0.2.0-beta.1 — 2026-11-30

- First unified GitHub beta, with Fedora RPM/SRPM and source release artifacts.
- State the project's independence from Valve, Dota 2 and the Largo character.
  Retain separate artwork terms and exact Valve wallpaper attribution.
- This is a prerelease, not COPR publication; no public DNF update repository is
  enabled or promised. See BETA_NOTES.md for installation and limitations.

- Add local Fedora RPM/SRPM builds, automatic package dependencies, AppStream
  metadata and an authoritative system launcher with guarded per-account migration.
  No privileged package scriptlet configures a user's home.
- Add a DNF-backed Updates screen with release notes, verified package upgrades
  and persistent Reopen requirement. Missing repositories/source installs are
  reported honestly. Appearance actions wait for reopening after an upgrade.
- Validate namespace RPM install/upgrade/erase and clean rootless Fedora repository
  dependency resolution, normal-user setup/update discovery and DNF upgrade.
  Local proof artifacts remain unsigned and not publishable until documented
  wallpaper/community-template provenance is resolved. Combined suite: 187 tests.

- Add in-app missing-component detection and **Install and continue** to setup.
  Only Fedora DNF is authenticated via Polkit; package verification precedes
  automatic continuation into normal unprivileged integration setup. Support
  cancellation, failure/retry, progress and continuing with existing components.
- Dependency/backend tests plus isolated real GTK flow checks cover successful,
  cancelled and failed installation without performing real package transactions.

- Include qt5ct, qt6ct and both Qt Wayland packages in the standard combined
  Fedora dependency set, documented in the README/install guide and recorded in
  `requirements-fedora.txt` for distribution tooling.

- Add maintained native Qt5/Qt6 Widgets setup, Fusion palette selection, same-ID
  GNOME-scoped desktop/action enrollment and `qt-run` for terminal launches.
- Keep Qt custom/Vanilla transitions and selective INI recovery in adapter
  journals; preserve fonts/unrelated settings and report missing plugins.
- Add actual native Qt5/Qt6 checks: 42 palette/mode combinations passed through
  enrolled launchers, plus restoration/non-GNOME routing. Combined suite: 163
  tests passed with native core/parity enabled. Qt Flatpak/QML/custom styles remain
  outside the native Widgets support claim; reopening apps is expected.

- Retain the GitHub Alpha 1 release as the distribution base, including the original install commands and application IDs. This checkout is not a published release or complete local-desktop parity.
- Add light Bubblegum and mode-aware rendering: 19 custom palettes, 21 total presets, 55 wallpapers and 18 supplied defaults.
- Add shared GNOME panel/dash roles, independent dock color, YAMIS symbolic aliases and GTK4 entry-file commits. Live GTK CSS still requires a separately patched toolkit.
- Add native Zed, Ptyxis and GNOME Text Editor setup/repair, palette updates and restoration through the integration backend.
- Add WordCraft/OpenCode desktop data adapters with verified runtime-byte and launcher detection, plus exact-input advanced recipes and read-only checks. No custom runtime or GTK package is automatically deployed.
- Add `--migrate-local` installation preserving existing appearance enrollment and wallpaper memory, and version identification in the picker. Existing enabled Obsidian snippets can be adopted without editing locked profiles or personal notes.
- Reuse complete managed user GTK3 base themes when their system package is absent. Extend the native Zotero bridge manifest to version 10.
- Carry light/dark mode into GDM requests and wallpaper preparation while retaining separate administrator setup and stock Vanilla resources.
- Add read-only installer ownership preflight, guarded durable publication/recovery and source provenance. Appearance enrollment and sequential uninstall remain separate from the publication journal.
- Add journaled `gtk-support` setup for installed adw-gtk3 light/dark base themes and per-application Flatpak GTK/icon/theme access, preserving explicit user denials.
- Tolerate removed optional Noctalia template inventory entries during GNOME staging.
- Add journaled `gnome-launchers` setup for direct Spotify/Chromium Flatpak launchers, preserving non-GNOME arguments and unrelated Chromium preferences. Custom wrappers/PWA conversions remain explicit review cases.
- Combined checks: 153 tests passed with native parity/core checks enabled and no skips; migrated reference-GNOME Catppuccin apply and unchanged appearance-selection checks passed. Prior 38 native GDM stylesheet checks retain their scope. Historical results below retain their original scope.
- Document remaining portability, root GTK, launcher, runtime-deployment, physical clean-GNOME and license/provenance gaps in [CONSOLIDATION.md](CONSOLIDATION.md).

## 0.1.0-alpha.1 — 2026-10-20

- Start a separate new-user-focused Alpha repository from the current first-run build, retaining runtime code and assets.
- Add a first-install guide, recovery guide, versioned source kit and Alpha verification notes.
- Correct an appearance test fixture to use bundled palettes, allowing the full extracted-source suite to run without an existing Largo installation.

- Add GTK **Set up / Refresh integrations** and matching setup/status/repair/recovery commands with per-profile outcomes and isolated verification.
- Discover installed native/Flatpak apps and registered profiles again on each run; skip missing apps and continue after individual failures.
- Introduce a Largo-owned renderer API and independent integration registry, retaining the native Noctalia backend and optional Niri compatibility.
- Enroll guarded LibreOffice, Zen, registered Obsidian vaults and native Zotero; maintain generated assets during ordinary palette application and reversible Vanilla transitions.
- Discover LibreOffice unopkg inside its actual sandbox; verify registration and exact colors, preserve retryable failures and support GTK3 desktop routes.
- Add separately authenticated, account-bound GDM system setup/restoration based on the existing local implementation, without session/login-manager restart.
- Install and enroll Bibata Modern Ice and YAMIS icons by default, preserving cursor size and previous selections for removal.
- Include 54 currently associated wallpapers, with portable defaults for 17 custom themes; Solarized intentionally keeps the current background.
- Preserve wallpaper memory and later cursor/icon choices on reinstall; provide `wallpaper-default` to explicitly reset the active custom theme's wallpaper.
- Avoid capturing an inferred preset's wallpaper before the first successful application, including listener startup.
- Support fresh GTK settings files in the icon recoloring helper and include cursor source/artwork notices and an integrity manifest.
- Allow GNOME theme application without an existing Noctalia settings file; optional wallpaper pairings leave the current wallpaper intact when absent.
- Keep Noctalia settings optional for Niri selection and historical wallpaper pairings; application template selections are now Largo-owned.
- Seed absent GTK runtime stylesheets before installing their imports, preserving existing generated colors on reinstall.
- Document Fedora's `glib2-devel`/`gresource` dependency and report missing renderer/resource prerequisites before rendering.
- Connect Zen's expanded URL popup, confirmation dialogs, menus, tooltips, site/bookmark/permission panels and shared controls to the selected palette.
- Theme browser-owned settings subdialogs, text-entry prompts and print controls through an explicit `chrome://` document allowlist.
- Preserve native workspace gradients and layout; startup-loaded Zen styles require a full browser quit/reopen after switching palettes.

## Historical baseline — original experimental source snapshot

- Publish the working GNOME palette picker as **Project Largo**.
- Preserve 18 custom dark palettes and native Vanilla Gnome Light/Dark presets.
- Preserve darkest-role GNOME top bars and per-theme wallpaper memory.
- Include existing application integration templates/helpers, source installer, recovery information and isolated checks.
- Retain legacy internal IDs and paths for compatibility with the original installation.

This is an early source version. Automatic theme importing/editing and an in-app wallpaper gallery are not implemented. First-run integration scope and remaining interactive verification are documented in INTEGRATIONS.md.
