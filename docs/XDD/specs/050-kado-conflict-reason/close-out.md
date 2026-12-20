---
title: "Close-out — 050 Kado conflicts recognised by their reason, and /review says what to do"
status: complete
---

# Close-out

## Standing rule for this document

Every acceptance criterion below traces to evidence that was **executed**, not to a task that mentions it:

- Every criterion traces to pytest node ids, all run in the one invocation of §1.
- Every test conflict is Kado's real JSON-RPC error body (Kado 1.5.0) fed through the client's real `_parse_rpc_response` (`tests/kado_conflict_payloads.py`, ADR-5). No test talks to a real Kado, and no test runs a model.
- What `/review` *tells the user* (F4-AC1 to F4-AC6) and what an agent *does* with `kado-write-patterns` (F3-AC3, F5-AC3) is model behaviour. The tests prove that the scripts emit the right `conflict` name and that the runtime prose holds the imperative for it (prose pins, each matched exactly once). They do not prove that a model follows the prose. No live walk was run for this spec (§4).
- For the five behaviours the plan names (parse order, `retries`, the state-promoter retry, exit 4, the `/review` `conflict` field) and for every criterion that was doubted, the evidence is a mutation sweep in a `git archive` copy (§3).

For each criterion the trace names the **mechanism** the evidence falsifies: the concrete change that would turn it red.

`requirements.md`, `solution.md` and the plan were not edited by this close-out. No production code was changed by it.

## Criteria count

The plan says **22**. The PRD (v1.1) has **22**: F1:5 F2:4 F3:3 F4:7 F5:3, counted as the `F<n>-AC<m>` id of each `- [ ]` line under Feature Requirements. No difference. (The spec README's Documents row still says "24 criteria" for requirements.md; that is the v1.0 count before ADR-4 moved F6 to Won't Have.)

**22/22 trace to executed tests that can fail.** By class:

- **12 trace to tests of code alone**: F1-AC1 to F1-AC5, F2-AC1 to F2-AC4, F3-AC1, F3-AC2, F4-AC7.
- **6 have a model part**: F4-AC1 to F4-AC6. The script part (the `conflict` name on every stopped output, the stored stage that still resumes) is tested; the sentence the user reads rests on the prose pins of `tests/test_050_t3_2_review_conflict_prose.py` alone. None was walked live.
- **2 are agent guidance**: F3-AC3, F5-AC3, on prose and AST pins of `kado-write-patterns/SKILL.md`. Neither had any test before this close-out (§3).
- **2 are user documentation**: F5-AC1, F5-AC2, on pins of README, `docs/installation.md` and `docs/troubleshooting.md`. Neither had any test before this close-out (§3).
- **0 OPEN.** 12 + 6 + 2 + 2 = 22.

## Quality gate (F1-AC1)

Run in full on the worktree, every hit read:

```bash
rg -n "unsaved changes|updated in the background|mismatch|already exists|expectedModified" tomo/scripts scripts/lib
```

59 hits. **None is used to classify a conflict.**

| Hits | Why it is not conflict classification |
|---|---|
| `tomo/scripts/lib/kado_conflict.py:16`, `:23` | the cause strings `modified-mismatch` in `CAUSES` and `_RETRYING`: Kado's `reason` value compared by set membership, the thing F1-AC1 asks for, never message text |
| `tomo/scripts/lib/review_kado_conflict.py:10`, `tomo/scripts/review-instructions.py:49`, `tomo/scripts/kado-write-file.py:45` | docstrings listing the cause names |
| `tomo/scripts/kado-write-file.py:25`, `:30`, `:41`, `:104`, `:143` | the `--no-overwrite` usage text, help string and the comment over `path_exists` (exit 3 by an existence probe, not by an error text); `:30` names the `expectedModified` guard in the docstring |
| `tomo/scripts/lib/kado_client.py:422`, `:452`, `:501` | `args["expectedModified"] = expected_modified`: the request argument Tomo sends |
| `scripts/lib/live_walk_kado.py:50`, `:51`, `:267`, `:273`, `:363` | docstrings and the `expectedModified` argument of `kado-delete` |
| `garden-audit-parser.py` (3), `garden-audit-suggest.py:115`, `render_md.py:483`, `suggestion-parser.py:1104` | digest or key comparisons of Tomo's own data |
| `inbox-triage.py` (3) | checksum drift (`checksum_mismatch`) |
| `target_structure.py` (3), `suggestions-reducer.py:1167`, `period.py` (3), `review_digest.py` (2), `review-session.py:319`, `read-shared-ctx.py:43`, `render_resolve.py:170` | validation problem names of Tomo's own parsers (`cell_count_mismatch`, `kind-mismatch`, `read-id-mismatch`, …) |
| `instructions-diff.py:10`, `:38`, `instructions_diff_garden.py:177`, `instructions_diff_report.py:277`, `instructions_diff_expected.py:265`, `instructions_diff_reconcile.py:79`, `garden-audit-render.py:687` | count mismatches of the instructions diff |
| `instruction-render.py:835`, `:1153`, `suggestions-reducer.py` (4), `render_withhold.py` (3), `duplicate_proposals.py:1`, `refusal_sentences.py:103`, `garden-audit-configure.py:19`, `scripts/lib/live_walk_vault.py:43` | Tomo's own user sentences and comments about a note that "already exists" (render refusals, MOC duplicates, seeds) |

