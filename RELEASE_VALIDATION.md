# Released RPM reference environment

The published Fedora RPM is the reference for release acceptance. The author's
source-managed desktop (including a patched GTK4 or adapted application runtimes)
is development evidence, not the clean-user baseline.

## Automated reference run

From this checkout, as a normal user on Fedora 44 with the documented native
test dependencies, Podman, and unprivileged user namespaces:

```bash
python3 -B tools/check-release.py
```

This downloads the **public** original Beta 1 release-2 RPM and Beta 1 Hotfix 1
RPM, checking both their pinned SHA256 hashes and the public release manifests.
It does not rebuild the application from the working tree. Changes to check
scripts exercise the released payload, not an unshipped application candidate.
The default Fedora 44 container image is digest-pinned; `--image` permits an
explicitly selected replacement digest for later compatibility checks.

Evidence lives in a unique `build/release-check/TIMESTAMP/` directory, including
downloaded artifacts, checksum manifests, command logs and `receipt.json`.
`--output NEW_DIRECTORY` selects another new evidence directory. Failed runs
retain evidence and are marked failed. Never interpret a partial run as a pass.

The three checks are:

1. **Namespace lifecycle + GTK preparation:** install original Beta 1, prepare an
   account on a private GTK Broadway display, upgrade to the public hotfix, reject
   conflicting source edits, retry, prepare a fresh hotfix account, remove the RPM,
   and verify a retained launcher cannot execute stale cached application code.
   Dependencies here come from the host; RPM dependency resolution is bypassed
   only inside the disposable namespace root.
2. **Interrupted original Beta 1:** terminate preparation after persisted intent
   at item 2753, upgrade to the hotfix, recover/retry, and repeat fresh-account and
   removal checks. This deliberately verifies the historical public regression.
3. **Clean Fedora container:** resolve real RPM dependencies with DNF, perform a
   repository upgrade and normal-user update discovery, prepare fresh and existing
   accounts, render/apply all 21 installed presets with real native CSS parsers,
   refresh enrolled Qt6 configuration, exercise Previous, wallpaper memory,
   Vanilla/custom resumption and selective Qt restoration, then remove the RPM.
   GSettings uses an in-memory backend. No running GNOME Shell is simulated.

### Known released dependency gap

The initial expanded clean-Fedora run reproduced a failed Vanilla Kitty refresh:
`/usr/bin/pkill` was absent because the published RPM does not declare `procps-ng`.
The checker reproduces and reports this as `LARGO-FINDING`, then explicitly adds
`procps-ng` inside the disposable container to continue the palette matrix. Such
a run is **passed-with-known-findings**, not an unqualified release acceptance.
The working-tree dependency list now includes `procps-ng` for the next candidate;
this does not change either published RPM. The container log records actual
GNOME, GTK, renderer and process-tool package versions. The Fedora base is pinned,
but current Fedora dependency repositories are not a frozen package snapshot.

The container mounts only the artifact directory and its small test probes,
read-only. It does not mount the host display, session bus or home. The unsigned
test repository and disabled signature checking exist only inside that disposable
container. No host package installation, repository enrollment or desktop changes
occur. GTK preparation timing is not VM or full-desktop performance evidence.

## Candidate cursor, Zed and Qt-title-bar checks

For a locally built candidate, not a claim that public artifacts were updated:

```bash
python3 -B tools/check-rpm-container.py OLD.rpm NEW.rpm --desktop-fixes --log build/rpm/candidate-desktop.log
```

Both RPMs must be in the same artifact directory. This opt-in additionally
installs test-only QDirStat, compiler/Qt headers, a software Vulkan renderer and
private desktop-session support inside the disposable container. It tests actual
system Xcursor lookup, 42 native Qt5/Qt6 palettes through enrolled launchers, and
actual QDirStat title-bar pixels under headless GNOME 50 with stock GTK4. Only
test scripts and the Qt probe source are mounted read-only alongside the RPMs.

`--zed-runtime /path/to/zed.app` can additionally mount an existing native runtime
read-only (never its user profile) and verify enrollment from absent settings,
then actual dark/light/dark changes after fully reopening native Zed, checking
the restart notice and fresh-process readiness. Native 1.25.3 watch loss was
reproduced on overlay storage and tmpfs; the checker does not force polling or
modify that runtime to manufacture a live-update pass. A
synthetic login keyring is initialized inside this private test session so first-run
prompts do not obscure screenshots. No user credentials are used or copied.
The log records that runtime's version. Screenshot PNGs are saved beside the log,
including captures from failed visual checks. Current checks cover the matched
Largo QDirStat title bar and reopened Zed transitions, not live stock-GTK4 frame-helper
CSS refresh or all Qt applications' decorations. Physical login and GNOME Software
acceptance remain separate.

## Interactive Fedora GNOME acceptance

Automated passes do **not** establish this section. Record the RPM hash, Fedora,
GNOME/GTK versions, machine/VM storage and each result separately. Use a fresh
Fedora 44 GNOME VM with stock repository GTK, no source Largo installation, no
adapted WordCraft/OpenCode runtimes and no pre-enrolled app profiles. Retain a
snapshot before beginning; do not use a personal working VM without a backup.

| Check | Required observation |
| --- | --- |
| GNOME Software | Open the downloaded hotfix RPM, complete installation, launch the menu entry. Record any local-file-details error separately from DNF results. |
| First launch | User setup shows progress and completes; no invisible indefinite preparation or manually copied source required. |
| User Themes | Follow documented enablement/discovery instructions, including a fresh login if needed; verify actual Shell styling. |
| Dark/light/custom | Apply Largo, Bubblegum, both Vanilla presets, then Largo again; inspect Shell, GTK3/GTK4 and native Qt Widgets. |
| Application setup | Open supported apps once, close them, run setup; verify individual statuses and unrelated settings survive. |
| Reopening | Keep representative apps open during a switch, observe deferral/restart notices, fully reopen and inspect the result. |
| Previous / wallpaper | Set distinct wallpapers for two presets, switch both ways, use Previous and verify memory. |
| Upgrade | In a separate pre-hotfix snapshot install original Beta 1, then upgrade using the public hotfix; preserve selection, wallpapers and personal settings. Do not start parallel preparation workers. |
| Interrupted setup | Use a separate disposable snapshot, interrupt a worker that is not in uninterruptible I/O wait, upgrade/retry; retain diagnostic journals on failure. |
| Login / reboot | Verify restored palette, launcher, wallpaper memory and supported app behaviour after a fresh session. |
| Removal | Restore desired integration operations, apply Vanilla, disable wallpaper listener if enabled, remove RPM; verify retained launchers do not resurrect cached Largo. Configuration retention is expected. |

Record **passed**, **failed**, or **not tested**, with evidence and recovery steps.
A container pass cannot clear an interactive row. Optional GDM and adapted runtime
acceptance are additional checks, not prerequisites for the stock baseline.
