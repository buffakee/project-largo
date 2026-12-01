# First-run application integrations

The Beta 2.5 picker places **Set up app themes**, **App theme status** and
**Recheck app theme status** in the header menu. Setup runs directly with progress
in the main window; it does not open the status window. Missing packages still
offer **Install and continue**. On errors or incomplete setup, a red warning icon
appears on the menu and beside **App theme status**. Open that view for grouped
**GTK 3**, **GTK 4**, **Qt 5**, **Qt 6** and app-specific diagnostics, per-target
repair and recovery. Reopening notices and absent optional apps are not errors.
Older Beta 2 builds retain their previous layout; see [Beta 2.5 notes](BETA25_NOTES.md).

First time: open the menu → **Set up app themes**, then select a theme and
**Apply theme**. After setup, normal use is simply select → Apply. Setup is needed
again only when adding apps/profiles that need additional intervention; new native
Terminal profiles inherit existing Terminal enrollment on the next Apply.
Checking status and pressing Retry are troubleshooting actions, not routine steps.
For the most consistent desktop-wide results, sign out and sign back in after
Apply. Largo updates supported live settings where possible, but closing an app's
window can leave its GTK process running with older startup-loaded CSS.
The current **applied** preset is used, not a different highlighted picker row.
On a new installation, setup can render the reported default preset before the
first desktop apply. Later palette changes update enrolled integrations.

## Installing required components from setup

On Fedora, the menu's **Set up app themes** action checks the
standard GTK/Qt dependency set before changing application profiles. Missing
packages are listed in a details expander. **Install and continue** invokes only
`/usr/bin/dnf` through Polkit's `/usr/bin/pkexec`; application code and user
configuration never run as root. The fixed reviewed package set matches
`requirements-fedora.txt`. Installation uses the Fedora main/updates repositories.

The window remains responsive and displays package-manager progress. Successful
exit is rechecked against RPM before setup resumes. Cancelling the offer, denied
authentication, transaction errors and failed verification leave integration
setup unstarted and offer a normal retry. Packages already successfully installed
are retained; they are not rolled back if a later optional app needs attention.
**Continue without installing** retains the original setup behavior, with missing
components reported by adapters. Status-only checks never authenticate or install.

This GUI flow requires Python/PyGObject/GTK4/libadwaita to be present so the picker
can open. Unsupported distributions or missing DNF/Polkit receive manual guidance.
CLI integration commands remain non-installing; GDM and application-specific
optional dependencies retain their separate setup requirements.
Close applications before enrolling guarded profiles; the native live-settings
adapters described below allow appearance updates while running. Missing optional
applications are successful skips; they are not installed by Largo.

Every operation discovers installed native/Flatpak applications and registered
profiles/vaults again. Old profile directories alone do not prove an application
is installed. After installing an app or adding a profile, run setup again.
Setup and repair share the same idempotent verification/transaction backend.

## Commands

```bash
project-largo integrations status
project-largo integrations status --json
project-largo integrations setup --dry-run
project-largo integrations setup
project-largo integrations setup --app zen
project-largo integrations repair --app libreoffice --json
project-largo integrations restore OPERATION
project-largo integrations admin-setup gdm
project-largo integrations admin-restore ADMIN_OPERATION
```

`--app` accepts `libreoffice`, `zen`, `obsidian`, `zotero`, `gdm`, `zed`,
`ptyxis`, `text-editor`, `qt5`, `qt6`, `gtk-support`, `gnome-launchers`, `wordcraft`, or `opencode-desktop`. The last two are
advanced opt-ins, not stock-runtime support. Status does
not write integration state or application profiles and never invokes unopkg.
Dry-run inspects current hooks without changing configuration. Setup/repair
render the current preset using the native Noctalia backend and apply only the
maintained app artifacts; they do not reset GNOME settings, cursor/icon choices
or wallpaper memory. Mutating CLI operations serialize with palette application.

Exit codes: **0** means no failure/blocking setup action (including missing apps
and reopening notices), **1** means failure, **2** means user/administrator action
is required. JSON retains every individual outcome even when another app fails.

