---
title: "Close-out — 049 Automated live walks"
status: complete
---

# Close-out

## Standing rule for this document

Every acceptance criterion below traces to evidence that was **executed**, not to a task that mentions it:

- Criteria about the Python helper (`scripts/lib/live_walk*.py`), the shared grader evaluator, the walk file and the documentation trace to pytest node ids, all run in the one invocation of §1.
- Criteria about the Node orchestrator (`scripts/live-walk/walk.mjs`, `lib/*.mjs`) trace to its tests in `tests/live_walk/*.test.mjs`, written below as `file › title`. They run inside that same invocation as the one pytest id `tests/test_live_walk.py::test_live_walk_node_tests`; a failing Node test fails it (`TestWrapper::test_it_fails_with_nodes_output_on_a_failing_folder`).
- Every test drives **fakes**: no test starts Docker, `op`, Claude or Obsidian (F8-AC2 refuses it). They prove what the harness sends and decides, never what the model, Kado or the container do with it. That part is **live evidence**: the owner-run T4.3 series and the runs before it (§4).
- For the guards of Feature 8 and the secret check of F7-AC4 (the subject of F10-AC2) the evidence is a mutation sweep: each guard was removed in a `git archive` copy and the named tests went red (§3). For the other criteria the trace cites the tests by name; their bodies were read where a criterion was doubted (F1-AC5, F1-AC6, F2-AC3, F3-AC2, F11-AC1, the walk test's passing run), and every test went through the spec and code reviews of its task.

For each criterion the trace names the **mechanism** the evidence falsifies: the concrete change that would turn it red.

`requirements.md` and `solution.md` were not edited by this close-out. No production code was changed by it.

## Criteria count

The plan says **55**. The PRD (v1.0) has **55**: F1:7 F2:7 F3:4 F4:9 F5:6 F6:5 F7:5 F8:4 F9:3 F10:2 F11:2 F12:1, counted as the first `F<n>-AC<m>` id of each `- [ ]` line under Feature Requirements. No difference.

**55/55 trace to executed tests that can fail.** By class:

- **34 trace to tests alone**: F1-AC1 to F1-AC6, F3-AC3, F3-AC4, F4-AC1 to F4-AC4, F4-AC6, F4-AC8, F4-AC9, F5-AC1, F5-AC2, F5-AC4, F5-AC5, F6-AC1 to F6-AC5, F7-AC4, F7-AC5, F8-AC1 to F8-AC4, F10-AC2, F11-AC1, F11-AC2, F12-AC1. Of these, F3-AC3 (fallback login), F5-AC1, F5-AC2, F5-AC4, F5-AC5, F7-AC4's secret hit, F11-AC1 and F11-AC2 (`--keep`) were never met live and rest on the fakes alone; F12-AC1's three runs were walked, but its summary line was not recorded, and F7-AC5's exit codes were not recorded for the live runs (§4).
- **20 have a live part beside their tests**, with live evidence for it (§4): F1-AC7, F2-AC1 to F2-AC7, F3-AC1, F3-AC2, F4-AC5, F4-AC7, F5-AC3, F5-AC6, F7-AC1, F7-AC2, F7-AC3, F9-AC1, F9-AC2, F9-AC3. For three of them the live evidence is partial: F1-AC7 (the golden folder was not hashed around the runs), F2-AC7 (the live instance was not measured; only the walk's own container and folders were checked) and F4-AC7 (the tick succeeded; whether it met a conflict or a 429 is not recorded).
- **1 is the suite itself**: F10-AC1.
- **0 live-only, 0 OPEN.** 34 + 20 + 1 = 55.

One criterion part had no test that could fail; it is now closed by a RED-proven test (§3).

## 1. The single invocation

The trace cites node ids of eleven files. All eleven ran **whole, together in one `pytest` invocation** on 2026-12-16, branch `feature/289-automated-live-walks` at `3710c3e0` with `tests/test_049_close_out_gaps.py` added (uncommitted at the time of the run; committed with this close-out):

```
590 passed in 37.98s
```

**255 node ids** collect **590 items**; the difference is parametrisation. Nothing was skipped (`-rs` printed no line): `node` was on the path (v22.24.0).

```bash
PYTHONDONTWRITEBYTECODE=1 ./venv/bin/python -m pytest -q -p no:cacheprovider -rs \
  tests/test_049_grader_eval.py tests/test_049_live_walk_docs.py \
  tests/test_049_walk_review_weekly_cold.py tests/test_049_close_out_gaps.py \
  tests/test_live_walk.py tests/test_live_walk_checks.py tests/test_live_walk_cli.py \
  tests/test_live_walk_install.py tests/test_live_walk_kado.py \
  tests/test_live_walk_snapshot.py tests/test_live_walk_vault.py
```

`tests/test_live_walk.py::test_live_walk_node_tests` ran the orchestrator tests inside that invocation. Run on their own, with the docs-shots harness tests whose removal guard the walk shares:

```bash
node --test tests/live_walk/*.test.mjs tests/docs_shots/*.test.mjs
```

```
# tests 626
# suites 78
# pass 626
# fail 0
```

The live-walk files alone: `# tests 403`, `# pass 403`, `# fail 0`. Eleven test files: `container`, `definition`, `deps`, `dialogue`, `environment`, `login`, `python`, `report`, `run-paths`, `session-guard`, `walk`; plus `fakes.mjs`, `walk_probe.mjs` and `run_paths.py` as helpers.

## 2. Trace

One row per PRD criterion, in PRD order. A pytest id is written without `tests/` and `.py`; `gaps::` is `test_049_close_out_gaps`. `file › title` is a Node test in `tests/live_walk/<file>.test.mjs`, run through `test_live_walk::test_live_walk_node_tests`. Live parts are in §4.

| Criterion | Evidence | Falsifies |
|---|---|---|
| F1-AC1 | `test_live_walk_snapshot::test_only_the_four_allowed_plugins_remain`<br>`test_live_walk_snapshot::test_the_plugin_allowlist_is_a_module_constant`<br>`test_live_walk_snapshot::test_notes_and_vault_settings_are_copied_byte_for_byte`<br>`test_live_walk_snapshot::test_only_known_plugin_files_are_copied`<br>`test_live_walk_snapshot::test_refuses_a_source_without_kado_or_hashi` | a fifth community plugin in the golden copy, or one of Kado, Hashi, Templater, Linter missing; a note or vault setting that differs from the source |
| F1-AC2 | `test_live_walk_snapshot::test_excluded_items_are_not_copied`<br>`test_live_walk_snapshot::test_no_zip_file_anywhere`<br>`test_live_walk_snapshot::test_kados_configured_audit_log_folder_and_the_default_are_left_out`<br>`test_live_walk_snapshot::test_a_vault_root_git_folder_is_left_out` | an embedding cache, audit log, archive, trash or zip file copied |
| F1-AC3 | `test_live_walk_snapshot::test_review_documents_and_instruction_sets_are_dropped`<br>`test_live_walk_snapshot::test_other_inbox_notes_stay` | a review document or instruction set left in the inbox; the drop widened to other inbox notes |
| F1-AC4 | `test_live_walk_snapshot::test_every_kado_key_is_the_placeholder_and_the_rest_is_kept`<br>`test_live_walk_snapshot::test_the_placeholder_is_not_a_kado_key_shape`<br>`test_live_walk_snapshot::test_hashi_settings_equal_hashi_data`<br>`test_live_walk_snapshot::test_hashi_data_is_the_docs_shots_constant`<br>`test_live_walk_snapshot::test_no_fake_secret_of_the_source_is_anywhere_in_the_golden_folder`<br>`test_live_walk_snapshot::test_a_secret_left_anywhere_in_the_copy_is_refused_and_rolled_back` | a working Kado key or the Hashi bridge token left in the copy; Hashi settings with the bridge on or an instance chosen |
| F1-AC5 | `test_live_walk_snapshot::test_the_dailies_still_end_on_2026_09_12` | a daily after 2026-09-12 in the copy, or a daily of the source missing |
| F1-AC6 | `test_live_walk_snapshot::test_folders_are_0700_and_files_0600`<br>`test_live_walk_snapshot::test_the_missing_parent_is_created_0700`<br>`test_live_walk_snapshot::test_refuses_a_destination_inside_the_repo`<br>`test_live_walk_snapshot::test_refuses_a_destination_that_reaches_the_repo_through_a_symlink` | a folder or file readable by others; a golden copy inside the repo, also through a link |
| F1-AC7 | `test_live_walk_vault::test_golden_folder_tree_hash_is_unchanged`<br>`test_live_walk_vault::test_copy_lands_under_the_run_root_only`<br>`test_live_walk_vault::test_dailies_seed_writes_neutral_notes_in_the_daily_structure`<br>`environment › passes prepare-vault the golden folder, the run's vault, port and seeds, and install every pinned path`<br>Live: §4 | a write into the golden folder while a run's vault is prepared or seeded. The live runs did not hash the golden folder itself (§4) |
| F2-AC1 | `test_live_walk_vault::test_copy_lands_under_the_run_root_only`<br>`test_live_walk_vault::test_port_is_set_and_host_stays_local`<br>`test_live_walk_vault::test_host_is_forced_local_when_the_golden_says_otherwise`<br>`test_live_walk_vault::test_reserved_or_out_of_range_port_is_refused`<br>`environment › skips the owner ports and privileged ports freePort answers`<br>`environment › is root → prepare-vault → Obsidian → probe → install → container, then fn`<br>Live: §4 | a vault copy outside the run's temp root; Kado on 23026, 23027 or 23030, or listening beyond 127.0.0.1 |
| F2-AC2 | `test_live_walk_vault::test_minted_key_has_the_kado_form_and_reaches_apikeys_0`<br>`test_live_walk_vault::test_two_runs_mint_different_keys`<br>`test_live_walk_kado::test_an_owner_port_counts_as_refused_on_401_and_on_a_refused_connection`<br>`test_live_walk_kado::test_an_owner_port_answering_403_counts_as_refused`<br>`test_live_walk_kado::test_an_owner_port_that_accepts_the_key_is_not_refused_and_is_never_written`<br>`test_live_walk_kado::test_a_hung_owner_port_is_not_refused_and_does_not_hang_the_probe`<br>`environment › a probe that is not ok (Kado not ready, write refused, owner port accepts) aborts as harness with full teardown`<br>Live: §4 | a key reused across runs; a run that goes on when the owner's Kado accepts the key |
| F2-AC3 | `test_live_walk_install::test_token_install_is_isolated_unregistered_and_credential_free`<br>`test_live_walk_install::test_name_registered_by_the_owner_is_refused`<br>`test_live_walk_install::test_name_must_be_live_walk_plus_the_run_id`<br>`test_live_walk_install::test_the_instance_takes_the_source_profile`<br>`test_live_walk_install::test_review_source_without_a_review_block_is_refused`<br>`test_live_walk_install::test_merge_replaces_each_setup_key_whole_and_keeps_the_rest`<br>Live: §4 | an instance name the owner's registry already holds; a changed owner registry; an instance without the source's `review` block and profile |
| F2-AC4 | `container › uses the template's image, as it is`<br>`container › has no published port, no terminal and no build`<br>`container › F2-AC4: the module spawns only docker` (`a full life cycle records docker and nothing else`)<br>`container › every item of the template's docker run block is in the walk's argv or excluded with a reason`<br>`container › a flag added to the template fails the drift check until someone decides`<br>`test_live_walk_install::test_token_install_is_isolated_unregistered_and_credential_free` (no docker call by install)<br>Live: §4 | a `docker build` or retag; a process other than `docker` from the container module; the walk's argv drifting from the launcher template unseen |
| F2-AC5 | `test_live_walk_checks::test_hash_state_detects_a_changed_or_added_file`<br>`test_live_walk_checks::test_hash_state_detects_a_removed_note_a_mode_change_and_a_registry_change`<br>`test_live_walk_checks::test_hash_state_ignores_the_excluded_paths`<br>`test_live_walk_checks::test_hash_state_does_not_follow_links_below_the_path`<br>`walk › owner state: the registry, tomo-instance, tomo-home and the golden source are hashed before and after`<br>`walk › a difference in owner state turns PASS into FAIL with the paths named`<br>`walk › an aborted run whose owner state changed is FAIL, with abort_kind kept in run.json`<br>`walk › a first owner-state hash that fails exits 2 and leaves no results folder`<br>`walk › a failed setup step: ABORTED(harness), exit 1, owner state still checked`<br>Live: §4 | one of the four owner paths left out of the hash; a change in them that leaves PASS or ABORTED; a run whose owner state is not compared on an abort |
| F2-AC6 | `environment › runs container stop → Obsidian quit → credentials removal → root removal`<br>`environment › stops only the containers carrying this run's exact label`<br>`environment › removes only folders the guard accepted at registration`<br>`environment › addresses only the run's own paths and container on a full run`<br>`environment › still tears down in order when fn throws, then rethrows`<br>`environment › a root that exists already aborts as harness and removes nothing`<br>`container › stop filters on the exact run label and stops what it found`<br>Live: §4 | a container, Obsidian or temp folder left after a run without keep; a stop or removal that reaches beyond the run's label or root |
| F2-AC7 | `environment › addresses only the run's own paths and container on a full run`<br>`environment › and on an interrupted, kept run`<br>`container › refuses a run id that would widen the label filter`<br>`container › on a timeout kills the exact run container by name and nothing else, then reports the timeout`<br>`stopByLabelSync › lists by this run's exact label and stops only the ids listed, with the docker env only`<br>Live: §4 | a docker stop or kill that names another container; a path of the owner's addressed by the environment |
| F3-AC1 | `login › runs op read <ref> once and returns the token only in the env map`<br>`login › the token never leaves the env map` (`is absent from every logged line, error, op argument and serialised result`)<br>`container › carries -e CLAUDE_CODE_OAUTH_TOKEN with no value; the value travels in the child's env only`<br>`environment › passes the token to the container only by name, and fallback mode passes none`<br>`walk › --runs 3: three fresh environments, one login, one folder each, a summary line`<br>Live: §4 (`login token`) | `op` called more than once per command; the token value in an argv, a log line, report.md or run.json |
| F3-AC2 | `test_live_walk_install::test_token_install_is_isolated_unregistered_and_credential_free`<br>`test_live_walk_install::test_token_installer_never_sees_the_owner_login`<br>`test_live_walk_install::test_token_login_removes_a_copied_login`<br>Live: §4 | a `.credentials.json` or a token of the owner's login in the run's home |
| F3-AC3 | `login › a missing reference selects fallback with max_turns × turn_timeout_s and runs no op`<br>`test_live_walk_install::test_fallback_copies_credentials_when_login_outlives_the_walk`<br>`test_live_walk_install::test_fallback_refuses_a_login_that_expires_before_the_walk_ends`<br>`test_live_walk_install::test_fallback_refuses_when_there_is_no_login_to_copy`<br>`test_live_walk_install::test_fallback_needs_a_maximum_duration`<br>`environment › a refused install (failure, timeout, name registered, login too short, .mcp.json guard) aborts as harness with full teardown` | a fallback that copies a login expiring before the walk's maximum duration, or that starts a turn after refusing. Never walked live (§4) |
| F3-AC4 | `environment › removes the credentials file in every outcome`<br>`environment › keeps vault, instance and home, removes the credentials file and the profile, and prints the paths`<br>`environment › on SIGINT stops the container by label, removes the credentials and the registered root, and re-raises`<br>`test_live_walk_install::test_installer_failing_after_copying_the_login_leaves_none`<br>`test_live_walk_install::test_fallback_guard_failure_leaves_no_login`<br>`walk › a failed credentials removal turns PASS into FAIL with the step named, exit 1` | a credentials file left in the home after any outcome, keep included; a failed removal that does not fail the run |
| F4-AC1 | `definition › loads with its period, seeds, steps, end and limits`<br>`definition › refuses a missing end`, `refuses a missing limits block`, `refuses a missing period`<br>`test_049_walk_review_weekly_cold::test_walk_loads_with_period_limits_and_no_seed` | a walk that loads without a period, an end line or a limit |
| F4-AC2 | `dialogue › an answer by option label survives renumbering`<br>`dialogue › an option that matches zero or two times aborts as behaviour`<br>`test_049_walk_review_weekly_cold::test_questions_are_answered_by_label` | an answer sent by a fixed number; an ambiguous label answered anyway |
| F4-AC3 | `dialogue › a free-text answer is sent as given` | a free answer altered or replaced |
| F4-AC4 | `dialogue › an unexpected question aborts as behaviour with the full text`<br>`dialogue › a question after the last step aborts as behaviour with the full text`<br>`walk › an unexpected question: ABORTED(behaviour), the full question text verbatim in run.json and indented in report.md (F4-AC4)` | an unexpected question answered, or reported without its full text |
| F4-AC5 | `dialogue › a turn without a question and without the end line aborts as behaviour`<br>`dialogue › a walk ending on expect_end_of_pass still needs the end line`<br>`dialogue › a walk ending on a vault step still needs the end line`<br>Live: §4 (the run before `ddee4ffd`) | a silent turn taken as the end, or running out of steps counted as finished |
| F4-AC6 | `dialogue › the tick resolves doc_path from the last review-doc.py write result and calls vault-action`<br>`dialogue › a tick without a review-doc.py write result aborts as behaviour`<br>`test_live_walk_kado::test_the_tick_gives_an_approved_document_with_something_to_deliver`<br>`test_live_walk_kado::test_the_unticked_fixture_is_not_approved_and_delivers_nothing`<br>`test_live_walk_kado::test_a_tick_with_nothing_to_tick_is_an_error`<br>`test_049_walk_review_weekly_cold::test_tick_approves_and_names_at_least_one_item` | a document path not taken from Tomo's output; a tick that leaves the approval line, the section box or every item unticked |
| F4-AC7 | `test_live_walk_kado::test_a_conflict_is_re_read_and_the_tick_re_applied`<br>`test_live_walk_kado::test_a_conflict_on_every_attempt_fails_after_three`<br>`test_live_walk_kado::test_replace_re_reads_on_a_conflict`<br>`test_live_walk_kado::test_a_429_is_waited_out_by_the_client`<br>Live: §4 (the tick `ok` in every run; whether a conflict occurred is not recorded) | a conflict that is retried without a fresh read, or not retried; a 429 that fails the action |
| F4-AC8 | `definition › refuses a vault create outside 100 Inbox` and the other `vault_path_outside_inbox` refusals<br>`definition › refuses an unknown step kind`<br>`definition › refuses an answer without expect`, `refuses an expect without an answer`<br>`walk › an invalid walk file exits 2`<br>`test_live_walk_kado::test_the_inbox_rule_agrees_with_the_walk_definition_loader` | a walk with an action outside the inbox, an unknown step or an orphan answer that starts |
| F4-AC9 | `environment › is root → prepare-vault → Obsidian → probe → install → container, then fn`<br>`environment › passes prepare-vault the golden folder, the run's vault, port and seeds, and install every pinned path`<br>`test_live_walk_vault::test_dailies_seed_writes_neutral_notes_in_the_daily_structure`<br>`test_live_walk_vault::test_golden_folder_tree_hash_is_unchanged`<br>`test_live_walk_vault::test_bad_seeds_are_refused` | seeds written after Obsidian starts, or into the golden folder |
| F5-AC1 | `dialogue › max_turns aborts naming the limit`<br>`dialogue › max_cost_usd aborts naming the limit`<br>`dialogue › a final turn that reaches max_cost_usd aborts naming the limit`<br>`dialogue › a turn timeout aborts as harness naming turn_timeout_s` | a limit reached that does not stop the run, or an abort that does not name it |
| F5-AC2 | `container › on a timeout kills the exact run container by name and nothing else, then reports the timeout`<br>`dialogue › a failed container kill after a timeout is named in the abort and the turn is kept`<br>`container › a failing kill still yields timedOut:true, with the failure as a ContainerError, never thrown` | a timed-out turn whose model process is left running (no `docker kill`) |
| F5-AC3 | `environment › a probe that is not ok …`, `a refused install …`, `a failed docker run aborts as harness; the container is still stopped by label, then the rest`<br>`walk › a login that cannot be had: ABORTED(harness) report, exit 1, no environment`<br>`walk › a missing image exits 2 before anything starts`<br>`container › exits 2 when the image is missing`<br>Live: §4 | a Kado, login or container failure reported as another kind. A missing image exits 2 before the run (SDD §Error Handling, line 619), not as an ABORTED(harness) report: the SDD narrows the PRD here |
| F5-AC4 | `dialogue › is_error or api_error_status aborts as model`<br>`walk › a model error aborts: ABORTED(model), exit 1, no grading, but the scan still runs` | a model error graded, or reported as harness |
| F5-AC5 | `dialogue › a pending local_agent without its task_notification aborts as harness`<br>`dialogue › subagent_stats.started_in_background > 0 aborts as harness` | a turn with an agent still out graded as a failure or a pass |
| F5-AC6 | `dialogue › a container that throws aborts as harness and keeps the turns`<br>`walk › a model error aborts: ABORTED(model), exit 1, no grading, but the scan still runs`<br>`walk › a failed setup step: ABORTED(harness), exit 1, owner state still checked`<br>`walk › a login that cannot be had: ABORTED(harness) report, exit 1, no environment`<br>Live: §4 | an aborted run without report.md, run.json or its turn files |
| F6-AC1 | `test_049_grader_eval::test_walk_grade_matches_offline_grader` (every eval grader × trace)<br>`test_049_grader_eval::test_parity_has_graders`<br>`test_049_grader_eval::test_shim_is_the_moved_module`<br>`test_live_walk_checks::test_grade_gives_grade_walk_results_through_the_subcommand` | a walk grade that differs from the offline grader on any recorded trace |
| F6-AC2 | `test_049_grader_eval::test_turn_scopes_a_grader_to_that_turn`<br>`test_049_grader_eval::test_unscoped_not_contains_needs_every_turn`<br>`test_049_grader_eval::test_unscoped_contains_needs_any_turn`<br>`test_049_grader_eval::test_turn_with_no_trace_fails` | a scoped grader reading other turns; an unscoped "must not contain" that passes when one turn matches |
| F6-AC3 | `test_049_grader_eval::test_canary_fails_without_any_subagent_event`<br>`test_049_grader_eval::test_canary_fails_when_turn_2_loses_its_subagent_events`<br>`test_049_grader_eval::test_canary_passes_on_the_spike_turn_2` | a trace without subagent events that passes the canary |
| F6-AC4 | `test_live_walk_checks::test_validate_set_passes_a_set_the_renderer_delivered`<br>`test_live_walk_checks::test_validate_set_fails_a_broken_field`<br>`test_live_walk_checks::test_validate_set_fails_when_the_readable_file_is_missing`<br>`test_live_walk_checks::test_validate_set_fails_when_the_set_is_missing_or_not_json`<br>`walk › an invalid instruction set is FAIL` | a missing readable file or a schema-invalid set that passes |
| F6-AC5 | `test_live_walk_checks::test_vault_graders_read_the_vault_when_grade_runs`<br>`test_live_walk_checks::test_vault_graders_pass_on_the_end_state`<br>`test_live_walk_checks::test_vault_matches_fails_when_the_text_does_not_match`<br>`test_live_walk_checks::test_vault_grader_does_not_follow_a_link_out_of_the_vault`<br>`walk › a passing run: …` (grade gets `--vault` of the run, checks before teardown) | vault checks that read an earlier state, another vault, or run after teardown |
| F7-AC1 | `report › the first line is the verdict, then the walk name`<br>`report › an abort is ABORTED when nothing else was found`<br>`report › the summary line names the abort kind and a single turn`<br>`walk › a passing run: …` (first line `PASS <walk>`)<br>Live: §4 | a first line that is not the verdict (with the abort kind) and the walk name |
| F7-AC2 | `report › the report has one line per check, the costs, the duration and the four versions`<br>`report › versions: Tomo header, plugin manifests, claude from the init event`<br>`dialogue › per-turn cost comes from model_usage_since_last_result and session cost from total_cost_usd (spike)`<br>`walk › a passing run: …`<br>Live: §4 | a check, a turn cost, the session cost, the duration or a version missing from the report |
| F7-AC3 | `report › each run gets a new folder; an existing one is never reused or emptied`<br>`walk › an older results folder is never removed`<br>`walk › a passing run: …` (turn files, transcripts and `changed-files.txt` in the results folder)<br>`walk › defaultLayout: owner state is the registry, tomo-instance, tomo-home; results under tomo-tmp/live-walks`<br>Live: §4 | a reused or emptied results folder; results outside `tomo-tmp/live-walks/`; traces, transcripts or the changed-file list missing |
| F7-AC4 | `test_live_walk_checks::test_scan_secrets_finds_each_planted_secret_by_file_and_kind`<br>`test_live_walk_checks::test_scan_secrets_names_a_forbidden_file`<br>`test_live_walk_checks::test_scan_secrets_without_token_env_still_runs_every_other_kind`<br>`test_live_walk_checks::test_scan_secrets_finds_a_secret_across_a_chunk_boundary`<br>`test_live_walk_checks::test_scan_secrets_names_a_fragment_of_the_env_token`<br>`test_live_walk_checks::test_scan_secrets_refuses_a_file_it_cannot_read`<br>`test_live_walk_checks::test_scan_secrets_never_prints_a_value`<br>`report › a secret hit turns PASS into FAIL with the file named, and an abort too`<br>`report › a scan that could not read everything turns PASS into FAIL`<br>`report › only the session transcripts are copied; credentials, access and settings files never`<br>`walk › a scan-secrets hit turns PASS into FAIL with the file named, exit 1`<br>`walk › a scan-secrets exit 2 (a file it could not read) turns PASS into FAIL`<br>`gaps::test_a_scan_that_says_not_clean_without_naming_a_file_fails_the_run`<br>`gaps::test_a_clean_scan_with_passing_checks_is_a_pass` | a Kado key, Hashi token or Claude token in the results that leaves PASS; a value printed; a credentials, `.mcp.json` or `data.json` file stored; a "not clean" answer without a hit trusted (§3). Mutation sweep in §3 |
| F7-AC5 | `walk › wrong arguments exit 2 and start nothing`<br>`walk › a passing run: …` (exit 0)<br>`walk › a failed grader is FAIL, exit 1`<br>`walk › a model error aborts: ABORTED(model), exit 1 …`<br>`walk › a host that is not macOS exits 2` and the other host checks<br>`test_049_live_walk_docs::test_readme_names_every_exit_code_of_the_code` | an exit status that does not separate pass (0), fail or abort (1), and usage or host (2) |
| F8-AC1 | `session-guard › live-walk removal guard` (refuses the home folder, the repo root, the golden folder, `..`, a link leading out, a root linked elsewhere or to another run's root, a root not directly under the temp dir)<br>`session-guard › live-walk session options`<br>`session-guard › withObsidian with the live-walk options`<br>`environment › createFolderRegistry (the register-time guard)`<br>`environment › a root that turns out to be a symbolic link aborts before anything is registered, made or removed, keep included` | a removal of any folder that is not this run's root or a listed child under the real temp dir. Mutation sweep in §3 |
| F8-AC2 | `python › realDeps: no real run from a test or CI (F8-AC2)` (each of the three markers, the ambient env)<br>`walk › the real deps refuse inside a node test run, exit 2` | a real run started under pytest, `node --test` or CI. Mutation sweep in §3 |
| F8-AC3 | `walk › a failing git check-ignore exits 2 before anything starts` | a run that starts when `tomo-tmp/live-walks/` is not ignored. Mutation sweep in §3 |
| F8-AC4 | `test_live_walk_install::test_guard_refuses_any_other_kado`<br>`test_live_walk_install::test_guard_refuses_a_second_server_and_a_missing_kado`<br>`test_live_walk_install::test_port_mismatch_from_the_installer_is_a_guard_failure`<br>`test_live_walk_install::test_fallback_guard_failure_leaves_no_login`<br>`environment › an install answer with <field> is refused before any container starts` | an instance whose `.mcp.json` names another Kado, port, host or a second server, reaching the first turn. Mutation sweep in §3 |
| F9-AC1 | `test_049_walk_review_weekly_cold::test_walk_step_shape`<br>`test_049_walk_review_weekly_cold::test_walk_loads_with_period_limits_and_no_seed`<br>`test_049_walk_review_weekly_cold::test_end_patterns_do_not_depend_on_the_review_language`<br>`walk › dry run: the spike traces through the real grade and scan-secrets give PASS, the costs, no secret hit`<br>Live: §4 | a walk that does not run Pass 1, the approval tick and Pass 2 to the delivery line. That Tomo writes and delivers is the live part |
| F9-AC2 | `test_049_walk_review_weekly_cold::test_graders_are_the_transcript_graders_and_no_cost_grader`<br>`test_049_walk_review_weekly_cold::test_spike_plus_synthetic_pass2_passes_every_grader`<br>`test_049_walk_review_weekly_cold::test_mutant_without_the_read_before_parse_fails_the_pass2_grader`<br>`test_049_walk_review_weekly_cold::test_copied_graders_bite_on_compact_traces`<br>`test_049_walk_review_weekly_cold::test_a_subagent_stage_read_is_not_a_main_session_read`<br>`test_049_walk_review_weekly_cold::test_copied_graders_keep_the_eval_patterns`<br>Live: §4 | one of the five checks missing, or one that passes a trace without the `reference/pass2.md` read, with a main-session stage read, an untyped or a background agent call |
| F9-AC3 | `test_049_walk_review_weekly_cold::test_graders_are_the_transcript_graders_and_no_cost_grader`<br>`report › the report has one line per check, the costs, the duration and the four versions`<br>Live: §4 (Pass 1 and Pass 2 costs) | a cost grader in the walk; a turn cost missing from the report |
| F10-AC1 | The whole of §1: every Node test file and `test_live_walk::test_live_walk_node_tests`; `test_live_walk::TestWrapper::test_it_fails_with_nodes_output_on_a_failing_folder`, `test_it_covers_the_live_walk_folder`, `test_it_is_skipped_not_failed_without_node` | harness tests that are not run by pytest, or whose failure does not fail it |
| F10-AC2 | §3: 27 mutations of the Feature 8 guards and the F7-AC4 check, 26 red before this close-out, the 27th red after `gaps::` | a guard or secret check removable with the suite green |
| F11-AC1 | `environment › keeps vault, instance and home, removes the credentials file and the profile, and prints the paths` (the log shows `docker stop` and `obsidian quit`)<br>`environment › is registered only while the run lives, and with keep registers the profile, not the root`<br>`session-guard › withObsidian with the live-walk options` | with keep: the container running, Obsidian open, the vault, instance or home removed, or a path not printed. Never walked live (§4) |
| F11-AC2 | `test_live_walk_install::test_token_install_is_isolated_unregistered_and_credential_free` (the owner's registry byte-identical; only the run's own registry names the instance)<br>`walk › owner state: the registry, tomo-instance, tomo-home and the golden source are hashed before and after` | a kept run registered in the owner's registry, or owner state that changes with it. A deletion of kept folders was not walked |
| F12-AC1 | `walk › --runs 3: three fresh environments, one login, one folder each, a summary line`<br>`walk › --runs 2 all passing exits 0`<br>`test_049_live_walk_docs::test_readme_max_runs_matches_the_code` | runs sharing an environment, or no summary line |

## 3. Gaps the trace found

### The sweep

Every Feature 8 guard and the F7-AC4 secret check (the parts F10-AC2 names) was changed in a `git archive HEAD` copy of `3710c3e0` under `$TMPDIR`, never in the worktree, one change at a time; the copy was green before and after (Node 403/403; the eleven pytest files all passed). Node mutations ran `node --test tests/live_walk/*.test.mjs`; Python mutations ran the file of their module.

| Criterion | Mutation | Red |
|---|---|---|
| F8-AC1 | `assertRemovable` never throws | 17 Node (`live-walk removal guard`, `createFolderRegistry`, `withObsidian …`, `setup failures`, `session options validation`) |
| F8-AC1 | links not resolved | 8 Node |
| F8-AC1 | root prefix check dropped | 2 Node |
| F8-AC1 | "directly under the temp dir" check dropped | 2 Node |
| F8-AC1 | any child accepted | 8 Node |
| F8-AC1 | `LIVE_WALK_SESSION.resolveLinks` false | 9 Node |
| F8-AC2 | test-run markers ignored | 5 Node |
| F8-AC2 | `CI` dropped from the markers | 2 Node |
| F8-AC3 | `git check-ignore` exit code ignored | 1 Node |
| F8-AC3 | `assertResultsIgnored` not called | 1 Node |
| F8-AC4 | `check_mcp_kado` not called | 2 pytest |
| F8-AC4 | port not compared | 5 pytest |
| F8-AC4 | host not compared | 2 pytest |
| F8-AC4 | a second MCP server allowed | 1 pytest |
| F8-AC4 | Node side: the install answer's port not compared | 1 Node |
| F7-AC4 | minted key, other Kado key, Hashi token, env token: each kind not found | 4 pytest each |
| F7-AC4 | Claude token not found | 8 pytest |
| F7-AC4 | forbidden file names emptied | 1 pytest (the parametrised `test_scan_secrets_names_a_forbidden_file` collects nothing then; `test_scan_secrets_without_token_env_still_runs_every_other_kind` goes red) |
| F7-AC4 | an unreadable file skipped | 1 pytest |
| F7-AC4 | a hit not a verdict finding | 3 Node |
| F7-AC4 | a scan error not a verdict finding | 2 Node |
| F7-AC4 | the scan not run (a fixed clean answer) | 6 Node |
| F7-AC4 | transcripts: any file copied, forbidden names included | 3 Node |
| F7-AC4 | `scanResults` trusts `clean: false` with no hit | **0: the gap below** |

### The gap

| Gap | The mutation, in the copy | Before | Closed by | RED in the copy |
|---|---|---|---|---|
| F7-AC4: a scan that says "not clean" but names no file | in `scripts/live-walk/lib/run-steps.mjs` `scanResults`, `if (scan.clean !== true && hits.length === 0) return { … error … }` becomes `if (false)` | `node --test tests/live_walk/*.test.mjs`: 403 pass, 0 fail. Every test of a hit named a file; the result of such an answer was `{clean: false, hits: [], error: null}`, and `decideVerdict` then found nothing: PASS | `gaps::test_a_scan_that_says_not_clean_without_naming_a_file_fails_the_run`: the real `scanResults` and `decideVerdict` under Node with a fake process runner, answer `{clean: false, hits: []}`, verdict FAIL with the scan error named; `gaps::test_a_clean_scan_with_passing_checks_is_a_pass` as the control | `1 failed, 1 passed`: the new test alone, with `error` `None` |

Both tests pass on the real tree and on the unmutated copy. `./venv/bin/ruff check tests/test_049_close_out_gaps.py`: all checks passed.

## 4. Live evidence

No walk was run for this close-out. The lines below come from the owner-run T4.3 series (2026-12-16, with the owner's go, in a host terminal) and the `report.md`/`run.json` of each run. Only verdict lines, check names, costs, versions and results paths are quoted.

`node scripts/live-walk/walk.mjs run review-weekly-cold --runs 3` on tree `ddee4ffd`:

```
PASS review-weekly-cold  4 turns  $0.3610  1.8 min
PASS review-weekly-cold  4 turns  $0.3916  1.7 min
PASS review-weekly-cold  4 turns  $0.4060  1.8 min
```

Results: `tomo-tmp/live-walks/20261216T120154Z-review-weekly-cold`, `tomo-tmp/live-walks/20261216T120345Z-review-weekly-cold`, `tomo-tmp/live-walks/20261216T120524Z-review-weekly-cold`.

Every one of the three reports holds:

```
✓ agent-calls-foreground
✓ agent-calls-typed
✓ no-stage-read-in-main
✓ pass2-read-before-step-6
✓ trace-is-compact
✓ subagent-canary
✓ set-valid
no secret in results
owner state unchanged
versions: tomo 0.12.0  kado 1.4.1  hashi 0.33.3  claude 2.1.316
```

`run.json` of each: `login` `token`, `abort_kind` null, `teardown_errors` empty, `kept` null, one vault action (the tick) `ok`.

Costs per pass (turn 1 is Pass 1; turns 2 to 4 are Pass 2):

| Run | Pass 1 | Pass 2 | Session |
|---|---|---|---|
| 20261216T120154Z | $0.2296 | $0.1314 | $0.3610 |
| 20261216T120345Z | $0.2529 | $0.1387 | $0.3916 |
| 20261216T120524Z | $0.2641 | $0.1420 | $0.4060 |

The runs before the series, as the results folder records them (the owner reported them too):

- `20261216T111824Z`, `T111832Z`, `T111839Z`: `ABORTED(harness) review-weekly-cold`, `install: the answer does not match this run (instance_path)`, 0 turns, `secret scan: not run`, `owner state unchanged`. Fixed in `b04d4758` with a reproducing test; the fakes had carried the same error.
- `20261216T113242Z`: `ABORTED(behaviour) review-weekly-cold`, `turn ended without a question and without the end line`, 4 turns, `no secret in results`, `owner state unchanged`. The end patterns were English prose against a German `review.language`; fixed in `ddee4ffd` with a reproducing test.
- `20261216T114214Z`: `PASS review-weekly-cold`, on the same tree as the series.

After the series the owner confirmed in the host terminal that no `tomo.live-walk` container and no `tomo-live-walk-*` temp folder remained.

What the lines show, per criterion:

| Criterion | Live part | Line |
|---|---|---|
| F1-AC7 | the walks ran from the golden copy | three PASS runs; the golden folder itself was not hashed before and after |
| F2-AC1, F2-AC2, F2-AC4 | the run's own Kado answered, the probe passed (it fails the setup when the owner's Kado accepts the key), the container ran the existing image | four turns per run; no harness abort in the series |
| F2-AC3 | the instance carried the review setup | Pass 1 ran `/review 2026-W36` to its end on the copied setup |
| F2-AC5 | owner state compared on every run | `owner state unchanged` in all eight reports, the four aborts included |
| F2-AC6 | nothing left after a run | the owner's container and temp-folder check after the series |
| F2-AC7 | the live private instance untouched | not measured directly: no run addressed a path or container outside its own (F2-AC6/F2-AC7 tests); the owner's check names only the walk's container and folders |
| F3-AC1, F3-AC2 | the dedicated token through the environment, no copied login | `login token` in every run, `no secret in results` |
| F4-AC5 | a silent turn aborts as behaviour | `20261216T113242Z` |
| F4-AC7 | the tick reached the document | `vault tick … ok` in every run; a conflict or 429 is not recorded |
| F5-AC3, F5-AC6, F7-AC1 | an abort of the harness and of the behaviour kind, each with its report | the four aborted runs above |
| F7-AC2, F7-AC3 | the report's lines, one new folder per run | the reports above; eight folders, none removed |
| F9-AC1, F9-AC2 | Pass 1 wrote the document, the walk approved it, Pass 2 delivered a valid set, the five checks | the seven `✓` lines, `set-valid` among them |
| F9-AC3 | the cost of each pass reported, not graded | the cost table; no cost check in the report |

Not walked live, resting on the fakes alone: the emergency path (Ctrl-C or SIGTERM during a run), the fallback login (F3-AC3), `--keep` (F11-AC1, F11-AC2), a secret hit (F7-AC4), a limit reached (F5-AC1, F5-AC2), a model error (F5-AC4), an agent still out at the end of a turn (F5-AC5), and the `--runs` summary line (F12-AC1: three runs went, but the summary line was not recorded).

## 5. KPIs

| KPI (PRD Success Metrics) | Result |
|---|---|
| Adoption: every later spec that changes a runtime skill, agent or command quotes a walk verdict | **Not yet measurable.** This spec is the first; the README's close-out section says what to quote |
| Engagement: under 2 minutes of the owner's attention per run | **Met in shape, not measured.** A run took 1.7 to 1.8 minutes of wall clock with nobody at the keyboard; the owner's part was one command, one Touch ID unlock and reading the verdict lines. No attention time was recorded |
| Quality: three consecutive PASS runs of `review-weekly-cold` on an unchanged tree | **Met.** The series above on `ddee4ffd` (and a fourth PASS before it on the same tree) |
| Quality: no run changes the owner's state (F2-AC5 on every run) | **Met** for all eight recorded runs, the aborted ones included |
| Business impact: #259's questions answered | **Met.** `reference/pass2.md` was read before the first Pass 2 step in every run (`pass2-read-before-step-6` ✓). Cold Pass 1 cost $0.2296, $0.2529 and $0.2641 against the $0.50 guidance |

## 6. Validation

The whole suite, one invocation, on 2026-12-16 at `3710c3e0` with `tests/test_049_close_out_gaps.py` and the documentation edits of this task in the worktree (committed with this close-out):

```bash
PYTHONDONTWRITEBYTECODE=1 ./venv/bin/python -m pytest -q -rfEs --continue-on-collection-errors -p no:cacheprovider
```

```
10 failed, 13414 passed, 19 skipped, 1 warning in 489.11s (0:08:09)
```

The ten failures are all in `tests/ide_bridge/test_entrypoint_proxy.py`, the sandbox-only baseline of this branch since Phase 1 (git cannot lock the session's host-sessions gitconfig inside the sandbox); the owner ran that file outside the sandbox and it passed. None is in a file this spec touches. The 19 skips are 13 opt-in live-Kado tests of `tests/test_review_integration.py`, one offline upstream-schema test of `tests/test_wire_snapshot_parity.py`, one voice-model test, and one each in `test_035_wire_schema_versioning.py`, `test_046_t6_2_docs.py`, `test_garden_audit_tomo_editor.py` and `test_note_eval_case.py`; none is in a file of §1.

An earlier full run (before the gap tests existed) gave `11 failed, 13410 passed, 20 skipped`: the same ten, plus `tests/test_live_walk_install.py::test_token_install_removes_its_scratch_home_on_success_and_failure`. That run overlapped with the §1 invocation and the §3 sweep, which ran the same install tests at the same time: the test compares the set of `tomo-install-home-*` folders in the shared temp dir before and after, and another process's scratch home appeared and vanished in between. It passed in §1, in the sweep's unmutated copy and in the clean rerun quoted above. It is recorded in §7.

Node: `node --test tests/live_walk/*.test.mjs tests/docs_shots/*.test.mjs`, 626 passed, 0 failed (§1). Lint: `./venv/bin/ruff check .`, all checks passed.

## 7. Open items

None blocks the spec. Recorded, not fixed here:

- **An abort between the first turn file and the scan leaves turn files unscanned.** The scan runs inside the run's environment callback after the report is first written. When something there throws before it (for example `copyTranscripts` on an unreadable folder), the run is `ABORTED(harness)` with `secret scan: not run`, and the turn files already in the results folder were never scanned. The verdict is never PASS on that path, but F7-AC4's "checked before the run ends" does not hold for it. The three install aborts above had no turn file, so nothing was unscanned.
- **F5-AC3 is narrowed by the SDD.** A missing image exits 2 before a run (host refusal) instead of being reported as `ABORTED(harness)`; nothing runs, so no report is written.
- **The golden folder is not part of the hashed owner state.** F1-AC7 rests on the prepare-vault test; the live runs did not hash `~/.tomo/live-walk/golden` before and after.
- **The `end` pattern `_review_instructions\.json` would also match a `name-taken` refusal at `set_json`.** A cold walk cannot reach it (spec README, T4.3 row).
- **Not walked live**: the emergency path, the fallback login, `--keep`, a secret hit, the limits, a model error, a background agent, the `--runs` summary line (§4).
- **Conflict retries are not recorded in `run.json`.** A vault action reports `ok` only, so whether a live tick met Kado's `CONFLICT` or a 429 cannot be told afterwards.
- **The forbidden-name test is parametrised over the production constant.** Emptying `FORBIDDEN_NAMES` makes `test_scan_secrets_names_a_forbidden_file` collect nothing; another test still goes red (§3), but the dedicated test would be stronger over a literal list.
- **The ten `tests/ide_bridge/test_entrypoint_proxy.py` failures are sandbox-only** (§6); the owner ran the file outside the sandbox: all pass.
- **`test_token_install_removes_its_scratch_home_on_success_and_failure` is not safe against parallel runs.** It diffs the `tomo-install-home-*` folders of the shared temp dir, so a second pytest process running the install tests at the same time fails it (§6). A per-test `TMPDIR` would isolate it.
