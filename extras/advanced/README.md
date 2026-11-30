# Optional advanced parity recipes

These are source recipes plus **exact-build existing-runtime detection**.
The public installer is unchanged. Python 3.11+ is required for the check tools.
No archive, executable, profile, authentication data, or private report is bundled.
All paths below are supplied by the operator; no original machine is required.

| Recipe | Reviewed input | What is included | Installation status |
| --- | --- | --- | --- |
| GTK4 | GTK 4.22.5; original packaging Fedora 44 `4.22.5-2` | Exact user-CSS monitor patch | Manual package build/install and live verification |
| WordCraft | v0.11.0, commit `e31f2f06a5f8004ceaa88f68c00b47908e321aa4` | Exact five-file Rust patch, including regression tests | Detect existing allowlisted Flatpak build; other builds require review |
| OpenCode desktop | Linux x86_64 1.19.4, exact executable/ASAR hashes | Original three JS hooks; guarded portable ASAR staging utility | Detect existing allowlisted shim and selected launch route; no deployment |

## Read-only entry point

From the repository root:

```sh
python3 tools/setup-advanced.py plan
python3 tools/setup-advanced.py check
python3 tools/setup-advanced.py detect --home "$HOME"
python3 tools/setup-advanced.py check-source --recipe gtk4 --source /path/to/gtk-4.22.5.tar.xz
python3 tools/setup-advanced.py check-source --recipe wordcraft --source /path/to/pristine-wordcraft
python3 tools/setup-advanced.py check-source --recipe opencode-desktop --source /path/to/OpenCode
python3 tools/setup-advanced.py check-runtime --recipe opencode-desktop --source /path/to/OpenCode --runtime /path/to/staged-runtime
```

Output is JSON. Exit 0 means the requested check passed, **not** installation or
activation. Exit 2 means blocked/invalid input. `check` validates bundled payloads;
`check-source` checks exact input bytes (WordCraft: lockfile and patch preimages,
not the entire checkout). `check-runtime` reconstructs OpenCode's expected ASAR
in memory and compares it plus the executable and support-file links. It does not
run the application. `detect` independently reports both installed runtimes and
their launch routes; `verified: false` is a normal detection result (exit 0), with
a reason. `check-runtime` remains the explicit OpenCode source/stage comparison;
use `detect` to establish the selected installed route as well. A WordCraft source
tree, version output or palette string alone cannot prove a compatible build.

These checks do not execute subprocesses, download, build, deploy, or write config.
The separate `opencode/archive.py stage` action writes only a new, explicit staging
directory when manually invoked. It does not select a launcher or install an app.

## Automatic detection and configuration-only migration

`src/runtime_capabilities.py` is a self-contained standard-library module. It
verifies supported installed bytes and the desktop launch route without executing
apps, wrappers, builders, Flatpak, or any code from an installed runtime. It uses
home-relative paths, normal user/system Flatpak roots and desktop-entry precedence.
It reads no credentials, conversation stores, documents or application profiles.

- **OpenCode:** exact reviewed package executable and ASAR, exact adapted ASAR and
  copied executable, support-file symlink destinations, executable permissions,
  original fallback-wrapper bytes, the wrapper's exact source-hash list, and a
  desktop entry selecting that wrapper. The reviewed wrapper uses `/opt/OpenCode`;
  arbitrary wrappers, paths, new versions and modified inputs need separate review.
- **WordCraft:** exact hashes of both deployed patched binaries, selected Flatpak
  branch/architecture (user installation takes precedence over system), app ID,
  command, Freedesktop 26.08 runtime declaration and palette environment. Only
  direct Flatpak desktop launches with the reviewed forwarding/control arguments
  are supported. Environment/unset-environment overrides are checked conservatively;
  network permission overrides are retained. Stock builds are rejected.
- Redirected palette-data paths are rejected. Each app fails independently; missing
  or unsupported runtime evidence does not prevent the other app being detected.
- `effective_config(home, config)` returns a deep copy preserving unrelated values
  and unknown capability entries. Known advanced flags are revalidated on every
  call, including flags previously entered by hand. Set the top-level
  `advanced_runtime_detection` to `false` to disable automatic enrollment for both.

The existing protocols already use the candidate's exact data paths:

| App | Home-relative data path retained in place |
| --- | --- |
| WordCraft | `.var/app/ai.storyteller.wordcraft/config/wordcraft/project-largo.json` |
| OpenCode | `.local/state/noctalia/application-themes/opencode-desktop.json` |