## Status meanings

| State | Meaning |
| --- | --- |
| Ready | The adapter verified its owned configuration and generated assets. GDM also requires the queued request to match the root publication. Advanced runtime compatibility remains caller-attested. This does not prove visual appearance. |
| Not installed | Optional application/backend is absent; skipped successfully. |
| Setup needed | Missing/outdated hooks, missing generated artifacts, a disabled Zotero bridge, or a queued GDM publication not yet verified. Details identify the next action. |
| Open app once | The app is installed but no usable registered profile/vault/workspace exists. Open it, finish its initial setup, close it, and retry. |
| Restart required | Startup-loaded files changed or Zotero has not activated its installed bridge. Fully quit/reopen the app. |
| Close app and retry | A process/profile lock prevents safe profile or extension work. Close the app and retry setup or ordinary palette application. |
| Administrator setup required | Optional GDM system setup or a required native LibreOffice GTK3 package needs administrator action. |
| Failed | Discovery, parsing, command execution, verification or recovery failed. Other targets continue; details and retained operation IDs identify recovery. |

Process checks are conservative across profiles of the same application. Active
profile locks also block edits. Largo never deletes a lock to force access.
Restart notices are conservative: a fresh process after publication plus unchanged
verified hooks can establish readiness while running; a closed application may
still show a reopening notice when no launch observation is available. Zotero
add-on activation is checked separately. Changes to a shared/symlinked profile
configuration require review instead of writing through that link.

## Maintained adapters

### LibreOffice: native and Flatpak

Native unopkg is discovered on PATH or in supported `/usr/lib*` and TDF `/opt`
layouts. Flatpak discovery queries the actual sandbox, including Fedora's
`/app/bin/unopkg`; it does not assume the upstream `/app/libreoffice` layout.
Sandbox configuration/data locations are queried from its XDG environment.
The extension archive is staged inside the sandbox's own data directory, without
adding permanent filesystem permissions or a global Flatpak environment override.

Initialized versioned profiles under native `~/.config/libreoffice` and Flatpak
`~/.var/app/org.libreoffice.LibreOffice/config/libreoffice` are supported. Arbitrary
custom `UserInstallation` directories are not searched. No initialized profile
is manufactured. Native GTK3 plugin availability and sandbox GTK3 support are
checked; Fedora's native package is `libreoffice-gtk3`.

The color extension is installed while closed. Readiness checks include its
identity, deployed color XML, package mapping and bundle/configuration backend
registration. A zero exit status alone is insufficient. Native and Flatpak
outcomes are independent, and failed/deferred work is retried rather than cached
as success. Extension-manager storage and affected settings are backed up before
commands run; a failed install restores them when safe.

Existing supported desktop IDs, MIME types, actions and original command arguments
are retained in user overrides. A generated launcher selects the GTK3 route,
uses the native color route in Vanilla, and retries deferred extension work before
launching. Existing running LibreOffice instances keep their backend until fully
closed. Direct shell invocations bypass this desktop-launcher environment.

### Zen: native and Flatpak

Only profiles registered in `profiles.ini` under native `~/.zen`,
`~/.config/zen`, or Flatpak `~/.var/app/app.zen_browser.zen/.zen` are enrolled.
Startup preferences, chrome/content imports and profile-local generated CSS are
managed without duplicates. Known legacy shared imports are adopted.

The supported native `zen-sessions.jsonlz4` spaces format is decoded with system
liblz4 while closed and profile-locked. Only each space's gradient type/color
references are changed; native opacity, texture, angle and all non-theme session
data are preserved. The existing approved primary/surface-variant/surface slots
remain in use. Unsupported schemas fail before profile changes. Restoration
matches workspace IDs and preserves later tabs and other session data.

New spaces/profiles are discovered on later setup; ordinary application also
rechecks enrolled closed profiles. CSS loaded at startup requires reopening.

### Obsidian: registered native/Flatpak vaults

