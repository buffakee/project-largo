# Fedora RPM build and publication

## Beta 2.5

Version `0.2.0-beta.2.5` adds menu-based direct setup, grouped diagnostics,
attention indicators, bounded automatic app refresh retries and idempotent
configured login-screen matching. See [BETA25_NOTES.md](BETA25_NOTES.md).
Build the reviewed committed candidate with
`python3 -B tools/build-rpm.py --github-beta --release 1`, then build/check its
clean-HEAD source kit. Publish prerelease `v0.2.0-beta.2.5` with matching RPM,
SRPM, graphical installer ZIP, source kit and combined SHA256SUMS. Keep all
earlier tags/assets. Unsigned RPMs, artwork notices and repository limitations
remain unchanged.

## Beta 2

Version `0.2.0-beta.2` combines Phase 2 durable palette recovery/clearer results,
native GTK4/Qt6 selection previews and the graphical Fedora installer companion.
See [BETA2_NOTES.md](BETA2_NOTES.md) and [release coordination](RELEASE_COORDINATION.md).
Build the reviewed committed candidate with
`python3 -B tools/build-rpm.py --github-beta --release 1`, then build/check its
clean-HEAD source kit. Publish prerelease `v0.2.0-beta.2` with matching RPM, SRPM,
installer ZIP, source kit and combined SHA256SUMS. Keep all earlier tags/assets.
The RPM remains unsigned; no public DNF/COPR repository or signing is introduced.

## Graphical installer release companion

GitHub-beta builds now also generate `*-installer-x86_64.zip` beside the RPM/SRPM.
It contains the matching RPM, a native **Install Project Largo** launcher with
embedded Python/GTK code and pinned package identity/SHA256, artwork notices and
checksums. Extracting the ZIP preserves the launcher's executable permission.
This requires `gcc` on the build machine. The target is Fedora 44 Workstation
x86_64 with its Python/PyGObject/GTK4/libadwaita bootstrap stack.

To wrap an existing reviewed RPM without rebuilding it:

```bash
python3 -B tools/build-rpm-installer.py dist/rpm/REVIEWED.noarch.rpm
```

Local `build-rpm.py` builds opt in with `--with-installer`; `--github-beta` includes
the companion automatically. Upload the ZIP along with the RPM, SRPM and source
kit, and include the ZIP in the release's combined SHA256SUMS. Publication remains
an explicit action; do not replace historical release assets or claim this
development addition is already available on GitHub.

The GUI uses fixed-path `pkexec` → Fedora `dnf`, verifies the resulting installed
identity, and opens Largo unprivileged. It neither replaces GNOME Software's
plugin nor changes authorization policy. It installs the same native RPM and
uses the ordinary account-preparation path. See [INSTALLING.md](INSTALLING.md)
for the confirmed external regression and user workflow. Test the extracted
download on stock Fedora, including authentication cancellation/retry and a real
fresh install or update. Do not substitute a source push, mocked DNF or a patched
GNOME Software instance for that acceptance test.

## Beta 1 Hotfix 2

Version `0.2.0-beta.1.2` is the desktop regression hotfix: Bibata enrollment and
eligible old-account repair, native Zed initialization/reopen readiness, GTK-framed
GNOME Qt launchers, and explicit process-tools/Xwayland dependencies. See
[HOTFIX2_NOTES.md](HOTFIX2_NOTES.md). Build its unsigned GitHub-beta RPM/SRPM from
the reviewed release commit with `python3 tools/build-rpm.py --github-beta --release 1`.
Publish it as prerelease `v0.2.0-beta.1.2` with the matching source kit and combined
SHA256SUMS. Original Beta 1 and Hotfix 1 tags/assets remain unchanged. This is not
a Beta 2 release, signing setup, COPR repository or unrestricted artwork license.

## Startup hotfix on main

