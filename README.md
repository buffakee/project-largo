# Project Largo

**One stop to make Gnome truly yours.**

Project Largo is a native, unified theming engine for GNOME, with GTK styling and
maintained native Qt5/Qt6 Widgets integration.

## Inspiration and affiliation

Project Largo's name and original visual inspiration come from Largo, the Dota 2
character created by Valve. Project Largo is an independent community project.
It is **not affiliated with, endorsed by, sponsored by, or officially connected
to Valve Corporation, Dota 2, or the Largo character**.

Valve's character, artwork and trademarks remain the property of Valve and their
respective rights holders. Project Largo claims no ownership of them. Artwork
terms and attribution are separate from the application's GPL license; see
[THIRD_PARTY.md](THIRD_PARTY.md).

Packaged with **19 custom palettes** (including light Bubblegum), stock **GNOME Light/Dark** presets — **21 presets** in total — coordinated icons and wallpapers, and **Set up app themes** for supported applications.

[![GNOME Activities overview with the Largo palette, matching wallpaper and cream-colored YAMIS icons](assets/screenshots/largo-gnome-overview.png)](assets/screenshots/largo-gnome-overview.png)

**Version:** `0.2.0-beta.2.5` — **Beta 2.5** · **Target:** Fedora 44 / GNOME Shell 50