The mutation `cause-reads-message` (§3) proves the reader would be caught if it started reading text.

## 1. The single invocation

The whole suite, without `tests/ide_bridge`, ran **once** on 2026-12-20, branch `feat/304-kado-conflict-reason` at `666d8e08` with `tests/test_050_close_out_gaps.py` and this document in the worktree (uncommitted at the time of the run; committed with this close-out):

```bash
PYTHONDONTWRITEBYTECODE=1 ./venv/bin/python -m pytest tests -q --ignore=tests/ide_bridge -p no:cacheprovider -rfEs
```

```
13605 passed, 17 skipped, 1 warning in 423.78s (0:07:03)
```

The 11 more than the earlier run below are the tests of `tests/test_050_close_out_gaps.py`. The one warning is the old `PytestReturnNotNoneWarning` of `tests/test-008-phase1.py`.

The 17 skips are 13 opt-in live-Kado tests of `tests/test_review_integration.py`, one each in `test_035_wire_schema_versioning.py`, `test_garden_audit_tomo_editor.py`, `test_note_eval_case.py` and `tests/voice/test_transcriber.py`; none is in a file the trace cites. An earlier run at `666d8e08` without the gap file: `13594 passed, 17 skipped, 1 warning in 436.32s (0:07:16)`.

Lint: `./venv/bin/ruff check tomo/scripts scripts tests`: `All checks passed!`

## 2. Trace

One row per PRD criterion, in PRD order. A node id is written without `tests/` and `.py`; `gaps::` is `test_050_close_out_gaps`, `prose::` is `test_050_t3_2_review_conflict_prose`, `names::` is `test_050_t3_1_review_conflict_names`. A parametrised test is cited once for all its cases.