No data copy or conversion is needed. Keeping these protocol paths is independent
of retiring the old picker/engine: the consolidated app can own their publication.
The detector does not overwrite existing palette data. The normal integration
setup transaction must enroll/publish it with its own original-content journal.

An **explicit** optional persistence action is available from the checkout:

```sh
python3 tools/setup-advanced.py migrate --home "$HOME"
```

It only updates `.config/project-largo/integrations.json` with the same verified
overlay. It preserves unrelated config and file mode, refuses redirected paths,
locks the home directory, saves a private content-addressed preimage beside the
config and uses fsync plus atomic replacement. Repeating it is a no-op. Without
verified capabilities and without an existing config it creates nothing. Old
unsupported capability flags are removed; manual flags do not bypass verification.
It does not write palette data, enroll output journals, modify launchers/permissions,
restore an old Flatpak, stage a runtime or switch a running application.

For rollback, inspect the returned `config`/`backup` paths and restore the preimage
only if the config has not received subsequent edits; otherwise merge just the
advanced fields. If there was no previous config, the returned backup is null;
remove only the newly created config after the same check. The read-only Context
hook below needs no on-disk capability migration to work.

## Exact hook for the integration owner

In `src/integrations.py`, replace only the return portion of `Context.config()`
with this overlay (the existing `path` calculation stays):

```python
from runtime_capabilities import effective_config

raw = json.loads(path.read_text()) if path.exists() else {}
return effective_config(self.home, raw)
```

This causes the existing `adapters(context)` selection and `AdvancedPalette` gate
to see verified flags automatically. Do not cache across operations: an application
update or launch-route change must revoke eligibility. Tests using injected
application backends should likewise inject/patch detection or use exact-byte
runtime fixtures, rather than caller flags. `detect` accepts explicit package and
Flatpak locations for isolated fixtures; production uses the reviewed default route.

The installer already recursively copies `src/` into `.config/oma-theme/`, so the
module requires no additional runtime payload packaging. It does not depend on the
checkout's `extras/` once installed. No engine, installer or integration source
was edited for this handoff. The existing Ready message still says caller-attested;
the integration owner should update that wording when connecting this hook.

## Capability contract and live verification

`src/integration_apps.py` consumes the top-level configuration list
`advanced_palette_capabilities`, whose recognized advanced app entries are
`wordcraft` and `opencode-desktop`. Its existing `AdvancedPalette` class treats
the list as caller attestation until the Context hook above is connected. Do not
add an entry because a recipe, source tree, stock app, or generated JSON exists.
GTK4 is not an entry in this contract. Automatic detection covers the allowlisted
existing builds only. These are compatibility checks, not fresh visual acceptance
or proof that a currently open process has adopted a different executable.

Before extending the supported-build allowlist, verify deployed binary provenance,
the actual launch route, and dark → light → disabled → custom transitions in the *same process*.
Use a disposable profile/document for verification. Confirm restart behavior,
invalid/oversized JSON handling and recovery. Keep the test results and hashes
locally with the deployment, not in this source distribution. A fresh source
build alone is insufficient. Existing adapter discovery supports WordCraft's
Flatpak identity and OpenCode's native route; a native-only WordCraft experiment
does not satisfy the existing adapter's Flatpak discovery contract.

## GTK4: exact patch, distribution-owned packaging

`gtk4/gtk4-user-css-live-reload.patch` is byte-identical to the inspected
`largo-live-css-deploy-20261021/SOURCES/gtk4-user-css-live-reload.patch`.
It monitors `$XDG_CONFIG_HOME/gtk-4.0/gtk.css` and its symlink target, debounces
events by 150 ms, and reloads the existing provider. It does **not** watch imported
CSS. The existing `src/gtk-live.py` commits an entry-file marker after palette
publication; keep that hook for live import changes. Stock GTK ignores the marker.

Obtain inputs separately from their official distribution/source channels; this
recipe performs no acquisition. Manifest SHA256 pins the upstream tarball and
the inspected Fedora source RPM's extracted `gtk4.spec`. Before any build:

