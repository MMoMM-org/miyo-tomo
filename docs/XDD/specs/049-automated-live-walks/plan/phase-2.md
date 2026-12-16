---
title: "Phase 2: Python helper"
status: completed
version: "1.0"
phase: 2
---

# Phase 2: Python helper

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Interface Specifications/Internal API Changes]`: the `live_walk.py` subcommand table and the JSON contract
- `[ref: SDD/Runtime View/Primary Flow; steps 3, 4, 7, 8, 10]`
- `[ref: SDD/Implementation Examples; the approval tick]`
- `[ref: SDD/Risks and Technical Debt/Implementation Gotchas]`

**Key Decisions**:
- ADR-1: `scripts/lib/live_walk.py` is the only Python entry point. It prints one JSON object on stdout and exits 0 for any usable result, or 2 for wrong arguments or a guard refusal. stderr is never merged into stdout.
- The module docstring and `--help` carry the documentation. Per CLAUDE.md, the docs live in the script.
- Every temp path is resolved with `realpath`. Every folder a subcommand writes must sit under the run root or the golden folder. The test vault and `tomo-instance/` are read only.

**Dependencies**:
- T1.1 (grader evaluator) for T2.5's `grade`. T2.1 to T2.4 can start right away.
- T2.2 needs T2.1's golden format.
- T2.3 and T2.4 need T2.2's key file.

---

## Tasks

This phase delivers every subcommand of `live_walk.py`, each tested against fixtures and a fake Kado, with no Obsidian, no Docker and no model.

- [x] **T2.1 `snapshot`: slim, secret-free golden copy** `[activity: backend-api]`

  1. **Prime:** `[ref: SDD/Interface Specifications/Application Data Models; Golden manifest]`, `[ref: PRD/Feature 1]`, and `scripts/docs-shots/lib/hashi.mjs:25` (`HASHI_DATA`). Kado key shape: `apiKeys[].id` (`Kado/src/core/config-normalize.ts:60-70`).
  2. **Test:** use a fixture vault in `tests/fixtures/049-live-walks/vault/` with these contents:
     - five community plugins;
     - `.smart-env/`, `logs/`, a `.zip`, `.trash/` and `.spec-040-archive/`;
     - review documents and instruction sets in `100 Inbox`;
     - Kado and Hashi `data.json` files with fake secrets;
     - a `workspace.json`;
     - dailies ending 2026-09-12.

     Assert:
     - Only Kado, Hashi, Templater and Linter remain, and `community-plugins.json` lists only them.
     - The exclusions are gone, and so are the review documents and sets.
     - The Kado `apiKeys[].id` is a non-working placeholder, and the Hashi settings equal `HASHI_DATA` with no bridge token.
     - `workspace.json` is reset, and the dailies still end 2026-09-12.
     - The folders are 0700, and the source fixture's tree hash is unchanged.
     - The manifest is written.

     It refuses a destination inside the repo or one that already holds another tree.
  3. **Implement:** `snapshot --source --dest` in `scripts/lib/live_walk.py`. The exclusion list and the plugin allowlist are module constants.
  4. **Validate:** pytest and ruff.
  5. **Success:** F1-AC1 to F1-AC7 `[ref: PRD/Feature 1]`.

- [x] **T2.2 `prepare-vault`: run copy, minted key, port, seeds** `[activity: backend-api]`

  1. **Prime:** `[ref: SDD/Runtime View/Primary Flow; step 4.2]` `[ref: PRD/F2-AC1, F4-AC9]`
  2. **Test:**
     - The copy lands under the run root only.
     - The minted key has the form `kado_<uuid>`. It is written into `apiKeys[0].id` with ref, paths and ACL kept, and into `<root>/key` (0600). It never appears on stdout.
     - The port is never 23026, 23027 or 23030, and `server.host` stays `127.0.0.1`.
     - The `dailies` seed writes neutral notes (no prose) in the structure of the fixture's daily note, dated inside the period, before any Obsidian start.
     - The golden folder's tree hash is unchanged.
     - A destination outside the run root is refused (exit 2).
  3. **Implement:** `prepare-vault --golden --dest --port --seeds`.
  4. **Validate:** pytest and ruff.
  5. **Success:**
     - Isolated vault and own Kado port and key `[ref: PRD/F2-AC1]`.
     - Seeds on disk, never in the golden folder `[ref: PRD/F4-AC9]`.

- [x] **T2.3 `install`: isolated instance** `[activity: backend-api]`

  1. **Prime:** `scripts/install-tomo.sh` (flags `--non-interactive`, `--instance-location`, `--instance-name`, `--home-dir`, `--config-file`, `--vault`, `--kado-host`, `--kado-port`, `--profile`; lines 1346-1358 and 1393-1407), `scripts/CLAUDE.md:88-91`, `tests/ide_bridge/test_configure_ide_bridge.py:457-487` (the isolation pattern), and `tomo/scripts/lib/review_config.py` (`setup_present`, which needs `naming.calendar_patterns.<g>` and `review.<g>`). The key is never passed to the installer: an argument shows in the process list, so `install` writes the `Authorization` header into `.mcp.json` itself. `[ref: SDD/Runtime View/Primary Flow; steps 4.5, 4.6]`
  2. **Test:** run the real installer against temp paths with a temp `TOMO_REGISTRY_FILE`, as the existing install smoke test does. Assert:
     - The instance name is `live-walk-<runid>`, and the real `~/.tomo/instances.json` is byte-identical before and after. A name the owner's registry already holds is refused.
     - The installer gets `--kado-host` and `--kado-port` and no key; its environment is only `PATH`, `HOME`, `TMPDIR`, `LANG`, `LC_*` and `TOMO_REGISTRY_FILE`; in token mode its `HOME` is an empty scratch folder; it is killed as a process group after 300 s.
     - `.mcp.json` (0600) points at the run port with `Authorization: Bearer <minted key>`.
     - The review setup (`REVIEW_SETUP_KEYS`: `review`, `naming.calendar_patterns`, `concepts.calendar`, `concepts.inbox`, `templates.mapping`, `templates.base_path`, `trackers`) and the profile are copied from a fixture `vault-config.yaml`; each key path replaces the installer's value whole. The flag keeps the name `--review-block-from`.
     - In token mode, `home/.claude/.credentials.json` is absent and `home/.claude.json` holds only the onboarding flag. In fallback mode, credentials are kept only when their expiry exceeds `--max-duration-s`; otherwise the result is a refusal with a named reason.
     - On any failure after the installer starts, `.credentials.json` and `.claude.json` are removed from the home.
     - A port mismatch in `.mcp.json` is reported as a guard failure.
  3. **Implement:** `install --root --name --vault --port --key-file --review-block-from --login token|fallback --max-duration-s`.
  4. **Validate:** pytest (the install test may be marked slow, but it runs in the suite), ruff.
  5. **Success:**
     - Unique, unregistered instance with the review setup `[ref: PRD/F2-AC3]`.
     - No owner credentials in token mode `[ref: PRD/F3-AC2]`.
     - Fallback only when the login outlives the run `[ref: PRD/F3-AC3]`.
     - Foreign-Kado guard `[ref: PRD/F8-AC4]`.

- [x] **T2.4 `probe` and `vault-action`** `[activity: integration]`

  1. **Prime:**
     - `tomo/scripts/lib/kado_client.py`: `read_note`, `write_note` with `expected_modified`, and 429 retries.
     - `tomo/scripts/lib/review_doc_parse.py:16, 71-75, 134-136, 166, 292-317`.
     - `lib/review_kado_conflict.py`.

     `[ref: SDD/Implementation Examples; the approval tick]` `[ref: PRD/F4-AC6, F4-AC7, F2-AC2]`
  2. **Test:** use a fake Kado HTTP server in the style of the existing Kado test fakes.
     - `probe` reports ready only after the server answers. The test write in `100 Inbox` succeeds and is removed.
     - The owner ports count as refused on 401, and on a refused connection.
     - Ticking a fixture review document gives text that `review_doc_parse` reads as approved with at least one landing item. The fixture is rendered by `review_doc`.
     - A CONFLICT re-reads and retries, up to three times, then fails.
     - 429 is retried by the client.
     - A path outside `100 Inbox` is refused.
     - `replace` and `create` work in the inbox.
  3. **Implement:** `probe --port --key-file --owner-ports` and `vault-action --port --key-file --action`.
  4. **Validate:** pytest and ruff.
  5. **Success:**
     - The owner's Kados refuse the minted key `[ref: PRD/F2-AC2]`.
     - The tick yields an approved document with something to deliver `[ref: PRD/F4-AC6]`.
     - Conflicts are retried `[ref: PRD/F4-AC7]`.

- [x] **T2.5 `grade`, `validate-set`, `scan-secrets`, `hash-state`** `[activity: backend-api]`

  1. **Prime:** `scripts/lib/grader_eval.py` (T1.1), `tests/review_deliver_helpers.py:38-47, 184-188` (`schema_errors`), `tomo/schemas/instructions.schema.json` and `hashi-instructions.schema.json`. `[ref: SDD/Interface Specifications/Internal API Changes]` `[ref: PRD/F6, F7-AC4, F2-AC5]`
  2. **Test:**
     - `grade` gives the T1.1 results through the subcommand.
     - `validate-set` passes a fixture set produced by the review renderer, and fails a set with a broken field and a set whose `.md` is missing. It uses Hashi's vendored schema when `../Hashi` exists.
     - The vault graders (`exists`, `absent`, `matches`) read the end state.
     - `scan-secrets` finds a planted minted key, a `kado_<uuid>`, a Hashi bridge token shape and an OAuth token shape. It names the file and kind, never the value, and passes a clean folder.
     - `hash-state` is stable across two calls. It ignores the fixed exclusion list (`.smart-env`, `logs/`, `.obsidian/workspace*.json`, `tomo-home/.claude/{projects,todos,statsig,shell-snapshots}`) and detects a changed note.
     - Each check fails its test when removed (RED proof).
  3. **Implement:** the four subcommands.
  4. **Validate:** pytest and ruff.
  5. **Success:**
     - The set is valid against the schemas `[ref: PRD/F6-AC4]`.
     - Vault checks read the end state `[ref: PRD/F6-AC5]`.
     - A secret fails the run `[ref: PRD/F7-AC4]`.
     - The owner-state comparison works `[ref: PRD/F2-AC5]`.
     - The removal tests go red `[ref: PRD/F10-AC2]`.

- [x] **T2.6 Phase validation** `[activity: validate]`

  - Run `./venv/bin/python -m pytest tests/` (the Phase 2 tests are `tests/test_live_walk_{cli,snapshot,vault,install,kado,checks}.py`; `tests/test_live_walk.py`, the pytest wrapper for the Node tests, is a Phase 3 deliverable) and confirm that ruff is clean.
  - `live_walk.py --help` lists all nine subcommands.
  - No test touched the real registry, `tomo-instance/`, `tomo-home/` or the test vault: compare their checksums before and after the suite.