| Criterion | Evidence | Falsifies |
|---|---|---|
| F1-AC1 | the quality gate above<br>`test_kado_conflict::test_reason_wins_over_a_contradicting_message`<br>`test_kado_conflict::test_editor_unsaved_message_without_reason_is_unknown_and_retries`<br>`names::test_conflict_name_never_reads_the_message`<br>`names::test_the_removed_readers_are_gone`<br>`test_kado_client_frontmatter::test_kado_client_has_one_conflict_class`<br>`test_strip_tomo_frontmatter::test_script_no_longer_names_the_removed_class`<br>`test_strip_tomo_frontmatter::test_non_retrying_cause_is_an_error_naming_it` | a cause taken from the message (`cause-reads-message`: 6 red); the removed `KadoConcurrencyError` or `conflict_reason` back; the strip script retrying every cause (`strip-retries-every-cause`: 3 red) |
| F1-AC2 | `test_kado_conflict::test_cause_of_missing_or_unrecognised_is_unknown`<br>`test_kado_conflict::test_cause_of_non_string_reason_is_unknown`<br>`test_kado_conflict::test_unknown_conflict_retries_end_to_end`<br>`test_kado_client_conflict::test_missing_or_non_string_reason_gives_conflict_without_reason`<br>`names::test_an_unknown_cause_is_changed_since_read`<br>`test_state_promoter::TestFlipState::test_retried_conflict_finds_target_state_no_second_write` (reason `None` among its cases)<br>`test_live_walk_kado::test_a_write_conflict_a_read_can_resolve_is_retried_at_most_three_times` (an unknown reason among its cases) | an unknown or missing reason passed through as a cause (`cause-passes-any`: 6 red) or not retried (`retries-no-unknown`: 17 red) |
| F1-AC3 | `test_kado_client_conflict::test_non_conflict_is_a_tool_error_with_parsed_code` (a VALIDATION_ERROR saying "mismatch", an IO_ERROR saying "CONFLICT", non-JSON text, code 409)<br>`names::test_a_tool_error_saying_conflict_is_no_conflict`<br>`names::test_conflict_of_is_empty_for_any_other_failure`<br>`test_kado_write_file::test_validation_error_mentioning_mismatch_exits_1`<br>`test_strip_tomo_frontmatter::test_non_conflict_tool_error_is_not_retried` | a conflict recognised from text (`parse-text-conflict`: 4 red) |
| F1-AC4 | `test_kado_client_conflict::test_each_reason_gives_a_conflict_with_that_reason`<br>`test_kado_client_conflict::test_every_write_method_raises_the_typed_conflict` (note, frontmatter, file; JSON and SSE framing)<br>`test_kado_client_conflict::test_conflict_whose_message_says_not_found_is_still_a_conflict`<br>`test_kado_client_conflict::test_str_keeps_the_tool_returned_an_error_form`<br>`test_kado_client_conflict::test_not_found_tool_error_is_unchanged`<br>`test_kado_client_frontmatter::test_write_frontmatter_lets_tool_errors_through_untouched` | the not-found text check before the code check (`parse-order`: 1 red); no `KadoConflictError` at all (`parse-no-conflict`: 191 red, 2 collection errors) |
| F1-AC5 | `names::test_no_field_carries_kados_message`<br>`names::test_error_of_takes_the_code_from_the_attribute_only`<br>`test_review_deliver_report::test_no_kado_message_reaches_the_output_whatever_it_says`<br>`test_kado_write_file::test_conflict_exits_4_and_names_the_cause`<br>`test_live_walk_kado::test_a_write_conflict_a_read_cannot_resolve_stops_at_once`<br>`test_state_promoter::TestCLIFlipConflict::test_non_retried_conflict_exits_1_naming_cause` | Kado's message in a `/review` error field (`review-error-carries-message`: 54 red) or in the write script's line (`exit4-prints-message`: 5 red) |
| F2-AC1 | `test_state_promoter::TestFlipState::test_retried_conflict_finds_target_state_no_second_write`<br>`test_state_promoter::TestFlipState::test_retried_conflict_flips_once_more_with_new_modified`<br>`test_state_promoter::TestFlipState::test_conflict_refused_again_raises_persistent`<br>`test_state_promoter::TestFlipState::test_persistent_reason_is_second_refusals_cause`<br>`test_state_promoter::TestCLIFlipConflict::test_retried_conflict_already_flipped_exits_0`<br>`test_state_promoter::TestCLIFlipConflict::test_retried_conflict_refused_again_exits_2_persistent`<br>`test_state_promoter::TestCLIFlipConflict::test_second_refusal_of_other_cause_exits_2_naming_it` | no retry (`promoter-no-retry`: 12 red); a second refusal raised raw, exit 1 (`promoter-no-persistent`: 5 red); no no-op when the state is already the target (`promoter-no-noop`: 6 red) |
| F2-AC2 | `test_state_promoter::TestFlipState::test_non_retried_conflict_is_raised_without_retry`<br>`test_state_promoter::TestCLIFlipConflict::test_non_retried_conflict_exits_1_naming_cause` | the flip retrying every cause (`promoter-retries-every-cause`: 6 red; `retries-all`: 21 red) |
| F2-AC3 | `test_live_walk_kado::test_a_write_conflict_a_read_can_resolve_is_retried_at_most_three_times`<br>`…::test_a_write_conflict_a_read_can_resolve_succeeds_on_the_retry`<br>`…::test_a_delete_conflict_a_read_can_resolve_is_retried_at_most_three_times`<br>`…::test_a_conflict_is_re_read_and_the_tick_re_applied`<br>`…::test_a_conflict_on_every_attempt_fails_after_three`<br>`…::test_replace_re_reads_on_a_conflict`<br>`…::test_a_probe_delete_that_always_conflicts_fails_after_three_attempts` | no retry at all (`retries-none`: 41 red); four attempts instead of three (`walk-three-to-four`: 12 red) |
| F2-AC4 | `test_live_walk_kado::test_a_write_conflict_a_read_cannot_resolve_stops_at_once`<br>`…::test_a_delete_conflict_a_read_cannot_resolve_stops_at_once` | the harness retrying every conflict (`walk-retries-every-conflict`: 9 red); a retry counted on a stop (`walk-counts-retry-on-stop`: 6 red); the cause missing from the reported error (`walk-no-cause-in-error`: 22 red) |
| F3-AC1 | `test_kado_write_file::test_conflict_exits_4_and_names_the_cause` (all five reasons and a missing one) | exit 1 on a conflict (`exit4-to-1`: 6 red); the cause left out of the line (`exit4-no-cause`: 6 red) |
| F3-AC2 | `test_kado_write_file::test_validation_error_mentioning_mismatch_exits_1`<br>`…::test_non_conflict_write_error_exits_1`<br>`…::test_read_error_during_fetch_exits_1`<br>`…::test_no_overwrite_existing_no_write_no_fetch`<br>`…::test_no_overwrite_wins_over_expected_modified`<br>`test_kado_write_file_no_overwrite` (whole file) | a non-conflict error that leaves exit 1, or an `EXISTS:` collision that leaves exit 3 |
| F3-AC3 | `gaps::test_the_write_skill_lists_every_exit_code_of_the_script`<br>`gaps::test_the_write_skill_says_what_to_do_on_exit_4_for_every_cause` | the skill's `4` line or its exit-4 branch per cause deleted; a code of the script's docstring missing from the skill. Closed by this close-out (§3) |
| F4-AC1 | script: `test_review_doc_parse::test_a_write_refused_by_a_conflict_names_it`, `…::test_a_replace_confirm_refused_by_a_conflict_names_it`, `test_review_doc_discard::test_discard_stops_on_a_kado_conflict_and_keeps_the_stage`, `test_review_deliver_report::test_doc_changed_names_why_kado_refused_the_mark`, `…::test_a_fresh_set_step_refused_by_a_conflict_names_it`, `test_review_deliver_rerun::test_an_overwrite_refused_by_a_conflict_names_it`, `test_review_deliver::test_drop_refused_by_a_conflict_names_it`, `names::test_conflict_of_names_the_conflict`<br>prose: `prose::test_pin` (rows `conflicts-lead`, `sentence-*`, `deliver-*`, `drop-*`, `discard-*`, `write-stopped`), `prose::test_one_sentence_per_conflict_name_of_the_script` | no `conflict` field (`review-conflict-field-empty`: 42 red); a deliver stop without its name (`deliver-stop-unnamed`, `deliver-conflict-key-dropped`: 41 red each); a step whose stop line is deleted from the skill. Whether the model says the sentence: not proven (§4) |
| F4-AC2 | `names::test_conflict_name_maps_every_cause`<br>`prose::test_pin[sentence-open-unsaved]`, `[deliver-open-unsaved]`, `[drop-open-unsaved]`<br>`prose::test_the_open_unsaved_sentence_names_no_next_action` | `editor-unsaved` named `changed-since-read` (`review-unsaved-as-changed`: 20 red); the two-second wait cut from the sentence (`prose-no-auto-save-wait`: 1 red) |
| F4-AC3 | `names::test_conflict_name_maps_every_cause`<br>`prose::test_pin[sentence-name-taken]`, `[deliver-name-taken]`, `[drop-no-rerun]`, `[discard-no-retry]`<br>`prose::test_retry_is_never_offered_for_name_taken_or_guard_missing`<br>`test_046_t6_3_resume_stored_payloads::test_a_first_deliver_refused_name_taken_at_the_set_json_leaves_no_payloads` | `already-exists` named `changed-since-read` (`review-taken-as-changed`: 17 red); Retry offered for `name-taken` (`prose-retry-for-name-taken`: 2 red) |
| F4-AC4 | `names::test_conflict_name_maps_every_cause`, `names::test_an_unknown_cause_is_changed_since_read`<br>`prose::test_pin[sentence-changed-since-read]`, `[deliver-changed-since-read]`, `[deliver-answers]`, `[drop-rerun]` | `heading-moved` or an unknown cause given another name; the "reads it again first" sentence or the Retry line deleted |
| F4-AC5 | `names::test_conflict_name_maps_every_cause`<br>`prose::test_pin[sentence-guard-missing]`, `[deliver-guard-missing]`<br>`prose::test_retry_is_never_offered_for_name_taken_or_guard_missing` | `modified-required` named `changed-since-read` (`review-guard-as-changed`: 17 red); "please report it" cut (`prose-guard-not-reported`: 1 red) |
| F4-AC6 | `test_review_deliver_report::test_a_stage_stopped_before_spec_050_resumes_and_completes` (stored `reason` `None`, `open-unsaved`, `changed-since-read`, `unknown`)<br>`prose::test_pin[sentence-changed-since-read]` ("or a name not listed here") | a stored stage of an older Tomo that no longer resumes; the legacy `unknown` left without a sentence (`prose-legacy-unknown-unlisted`: 1 red) |
| F4-AC7 | `test_review_deliver_report::test_a_stop_that_is_no_conflict_is_unchanged`<br>`test_review_deliver_rerun::test_an_overwrite_that_fails_without_a_conflict_is_unchanged`<br>`test_review_doc_parse::test_a_stopped_write_reports_only_the_closed_uppercase_code`<br>`test_review_deliver::test_drop_kado_failure_is_stopped_and_keeps_the_stage`<br>`names::test_conflict_of_is_empty_for_any_other_failure`<br>and every unchanged `/review` test of the invocation | a `conflict` key on an output that was not refused by a conflict (`review-conflict-on-non-conflict`: 13 red) |
| F5-AC1 | `gaps::test_the_requirements_state_kado_1_5_0_and_the_reason` (README, installation) | the `v1.5.0+` minimum or its reason removed. Closed by this close-out (§3) |
| F5-AC2 | `gaps::test_troubleshooting_has_one_row_per_cause_each_with_an_action`<br>`gaps::test_the_unsaved_row_names_the_two_second_auto_save_wait`<br>`gaps::test_the_blocked_writes_section_quotes_no_kado_message`<br>`gaps::test_the_review_and_compatibility_pages_link_the_section` | a cause row deleted; the two-second wait cut; Kado's message quoted. Closed by this close-out (§3) |
| F5-AC3 | `gaps::test_the_conflict_example_uses_the_conflict_class_and_the_cause_reader`<br>`gaps::test_the_conflict_example_never_reads_the_exception_text` | the example importing `KadoConcurrencyError` again, or using the caught exception other than as `cause_of(exc)` or `type(exc)`. Closed by this close-out (§3) |

