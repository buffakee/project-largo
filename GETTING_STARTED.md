# Getting started with Project Largo

## Native package status

For release builds with an **installer-x86_64.zip** attachment, download and
extract the complete ZIP, double-click **Install Project Largo**, then click
**Install/Update Project Largo** and authenticate when Fedora asks. After
verification, click **Open Project Largo**. The installer includes the matching
RPM; no terminal or separate RPM download is needed. See [INSTALLING.md](INSTALLING.md).
Beta 2.5 includes this companion; previous release attachments are unchanged.

Beta 2.5 provides an unsigned Fedora RPM with automatic dependencies, guarded
first-account preparation and Largo's **Updates** screen. Download the `.noarch.rpm`
from [the Beta 2.5 release](https://github.com/buffakee/project-largo/releases/tag/v0.2.0-beta.2.5),
verify `SHA256SUMS`, then install with Fedora's package manager:

```bash
sudo dnf install "$HOME/Downloads/project-largo-0.2.0.beta.2.5-1.fc44.noarch.rpm"
```

Open Largo, complete setup and enable User Themes in your GNOME session before
applying a custom Shell theme. A fresh login may be needed for extension discovery.
There is no public DNF update repository yet; later beta RPMs can be downloaded
and installed with DNF. See [BETA25_NOTES.md](BETA25_NOTES.md) for limitations.

This same command upgrades an existing RPM installation; no uninstall is needed.
Close Largo first, install the RPM, then reopen it to prepare your account. Run
menu → **Set up app themes** if setup is incomplete or a newly installed app
needs intervention. Normal theme changes require only select → **Apply theme**.
For the most consistent results, sign out and sign back in: some apps keep their
process alive after their windows close. No routine status/retry sequence is needed.
Hotfix 2 declares the missing process-tools and Xwayland dependencies, corrects
fresh-account Bibata enrollment and native Zed default-settings enrollment, and
routes supported GNOME Qt launchers through GTK-framed Xwayland windows. Fresh
accounts select the bundled Bibata cursor without changing cursor size. Upgrades
repair the older RPM's skipped selection only while the original default cursor
remains unchanged; later personal choices survive. An already-running stock GTK4
frame helper can retain old colours until a fresh GNOME session. See
[Hotfix 2 notes](HOTFIX2_NOTES.md) and [release validation](RELEASE_VALIDATION.md).

The steps below are the source/manual installation path. Use the beta source kit
for current features; the older Alpha archive is historical.

Existing local Largo installations can adopt this unified application with
`python3 install.py --migrate-local`. It preserves existing appearance selections
and wallpaper memories; use this same checkout for subsequent updates. Runtime
files are backed up and recorded by the installer. Run integration setup afterward.

This guide targets **Fedora 44 Workstation with GNOME Shell 50**. You need a normal
desktop account; the installer itself runs **without sudo**. The Alpha is a
source build, and clean-machine interactive verification is still pending.

## 1. Ensure Largo can open

On the supported Fedora GNOME desktop, Largo needs Python, PyGObject, GTK4 and
libadwaita to launch. If needed, install this small bootstrap set:

```bash
sudo dnf install python3 python3-gobject gtk4 libadwaita
```

**The remaining standard components can be installed from inside Largo.** After
installing and opening the app, open the menu → **Set up app themes**, then
**Install and continue**. Review the package details and authenticate through the
normal administrator prompt. Largo installs only missing standard packages,
verifies the result and resumes application setup automatically. Cancelling or
an installation failure does not start profile changes; retry setup when ready.
You can also choose **Continue without installing** to use existing components.

For manual/managed deployment, the complete combined GTK + Qt set remains below
and in [requirements-fedora.txt](requirements-fedora.txt):

```bash
sudo dnf install python3 python3-gobject python3-pyqt6-base gtk3 gtk4 libadwaita \
  gnome-shell gnome-extensions-app glib2-devel adw-gtk3-theme git zip noctalia \
  qt5ct qt6ct qt5-qtwayland qt6-qtwayland procps-ng xorg-x11-server-Xwayland
```

The required Noctalia is the **native `noctalia-dev/noctalia` renderer** providing
`noctalia theme --theme-json ... --render ...` and installed template assets.
Neither Niri nor a running Noctalia desktop shell nor existing Noctalia settings
are needed. `glib2-devel` supplies `gresource`.

Install and enable a **GNOME 50-compatible User Themes** extension from
[GNOME Extensions](https://extensions.gnome.org/extension/19/user-themes/).

Optional adapter dependencies:

- Native LibreOffice: its `unopkg` extension manager and `libreoffice-gtk3`.
- Zen workspace enrollment: system liblz4 (`lz4-libs` on Fedora).
- Optional GDM wallpaper setup: `python3-pillow` and Polkit/pkexec.

Install only applications you want to use. Largo skips missing optional apps.
For the GTK-and-Qt release, `qt5ct`/`qt6ct` provide the native Qt platform-theme
plugins. The Wayland packages support native Qt windows on GNOME Wayland.
No Kvantum or KDE desktop installation is required. Missing Qt plugins produce an
actionable **Setup needed** result if component installation is skipped. The
source installer never runs as root; the in-app flow authenticates only Fedora
DNF, using Fedora's main and updates repositories. It does not install optional
third-party applications, enable extensions or perform GDM setup.

## 2. Get the Alpha

Download `project-largo-alpha-0.1.0-alpha.1.tar.gz` and `SHA256SUMS` from
[the Alpha 1 release](https://github.com/buffakee/project-largo-alpha/releases/tag/v0.1.0-alpha.1).
In the download directory:

```bash
sha256sum --check SHA256SUMS
tar -xzf project-largo-alpha-0.1.0-alpha.1.tar.gz
cd project-largo-alpha-0.1.0-alpha.1
```

Or, with access to the private repository:

```bash
git clone --branch v0.1.0-alpha.1 https://github.com/buffakee/project-largo-alpha.git
cd project-largo-alpha
```

Both release routes retain the original Alpha 1 source and appearance assets.
They do not fetch the unreleased consolidation changes described here. If using
the consolidation checkout, run the same installation commands from its root;
it includes 19 custom palettes, 21 presets and all 55 associated wallpapers.
The installer does not download appearance assets or third-party applications.
Keep the extracted directory or checkout for recovery/removal.

## 3. Inspect and install

```bash
python3 install.py --dry-run
python3 install.py
```

Installation adds the user-local launcher, GTK imports, source files, GNOME
autostart entry and bundled assets. On initial appearance enrollment it selects
Bibata Modern Ice and YAMIS, preserving cursor size and backing up prior choices.
It does **not** apply a palette, install GNOME extensions or start services.
Later reinstallations retain your appearance selections and wallpaper memory.

`--dry-run` is a read-only plan and ownership preflight, not a live desktop test.
Reinstall checks all recorded installed files, including ones omitted by a newer
kit, before publication. Changed sources or redirected targets require review.
Publication is journaled and interrupted publication is recovered on the next
normal install/uninstall invocation; dry-run refuses a pending transaction.
Initial appearance enrollment follows the file transaction. See
[installer recovery](RECOVERY.md#installer-preflight-and-interrupted-publication).

## 4. Apply your first palette

Launch **Project Largo** from the applications menu, or run:

```bash
~/.local/bin/project-largo pick
```

Before the first palette apply, complete menu → **Set up app themes** so any
missing renderer or GTK/Qt components can be installed from the app.

Choose a preset and press **Apply palette**. Vanilla Gnome and Vanilla Gnome Dark
provide stock GNOME appearance; the 19 custom presets coordinate palette colors,
including Bubblegum's light mode (21 presets altogether).
If the Shell theme does not change, check that User Themes is enabled and
compatible with GNOME 50.

## 5. Set up your applications

1. Open a newly installed supported app once so it creates its own profile.
   For Obsidian, register/open the vault you want themed.
2. Fully close apps whose profile/settings/extension hooks need enrollment.
3. In Largo, open the menu → **Set up app themes**.
4. Read the individual results. Missing apps are skipped. Follow any **Open app
   once**, **Close app and retry**, **Restart required** or administrator message.
5. Reopen startup-styled apps to load the new palette. Zotero may need its PDF
   bridge enabled in the plugin manager after installation.

Setup uses the currently **applied** preset, not another highlighted picker row.
You do not need to rerun setup on every palette change. Use it again after adding
an application/profile/vault or when status reports a hook needing repair.

Native Zed, Ptyxis and GNOME Text Editor now participate in ordinary setup.
The same setup includes `gtk-support` for supported installed Flatpaks: package
base-theme copies and per-app read-only GTK/icon/theme access. Reopen affected
Flatpaks afterward; see [GTK sandbox support](INTEGRATIONS.md#gtk-sandbox-support).
Initialize Zed's settings and Ptyxis profiles by opening the apps once; supported
native schemas/settings must be available. Zed uses watched appearance files;
Ptyxis and Text Editor use native GSettings. Their live settings paths do not
require closing the app, but they do not make all GTK interface CSS live. See
[live updates and reopening](INTEGRATIONS.md#live-updates-and-reopening).

Advanced WordCraft/OpenCode desktop compatibility and GTK4 live-CSS support are
separate manual recipes, not first-install prerequisites or automatic runtime
installation. See [advanced runtime gates](INTEGRATIONS.md#optional-advanced-runtime-gates).

Native Qt5/Qt6 Widgets apps are included in the same setup operation. Largo selects
Fusion and the current palette, and enrolls supported native desktop launchers.
Reopen those applications from the launcher afterward. Listed desktop actions are
also enrolled. Global session variables are not changed, so this route does not
require logout/login. Existing fonts and unrelated Qt settings are retained.

For native applications launched from a terminal, use:

```bash
project-largo qt-run --major 6 -- APPLICATION ARGUMENTS
```

Use `--major 5` for Qt5. Flatpak Qt apps, Qt Quick/Kirigami, custom wrapper scripts,
app-owned styles and D-Bus activation are not covered by this native Widgets claim.
See [Qt scope and recovery](INTEGRATIONS.md#native-qt5-and-qt6-widgets).

CLI equivalents:

```bash
~/.local/bin/project-largo integrations status --json
~/.local/bin/project-largo integrations setup
~/.local/bin/project-largo integrations repair --app libreoffice
```

GDM is optional. Its **Set up GDM (Administrator…)** control is a separate action;
normal app setup does not silently install system services. Read the
[GDM setup and recovery details](INTEGRATIONS.md#gdm-separate-administrator-setup)
before using that option. It never restarts the current session or GDM.

## 6. Wallpaper memory

After applying a preset, choose a wallpaper normally in GNOME. Largo remembers
that preset's choice when you switch/reapply through Largo. To save external
wallpaper edits immediately, enable the supplied GNOME-session listener:

```bash
systemctl --user daemon-reload
systemctl --user enable --now oma-wallpaper-memory.service
```

Light/Dark Vanilla presets have separate memories. Eighteen custom themes have
supplied defaults; Solarized keeps the current wallpaper. To explicitly restore
the active custom theme's supplied default:

```bash
~/.local/bin/project-largo wallpaper-default
```

For troubleshooting, start with [the status meanings](INTEGRATIONS.md#status-meanings),
[recovery](RECOVERY.md) and [Alpha verification notes](ALPHA_NOTES.md).