```sh
export LARGO_REPO=/absolute/path/to/project-largo-consolidated
export GTK_TOP=/absolute/path/to/new-rpmbuild-workspace
# Prepare SOURCES/SPECS/BUILD/BUILDROOT/RPMS/SRPMS under GTK_TOP.
# Extract the official gtk4-4.22.5-2.fc44.src.rpm in GTK_TOP/SOURCES:
# rpm2cpio /path/to/gtk4-4.22.5-2.fc44.src.rpm | cpio -idm --quiet
python3 "$LARGO_REPO/tools/setup-advanced.py" check-source --recipe gtk4 --source "$GTK_TOP/SOURCES/gtk-4.22.5.tar.xz"
cp "$LARGO_REPO/extras/advanced/gtk4/gtk4-user-css-live-reload.patch" "$GTK_TOP/SOURCES/gtk4-user-css-live-reload.patch"
python3 - <<'PY'
import hashlib, os
from pathlib import Path
top = Path(os.environ['GTK_TOP'])
raw = (top / 'SOURCES/gtk4.spec').read_bytes()
if hashlib.sha256(raw).hexdigest() != '6dc5104b9161d2fd8848fc2e8a33f6ee11f0236527af5c08a2f2f44b0e11a881':
    raise SystemExit('Unreviewed Fedora spec; stop and rebase packaging')
text = raw.decode()
release = 'Release:        %autorelease'
source = 'Source0:        https://download.gnome.org/sources/gtk/4.22/gtk-%{version}.tar.xz'
if text.count(release) != 1 or text.count(source) != 1:
    raise SystemExit('Unexpected spec anchors')
text = text.replace(release, 'Release:        2%{?dist}.largo1')
text = text.replace(source, source + '\nPatch1000:      gtk4-user-css-live-reload.patch')
with (top / 'SPECS/gtk4.spec').open('x') as stream:
    stream.write(text)
PY
# Manual build only, with Fedora build requirements already provisioned:
rpmbuild -ba --define "_topdir $GTK_TOP" --define '_smp_mflags -j4' --define '_smp_build_ncpus 4' "$GTK_TOP/SPECS/gtk4.spec"
```

This reproduces the original two spec changes while retaining Fedora's backend,
printing, Vulkan, media and introspection choices. For another distribution use
its matching packaging and patch application mechanism, not a Fedora binary.
For an extracted pristine 4.22.5 tree, the preliminary check is:

```sh
git -C /path/to/gtk-4.22.5 apply --check "$LARGO_REPO/extras/advanced/gtk4/gtk4-user-css-live-reload.patch"
```

Installing a rebuilt system GTK is an administrator action outside these tools.
Retain the original signed package and all matching subpackages for rollback;
review dependency resolution before installing/reverting. Reopen native GTK apps
once after replacing the library. Verify the new library is actually mapped in
a persistent test app, then change the entry stylesheet and test both direct
writes and symlink replacement. A version string or package suffix is not proof
of live behavior. Flatpak runtime GTK is independent and is not patched by a host
package. Later distribution updates may replace this patch; do not pin blindly.

## WordCraft: source build and Flatpak recipe

`wordcraft/wordcraft-v0.11.0-largo.patch` is the exact patch produced by the
inspected local `save-patch.py` against the release commit above. It adds the
bounded 32 KiB / one-second `WORDCRAFT_PALETTE` protocol and screen-only UI/paper/
ink rendering. Explicit document page colors/pictures and Read Mode retain their
own rendering. Export/print paths never receive the screen override. The patch
includes renderer invariance/highlight-contrast tests and parser tests.

Use a new checkout of the exact release commit, Rust 1.95 or a compatible newer
toolchain, and already-provisioned locked Cargo dependencies. The original font
input was `https://github.com/storytold/craft-fonts` at
`b076417b5880bd4154bd22f00695b1d28c6bea83`. Keep its manifest and OFL licenses with
any built distribution. The build also uses the pinned craft-libs revisions in
the release Cargo.lock; nothing is fetched by these `--offline` commands.

```sh
export WC_SOURCE=/absolute/path/to/pristine-wordcraft
export CRAFT_FONTS_DIR=/absolute/path/to/pinned-craft-fonts
export CRAFT_FONTS_REQUIRED=1
export CARGO_TARGET_DIR=/absolute/path/to/new-wordcraft-target
test "$(git -C "$WC_SOURCE" rev-parse HEAD)" = e31f2f06a5f8004ceaa88f68c00b47908e321aa4
test "$(git -C "$CRAFT_FONTS_DIR" rev-parse HEAD)" = b076417b5880bd4154bd22f00695b1d28c6bea83
python3 "$LARGO_REPO/tools/setup-advanced.py" check-source --recipe wordcraft --source "$WC_SOURCE"
git -C "$WC_SOURCE" apply --check "$LARGO_REPO/extras/advanced/wordcraft/wordcraft-v0.11.0-largo.patch"
git -C "$WC_SOURCE" apply "$LARGO_REPO/extras/advanced/wordcraft/wordcraft-v0.11.0-largo.patch"
# Run these in WC_SOURCE (Cargo workspace root):
cargo test --offline --locked -p wordcraft-render
cargo test --offline --locked -p wordcraft-ui-egui largo
cargo build --offline --locked --release -p wordcraft -p wordcraft-cli
```