## 3. Gaps the trace found

### The sweep

Every mutation was applied in a `git archive HEAD` copy of `666d8e08` under `$TMPDIR/sweep050`, never in the worktree, one at a time, each by an exact string replacement matched exactly once and restored after its run. Each run was the 21 `test_*.py` files the branch touched plus `test_review_deliver_resume.py` and `test_kado_write_file_no_overwrite.py` (23 files, 1328 tests, green in the copy before), with `PYTHONDONTWRITEBYTECODE=1 -p no:cacheprovider`. The restored copy was green after the sweep.

**The five behaviours of the plan:**

| Behaviour | Mutation | Red |
|---|---|---|
| parse order | in `_parse_rpc_response` the "not found" text check moved before the `CONFLICT` code check (`parse-order`) | 1: `test_kado_client_conflict::test_conflict_whose_message_says_not_found_is_still_a_conflict` |
| parse order | `if code == "CONFLICT":` → `if False:` (`parse-no-conflict`) | 191 failed, 2 collection errors (`test_review_deliver`, `test_review_doc_parse` build a conflict at import) |
| `retries` | every cause retries (`retries-all`) | 21: `test_kado_conflict` 3, `test_live_walk_kado` 9, `test_state_promoter` 6, `test_strip_tomo_frontmatter` 3 |
| `retries` | no cause retries (`retries-none`) | 41: `test_kado_conflict` 5, `test_live_walk_kado` 20, `test_state_promoter` 12, `test_strip_tomo_frontmatter` 4 |
| `retries` | `unknown` dropped from the retried set (`retries-no-unknown`) | 17 (`test_kado_conflict::test_editor_unsaved_message_without_reason_is_unknown_and_retries` among them) |
| state-promoter retry | `flip_state` re-raises instead of `_retry_after_conflict` (`promoter-no-retry`) | 12 `test_state_promoter` |
| state-promoter retry | the second refusal raised raw, not `PersistentConflictError` (`promoter-no-persistent`) | 5 `test_state_promoter` (exit 2 tests) |
| state-promoter retry | no no-op when the re-read state is the target (`promoter-no-noop`) | 6 `test_state_promoter` |
| state-promoter retry | every cause retried (`promoter-retries-every-cause`) | 6 `test_state_promoter` |
| exit 4 | `return 4` → `return 1` (`exit4-to-1`) | 6: `test_kado_write_file::test_conflict_exits_4_and_names_the_cause` |
| exit 4 | the cause left out of the error line (`exit4-no-cause`) | 6: the same test |
| `/review` `conflict` field | `conflict_of` returns `{}` (`review-conflict-field-empty`) | 42: `names` 5, `test_review_deliver` 15, `test_review_doc_discard` 8, `test_review_doc_parse` 14 |
| `/review` `conflict` field | `_named` leaves the stop unnamed (`deliver-stop-unnamed`) | 41: `test_review_deliver_report` 22, `test_review_deliver_rerun` 14, `test_review_deliver` 3, `test_046_t6_3_resume_stored_payloads` 2 |
| `/review` `conflict` field | `stopped["conflict"]` not set (`deliver-conflict-key-dropped`) | 41: the same tests |