**[Download Beta 2.5](https://github.com/buffakee/project-largo/releases/tag/v0.2.0-beta.2.5)**
for menu-based setup, clearer toolkit status/attention indicators, automatic app
refresh retries and password-free reuse of configured login-screen theme support.
It retains Beta 2's native GTK/Qt previews, recoverable changes and graphical installer.
See [BETA25_NOTES.md](BETA25_NOTES.md) for upgrading and sign-out guidance.
Earlier releases and attachments remain available unchanged.

Beta 1 consolidates the earlier Alpha installer and newer local desktop features
into one application. See [CONSOLIDATION.md](CONSOLIDATION.md) for implementation
scope; this beta does not claim complete coverage of every application.

## Start here

**[Download Beta 2.5](https://github.com/buffakee/project-largo/releases/tag/v0.2.0-beta.2.5)**
for the unified Fedora/GNOME app. The release includes a graphical installer ZIP,
unsigned RPM/SRPM and a source kit with checksums. Read [BETA25_NOTES.md](BETA25_NOTES.md) before installation.
There is no public update repository yet. See [release workflow](PUBLISHING.md).
The Alpha links below are retained as historical source, not the current package.

1. **[Download Beta 2.5](https://github.com/buffakee/project-largo/releases/tag/v0.2.0-beta.2.5)**
   — choose `installer-x86_64.zip`, the Fedora `.noarch.rpm`, or the source kit;
   verify `SHA256SUMS`.
2. **[Follow the first-install guide](GETTING_STARTED.md)**
   — prerequisites, installation, first palette and application setup.
3. **[Understand app statuses](INTEGRATIONS.md#status-meanings)**
   — first-time menu → Set up app themes, then select → Apply theme. Sign out/in
   for the most consistent results; checking status is optional troubleshooting.
4. **[Recovery and removal](RECOVERY.md)**
   — stock appearance, previous palette and backed-up settings.

The [Alpha tag/archive](https://github.com/buffakee/project-largo/releases/tag/v0.1.0-alpha.1)
remains available as the older source baseline.

## Native installation and updates

New release builds include a **graphical installer ZIP**: extract it, double-click
**Install Project Largo**, install/update, then **Open Project Largo**. This uses
Fedora DNF directly, avoiding GNOME Software's local-RPM authorization regression.
See [graphical installation](INSTALLING.md). The RPM declares
the GTK/Qt/startup dependencies and User Themes extension package. Root package
transactions do not configure user profiles or enable extensions.

First launch prepares the calling account with a progress window, preserving
existing selections and wallpaper memory. Later builds trigger guarded per-user
migration automatically. The package's system payload is authoritative; stale
cached engine copies are not executed by the native launcher.

**Updates** in Largo shows installed/available package versions, release notes,
**Update Largo** and **Reopen Largo**. It uses the same configured DNF repository
as normal system updates. A repository must be enabled once; the current local
proof does not silently add one or pretend updates are available without it.
After an update, reopening is required before appearance changes resume.

The source installer remains for development/manual installs; its update screen
explains that those are not RPM-managed. See [migration, removal and production
delivery requirements](PUBLISHING.md).

## Standard dependencies — GTK and Qt together

The unified release includes GTK and native Qt5/Qt6 Widgets support. Once Largo
opens, use the menu → **Set up app themes**: it detects missing components,
offers **Install and continue**, authenticates with Polkit and resumes setup after
verification. Package details are available before approving. Cancelling retains
existing integration configuration; setup can be retried.

The initial app still needs Python, PyGObject, GTK4 and libadwaita to open. These
are the bootstrap dependencies on a Fedora GNOME installation. The source
installer itself runs as the normal user. For a fully manual installation, the
complete standard dependency command remains:

```bash
sudo dnf install python3 python3-gobject python3-pyqt6-base gtk3 gtk4 libadwaita \
  gnome-shell gnome-extensions-app glib2-devel adw-gtk3-theme git zip noctalia \
  qt5ct qt6ct qt5-qtwayland qt6-qtwayland procps-ng xorg-x11-server-Xwayland
```

The same package set is recorded in [requirements-fedora.txt](requirements-fedora.txt).
Qt plugins and Wayland support are part of the standard dependency set, not a
separate optional add-on. The RPM installs required packages through DNF. For
source/manual installation, `install.py` does not install system packages.
In-app installation runs only Fedora DNF as root,
using Fedora's main/updates repositories; Largo and profile setup stay unprivileged.
Enable GNOME User Themes separately, then follow
[the installation guide](GETTING_STARTED.md). Optional application-specific and
administrator features have their own additional requirements.

## Largo in action

One palette, across the desktop and the apps you use. These screenshots show the **Largo** preset on the original Fedora/GNOME setup: forest-green surfaces, warm cream text and sage accents, paired with its wallpaper and palette-colored icons.

Click any screenshot to view it at full size.

| Project Largo · native palette picker | Files · GTK surfaces and YAMIS icons |
| --- | --- |
| [![Project Largo's native theme picker with color swatches and the Largo preset selected](assets/screenshots/largo-theme-picker.png)](assets/screenshots/largo-theme-picker.png) | [![GNOME Files with forest-green surfaces and cream-colored folder icons](assets/screenshots/largo-files.png)](assets/screenshots/largo-files.png) |

| Zen · browser chrome and new-tab popup | LibreOffice Writer · tools and document colors |
| --- | --- |
| [![Zen browser with the Largo workspace gradient and themed new-tab address popup](assets/screenshots/largo-zen.png)](assets/screenshots/largo-zen.png) | [![LibreOffice Writer with coordinated toolbars, sidebar and a dark document page](assets/screenshots/largo-libreoffice-writer.png)](assets/screenshots/largo-libreoffice-writer.png) |

| Obsidian · notes, accents and graph | Spotify · Marketplace/Ziro integration |
| --- | --- |
| [![Obsidian with Largo-colored editor surfaces, headings, inline code and graph view](assets/screenshots/largo-obsidian.png)](assets/screenshots/largo-obsidian.png) | [![Spotify's Marketplace/Ziro interface using Largo backgrounds, text and playback controls](assets/screenshots/largo-spotify.png)](assets/screenshots/largo-spotify.png) |

| Codex · coordinated developer tools | Terminal · Ptyxis and Fastfetch |
| --- | --- |
| [![Codex desktop with forest-green chat surfaces and warm cream text](assets/screenshots/largo-codex.png)](assets/screenshots/largo-codex.png) | [![Ptyxis terminal displaying Fastfetch and Largo's terminal color swatches](assets/screenshots/largo-terminal.png)](assets/screenshots/largo-terminal.png) |

The gallery shows the configured original desktop; see [Maintained integration setup](#maintained-integration-setup) and the [advanced integration reference](REFERENCE.md) for application setup requirements.

## What you get

- A native palette picker: Apply, Previous palette and integration setup.
- Selection-driven native GTK4/Qt6 previews, including an enlarged sample view.
- Durable interrupted-change recovery and targeted app-update retries with clear results.
- GNOME Shell and GTK colors, with the native GNOME layout retained.
- Palette-foreground-colored **YAMIS icons** and **Bibata Modern Ice** by default;
  cursor size and later appearance choices are preserved.
- **55 associated wallpapers**, **18 supplied theme defaults** and per-preset
  wallpaper memory. Solarized keeps your current background.
- Reversible Vanilla GNOME Light/Dark modes.
- Rescannable app enrollment with individual results, backups and restoration.

## Maintained integration setup

| Application | Setup scope |
| --- | --- |
| LibreOffice | Native and Flatpak profiles; executable discovery, color extension verification, scheme selection and supported GTK3 desktop launch routes. |
| Zen | Registered native/Flatpak profiles; stylesheet loading/imports and native workspace gradient references. |
| Obsidian | Registered native/Flatpak vaults; enables the palette snippet using only `.obsidian` configuration/snippets. Personal notes are never read or changed. |
| Zotero | Native UI styles and the existing local PDF bridge. Zotero Flatpak is outside maintained scope. |
| Zed | Native theme/settings files; preserves unrelated JSONC settings and overrides. Reopen after palette changes; a fresh process verifies readiness. |
| Ptyxis | Native palette assets and registered profiles' GSettings selections. |
| GNOME Text Editor | Native GtkSourceView schemes and the editor's style-scheme selection. |
| Native Qt5 / Qt6 Widgets | Qt platform-plugin detection, Fusion palettes and GNOME-scoped launcher enrollment; reopen apps after changing palette. Flatpak/QML/custom styling has separate limitations. |
| GTK Flatpak support | Package base-theme copies and journaled per-app read-only GTK/icon/theme access. |
| GNOME app launchers | Session-aware Spotify/Chromium Flatpak launch routes; guarded Chromium GTK/frame preferences. Custom wrappers and installed PWA conversion require review. |
| GDM | Optional, separate administrator-authenticated setup for GNOME 50. No login-manager or session restart. |

Missing optional applications are normal. Install an app later, open it once,
close it and run setup again. Once enrolled, ordinary palette switching updates
its integration; some clients need reopening or deferred work while closed.
See [integration details](INTEGRATIONS.md) for exact behavior and verification.

WordCraft and OpenCode desktop are optional advanced data adapters requiring
verified palette-aware runtimes; compatible existing runtimes are detected automatically.
Their source recipes, and the GTK4 live-CSS recipe, are **not automatically built
or installed**. Stock GTK clients can still need reopening; see
[live versus reopen behavior](INTEGRATIONS.md#live-updates-and-reopening).

## Compatibility

- **GNOME Shell 50** is required by the current Shell adapter.
- Install the compatible **User Themes** GNOME extension.
- Keep the native [Noctalia renderer](https://github.com/noctalia-dev/noctalia)
  dependency. Niri, a running Noctalia shell and Noctalia user settings are **not
  required** for GNOME setup. The similarly named QML shell is a different project.
- Fedora RPM and user-local source installation are offered. Flatpak/AppImage
  distribution, other distributions and non-default XDG layouts remain unverified.

The combined consolidation suite passed **208 tests with no skips**
and **38 native GDM stylesheet checks**. Original Alpha verification is retained
separately in [Alpha notes](ALPHA_NOTES.md). These results do not establish real
Flatpak enrollment, physical clean-GNOME application visuals or actual GDM login
behavior. [Implementation and remaining gaps](CONSOLIDATION.md).

Qt verification additionally passed **42 native Qt5/Qt6 palette combinations**
through enrolled launchers, covering all custom palettes and both Vanilla modes,
plus journal restoration. See [Qt support](INTEGRATIONS.md#native-qt5-and-qt6-widgets).

## Useful commands

Normal integration setup also includes `gtk-support`: it copies the installed
adw-gtk3 light/dark base themes and adds reversible, per-app read-only theme,
icon and GTK configuration access for supported installed Flatpaks. See
[GTK sandbox support](INTEGRATIONS.md#gtk-sandbox-support).

```bash
~/.local/bin/project-largo pick
~/.local/bin/project-largo integrations status --json
~/.local/bin/project-largo integrations setup
~/.local/bin/project-largo integrations repair --app libreoffice
~/.local/bin/project-largo wallpaper-default
```

`wallpaper-default` explicitly restores the active custom preset's supplied
wallpaper; it reports when no default exists. Reinstallation retains later
cursor/icon choices and wallpaper memory.

## More information

- [Advanced reference and manual integrations](REFERENCE.md)
- [Development and tests](DEVELOPMENT.md)
- [Consolidation scope and parity matrix](CONSOLIDATION.md)
- [Changelog](CHANGELOG.md)
- [Alpha packaging/publishing](PUBLISHING.md)
- [Report an issue](https://github.com/buffakee/project-largo/issues/new)

The Alpha base starts from the first-run build of
[Project Largo](https://github.com/buffakee/project-largo).
`UPSTREAM_SNAPSHOT.json` records that historical source snapshot, not the current
modified checkout. Consolidation retains the application IDs and install paths.

## License and credits

Original Largo code is **GPL-3.0-only**, copyright © 2026 buffakee. Bundled palettes,
templates and artwork retain their original notices. See [LICENSE](LICENSE),
[THIRD_PARTY.md](THIRD_PARTY.md) and [appearance asset notes](assets/appearance/README.md).