Only the native/Flatpak `obsidian.json` registries and each registered vault's
`.obsidian/appearance.json` and `.obsidian/snippets/noctalia.css` are accessed.
Vault contents and personal notes are never traversed, read or modified.
Other snippet entries, themes and settings are retained. Vanilla suspends the
snippet and stock-appearance overrides reversibly, preserving unrelated later
JSON edits. When running, only the already-enrolled generated CSS is updated;
appearance settings wait until closed.

### Native Zotero

Registered profiles under `~/.zotero/zotero` or `~/.zotero` receive UI imports,
the stylesheet-loading preference and the existing local PDF bridge as an XPI.
The package retains the existing `omarchy-pdf-theme@local` ID and is versioned
1.0.4. It targets Zotero 7–9 and uses the existing private reader API bridge;
future Zotero versions require compatibility review. A newer bridge is preserved
for review rather than downgraded. Other add-ons are untouched. Zotero-owned
extension-manager records are inspected for activation, not edited to force it.

Reopen Zotero and enable the bridge in its plugin manager if reported disabled.
The bridge reads generated palette data and does not alter synced reader
preferences, attachments or document content. Vanilla disables its override.
**Zotero Flatpak is explicitly outside maintained scope** and is never enrolled.

### Native Zed, Ptyxis and GNOME Text Editor

These three adapters participate in ordinary setup/repair and palette updates.
They discover native applications; this does not enroll their Flatpak variants.

- **Zed** detects the native executable and uses `~/.config/zed/settings.json`.
  Zed can run with defaults without creating that file: explicit setup now creates
  a journaled preferences file when absent, rather than repeatedly asking the user
  to open Zed once. Status and dry-run do not create it. It publishes
  `themes/project-largo.json` alongside settings changes, using native
  theme/terminal definitions and overrides. JSONC comments and unrelated settings/overrides are
  preserved; restoration merges owned members and refuses conflicting edits.
  Planning checks for concurrent changes before publishing. Vanilla selects
  native One Light/Dark appearance. Restoration removes a newly created file if
  unchanged, or retains unrelated later settings through the semantic merge.
  Settings can be staged while Zed runs, but **Restart required** is reported
  after a change: native Zed 1.25.3 was observed losing watches after atomic file
  replacement. Fully quit/reopen to load the current palette. A process observed
  after publication plus matching owned-file signatures establishes readiness;
  this does not claim reliable live rendering on arbitrary Zed builds.
- **Ptyxis** uses registered profile UUIDs and each profile's `palette` GSettings
  key. It publishes `project-largo-a/b.palette` under the native palette directory
  and changes slots when needed to refresh loaded colors, including profiles
  whose recorded generation missed an update. It does not create profiles.
- **Text Editor** publishes `project-largo.xml` to the user GtkSourceView 4 and 5
  style directories and selects `org.gnome.TextEditor`'s `style-scheme` key.
  It does not change document contents.

The GTK adapters journal their files and selected settings. Vanilla resets only
Largo-owned selections to application defaults; unrelated selections are retained.
No Flatpak grants, base-theme copies or root GTK configuration are installed by
these adapters.

### Native Qt5 and Qt6 Widgets

`qt5` and `qt6` participate in ordinary **Set up app themes** and
subsequent palette application. Fedora dependencies are `qt5ct` and `qt6ct`;
native GNOME Wayland applications also need the matching Qt Wayland package.
Missing plugins report **Setup needed** with an installation command and do not
partially enroll that Qt version. Plugins are checked in native system library
paths; AppImage/private runtime plugin paths are not inferred.

The adapters own these Appearance keys in each `~/.config/qtNct/qtNct.conf`:
`style`, `custom_palette`, `color_scheme_path`, and `icon_theme`. They select
Fusion and write `colors/project-largo.conf` with all 21 Qt5 / 22 Qt6 palette
roles. Existing fonts, dialog choices, comments and unrelated configuration remain.
Vanilla Light/Dark use explicit neutral Fusion palettes and Adwaita icons; they
are stock-like Qt colors, not pixel-identical GNOME/Adwaita widgets.