**Doubted criteria:**

| Criterion | Mutation | Red |
|---|---|---|
| F1-AC1 | `cause_of` returns `editor-unsaved` when the message says "unsaved" (`cause-reads-message`) | 6: `test_kado_conflict` 2, `names::test_conflict_name_never_reads_the_message` 4 |
| F1-AC1 | the strip script retries every cause (`strip-retries-every-cause`) | 3 |
| F1-AC2 | `cause_of` passes any string through (`cause-passes-any`) | 6 |
| F1-AC3 | any tool error whose text holds "CONFLICT" becomes a conflict (`parse-text-conflict`) | 4: `test_kado_client_conflict::test_non_conflict_is_a_tool_error_with_parsed_code` |
| F1-AC5 | `error_of` adds `detail: str(exc)` (`review-error-carries-message`) | 54 |
| F1-AC5 | the write script prints `{exc}` on a conflict (`exit4-prints-message`) | 5 |
| F2-AC3 | `CONFLICT_ATTEMPTS` 3 → 4 (`walk-three-to-four`) | 12 `test_live_walk_kado` |
| F2-AC4 | the harness retries every conflict (`walk-retries-every-conflict`) | 9 |
| F2-AC4 | `conflict_retries` counted on a stop (`walk-counts-retry-on-stop`) | 6 |
| F2-AC4 | no `cause` in the reported error (`walk-no-cause-in-error`) | 22 |
| F4-AC2 | `editor-unsaved` → `changed-since-read` (`review-unsaved-as-changed`) | 20 |
| F4-AC2 | the two-second wait cut from the pass2 sentence (`prose-no-auto-save-wait`) | 1: `prose::test_pin[sentence-open-unsaved]` |
| F4-AC3 | `already-exists` → `changed-since-read` (`review-taken-as-changed`) | 17 |
| F4-AC3 | `1 Retry · 2 Drop · 3 Abort` after `name-taken` in deliver (`prose-retry-for-name-taken`) | 2 |
| F4-AC5 | `modified-required` → `changed-since-read` (`review-guard-as-changed`) | 17 |
| F4-AC5 | "this is a Tomo problem, please report it" cut (`prose-guard-not-reported`) | 1 |
| F4-AC6 | ", or a name not listed here" cut from the changed-since-read sentence (`prose-legacy-unknown-unlisted`) | 1 |
| F4-AC7 | `conflict_of` gives `{"conflict": None}` on any other error (`review-conflict-on-non-conflict`) | 13 |
| F3-AC3, F5-AC1, F5-AC2, F5-AC3 | eight mutations, below | **0 each: the gaps below** |

