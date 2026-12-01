# Project Largo Beta 2.5 — 0.2.0-beta.2.5

Target: **Fedora 44 Workstation x86_64 / GNOME Shell 50**.

## Simpler setup, clearer results

- **Set up app themes** is now in the header menu. It runs directly with progress
  in the main window, without opening a separate status window. Missing required
  components still offer **Install and continue** with normal authentication.
- **App theme status**, **Recheck app theme status** and targeted retry actions
  live in the menu. Error-coloured attention icons identify incomplete setup or
  failures on the menu and relevant status entry. Optional absent apps and normal
  reopening notices are not errors.
- Detailed status groups **GTK 3**, **GTK 4**, **Qt 5**, **Qt 6** and app-specific
  themes. Terminal and Text Editor content integrations sit under GTK 4.
- **Apply theme** updates configured integrations, with one bounded additional
  attempt for eligible unresolved updates. Locked profiles, retained recovery
  journals and administrator setup are not forced. New native Terminal profiles
  inherit existing Terminal enrollment; unrelated new apps still require setup
  when they need manual intervention.
- Fedora Terminal/Ptyxis now has a matching palette-coloured monochrome icon alias.
- Repeating **Match login screen** uses the verified existing GDM publisher
  without repeating administrator installation. Initial setup and actual helper
  migrations still require authentication. Ordinary Apply updates an enrolled
  login-screen integration without asking for another password.

All Beta 2 previews, recoverable palette changes and graphical installation remain.

## Your normal procedure

1. First time: open Largo's menu → **Set up app themes** and complete any required
   component installation. Setup uses the currently applied theme, not a different
   theme highlighted for preview.
2. Select a theme and click **Apply theme**. Configured app integrations and an
   enabled login-screen integration update automatically.
3. **For the most consistent results, sign out and sign back in.** Largo updates
   supported live settings where possible, but some GTK apps retain startup-loaded
   colours in background processes even after their windows close. Fully quitting
   and reopening affected apps can also refresh them.

Setup is not a required step for every theme change. Recheck/Retry are diagnostic
and recovery actions. Signing out does not replace resolving a real failed setup.
Login-screen theming is optional; enable it once from **Login screen appearance…**.
Its publication is asynchronous and becomes visible when a new greeter starts.

## Download and update

Release: <https://github.com/buffakee/project-largo/releases/tag/v0.2.0-beta.2.5>

Download **`project-largo-0.2.0.beta.2.5-1.fc44.noarch-installer-x86_64.zip`**,
verify `SHA256SUMS`, extract the whole ZIP and open **Install Project Largo**.
Keep the matching RPM beside the launcher. Close Largo before updating and reopen
afterward to finish guarded account preparation. Existing selections, wallpaper
memory and application profiles are retained.

Alternatively:

```bash
sudo dnf install "$HOME/Downloads/project-largo-0.2.0.beta.2.5-1.fc44.noarch.rpm"
```

The installer ZIP contains that same RPM. SRPM and source kit are available for
inspection/development; ordinary installation does not need them. Earlier release
tags and downloads remain unchanged.

## Boundaries and recovery

- This is an experimental prerelease with **unsigned Fedora RPMs**, no public
  DNF/COPR repository or automatic GitHub updater, and separate artwork notices.
- Supported GTK/Qt files and settings do not prove that every running application
  has refreshed its pixels. No automatic application termination, session restart
  or patched GTK runtime is installed by this update.
- Terminal refresh/recovery paths have regression coverage; the originally
  reported historical Apply-versus-Retry event was not reproduced precisely.
- Native preview samples are not every app's actual interface. GTK3/Qt5/QML and
  individual app-specific preview pages retain Beta 2's documented boundaries.
- Source/native tests, isolated GTK controls/pixels and RPM lifecycle checks are
  separate from physical authentication cancellation and full login/application
  acceptance. Those physical acceptance checks remain incomplete.
- If **Recover interrupted change** appears, finish recovery before another
  theme/setup operation. Keep retained journals and resolve conflicts rather than
  deleting them. Recover pending operations before downgrading to older code.

See [INTEGRATIONS.md](INTEGRATIONS.md), [RECOVERY.md](RECOVERY.md),
[INSTALLING.md](INSTALLING.md) and [THIRD_PARTY.md](THIRD_PARTY.md).

Project Largo is independent and **not affiliated with or endorsed by Valve,
Dota 2 or the Largo character**. The application's GPL license does not relicense
their artwork or trademarks.
