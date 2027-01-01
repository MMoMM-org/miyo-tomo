# scripts/ — User-invoked scripts only

## Nature of this directory

**Only user-invoked scripts live here** (shell, plus the one Python helper the eval runner calls and the docs-pictures tool in Node and Python). Runtime code, tests, and
install-time helpers were split out on 2026-04-22 after a test cascade
(`test-phase1.sh` → `install-tomo.sh` at default path → `rm -rf`) wiped
real installations. The new layout contains the blast radius: anything
that can `rm -rf` lives behind an explicit confirmation and never
targets a path anyone else writes to.

Contents:

- `install-tomo.sh` — creates / updates a Tomo instance.
- `update-tomo.sh` — syncs runtime changes from the source tree into an
  existing instance.
- `backup-tomo.sh` — tars the instance to `tomo-backups/`. `--instance <name>`
  targets a registered instance; default is the repo-root dev instance.
- `restore-tomo.sh` — restores an instance from a backup archive, with the
  same `--instance` selector. Refuses an archive of another instance.
- `cleanup-tomo.sh` — retires one instance via two SEPARATE operations:
  `registry-only` (drop it from `~/.tomo/instances.json`, print the
  on-disk paths for the user to delete themselves — never touches files)
  and `delete-disk` (also remove files; needs `--force` to skip the
  confirm). Interactive runs are asked `r/d/N`; non-interactive runs
  default to the SAFE registry-only action. `--instance <name>` targets a
  registered instance (may live outside the repo since spec 020); default
  targets the repo-root dev instance. A hardened guard refuses `/`,
  `$HOME`, the repo root, non-absolute, and shallow paths before any
  deletion. `--list` shows registered instances.
- `download-whisper-model.sh` — fetches a faster-whisper model dir.
- `run-evals.sh` — runs the `evals/` suite with `claude plugin eval`
  against the runtime prose and prints one verdict line (GREEN / RED /
  NOT GRADED). Costs money: run it only as `evals/README.md` says.
- `lib/eval_verdict.py` — reads the aggregate result of `run-evals.sh`
  and derives the verdict line and exit code; `--compare` diffs two
  results. Python, not shell.
- `lib/grader_eval.py` — the offline evaluator for `evals/` grader files
  (spec 043), shared with the live walks (spec 049): `grade_walk` adds
  `turn:` scoping and the subagent canary. Library, no CLI;
  `tests/grader_patterns.py` re-exports it.
- `docs-shots/` — retakes the documentation pictures in `docs/images/`
  from a throwaway demo vault in a separate Obsidian (spec 048):
  `node scripts/docs-shots/shoot.mjs [--only <name>[,<name>…]] [--keep]`.
  Node, not shell; macOS host only. Holds the command, its modules
  (`lib/*.mjs`), the picture registry `shots.json` and the demo input
  `demo/`. Its one network call is the Hashi release download for the
  Hashi preview picture. How to run it: `docs-shots/README.md`.
- `live-walk/` — automated live walks of Tomo workflows (spec 049):
  `node scripts/live-walk/walk.mjs run <walk> [--keep] [--hold] [--runs N]`,
  `snapshot [--source <folder>]` and `list`. Node, not shell; macOS host
  only, started by the owner in an unsandboxed host terminal (a real run
  costs model time). Holds the command, its modules (`lib/*.mjs`) and the
  walk files with their graders (`walks/`). Blast radius: a run works only
  in its own temp root (vault copy, Kado, Obsidian profile, instance,
  home, container) and in its own folder under `tomo-tmp/live-walks/`;
  it hashes the owner's registry, `tomo-instance/`, `tomo-home/` and the
  test vault before and after, and fails when one differs.
  Its own Kado never listens on 23026, 23027 or 23030; the only contact with the owner's Kado ports is one `tools/list` probe that must be refused.
  Its Python half is
  `lib/live_walk.py`. How to run it: `live-walk/README.md`.
- `lib/docs_demo.py` — renders the demo documents behind the docs
  pictures through Tomo's own renderers under a frozen clock (spec 048).
  No Kado, no instance, no network. `build --out <dir>` writes the
  throwaway demo vault (documents, rendered notes, CSS snippet,
  `.docs-demo.json`); it refuses any folder that is not under the system
  temp directory, or that exists and is not empty. `refresh` rewrites
  the checked-in documents in `tests/fixtures/048-docs-shots/expected/`.
- `lib/docs_demo_clock.py` — the frozen clock of `docs_demo.py`: the fixed
  run time and the patches that make every renderer read it (spec 048).
