# Project Largo — Beta 1, Hotfix 1

**Version:** `0.2.0-beta.1.1` · **Target:** Fedora 44 / GNOME Shell 50

Download the **`.noarch.rpm`** from this release, then run inside the test machine:

```bash
sudo dnf upgrade "$HOME/Downloads/project-largo-0.2.0.beta.1.1-1.fc44.noarch.rpm"
```

For a fresh installation use `dnf install` instead of `dnf upgrade`. Run Largo as
your normal user afterward. The package is **unsigned**; verify SHA256SUMS. GitHub
asset filenames use dots, while the internal RPM version uses a tilde for correct
prerelease ordering. No public DNF/COPR update repository is enabled by this beta.

Project Largo is independent and is not affiliated with, endorsed by, sponsored
by, or officially connected to Valve Corporation, Dota 2 or the Largo character.
Valve artwork and trademarks retain their own rights and terms; see THIRD_PARTY.md.

Beta 1 could spend minutes on first-account preparation on persistent/virtual
storage. It expanded more than 6,000 static assets into the account and performed
durable file/directory writes per transaction step, while displaying only an
indeterminate spinner. A reported Boxes guest worker was observed in `D` state at
`barrier_all_devices`; this identifies a storage wait, not a Python exception or
proof that the guest disk is damaged.

## Correction

- Wallpapers are read from the RPM's existing system resource directory.
- Icon/cursor bases are expanded at package build time into
  `/usr/share/icons/Project-Largo-YAMIS` and `/usr/share/icons/Project-Largo-Bibata`.
  They do not overwrite another package's theme directories.
- Account preparation deploys only configuration and compatibility/helper files;
  an automated budget requires fewer than 200 planned files instead of ~6,580.
- Palette-colored icon slots remain user-owned. Their renderer reads the shared
  base without modifying it. Existing wallpaper memories take precedence.
- The preparation window receives actual phase/count events and displays a
  progress bar plus a waiting indication if the current step stops reporting.
- Interrupted Beta 1 setup is validated before rollback. Deleted/restored
  directory entries are flushed once per directory before the journal is retired;
  restored file data remains individually durable. Concurrent edits still stop
  recovery rather than being overwritten.

The source/manual installer retains its portable asset-copy behavior. This
optimization targets the native RPM's account preparation, not a workaround that
disables filesystem barriers or weakens guest/host settings.

## Testing and delivery

- **197 tests passed**, including new bounded-plan, immutable-resource, progress
  and interrupted-setup recovery regressions, with native core/parity enabled.
- Actual first-account GTK preparation completed in **1.252 and 1.209 seconds**
  on the host's persistent filesystem, with **85 planned files**. Existing-account
  upgrade planning used **84 files**. These are measured host results, not a
  promise of identical timing in the reported VM.
- A real Beta 1 transaction was interrupted at **item 2753**, retained, and then
  successfully recovered by the hotfix through an RPM upgrade. Conflict/refusal
  and retry remained functional.
- The rootless Fedora repository check passed upgrade, a fresh hotfix account,
  Qt setup and generation of user-colored icons from the read-only system base.
- This fixes the preparation path; the earlier GNOME Software local-file-details
  issue is not claimed to be solved by these changes.

This hotfix is a separate GitHub prerelease, `v0.2.0-beta.1.1`. The original
`v0.2.0-beta.1` tag and assets remain unchanged. Installing that original Beta 1
RPM again will not install this fix. The corresponding maintainer build is:

```bash
python3 tools/build-rpm.py --github-beta --release 1
```

The release includes the unsigned RPM, source RPM, source kit and SHA256SUMS. It
retains existing artwork notices and does not claim unrestricted/COPR eligibility.

An old preparation process in kernel `D` state may not exit until its I/O wait
completes. Do not run two account preparations concurrently or delete its journal.
Finish/stop the older run before starting a newly installed candidate. The hotfix
can then recover the retained Beta 1 journal and prepare the account with the
smaller plan. A repository change cannot retroactively unblock a kernel write.

When installing a delivered candidate, use its full actual file path rather than
assuming the terminal's current directory is Downloads. Package-owned default
wallpapers/icons are removed if the RPM is removed; restore Vanilla or choose
your own wallpaper first if you want appearance detached from those resources.