Setup scans native desktop entries and identifies directly linked Qt Widgets
executables by reading ELF dependencies, never executing them. Supported main
Exec lines and listed desktop actions receive same-ID user overrides invoking
Largo's Qt launcher. Metadata, file/URL arguments and action arguments are retained.
New apps/launchers require another setup refresh. Changing palette afterward
updates the shared configuration; **fully close and reopen Qt applications** to
ensure it is loaded.

The launcher sets the matching `QT_QPA_PLATFORMTHEME` and Fusion override only
for that child under GNOME. When `DISPLAY` is available and no explicit
`QT_QPA_PLATFORM` is set, it selects `xcb`: GNOME Wayland then uses Xwayland and
Mutter's native GTK4 frame helper instead of QtWayland's separately styled client
title bar. This makes QDirStat's title bar consume the same GTK colours and native
window-decoration treatment. Fedora's `xorg-x11-server-Xwayland` is part of the
standard requirements. Explicit backend choices and headless/offscreen tests are
preserved; without X11 availability, a Wayland client's decoration may remain
independent of GTK. Launchers with explicit platform flags are not rewritten.

On stock GTK4, an already-running Mutter frame helper can cache its startup CSS;
a fresh GNOME session loads the current colours. Largo does not terminate that
shared process. The separately patched GTK4 live-CSS runtime can refresh it in
session. This is distinct from reopening Qt apps to load their content palette.

The launcher does not change global, D-Bus, systemd or shell
environments and leaves other desktops' inherited environments untouched. No
logout/login is needed for the new launcher route itself. For terminal launches:

```bash
project-largo qt-run --major 5 -- APPLICATION ARGUMENTS
project-largo qt-run --major 6 -- APPLICATION ARGUMENTS
project-largo integrations setup --app qt5
project-largo integrations setup --app qt6
```

Qt configuration files are standard user-wide qtct profiles: another desktop
explicitly configured to use qtct also reads these files. GNOME-only launcher
routing does not make the underlying profiles session-private.

**Coverage boundaries:** Flatpak/private Qt runtimes require their own plugins;
host setup does not theme them. Qt Quick/Kirigami and apps overriding their own
palette/style are not guaranteed. Script/custom-env launchers and indirect Qt
dependencies cannot be inferred safely. Recognized Widgets launchers with D-Bus
activation, explicit style/theme flags or actions using another executable are
reported as unsupported without rewriting them. KDE apps using standard Widgets
may work, but KDE-specific configuration is not replaced or claimed as supported.

Files and launchers are journaled. Restore operations newest-first with
`project-largo integrations restore OPERATION`, then reopen affected apps.
Restoration merges only owned INI members and retains unrelated later edits;
conflicting owned changes stop recovery. Uninstall should follow integration
restoration so launchers do not refer to a removed helper.

Native verification loaded the actual Qt5/Qt6 platform plugins through enrolled
launchers for all 19 custom palettes and both Vanilla modes (**42 combinations**),
then restored journals and checked non-GNOME launch environments. These offscreen
tests establish actual Fusion/QPalette loading, not every application's pixels.

### GTK sandbox support

`gtk-support` participates in ordinary setup and can be selected explicitly with
`project-largo integrations setup --app gtk-support`. It detects installed Zen,
Firefox, Obsidian, LibreOffice, Chromium, Spotify and WordCraft Flatpaks.

The adapter copies both installed `adw-gtk3` package themes into `~/.themes` and
adds per-app read-only access to `~/.themes`, `xdg-data/icons`, and
`xdg-config/gtk-3.0` / `xdg-config/gtk-4.0`. It preserves unrelated override
groups, keys and comments. Explicit user denials (including global user denials),
symlinked destinations and unmanaged nonempty theme directories require review.
Missing package themes report **Setup needed**, without partial publication.