Version `0.2.0-beta.1.1` is Beta 1 Hotfix 1, with the shared-asset/progress
correction in HOTFIX_NOTES.md. It is published as a separate GitHub prerelease.
The original Beta 1 tag and attachments are retained unchanged. Check out that
tag to reproduce the historical commands below; current-main builds use VERSION.

The RPM expands icon/cursor bases into uniquely named system theme directories;
wallpapers remain in the system payload. Guarded user helper/configuration
deployment remains, but no immutable assets are copied into each native account.
Source/manual asset-copy installation remains a separate supported path.

## Beta 1 publication

Version `0.2.0-beta.1` is the first explicitly requested **GitHub prerelease**.
Build its unsigned RPM/SRPM with `python3 tools/build-rpm.py --github-beta --release 2`.
The reviewed beta retains separate artwork attribution and terms in THIRD_PARTY.md;
it is not a claim of unrestricted distribution or COPR eligibility. The earlier
`0.2.0~dev` artifacts remain local-only proofs and are not release attachments.

After committing the reviewed candidate, `tools/build-alpha.py` (legacy tool name)
builds a beta source kit from Git HEAD, including a per-file SHA256 manifest.
`tools/check-alpha.py` validates it and runs the extracted suite. Publish the RPM,
SRPM, source kit and combined SHA256SUMS under tag `v0.2.0-beta.1`, marked prerelease.
No public DNF/COPR repository or automatic update service is claimed by this beta.
The older proof/repository assessment below records its original scope.

## Current status

The unified source is `buffakee/project-largo`; the beta tag identifies its release
commit. The older Alpha tag/archive remains historical source, not the current
native package. Development branches are not automatically released.

Native **local-only, unsigned** RPM/SRPM proofs are now buildable. They declare
the combined GTK/Qt dependencies, install application code/resources under
`/usr/share/project-largo`, and provide `/usr/bin/project-largo`, the same desktop
ID and AppStream metadata. No package scriptlet changes a user's home or runs
application setup as root.
The RPM also requires Fedora's User Themes extension package. Enabling the
extension is a user-session action, not a privileged RPM scriptlet; a new Shell
session may be needed for discovery on a fresh desktop.

**Do not upload the older local-proof RPM or SRPM as release builds.** `THIRD_PARTY.md` records separate
wallpaper/community-template provenance. The RPM uses an explicit
`LicenseRef-Largo-Unresolved-Assets`; it does not assign those files a license.
The builder's unrestricted/COPR `--publishable` mode deliberately refuses. Resolve the rights, or
remove/replace the affected content and update manifests before publication.

## Build local proofs

Required build tools: Fedora `rpm-build`, Python and the normal validation tools.
Builds do not install dependencies or contact a publishing service.

```bash
python3 -B tools/build-rpm.py --release 1
python3 -B tools/build-rpm.py --release 2
```

The builder snapshots an explicit working-tree allowlist so uncommitted
development can be tested without committing it. Git metadata, machine reports,
private profiles, build directories and authentication files are not included.
Publication must instead use a reviewed, committed/tagged source.

Outputs are under `dist/rpm/`; full build logs are under `build/rpm/RELEASE/`.
The source version `0.2.0-dev` maps to RPM version `0.2.0~dev`. Increment RPM
Release for packaging changes; bump the application version for releases.

## Validate

For regression acceptance of the currently published RPMs, run
`python3 -B tools/check-release.py`; see [released RPM reference validation](RELEASE_VALIDATION.md).
The candidate-build checks below remain necessary for a new release and do not
replace testing the actual downloaded attachments.

```bash
LARGO_NATIVE_PARITY=1 LARGO_NATIVE_CORE_CHECK=1 python3 -B -m unittest discover -s tests
python3 -B tools/check-picker.py
desktop-file-validate packaging/oma-themes.desktop
appstreamcli validate --no-net packaging/io.github.buff.OmaThemes.metainfo.xml
bash tools/check-rpm.sh dist/rpm/OLD.noarch.rpm dist/rpm/NEW.noarch.rpm --gui /tmp
python3 -B tools/check-rpm-container.py dist/rpm/OLD.noarch.rpm dist/rpm/NEW.noarch.rpm
```

