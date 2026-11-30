# Project Largo — Beta 1

**Version:** 0.2.0-beta.1 · **Target:** Fedora 44 Workstation / GNOME Shell 50

Project Largo is an independent community project inspired by Valve's Largo
character. It is not affiliated with, endorsed by, sponsored by, or officially
connected to Valve Corporation, Dota 2, or the Largo character. Valve artwork and
trademarks remain their property; artwork terms are separate from Largo's GPL code.

## What's included

- One native GNOME app with 19 custom palettes and Vanilla Light/Dark (21 presets).
- Coordinated GTK styling, icons, cursors and per-preset wallpaper memory.
- Native Qt5/Qt6 Widgets setup with Fusion palettes; reopen applications after
  palette changes. Flatpak/QML/Kirigami/custom app styles have separate limitations.
- Maintained application setup, individual statuses and recovery journals.
- In-app installation of missing standard Fedora components through the normal
  administrator prompt, followed by unprivileged integration setup.
- Native RPM installation, guarded account migration and an Updates/Reopen screen.

## Install on Fedora

Download the `.noarch.rpm` asset. A terminal fallback for native installation is:

```bash
sudo dnf install ./project-largo-0.2.0.beta.1-2.fc44.noarch.rpm
```

This beta RPM is **unsigned**. Its SHA256 is provided in `SHA256SUMS`; a checksum
is not a signing identity. GitHub filenames use dots where the RPM's internal
version uses a tilde; DNF reads the correct version from the package header.
Dependencies come from Fedora. Open Project Largo,
complete Set up / Refresh integrations, enable the GNOME User Themes extension
in your session, then choose a palette. A fresh login may be needed for extension
discovery. Source/manual installation remains available in the source archive.

Older source installations can have a user launcher that shadows the package.
After installing, migrate once with `/usr/bin/project-largo --prepare-user`.
Appearance selections and wallpaper memory are retained; conflicting managed
source edits stop migration for review rather than being overwritten.

## Updates and beta boundaries

There is **no public Largo DNF/COPR update repository yet**. The Updates screen
reports that honestly. For this beta, install later downloaded RPMs through DNF;
once a supported repository is available the same updater can use it.

This is a prerelease, not a promise that every application or GNOME version is
supported. App reopening and deferred profile work are normal. Optional patched
GTK4/WordCraft/OpenCode runtimes are not installed automatically.

Code license: GPL-3.0-only, with retained third-party notices. Wallpapers and other
artwork are **not all covered by the code license**. See `THIRD_PARTY.md`, including
the Valve non-commercial fan-art provision and remaining collection-attribution
notes. This GitHub beta is not a claim of COPR content eligibility.

## Verification and recovery

The candidate passed 187 automated tests, native palette checks, headless GTK
setup/update tests, RPM namespace lifecycle checks and clean rootless Fedora
dependency/repository upgrade checks. See DEVELOPMENT.md and PUBLISHING.md for
the exact scope. Actual GNOME Software click-through and physical coverage of
every application remain separate from those checks.

Keep a backup of existing appearance configuration. Recovery instructions are in
RECOVERY.md. Removing the RPM retains personal configuration; undo integrations
and apply Vanilla first if you want appearance restored as well.
