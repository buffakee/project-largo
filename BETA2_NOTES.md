# Project Largo Beta 2 — 0.2.0-beta.2

Target: **Fedora 44 Workstation x86_64 / GNOME Shell 50**.

## What's new

- **Preview before applying:** select a preset to see isolated native
  GTK4/libadwaita and Qt6/Fusion widget samples. Enlarge the sample; the picker
  adapts to narrower windows. Your desktop and app settings do not change while
  previewing. All 21 presets are supported. See [preview details](PREVIEW_NOTES.md).
- **Recoverable palette changes:** durable desktop-file/settings journals,
  conflict-aware recovery, retained committed appearance if optional app updates
  fail, and targeted retries. The picker explains Selected versus Applied and
  names apps needing reopening or attention. Largo's own colours update live.
  See [Phase 2 details](PHASE2_NOTES.md).
- **Graphical Fedora installer:** a ZIP containing the matching RPM and native
  **Install Project Largo** launcher, pinned identity/checksum, normal Fedora
  authentication and post-install verification. It uses DNF directly, avoiding
  Fedora's current GNOME Software local-RPM details regression.
- Includes Beta 1's fast shared-asset account preparation and both hotfixes:
  Bibata enrollment, native Zed setup/reopening guidance and GNOME Qt GTK frames.

## Download and install/update

Release: <https://github.com/buffakee/project-largo/releases/tag/v0.2.0-beta.2>

Choose **`project-largo-0.2.0.beta.2-1.fc44.noarch-installer-x86_64.zip`** and
verify `SHA256SUMS`. Extract the whole ZIP, open **Install Project Largo**, click
Install/Update and authenticate when Fedora asks. After verification, click
**Open Project Largo**. Keep the RPM beside the launcher. See [INSTALLING.md](INSTALLING.md).

Alternatively, download the `.noarch.rpm` and run:

```bash
sudo dnf install "$HOME/Downloads/project-largo-0.2.0.beta.2-1.fc44.noarch.rpm"
```

Close Largo before updating; reopen afterward and let guarded account preparation
finish. Existing selections, wallpapers and app profiles are retained. Use
**Set up app themes** to refresh integration setup, and reopen apps when requested.
The source kit and SRPM are for source inspection/development, not required for
ordinary installation. Earlier releases and downloads remain unchanged.

## Boundaries and recovery

- This is an experimental prerelease, with an **unsigned RPM** and separate
  artwork notices. No public DNF repository, automatic GitHub updater or signing
  enrollment is added. Download a later release's installer/RPM to update manually.
- GTK4/Qt6 previews are native rendered visual samples, not interactive app
  instances or complete simulations of GNOME Shell, window frames, every app,
  GTK3/Qt5/QML or every wallpaper placement mode. A theme editor is future work.
- Fedora `python3-pyqt6-base` is now required and installed by the RPM. Source
  users can use in-app component setup. Preview errors offer Retry and do not
  disable palette application.
- The companion uses the existing Fedora Python/PyGObject/GTK4/libadwaita bootstrap
  stack. GNOME Software itself is not patched. The existing real-VM companion
  acceptance covered reinstallation; automated tests cover version selection,
  cancellation/error handling, and clean-Fedora install/upgrade paths. Physical
  authentication cancellation and a full physical desktop/login matrix remain
  separate acceptance checks, not claims made by the automated suite.
- Other apps may require reopening. Stock GTK4's GNOME frame helper can cache old
  CSS until a fresh GNOME session. Largo does not force a session restart.
- If **Recover interrupted change** appears, finish recovery before another
  palette/setup operation. Conflicting later edits are preserved and reported.
  Keep the journal; do not delete it to bypass a conflict. Recover a pending
  Beta 2 operation **before downgrading** to older code without this recovery path.
- Personal profiles, optional app coverage, GDM setup and artwork licensing
  retain their documented boundaries; see [INTEGRATIONS.md](INTEGRATIONS.md),
  [RECOVERY.md](RECOVERY.md) and [THIRD_PARTY.md](THIRD_PARTY.md).

Project Largo is independent and is **not affiliated with or endorsed by Valve,
Dota 2 or the Largo character**. Their artwork and trademarks remain theirs;
the application's GPL license does not relicense that artwork.