The local deployment replaced two binaries in a copy of the existing Flatpak,
preserving identity, application assets and permissions. Reproduce staging only
after building against a libc/toolchain compatible with the chosen sandbox SDK.
The inspected build used host GLIBC 2.43 and Freedesktop 26.08; do not assume a
host-built binary works in an older runtime. Prefer building inside the matching
SDK. The exact original Flatpak commit/assets are not bundled, so this is a
recipe for source behavior, not a claim of bit-for-bit package reproduction.

Set `WC_DEPLOYMENT` to the original Flatpak deployment (directory containing
`files/` and `metadata`), and `WC_STAGE` to a new staging path. Save the stock
bundle/commit for rollback before replacement. The following is the portable
equivalent of the inspected `prepare-flatpak.py`:

```sh
export WC_DEPLOYMENT=/absolute/path/to/original-wordcraft-deployment
export WC_STAGE=/absolute/path/to/new-wordcraft-flatpak-stage
python3 - <<'PY'
import configparser, hashlib, os, shutil
from pathlib import Path
original, stage, target, fonts = [Path(os.environ[k]) for k in
    ('WC_DEPLOYMENT', 'WC_STAGE', 'CARGO_TARGET_DIR', 'CRAFT_FONTS_DIR')]
metadata = configparser.ConfigParser(interpolation=None)
metadata.optionxform = str
metadata.read(original / 'metadata')
if metadata['Application']['name'] != 'ai.storyteller.wordcraft':
    raise SystemExit('Unexpected application identity')
stage.mkdir()  # Refuse an existing stage.
shutil.copytree(original / 'files', stage / 'files')
for name in ('wordcraft', 'wordcraft-cli'):
    shutil.copy2(target / 'release' / name, stage / 'files/bin' / name)
licenses = stage / 'files/share/doc/wordcraft/craft-fonts-licenses'
licenses.mkdir(parents=True, exist_ok=True)
for line in (fonts / 'fonts/manifest.txt').read_text().splitlines():
    if not line.strip() or line.startswith('#'):
        continue
    fields = line.split(' | ')
    if hashlib.sha256((fonts / fields[2]).read_bytes()).hexdigest() != fields[6]:
        raise SystemExit('Font checksum mismatch')
    license_path = Path(fields[5])
    shutil.copy2(fonts / license_path, licenses / (license_path.parent.name + '-OFL.txt'))
shutil.copy2(fonts / 'fonts/manifest.txt', licenses / 'manifest.txt')
metadata['Application']['runtime'] = 'org.freedesktop.Platform/x86_64/26.08'
metadata['Application']['sdk'] = 'org.freedesktop.Sdk/x86_64/26.08'
if not metadata.has_section('Environment'):
    metadata.add_section('Environment')
metadata['Environment']['WORDCRAFT_PALETTE'] = '/var/config/wordcraft/project-largo.json'
with (stage / 'metadata').open('x') as stream:
    metadata.write(stream, space_around_delimiters=False)
PY
# Export to a new local repository, then create a local bundle:
flatpak build-export /path/to/new-local-repository "$WC_STAGE"
flatpak build-bundle /path/to/new-local-repository /path/to/wordcraft-largo.flatpak ai.storyteller.wordcraft master
# Later, after reviewing the bundle/permissions and saving a stock rollback:
# flatpak install --user /path/to/wordcraft-largo.flatpak
```

The branch above is `master`, the default of `build-export`; adapt both commands
together if retaining another branch. Check that both executables run inside the
actual sandbox, that the launch environment contains `WORDCRAFT_PALETTE`, and that
the host adapter path
`~/.var/app/ai.storyteller.wordcraft/config/wordcraft/project-largo.json` maps to
`/var/config/wordcraft/project-largo.json`. Validate UI/paper transitions and
byte-stable disposable document exports before reviewing a new supported build. To roll
back, close the app and install the saved original bundle/commit, then remove
only the `wordcraft` capability entry. Keep documents and profile data.

## OpenCode: exact-version optional local shim