Files are covered by ordinary integration journals. Restore the returned operation
with `project-largo integrations restore OPERATION` to undo enrollment. Vanilla
retains these filesystem mounts: they expose current stock configuration too.
Close and reopen Flatpaks after permission changes. No global Flatpak override,
root GTK configuration, application backend selection or runtime patch is installed.
Permission tests use temporary fixture files; actual sandbox visuals remain a
separate verification step.

### GNOME application launchers

`gnome-launchers` is included in ordinary setup and supports direct Flatpak
desktop launchers for Spotify and Chromium, including existing Chromium URL-app
entries. User desktop entries take precedence over exported package entries.
It installs same-ID user overrides through the normal integration journal,
preserving labels, icons and original command arguments. Supported listed desktop
actions receive the same route, including Chromium's new/private-window actions.

On GNOME the helper requests an X11 socket and backend and disables Flatpak's
conditional `fallback-x11` permission; Chromium additionally
uses GTK3 and guarded profile settings for native GTK framing. Other desktops
retain the original command/backend. No architecture or branch is hardcoded.
Chromium must be closed, and its selected profile initialized. Unrelated
preferences are preserved and selectively restored by the journal.

Custom wrapper commands, custom data directories and `--app-id` PWAs report
**Setup needed** without changes; this adapter does not infer URLs or rewrite
browser application identity. Reopen through the enrolled launcher to use the
new route. Fixtures verify arguments and recovery, not actual window pixels.

### Optional advanced runtime gates

WordCraft and OpenCode desktop adapters publish palette **data**, not application
builds. `runtime_capabilities.py` verifies known runtime bytes, palette-data paths
and launch routes on each operation. Compatible existing installations join
ordinary setup automatically. Manual capability flags cannot bypass verification
after an update. Set `advanced_runtime_detection` to `false` in integration
configuration to opt out. Stock or unrecognized runtimes are not replaced.

WordCraft uses Flatpak `ai.storyteller.wordcraft`; OpenCode uses its native route.
**Ready** verifies data and the supported runtime/launcher identity, not physical
application pixels. `tools/setup-advanced.py detect` reports read-only evidence.

The [advanced recipes](extras/advanced/README.md) cover WordCraft v0.11.0,
exact-input OpenCode desktop 1.19.4 and GTK 4.22.5. From the checkout:

```bash
python3 tools/setup-advanced.py plan
python3 tools/setup-advanced.py check
```

These commands inspect recipes/payloads read-only. They do not download, build,
install, launch apps or write capabilities. Source checks are not deployed-runtime
verification. OpenCode's explicit runtime check verifies payloads without running
them; WordCraft detection is restricted to the exact supported deployment. GTK is not an
entry in `advanced_palette_capabilities`.

### Live updates and reopening

| Surface | Update boundary |
| --- | --- |
| GNOME Shell | Native theme selection after publication; physical appearance still needs verification. |
| Zed | Palette/settings are staged safely; fully quit/reopen after changes. A fresh process plus matching owned appearance signatures verifies readiness. |
| Ptyxis | Palette slot selection through GSettings refreshes terminal colors. |
| Text Editor | Live GSettings selection; a running editor may cache rewritten same-ID GtkSourceView schemes, so reopen if colors remain stale. |
| GTK3 / stock GTK4 interface CSS | Clients can retain startup-loaded CSS; reopen affected apps. |
| Patched native GTK4 | The entry-file commit marker triggers a separately installed user-CSS monitor; the marker alone does not add live reload. Flatpak GTK runtimes are independent. |
| Zen / Zotero UI | Fully quit/reopen for startup stylesheet changes; Zotero PDF behavior is separately bridge-owned. |
| LibreOffice | Close for extension/profile changes; the enrolled launcher retries deferred work. |
| Obsidian | Enrolled snippet CSS can update while running; appearance enrollment waits until closed. |
| Advanced WordCraft / OpenCode desktop | Reopen initially to load the adapted runtime; verified compatible runtimes consume later palette data live. Stock apps do not gain this capability from JSON alone. |
| GDM | A new greeter Shell must start to load new resources; setup does not restart it. |

### GDM: separate administrator setup

