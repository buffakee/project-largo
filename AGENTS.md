# Project Largo — canonical unified application

This is the canonical source for the unified GNOME application. Start with
`git status` and preserve existing development work. Read README.md,
DEVELOPMENT.md, INTEGRATIONS.md and RECOVERY.md.

For every task, also read `RELEASE_COORDINATION.md`. Parallel work must leave a
durable per-task handoff; the next release must reconcile all workstreams against
the actual source and build matching artifacts. Chat history is not the tracker.

- Keep the original GitHub install/setup experience; new features must be wired
  into installation, ordinary palette switching, Vanilla and recovery.
- Runtime installation is under `~/.config/oma-theme` and shared
  `~/.config/noctalia`. Use `python3 install.py --migrate-local` to update this
  existing installation; avoid direct live-only source edits.
- Keep public assets portable. Machine reports, snapshots, credentials and
  personal profiles do not belong in this repository.
- Previous `project-largo` and `project-largo-alpha` checkouts contain preserved
  historical work. They are not active deployment sources.
- Changes here are not automatically installed or published. Commit, push and
  release only when requested. Check installer ownership before deployment.
- Default verification: `python3 -B -m unittest discover -s tests`.
  Native isolated checks: `LARGO_NATIVE_PARITY=1 LARGO_NATIVE_CORE_CHECK=1`.
- Keep personal notes untouched; Obsidian integrations own only configuration and
  palette snippets. Do not stop document applications to force setup.
- Native RPM tooling is under `packaging/`, `package_entry.py` and
  `tools/build-rpm.py`. Default builds are local proofs; explicitly requested
  GitHub betas use `--github-beta` and retain separate artwork notices.
  `--publishable` still refuses unrestricted/COPR eligibility. Do not claim Valve
  artwork is covered by the application's GPL license or imply Valve affiliation.
- Package transactions never run user setup as root. The system payload is
  authoritative; package build IDs drive guarded per-user compatibility/helper
  deployment on first launch after updates. Preserve this source/RPM distinction.
- RPM lifecycle checks use `tools/check-rpm.sh` in an unprivileged namespace and
  `tools/check-rpm-container.py` in rootless Fedora. They are not host installation
  or interactive GNOME Software verification. Production signing/repository
  enrollment and GUI click-through remain release tasks.