The three `opencode/*-hook.js` files are byte-identical to the inspected local
sources. `archive.py` ports that local `build.py` with explicit source/output
paths, hard SHA256 guards, validation of ASAR ranges, a new-directory-only stage,
and read-only verification. It appends exactly three JS entries and preserves
all other packed contents. It retains the native legacy and V2 token generators,
1.5-second refresh, bounded main-process JSON read, and read-only preload endpoint.
The protocol path matches the existing data adapter:
`~/.local/state/noctalia/application-themes/opencode-desktop.json`.

```sh
export OC_SOURCE=/absolute/path/to/official-OpenCode-1.19.4
export OC_RUNTIME=/absolute/path/to/new-user-owned-runtime
python3 "$LARGO_REPO/tools/setup-advanced.py" check-source --recipe opencode-desktop --source "$OC_SOURCE"
python3 "$LARGO_REPO/extras/advanced/opencode/archive.py" stage --source "$OC_SOURCE" --runtime "$OC_RUNTIME"
python3 "$LARGO_REPO/tools/setup-advanced.py" check-runtime --recipe opencode-desktop --source "$OC_SOURCE" --runtime "$OC_RUNTIME"
```

Staging makes a local copy of the executable and adapted ASAR and symlinks support
files to the original application directory, as the local source did. Source
packages remain untouched; the source directory must remain installed. A partial
failed stage is never reused: inspect/remove that new staging directory and retry
with a fresh path. No desktop entry is installed automatically.

Before using a launcher, manually verify it selects this runtime and retains the
original app identity and arguments. A launch wrapper must run `archive.py verify`
against the source and runtime **on every launch**, use the staged executable only
on success, and otherwise fall back to the stock executable. For example, with
absolute paths substituted into a user-owned wrapper:

```sh
#!/bin/sh
SOURCE=/absolute/path/to/official-OpenCode-1.19.4
RUNTIME=/absolute/path/to/user-owned-runtime
RECIPE=/absolute/path/to/project-largo-consolidated/extras/advanced/opencode/archive.py
if python3 "$RECIPE" verify --source "$SOURCE" --runtime "$RUNTIME" >/dev/null; then
    exec "$RUNTIME/ai.opencode.desktop" "$@"
fi
exec "$SOURCE/ai.opencode.desktop" "$@"
```

This illustrative wrapper is not itself an automatically recognized launch route;
the detector currently recognizes only the preserved original wrapper bytes.
Review and extend the route verifier before enrolling a different wrapper.

Do not reuse the shim after an unreviewed package update: even the same version
with different bytes is refused. Full application quit/reopen is needed to select
the shim initially. Observe live custom/light/disabled/recovery transitions before
attesting `opencode-desktop`. To roll back, close OpenCode, restore the original
launch route, remove its capability entry, and remove only the staging directory
and wrapper. Do not restore or replace application profiles or conversations.

## Provenance, licensing and limits

Sources inspected for this extraction:

- `largo-live-css-deploy-20261021/{prepare.py,build-package.py,SOURCES/gtk4-user-css-live-reload.patch,SPECS/gtk4.stock.spec}`.
- `wordcraft-largo-20261026/{save-patch.py,check-release.py,prepare-flatpak.py,wordcraft-v0.11.0-largo.patch}` and relevant release build inputs.
- `.local/share/opencode-largo/{build.py,main-hook.js,preload-hook.js,renderer-hook.js,source-hashes.json}`.

`manifest.json` pins exact copied patch/hook bytes and reviewed upstream inputs.
The original OpenCode builder SHA256 was
`42a7ba3e243277c2def4576cde09db3211c34305719ab43818253ce17a9d21ff`;
the portable derivative has its own manifest checksum. These checksums establish
which inspected inputs are supported, not a vendor signature or supply-chain
attestation. Obtain upstream software and verify vendor signatures separately.

WordCraft upstream is MIT OR Apache-2.0; retain its LICENSE-MIT, LICENSE-APACHE,
NOTICE and font licenses in built packages. GTK's patch modifies LGPL-covered
GTK source; preserve that source's license notices and distribute corresponding
source with rebuilt packages as required. The local preparation script identifies
the monitor as a copied upstream patch, but the inspected patch has no embedded
author/URL/license header. Its original upstream attribution remains a provenance
gap to resolve before redistribution of a derived GTK binary. No original author
or license grant is invented here. OpenCode binaries and third-party resources
are not redistributed; their original licenses continue to apply.

Automated detection supports only the exact existing WordCraft/OpenCode builds
listed in `src/runtime_capabilities.py`. GTK binary attestation, other builds,
broad distro packaging, fresh-machine builds, physical launcher activation and
runtime visual acceptance remain separate work. No check claims those have passed.