### The gaps

Four criteria had no test that read what they require: no test opened `kado-write-patterns/SKILL.md`, and no test pinned the Kado minimum or the Blocked Writes table. Each mutation below left the 1328 tests green. `tests/test_050_close_out_gaps.py` closes them; each test went red in the copy under its mutation (`1 failed` each), and the file passes on the real tree and on the restored copy.

| Criterion | The mutation, in the copy | Before | Red after |
|---|---|---|---|
| F3-AC3 | the `` `4` — Kado conflict `` line deleted from the skill's Exit Codes | 0 | `gaps::test_the_write_skill_lists_every_exit_code_of_the_script` |
| F3-AC3 | "On exit 4 → read `<cause>` from the stderr line:" → "On exit 4:" | 0 | `gaps::test_the_write_skill_says_what_to_do_on_exit_4_for_every_cause` |
| F5-AC3 | the example's cause read from `"unsaved" in str(exc)` | 0 | `gaps::test_the_conflict_example_never_reads_the_exception_text` |
| F5-AC3 | the example imports `KadoConcurrencyError` | 0 | `gaps::test_the_conflict_example_uses_the_conflict_class_and_the_cause_reader` |
| F5-AC1 | README: `v1.5.0+` removed | 0 | `gaps::test_the_requirements_state_kado_1_5_0_and_the_reason[readme]` |
| F5-AC1 | README: the "From 1.5.0 Kado says why it refused a write" reason removed | 0 | the same test |
| F5-AC2 | the two-second wait cut from the unsaved row | 0 | `gaps::test_the_unsaved_row_names_the_two_second_auto_save_wait` |
| F5-AC2 | the Heading moved row deleted | 0 | `gaps::test_troubleshooting_has_one_row_per_cause_each_with_an_action` |