Replace OLD/NEW with the actual artifact filenames. The namespace check installs,
upgrades and erases real RPMs in a disposable database/root. It bypasses dependency
resolution there and checks first-account GUI preparation, source conflicts,
retry, preserved settings and authoritative package code. It requires permitted
unprivileged user namespaces. It does not install to the host.

The rootless-container check pulls official Fedora 44, creates a disposable
unsigned local test repository, resolves the package's actual dependencies,
performs normal-user setup and a DNF repository upgrade, and checks update
discovery before/after. Only local RPM artifacts are mounted, read-only. SELinux
labels are disabled for this one rootless test container to avoid relabeling
workspace files. No host repository or package is changed. Local signature
checking is disabled only in the disposable unsigned test repository, never in
the production updater.

The real desktop GNOME Software click-through, production signature trust and
public repository enrollment still need verification before advertising the
finished installation experience. A container is not a physical GNOME login.

## Account migration and upgrades

The system payload is authoritative. First launch prepares the calling user's
deployment and records the package build ID. A changed build triggers the same
journaled migration, preserving appearance selections and wallpaper memory.
Unchanged files are not rewritten. Conflicting local edits stop preparation;
Largo does not silently execute a stale cached engine instead.

Some compatibility/helper source copies remain under the legacy user paths for
existing application launch routes and Niri hooks. These are managed deployments,
not independent development sources. The normal RPM application executes the
system payload; package updates automatically refresh the user deployment.

Updated source-install launchers detect a root-owned native package automatically.
Older Alpha launchers that predate that bridge can shadow the system desktop
entry. Their one-time migration is:

```bash
/usr/bin/project-largo --prepare-user
```

This updates existing user launchers while retaining the same application ID.
Subsequent package updates need no source checkout or installer command.

Package removal removes the system application but intentionally retains personal
configuration, palettes and helper deployments. User menu/autostart entries have
`TryExec` guards and cannot resurrect a removed package from cached source.
Restore integration journals/Vanilla and disable the wallpaper listener first if
the user wants appearance setup undone, rather than merely removing the app.

## Production update delivery

Use a signed Fedora RPM repository. COPR is the initial candidate build/hosting
service after asset eligibility is resolved; no COPR project or credentials were
created by this implementation. Its licensing rules apply to both source and
binary content. Self-hosted signed repository metadata is another backend for
the same package/update mechanism if needed, not a second application format.

Before launch:

1. Resolve/exclude the recorded unlicensed content and update notices/manifests.
2. Build from a reviewed GitHub tag and repeat the checks above.
3. Configure a signed repository for the explicitly supported Fedora release.
4. Verify fresh installation and the one-time update-source enrollment in GNOME
   Software on a real supported desktop.
5. Keep a previous known-good RPM/SRPM, release notes, source and checksums.
   Verify downgrade together with account-data recovery; package downgrade alone
   is not a guarantee of configuration rollback.

Largo's **Updates** window checks configured DNF repositories, shows installed and
available versions, links release notes, and requests an authenticated upgrade of
`project-largo` plus required dependencies. It does not request a full system
upgrade, fetch/run release scripts or enable arbitrary repositories. A missing
repository is reported explicitly, never as "up to date".

After successful package verification, **Reopen Largo** remains available even
after another update check; appearance mutation is disabled until reopening so
old running code does not change new-version configuration. On restart, user
preparation runs without administrator privileges. Normal GNOME Software updates
use the same RPM/repository and version tracking.

Do not run two independent updaters over the same installation. Source/manual
installations remain supported for development and report that they are not
RPM-managed. GitHub publishing, signing and repository enrollment remain explicit
release tasks, not side effects of local builds.
