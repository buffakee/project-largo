# Project Largo — parallel work and release coordination

## Purpose and ownership

The user has multiple Largo tasks running in parallel and will later request
tracking, integration and bundling for the next release. Every contributing agent
must follow this protocol. Work saved on disk survives a chat reaching its context
limit; chat memory alone is not a durable record of release contents.

On this development machine:

- Canonical application/integration checkout: `~/Work/Projects/project-largo-consolidated`.
- Historical preserved checkouts: `~/Work/Projects/project-largo` and
  `~/Work/Projects/project-largo-alpha`. Do not deploy or release from these by
  accident. Explicitly targeted work there needs a handoff for later integration.
- VM/demo/transfer tooling: `~/Work/Project Largo`; deliverables here may support
  release testing but are not the canonical application source.
- Installed user application: `~/.config/oma-theme` and shared `~/.config/noctalia`;
  source edits, installed changes and published packages are separate states.
- Private handoffs and release inventory: flat `~/System Reports` folder. Keep
  machine-specific records, profiles, credentials and private evidence out of Git.

On another machine, locate the equivalent canonical checkout and record its real
path. These paths describe ownership, not permission to change other tasks.

## Each contributing agent

1. Read applicable `AGENTS.md`, this protocol and relevant existing handoffs.
   Inspect `git status`, branch, HEAD and relevant diffs before editing. Record
   pre-existing changes; do not claim them as your own. Do not reset, stash,
   clean, overwrite or stage another workstream's changes to tidy the checkout.
2. Create a uniquely named handoff at task start and update it at meaningful
   checkpoints and before pausing/ending. Use
   `~/System Reports/Project Largo — handoff — <task-id>.md`, where `<task-id>`
   includes a date and distinctive task name; add a suffix if it already exists.
   Each agent owns its own file, avoiding competing edits to one shared ledger.
3. Record exact touched files and overlapping dependencies. If another active
   agent owns the same area, coordinate before overlapping writes. Separate
   branches/worktrees are useful when appropriate, but do not move or duplicate
   ongoing dirty work without understanding its ownership.
4. Keep scope bounded. Record work in another checkout, live-only changes, local
   patches and generated deliverables explicitly so the release coordinator can
   find them. Reference durable evidence paths rather than only temporary logs.
5. Preserve the user's commit/push/deployment/publication boundaries. Do not
   assume a task completion authorises any of these actions. Uncommitted work is
   valid handoff material; describe its location and status accurately.

### Handoff template

```markdown
# Project Largo — handoff — <task-id>
#project-largo #handoff

- Updated: <date/time and timezone>
- Workstream/task and owner/chat label: <description>
- Status: <in progress | paused | ready for integration | blocked | integrated | released>
- Checkout/worktree: <absolute path>
- Branch and base/starting HEAD: <branch; full commit ID>
- Pre-existing changes/other workstreams: <known ownership or unknown>
- Summary and intended release contribution: <what and why>
- Files changed by this task: <exact paths; identify shared-file overlap>
- Saved/commit/push status: <uncommitted; commit IDs; remote/branch if pushed>
- Dependencies/conflicts/integration order: <details or none known>
- Verification: <exact commands, results, evidence paths; untested items>
- Unfinished work and known issues: <details>
- Deployment: <source only | isolated test | installed; exact target>
- Artifacts: <paths, version/build identity, hashes if built; local/published>
- Next action and inclusion decision: <pending coordinator review, etc.>
```

Do not invent ownership or completed checks. Mark unknowns explicitly. An old
handoff is evidence to recheck, not proof of the current working tree.

## Future release coordinator

When the user requests tracking/bundling:

1. Discover all `Project Largo — handoff — *.md` files and relevant existing
   reports, then inspect actual checkout/branch/diff/commit/artifact state.
   Include work that predates this protocol; absence of a handoff does not mean
   a change can be discarded. Ask about unidentified active workstreams where
   needed; never infer completeness from this chat alone.
2. Maintain a dated private release inventory in `~/System Reports` with one
   entry per workstream: source location, contribution, dependencies, verification
   and explicit included/deferred/blocked decision with reason. Account for each
   contribution; do not silently omit unfinished work or promise it is included.
3. Reconcile overlapping edits in the canonical source, preserving unrelated
   work. Coordinate a stable candidate/checkpoint with active agents before final
   verification or builds. Do not mix subsequent parallel edits into an already
   verified candidate without reviewing and checking the changed scope.
4. Review the combined diff and run applicable tests, installer/recovery/native
   and RPM checks from `AGENTS.md`, `DEVELOPMENT.md` and `PUBLISHING.md`.
   Individual workstream passes do not establish combined-candidate correctness.
5. When explicitly authorised, commit the intended integrated source, build
   release artifacts from that exact reviewed candidate, and verify matching
   version, source identity and checksums. Check the actual build inputs: a
   HEAD-based source archive can omit uncommitted changes even when an RPM built
   from the working tree contains them. Follow `PUBLISHING.md` for current outputs.
6. Push/tag/upload only as requested. Verify published assets and update the
   inventory/handoffs with release tag/commit/URLs and final inclusion decisions.
   Report source integration, installation and downloadable release separately.

## Loading and rollback

Project `AGENTS.md` and this machine's shared OpenCode `AGENTS.md` point here.
Already-running chats should explicitly read this file immediately; automatic
instruction reload requires quitting/restarting OpenCode and a fresh conversation.
Other assistants must read the project guidance or be given this file explicitly.

This protocol organises future work; it does not itself release or deploy Largo.
To undo this setup, remove its pointers and newly added guidance files, preserving
later edits. Original instruction backups are under `~/Work` with names containing
`before-release-coordination-20261201` (shared context uses
`AGENTS.before-largo-release-coordination-20261201.md`).