- `lib/docs_demo_kado.py` — read-only stand-in for Kado over the demo
  vault; `docs_demo.py` hands it to the Pass-2 renderer for the
  instruction set (spec 048).
- `lib/live_walk.py` — the one Python entry point of the automated live
  walks (spec 049, ADR-1), called by `live-walk/walk.mjs`:
  `live_walk.py <subcommand> [args]` always prints one JSON object on
  stdout: exit 0 for a result, 2 for wrong arguments, a refused guard, a
  file-system error or an internal error (`{"ok": false, "error": ...}`;
  an internal error's traceback goes to stderr). Each
  subcommand lives in a sibling module that exposes `register(subparsers)`
  (`live_walk_snapshot`, `_vault`, `_install`, `_kado`, `_user`, `_checks`);
  `live_walk_common.py` holds the output contract and the path guards;
  `live_walk_vault_graders.py` holds the vault graders `grade` runs.
  Blast radius: `snapshot` writes only a new or empty golden folder
  outside the repo (default `~/.tomo/live-walk/golden`) and its
  `<dest>.json` manifest; it only reads the test vault and refuses a
  destination inside the repo, overlapping the source, or not empty.
  `prepare-vault` only reads the golden folder and writes only a new
  `<run root>/vault` (with the walk's seeded notes, never over a file the
  golden folder holds) and `<run root>/key` (0600), where the run root is an
  existing `tomo-live-walk-*` folder directly under the real `$TMPDIR`;
  it refuses ports 23026, 23027 and 23030.
  `install` runs `install-tomo.sh` with every path pinned and writes only
  under the run root: a new `<run root>/home`, `<run root>/registry.json`
  (its own `TOMO_REGISTRY_FILE`) and `<run root>/instance-root/<name>`,
  plus a scratch HOME in `$TMPDIR` it removes again; it only reads the
  `--review-block-from` config (with `--setup`, the walk's own folder
  instead) and the owner's registry, and refuses a
  name that registry already holds.
  `user-edit` changes or adds one `.md` file in a run's own vault copy
  (`<run root>/vault`, links out of it refused), outside the inbox too.
  `prepare-vault --empty-inbox` empties `100 Inbox/` of that copy only.
  `probe` and `vault-action` write only below `100 Inbox/` of the run's
  Kado on `--port`; an owner port gets one MCP `tools/list` and nothing
  else.
  Tests use only `tests/fixtures/049-live-walks/` and temp folders.
- `lib/configure-voice.sh` — sourced by install/update for the voice
  wizard.
- `lib/begin-tomo.sh.template` — launcher template substituted by
  install-tomo.sh into `$REPO_ROOT/begin-tomo.sh`.

## What moved where

- **Runtime Python** (`cache-builder.py`, `shared-ctx-builder.py`,
  `voice-transcribe.py`, every `*-parser/render/reducer` etc.) →
  `tomo/scripts/` (source tree; `update-tomo.sh` copies into the
  instance at `$INSTANCE_PATH/scripts/`).
- **Runtime Python libs** (`kado_client.py`, `voice_render.py`,
  `voice_transcriber.py`, `obsidian_filename.py`) →
  `tomo/scripts/lib/`.
- **Runtime shell** (`tomo-statusline.sh`) → `tomo/scripts/`.
- **Integration & unit tests** (`test-phase*.sh`, `test-004-phase*.sh`,
  `test-005-phase*.sh`, `test-kado.py`, `test-splash.sh`,
  `vault-reset.sh`) → `tests/`.
- **Test fixtures** (`scripts/fixtures/`) → `tests/fixtures/`.

## Conventions

- Shell scripts must run on bash 3.2 (macOS default) — no `declare -A`.
- `$TOMO_SOURCE` = `$REPO_ROOT/tomo` — the template source dir.
- Template source: `tomo/dot_claude/` (visible name, renamed at install
  → `.claude/`).
- Instance destination paths keep `.claude/` (Claude Code runtime
  requires it).
- Any `rm -rf` must be guarded by (a) a user confirmation OR (b) a
  path check that refuses the repo root / outside-repo targets OR (c)
  strict scoping to a tmpdir. See `cleanup-tomo.sh` for the pattern.
- Integration tests that need an install MUST pass
  `--instance-location <TMPDIR> --instance-name <isolated>
  --home-dir <TMPDIR> --config-file <TMPDIR>/*.json` so the test
  never touches `$REPO_ROOT/tomo-instance`.
