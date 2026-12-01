# Project Largo — Beta 1, Hotfix 2

**Version:** `0.2.0-beta.1.2` · **Target:** Fedora 44 / GNOME Shell 50

## Update an existing RPM installation

Download `project-largo-0.2.0.beta.1.2-1.fc44.noarch.rpm` and `SHA256SUMS` from
[this release](https://github.com/buffakee/project-largo/releases/tag/v0.2.0-beta.1.2).
In the VM, close Largo, verify the downloaded file's SHA256 against the manifest,
then run:

```bash
sudo dnf install "$HOME/Downloads/project-largo-0.2.0.beta.1.2-1.fc44.noarch.rpm"
```

DNF upgrades the existing package in place; no uninstall is needed. The same
command works for a fresh installation. Run Largo as your normal user afterward,
allow account preparation to finish, and click **Set up / Refresh integrations**.
Selections and wallpaper memories are preserved by guarded migration.

Fully quit/reopen **Zed** and **QDirStat/other enrolled Qt applications**, using
their desktop launchers. An already-running stock GTK4 frame helper can retain
old colours; a fresh GNOME session loads the current title-bar styling.

Confirm the version with:

```bash
rpm -q project-largo
```

Expected: `project-largo-0.2.0~beta.1.2-1.fc44.noarch`. GitHub filenames use dots;
the RPM header retains a tilde for prerelease ordering. This version also upgrades
the local `0.2.0~beta.1.1-6` test candidate.

## Corrections

- **Bibata:** genuinely fresh accounts now run cursor enrollment instead of being
  marked as an existing migration. Cursor size is preserved. Older RPM accounts
  with an unchanged Adwaita default and an installer-owned adoption baseline are
  eligible for repair. Later personal cursor choices are retained.
- **Native Zed:** setup can journal a new settings file when Zed is installed but
  uses defaults without `settings.json`. JSONC comments and unrelated preferences
  survive, and renderer staging cannot manufacture replacement personal settings.
  Native theme files include their actual palette styles.
- **Zed readiness:** native Zed 1.25.3 was observed losing later file-watch updates
  after atomic replacement. Largo stages changes safely and reports **Restart
  required**; a fresh process plus matching owned signatures establishes **Ready**.
  Reopen Zed after switching palettes rather than relying on live reload.
- **Qt title bars:** supported GNOME launchers use Xwayland and Mutter's native
  GTK4 frames when an X display is available, instead of QtWayland's independently
  coloured client title bar. Qt content palettes remain Fusion/qtct. Explicit
  backend choices and other desktop environments are preserved.
- **Dependencies:** RPM and in-app source setup declare `procps-ng` and
  `xorg-x11-server-Xwayland`; no user Python code runs as root.

Hotfix 1's shared immutable assets, setup progress and interrupted Beta 1 recovery
are included. Original Beta 1 and Hotfix 1 attachments are not replaced.

## Verification and boundaries

- **208 native-enabled tests** passed without skips.
- **42 native Qt5/Qt6 combinations** passed using installed package code and
  enrolled launchers, with journal restoration/non-GNOME routing.
- All **21 presets**, Previous, wallpaper memory and Vanilla/custom transitions
  passed isolated package checks.
- Actual packaged cursor enrollment and decoded libXcursor pixel lookup passed.
- A private headless GNOME 50 compositor with **stock GTK4** rendered actual
  QDirStat title-bar pixels matching Largo and native Zed dark/light/dark palettes
  after reopening, preserving an unrelated font setting.
- RPM upgrade/fresh-account/removal and actual interrupted original Beta 1
  recovery at item 2753 passed. The account plan remains below 200 files.

These checks are not physical VM login/reboot, interactive GNOME Software
installation or certification of every application's custom decorations.
Stock GTK4 frame-helper live CSS refresh is not claimed. The earlier GNOME
Software local-file-details problem is not claimed fixed. See
[RELEASE_VALIDATION.md](RELEASE_VALIDATION.md), [INTEGRATIONS.md](INTEGRATIONS.md)
and [RECOVERY.md](RECOVERY.md).

## Delivery and notices

This is an **unsigned GitHub prerelease**, supplied with RPM, SRPM, source kit and
SHA256SUMS. There is no public DNF/COPR update repository; download later RPMs and
install them with DNF. Original code is GPL-3.0-only; artwork retains its separate
terms and attribution in THIRD_PARTY.md. Unrestricted/COPR eligibility is not claimed.

Project Largo is independent and is not affiliated with, endorsed by, sponsored
by, or officially connected to Valve Corporation, Dota 2 or the Largo character.
Valve artwork and trademarks retain their respective rights and terms.
