# Graphical Fedora installation

## Download, extract, install

For a release with an **`installer-x86_64.zip`** attachment:

1. Download that ZIP and verify it against the release's `SHA256SUMS`.
2. **Extract the entire ZIP** using Files/Archive Manager.
3. Open the extracted folder and double-click **Install Project Largo**.
4. Click **Install Project Largo** or **Update Project Largo**. Enter your
   administrator password in Fedora's authentication dialog if requested.
5. After installation is verified, click **Open Project Largo**. Its normal
   account preparation runs as you, preserving existing selections and settings.

The ZIP includes the exact matching RPM. Keep it beside the launcher and launch
from the extracted folder, not from inside the archive viewer. If your extraction
tool discarded executable permissions, enable **Executable as Program** in the
launcher's Files properties. No `.desktop` trust workaround is required.

This companion is included with **[Beta 2.5](https://github.com/buffakee/project-largo/releases/tag/v0.2.0-beta.2.5)**.
Earlier Beta 1/Hotfix 1/Hotfix 2 downloads are unchanged. For build and publication
instructions, see [PUBLISHING.md](PUBLISHING.md).

## What the installer does

- Supports Fedora 44 Workstation x86_64. It uses the desktop's existing Python3,
  PyGObject, GTK4 and libadwaita to open; it needs neither Largo nor a source checkout.
- Checks the supplied RPM's SHA256 and exact package identity against values
  embedded in the launcher, then checks again before installation.
- Shows Install, Update or Reinstall according to the actual RPM database. It
  refuses a downgrade over a newer installed version.
- Runs only `/usr/bin/dnf` through `/usr/bin/pkexec` for administrator work.
  Dependencies come from Fedora's `fedora` and `updates` repositories. No
  global signature-check bypass, repository enrollment, GNOME Software plugin
  replacement or authorization-policy change is performed.
- Keeps the window responsive with bounded progress text and a private full log
  under `~/.local/state/project-largo/installer/` (or `$XDG_STATE_HOME`). Passwords
  are handled by Fedora, not by the installer or its log.
- Verifies the exact installed package before showing success, then launches
  Largo as the normal user. It does not apply a theme or change app profiles.

The beta RPM remains unsigned. The pinned checksum protects against mixing or
damaging bundle files; it is not an independent publisher signature. Review the
release and separate artwork notices as with the ordinary RPM download.

## Cancellation, retry and updates

Close the window before starting to leave the system unchanged. To cancel
authentication, use **Cancel** in Fedora's password dialog; the installer offers
**Check again**. Once DNF is working, leave the window open until it finishes.
An interrupted/failed transaction reports the log location and can be retried;
already-installed dependencies are retained.

An existing same-version installation offers **Reinstall Project Largo**. A newer
GitHub build uses **Update Project Largo** without removing the app or its user
configuration. Close Largo before updating and reopen afterward. Optional app
setup/reopening requirements still apply; see [GETTING_STARTED.md](GETTING_STARTED.md).

There is no public Largo DNF repository yet. Download a later release's matching
installer ZIP to update manually. The application's repository-based Updates
screen still requires an enabled repository; this companion does not invent one.

## Why opening an RPM in GNOME Software can fail

On Fedora 44, GNOME Software `50.4-1.fc44` with DNF5 daemon `5.4.8.0-2.fc44`
can show **Unable to Show App Details** for local RPMs. The decisive error is:

```text
Failed to call list: Not authorized
```

DNF5's local-package security check requires authorization. This GNOME Software
plugin does not forward the interactive flag on its local-package `list` request,
so the request is denied without a password prompt. A focused client-side plugin
correction restored the details page for the unchanged public Largo RPM in the
Fedora VM. This identifies the external regression; it does not establish fresh
installation through GNOME Software.

An RPM cannot repair the application refusing to inspect it: package scripts
have not run at that stage. The release companion avoids that broken path by
using normal Fedora DNF. It does **not** claim to fix GNOME Software itself.
Do not disable polkit or undo the DNF security update as a workaround.

Existing public RPMs can also be installed/upgraded with normal DNF as documented
in [GETTING_STARTED.md](GETTING_STARTED.md). Removal and appearance restoration
remain the standard [RPM/user recovery paths](RECOVERY.md).