`./venv/bin/ruff check tests/test_050_close_out_gaps.py`: all checks passed.

## 4. Live evidence

**Live check: not run (owner-started, optional).** The plan's check (after `update-tomo.sh --instance tomo-instance`, `/review` Pass 2 against a review document held open with unsaved edits, confirm the `open-unsaved` sentence) needs the owner; this close-out did not start it.

Never exercised live, resting on the tests and Kado's documented payload alone:

- **Kado 1.5.0 really sending each reason.** The payloads of `tests/kado_conflict_payloads.py` are copied from Kado's source (`response-mapper.ts`, `concurrency-guard.ts`, `note-adapter.ts`), not recorded from a running Kado. `heading-moved` and `modified-required` are not provoked by any Tomo flow in practice.
- **The `/review` prose followed by a model** (F4-AC1 to F4-AC6): which sentence the model says, and that it offers only the listed choices. No live walk and no eval case covers a conflict stop. `periodic-review` is not behind the eval gate.
- **An agent following `kado-write-patterns`** on exit 4 (F3-AC3, F5-AC3).
- **The state-flip retry against a real stale read** (F2-AC1): no `/inbox` Pass 2 run met a conflict.
- **The live-walk harness stopping on `editor-unsaved`** (F2-AC4, the PRD's "0 re-reads" KPI): no walk met an open note.

## 5. KPIs

| KPI (PRD Success Metrics) | Result |
|---|---|
| Adoption: 0 places in `tomo/scripts` and `scripts/lib` read Kado's message text to classify a conflict | **Met.** The quality gate above: 59 hits, none a classification |
| Quality: the state-flip retry and the write script's exit 4 each proven by a test on Kado's real payload that fails when the behaviour is removed | **Met.** `promoter-no-retry` 12 red, `exit4-to-1` 6 red; both suites build their conflicts through `kado_conflict_payloads.conflict_error` |
| Quality: a live walk that meets an unsaved note makes 0 re-reads after the refusal | **Met on the fakes, not live.** `test_a_write_conflict_a_read_cannot_resolve_stops_at_once` asserts one write and `conflict_retries` 0; no live walk met an open note |
| Business impact: fewer stalled `/review` runs | Not measured; no telemetry |

## 6. Open items

None blocks the spec. Recorded, not fixed here:

- **The spec README's Documents row says 24 criteria** for requirements.md; the PRD v1.1 has 22.
- **`parse-no-conflict` stops two test modules at collection.** `test_review_deliver.py` and `test_review_doc_parse.py` build a `KadoConflictError` at import, so a broken parser fails them as collection errors rather than as named tests. The run is still red.
- **The F5-AC2 gap tests pin the row labels of the troubleshooting table.** Rewording a cause label there needs the `CAUSE_ROWS` set of `test_050_close_out_gaps.py` changed with it.
- **Not walked live**: everything in §4.