The GTK **Set up GDM (Administrator…)** control and `admin-setup gdm` invoke
Polkit authentication. The reviewed installer is first copied to a root-owned,
hash-verified location; root runtime code never imports code from a user's home.
The publisher consumes bounded, owner-checked, data-only requests and images.
Wallpaper preparation uses the user-side `python3-pillow` package; Polkit/pkexec
is needed for the separate administrator action.

Setup installs an account binding, root-owned publisher, system path/service and
an `org.gnome.Shell@gdm.service`-only resource override. The existing local
implementation can be migrated: original units/overrides and resource pointer
are backed up. The GDM user manager is daemon-reloaded if present; **neither GDM
nor the current desktop session is restarted**. New resources take effect when
a new greeter Shell actually starts. A currently running greeter can retain its
old resources. Custom styling targets GNOME Shell 50; a future major falls back
to stock resources. Both Vanilla presets use exact stock stylesheets.

Once enrolled, successful explicit GNOME palette application queues GDM data.
Ordinary Apply does not request administrator authentication. Repeating **Match
login screen** also reuses a verified configured publisher without authentication;
only initial installation or an actual system-helper/configuration migration
requires administrator setup. The user request is queued asynchronously, so
publication and its later appearance at the login screen are separate states.
Automatic GNOME/Niri startup restoration does not overwrite the last explicit
choice. A native Noctalia/Niri greeter watcher is not installed automatically;
existing separately installed compatibility watchers remain separately owned.

GDM status checks system-file contents/ownership, account binding, units and the
exact request fingerprint of the published generation. Publication is asynchronous
after a palette switch; refresh status after the system job finishes. Authentication
can require separate prompts for the trusted copy and installation commands.

Administrator operation IDs are printed by setup. Restore with
`project-largo integrations admin-restore ADMIN_OPERATION`. The root-owned
recovery helper also works independently:

```bash
sudo /usr/bin/python3 -I /usr/local/libexec/project-largo-gdm restore ADMIN_OPERATION
```

Failed administrator setup prints the retained root-owned recovery command.
Root backups are under `/var/lib/project-largo-gdm-backup/`. Recovery copies and
resource generations are retained rather than pruning a potentially needed
baseline. System restoration preserves later user palette/queue choices; the
separate user queue operation can be restored explicitly if appropriate.

## Backups and restoration

Enrollment and results live under `~/.local/state/project-largo/integrations/`,
independently of Noctalia settings. Per-operation directories are private and
contain the before/after data and manifest. No credentials or notes are copied.
Browser session backups can contain private session state, so keep these private.

Every changed target reports an operation ID. Restore operations newest-first;
restoring one update returns the previous enrollment record, whose operation can
then be restored. Shared JSON/scheme fields and Zen workspace themes are restored
semantically so unrelated later settings/tabs survive. Text imports use a
three-way merge. Conflicts in owned fields, CSS, extensions or manager storage
stop restoration and retain backups rather than discarding later changes.

If an app starts during a transaction, automatic rollback also defers rather than
writing into a live profile. Close it and use the retained recovery operation.
Review interrupted operations' manifests before recovery. Source uninstall is
not a profile-data purge or an automatic reversal of the adapter journal; keep
the checkout and restore desired integration operations before removing sources.

## Renderer boundary and verification scope

`Palette → Renderer → generated artifacts → application adapters` is the Largo
boundary. `NoctaliaRenderer` remains the implementation for this milestone.
Integration enrollment does not depend on Noctalia user settings. Optional legacy
template selection is Largo-owned in
`~/.config/project-largo/integrations.json` (`templates` is a list of existing
optional built-in template IDs); Niri selection and historical wallpaper pairings
remain optional compatibility inputs.

The unit suite uses synthetic native/Flatpak profiles and command fixtures for
enrollment and recovery. `tools/check-picker.py` exercises GTK on a disposable
Broadway display. `tools/check-gdm.py` parses all palette resources without
installing system files. These checks do not establish real sandbox extension
activation, clean-VM interactive application visuals, or actual GDM login behavior.
