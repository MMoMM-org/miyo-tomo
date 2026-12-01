---
title: "Close-out — 047 /review: read every day of the period, follow up the previous reviews"
status: complete
---

# Close-out

## Standing rule for this document

Every acceptance criterion below traces to evidence that was **executed**, not to a task that mentions it:

- Criteria about scripts, libs, schemas, the writer, the documents and the fake-vault walks trace to pytest node ids, all run in the one invocation of §1. The test body was read for every cited id; a name or docstring was never taken as the evidence.
- Criteria about what a model does — the three review agents and the main session following `periodic-review/SKILL.md` — trace to a **prose pin** (`tests/test_047_agents.py::test_pin[…]`, `tests/test_047_skill_contract.py::test_pin[…]`: the imperative exists exactly once). A prose pin is red when the imperative is deleted or reworded; it is never evidence that the model obeys it. Live evidence is a run of [`live-walk.md`](live-walk.md) or a count taken for this close-out from the walk's container transcripts (§4). Where a model part has a prose pin and no live evidence, the trace says so.
- The walk recorded counts per run, not the planned yes/no row per model-behaviour criterion (plan T9.2 step 2); §4 says which criteria the counts do show.
- `tests/test_review_integration.py` (`-m integration`, live Kado) is not in the invocation.

For each criterion the trace names the **mechanism** the evidence falsifies: the concrete change that would turn it red.

`requirements.md` and `solution.md` were not edited by this close-out.

## Criteria count

The plan says **56**. The PRD (v1.2) has **56**: F1:7 F2:6 F3:11 F4:11 F5:6 F6:8 F7:5 F8:2, counted as the first `F<n>-AC<m>` id of each `- [ ]` line under Feature Requirements. No difference.

**55/56 trace to executed tests that can fail for their script part; F8-AC2 has no code to test and traces to §5.** By class:

- **31 trace to script, lib, e2e, golden, schema or documentation tests alone**: F1-AC2, F1-AC6, F1-AC7, F2-AC1, F2-AC2, F2-AC4, F2-AC5, F2-AC6, F3-AC1, F3-AC2, F3-AC3, F3-AC4, F3-AC5, F3-AC7, F3-AC9, F3-AC10, F3-AC11, F4-AC9, F5-AC1 to F5-AC6, F6-AC5, F6-AC7, F7-AC1 to F7-AC4, F8-AC1.
- **24 have a model-behaviour part** beside their script tests: F1-AC1, F1-AC3, F1-AC4, F1-AC5, F2-AC3, F3-AC6, F3-AC8, F4-AC1 to F4-AC8, F4-AC10, F4-AC11, F6-AC1, F6-AC2, F6-AC3, F6-AC4, F6-AC6, F6-AC8, F7-AC5. Of these, **10 have live evidence for the model part** (§4): F1-AC1, F3-AC6, F4-AC1, F4-AC2, F4-AC4, F4-AC6, F6-AC1, F6-AC4, F6-AC8, F7-AC5 — F4-AC1, F4-AC2 and F4-AC4 only as counts, not as a check per item. The other **14 rest on the prose pin alone**: F1-AC3, F1-AC4, F1-AC5, F2-AC3, F3-AC8, F4-AC3, F4-AC5, F4-AC7, F4-AC8, F4-AC10, F4-AC11, F6-AC2, F6-AC3, F6-AC6. The four the plan's T9.2 carry-overs named are among them or have their script half: F4-AC5 (best fit off limits → next section: not walked), F4-AC6 (walked: R1d), F4-AC10 (same-mark merge: not walked), F6-AC3 (the proposer's real correction: no run met `proposals-invalid`).
- **1 has no code**: F8-AC2 "completes like any other run; the overrun is reported in the close-out". No review script or the skill reads a cost or a time (checked: `rg -i "cost|elapsed"` over `tomo/scripts/review*.py`, `tomo/scripts/lib/review*.py` and `SKILL.md` finds only docstrings about Kado calls). Its evidence is the runs over a limit that completed and the report in §5.
- **0 OPEN.**

Two criterion parts had no test that could fail; both are now closed by RED-proven tests (§3).

## 1. The single invocation

The **221 node ids** in the trace table ran **together in one `pytest` invocation** on 2026-12-01, branch `feature/270-redesign-the-quarterly-read-chunked-data` at `05b59926` with `tests/test_047_close_out_gaps.py` added (uncommitted at the time of the run; committed with this document):

```
305 passed in 5.29s
```

221 node ids collect **305 items**; the difference is parametrisation. Nothing was skipped. Collection was checked by script: the cited ids (a pin cited with its parameter, every other id bare) and the collected ids (parameters stripped where the cited id has none) are identical, and the trace's 56 keys are exactly the PRD's 56 ids.

<details><summary>The command, exactly as run</summary>

```bash
PYTHONDONTWRITEBYTECODE=1 ./venv/bin/python -m pytest -q -p no:cacheprovider -rs \
  tests/test_045_close_out_gaps.py::test_a_month_reads_the_day_after_it_for_the_last_days_yesterday_fields \
  tests/test_046_t4_5_quarter_read.py::test_the_habits_count_and_average_every_day_of_the_quarter_that_carries_a_value \
  tests/test_047_agents.py::test_pin[review-carryover-as-it-stands] \
  tests/test_047_agents.py::test_pin[review-carryover-both-notes-one-item] \
  tests/test_047_agents.py::test_pin[review-carryover-language] \
  tests/test_047_agents.py::test_pin[review-carryover-never-kado] \
  tests/test_047_agents.py::test_pin[review-carryover-stage-only] \
  tests/test_047_agents.py::test_pin[review-carryover-types] \
  tests/test_047_agents.py::test_pin[review-carryover-user-text-and-tomo-blocks] \
  tests/test_047_agents.py::test_pin[review-digester-days-exactly] \
  tests/test_047_agents.py::test_pin[review-digester-every-day-file] \
  tests/test_047_agents.py::test_pin[review-digester-never-kado] \
  tests/test_047_agents.py::test_pin[review-digester-stage-only] \
  tests/test_047_agents.py::test_pin[review-proposer-carried-again-no-age] \
  tests/test_047_agents.py::test_pin[review-proposer-carried-placement] \
  tests/test_047_agents.py::test_pin[review-proposer-child-lists-from-context-files] \
  tests/test_047_agents.py::test_pin[review-proposer-child-marks-over-the-period] \
  tests/test_047_agents.py::test_pin[review-proposer-every-id-once] \
  tests/test_047_agents.py::test_pin[review-proposer-marks] \
  tests/test_047_agents.py::test_pin[review-proposer-never-kado] \
  tests/test_047_agents.py::test_pin[review-proposer-never-off-limits] \
  tests/test_047_agents.py::test_pin[review-proposer-one-carried-item] \
  tests/test_047_agents.py::test_pin[review-proposer-one-item-across-weeks] \
  tests/test_047_agents.py::test_pin[review-proposer-one-place] \
  tests/test_047_agents.py::test_pin[review-proposer-open-against-later-weeks] \
  tests/test_047_agents.py::test_pin[review-proposer-review-language] \
  tests/test_047_agents.py::test_pin[review-proposer-rewrite] \
  tests/test_047_agents.py::test_pin[review-proposer-same-mark-merge] \
  tests/test_047_agents.py::test_pin[review-proposer-stage-only] \
  tests/test_047_agents.py::test_pin[review-proposer-theme-never-done] \
  tests/test_047_agents.py::test_pin[review-proposer-themes-over-the-period] \
  tests/test_047_agents.py::test_the_rewrite_names_a_fix_for_every_section_error_and_the_carried_errors \
  tests/test_047_agents.py::test_tools_are_read_and_write_only \
  tests/test_047_baseline_e2e.py::test_a_carried_section_item_shows_the_carried_mark_before_the_child_mark \
  tests/test_047_baseline_e2e.py::test_a_key_outside_allowed_fails_and_the_set_is_never_allowed \
  tests/test_047_baseline_e2e.py::test_a_quarter_day_reaches_the_proposer_with_the_material_of_a_week_read \
  tests/test_047_baseline_e2e.py::test_baseline \
  tests/test_047_baseline_e2e.py::test_the_new_flow_adds_only_what_spec_047_adds \
  tests/test_047_baseline_e2e.py::test_the_quarter_baseline_carries_a_mark_suffix_and_every_kind_its_set \
  tests/test_047_close_out_gaps.py::test_a_theme_on_two_days_in_different_weeks_of_a_month_is_written_as_a_theme \
  tests/test_047_close_out_gaps.py::test_plan_and_check_make_no_kado_call_and_only_write_writes_the_document \
  tests/test_047_close_out_gaps.py::test_the_digest_script_names_no_kado_client_module_or_tool \
  tests/test_047_e2e_failures.py::test_a_broken_section_checkbox_still_stops_the_second_delivery \
  tests/test_047_e2e_failures.py::test_a_carryover_failing_as_a_whole_carries_nothing_and_says_so_once \
  tests/test_047_e2e_failures.py::test_a_changed_section_mapping_reads_anew_and_plans_every_unit \
  tests/test_047_e2e_failures.py::test_a_found_note_that_carried_nothing_is_written_found_carried_zero \
  tests/test_047_e2e_failures.py::test_a_kado_stop_after_the_discard_leaves_nothing_to_continue \
  tests/test_047_e2e_failures.py::test_a_pass1_abort_after_the_read_leaves_only_meta_and_payloads \
  tests/test_047_e2e_failures.py::test_a_resumed_run_continues_the_stored_read_and_equals_an_uninterrupted_one \
  tests/test_047_e2e_failures.py::test_a_start_over_reads_the_previous_notes_anew_and_never_the_period_itself \
  tests/test_047_e2e_failures.py::test_a_unit_failing_twice_is_named_and_its_days_are_no_sources \
  tests/test_047_e2e_failures.py::test_every_unit_failing_stops_with_every_week_named_and_no_document \
  tests/test_047_e2e_failures.py::test_one_of_two_notes_failing_carries_the_other_and_names_the_failed_one \
  tests/test_047_e2e_failures.py::test_proposals_invalid_twice_write_no_document_and_show_the_errors \
  tests/test_047_e2e_failures.py::test_rereview_replaces_block_with_carried_items \
  tests/test_047_e2e_failures.py::test_vault_growth_never_reaches_the_proposer_and_is_the_group_the_read_lists \
  tests/test_047_e2e_failures.py::test_w14_reads_w13_and_the_month_before_the_month_it_starts_in \
  tests/test_047_skill_contract.py::test_allowed_tools_add_agent \
  tests/test_047_skill_contract.py::test_continued_and_new_reads_show_report_text_and_render_no_field_themselves \
  tests/test_047_skill_contract.py::test_pin[fresh] \
  tests/test_047_skill_contract.py::test_pin[nothing-condensed] \
  tests/test_047_skill_contract.py::test_pin[pass1-abort] \
  tests/test_047_skill_contract.py::test_pin[read-staged-resume] \
  tests/test_047_skill_contract.py::test_pin[report-carry-failed] \
  tests/test_047_skill_contract.py::test_pin[report-not-condensed] \
  tests/test_047_skill_contract.py::test_pin[report-previous] \
  tests/test_047_skill_contract.py::test_pin[rewrite] \
  tests/test_047_skill_contract.py::test_pin[strict-3] \
  tests/test_047_skill_contract.py::test_pin[strict-8] \
  tests/test_047_skill_contract.py::test_pin[strict-read] \
  tests/test_047_skill_contract.py::test_step4_5_ask_no_new_question \
  tests/test_047_t4_4_condense_gate.py::test_a_failed_unit_is_not_waited_for \
  tests/test_047_t4_4_condense_gate.py::test_an_item_on_a_failed_units_day_is_rejected_as_spec_045_rejects_one \
  tests/test_047_t4_4_condense_gate.py::test_write_refuses_a_unit_still_open \
  tests/test_047_t5_4_carried_write.py::test_a_carried_group_item_is_written_with_its_label_and_counted_at_the_top \
  tests/test_047_t5_4_carried_write.py::test_a_carryover_not_passed_writes_the_carry_failed_line_and_no_carried_label \
  tests/test_047_t5_4_carried_write.py::test_a_full_section_without_a_carried_item_is_still_over_cap \
  tests/test_047_t5_4_carried_write.py::test_coverage_refuses_a_carryover_id_no_item_lists \
  tests/test_047_t5_4_carried_write.py::test_one_of_two_notes_failing_its_carry_is_named_and_the_others_item_stays \
  tests/test_047_t5_4_carried_write.py::test_overflow_moves_a_carried_item_of_a_full_section_before_over_cap \
  tests/test_eval_review_no_stage_read.py::test_each_model_turns_exactly_its_graders_red \
  tests/test_eval_review_no_stage_read.py::test_read_day_file_injects_a_main_session_read_grader_1_sees \
  tests/test_review_carried.py::test_a_carried_item_the_days_also_hold_is_one_item_with_note_and_days \
  tests/test_review_carried.py::test_a_full_document_covers_every_id_once \
  tests/test_review_carried.py::test_carried_needs_day \
  tests/test_review_carried.py::test_carried_needs_previous_note \
  tests/test_review_carried.py::test_carried_theme_done \
  tests/test_review_carried.py::test_group_value_combinations \
  tests/test_review_carried.py::test_one_item_over_ids_from_both_previous_notes_is_accepted_once \
  tests/test_review_carried.py::test_overflow_leaves_non_carried_items_over_the_cap \
  tests/test_review_carried.py::test_overflow_moves_to_group_of_mark \
  tests/test_review_carried.py::test_overflow_stops_once_the_section_fits_and_moves_the_last_carried_first \
  tests/test_review_carried.py::test_previous_sources_a_proper_subset_of_the_ids_sources_are_accepted \
  tests/test_review_carried.py::test_row10_an_over_cap_section_without_a_carried_item_is_still_refused \
  tests/test_review_carried.py::test_row11_a_carryover_id_left_out_is_missing \
  tests/test_review_carried.py::test_row12_an_id_in_a_group_and_in_a_section_is_carried_twice \
  tests/test_review_carried.py::test_row1_done_in_done_with_both_notes_and_a_day_is_accepted \
  tests/test_review_carried.py::test_row2_not_mentioned_in_open_with_its_note_only_is_accepted \
  tests/test_review_carried.py::test_row3_not_mentioned_with_a_day_is_gone_has_day \
  tests/test_review_carried.py::test_row4_a_previous_note_outside_its_ids_sources_is_refused \
  tests/test_review_carried.py::test_row5_done_in_themes_is_not_allowed \
  tests/test_review_carried.py::test_row6_still_open_with_not_in_weekly_in_a_section_is_accepted \
  tests/test_review_carried.py::test_row9_overflow_moves_the_carried_item_of_a_full_section_to_done \
  tests/test_review_day.py::test_a_day_over_the_cap_is_cut_at_a_section_boundary_and_partly_read \
  tests/test_review_day.py::test_cut_at_boundary_keeps_whole_units_and_reports_partly_read_as_read_day_did \
  tests/test_review_digest.py::test_a_carryover_failing_as_a_whole_after_the_retry_is_carry_failed \
  tests/test_review_digest.py::test_a_unit_without_a_taking_part_day_is_not_dispatched \
  tests/test_review_digest.py::test_digest_naming_a_day_outside_its_unit_is_retried_then_failed \
  tests/test_review_digest.py::test_each_digest_fixture_produces_exactly_its_error \
  tests/test_review_digest.py::test_every_unit_failed_stops_nothing_condensed_and_keeps_the_stage \
  tests/test_review_digest.py::test_no_error_string_holds_note_text \
  tests/test_review_digest.py::test_one_notes_invalid_items_fail_that_note_only_and_leave_carryover_json \
  tests/test_review_digest.py::test_plan_leaves_an_invalid_present_file_pending \
  tests/test_review_digest.py::test_plan_march_dispatches_six_digesters_and_the_carryover_of_the_found_note \
  tests/test_review_digest.py::test_plan_on_a_continued_read_validates_present_files_without_an_attempt \
  tests/test_review_doc.py::test_a_found_previous_note_is_linked_by_the_stem_of_its_path_en_and_de \
  tests/test_review_doc.py::test_a_group_item_renders_its_carried_label \
  tests/test_review_doc.py::test_a_missing_unset_or_unread_previous_note_stays_plain_text \
  tests/test_review_doc.py::test_a_theme_naming_fewer_than_two_days_is_rejected \
  tests/test_review_doc.py::test_after_write_only_meta_is_left_and_growth_is_gone \
  tests/test_review_doc.py::test_carried_labels_owner_wording_en_de_and_english_otherwise \
  tests/test_review_doc.py::test_not_condensed_and_carry_failed_lines_en_and_de \
  tests/test_review_doc.py::test_one_top_line_per_previous_note \
  tests/test_review_doc.py::test_previous_rows_count_the_accepted_carried_items_linking_each_found_note \
  tests/test_review_doc.py::test_replace_abort_keeps_only_meta_and_payloads \
  tests/test_review_doc.py::test_the_carried_label_comes_before_the_child_mark_both_sdd_lines_byte_exact \
  tests/test_review_doc_parse.py::test_a_carried_mark_the_user_edited_or_deleted_is_kept_as_left_and_is_no_edit \
  tests/test_review_doc_parse.py::test_a_ticked_carried_line_keeps_its_mark_as_item_text \
  tests/test_review_doc_parse.py::test_an_unticked_or_deleted_carried_item_is_absent \
  tests/test_review_doc_parse.py::test_both_marks_and_a_trailing_done_date_read_the_date_only_as_the_done_mark \
  tests/test_review_e2e.py::test_every_write_attempted_so_far_was_under_the_inbox_prefix \
  tests/test_review_e2e_cleanup.py::test_no_content_file_is_left_after_a_drop_of_a_delivered_review \
  tests/test_review_e2e_cleanup.py::test_no_content_file_is_left_after_a_drop_of_a_delivered_review_with_a_new_read \
  tests/test_review_e2e_cleanup.py::test_no_content_file_is_left_after_a_drop_of_a_written_review_with_a_new_read \
  tests/test_review_e2e_cleanup.py::test_no_content_file_is_left_after_a_pass1_abort \
  tests/test_review_e2e_cleanup.py::test_no_content_file_is_left_after_the_document_is_written \
  tests/test_review_period_previous.py::test_a_kind_not_set_up_costs_no_call \
  tests/test_review_period_previous.py::test_a_refused_previous_note_does_not_stop_the_read \
  tests/test_review_period_previous.py::test_one_summary_covers_the_period_and_the_previous_notes \
  tests/test_review_period_previous.py::test_previous_rows_use_the_day_settings_limit \
  tests/test_review_period_previous.py::test_the_report_lists_the_previous_notes_without_text \
  tests/test_review_period_previous.py::test_the_report_names_the_cause_of_a_note_not_read \
  tests/test_review_previous.py::test_any_user_text_is_found \
  tests/test_review_previous.py::test_each_state_once_per_note_and_review_continues \
  tests/test_review_previous.py::test_empty_listing_is_missing \
  tests/test_review_previous.py::test_every_state_is_one_of_five_and_the_read_continues \
  tests/test_review_previous.py::test_forbidden_listing_is_not_read_refused \
  tests/test_review_previous.py::test_forbidden_read_is_not_read_refused \
  tests/test_review_previous.py::test_found_flat \
  tests/test_review_previous.py::test_found_in_the_year_subfolder \
  tests/test_review_previous.py::test_no_folder_or_format_is_not_set_up_without_a_call \
  tests/test_review_previous.py::test_note_is_read_as_it_stands_now \
  tests/test_review_previous.py::test_note_over_the_limit_cut_at_a_heading_boundary \
  tests/test_review_previous.py::test_note_under_another_name_is_missing_and_never_searched \
  tests/test_review_previous.py::test_off_limits_heading_kept_as_text \
  tests/test_review_previous.py::test_only_a_tomo_block_is_found \
  tests/test_review_previous.py::test_previous_periods_per_kind \
  tests/test_review_previous.py::test_previous_periods_week_under_sunday_one_day_rule \
  tests/test_review_previous.py::test_skeleton_only_note_is_empty \
  tests/test_review_previous.py::test_still_pending_after_the_end_pass_is_failed \
  tests/test_review_previous.py::test_target_note_is_never_a_previous_note \
  tests/test_review_previous.py::test_week_previous_month_is_decided_by_the_week_start \
  tests/test_review_privacy.py::test_a_cost_record_of_a_marked_session_holds_no_marker \
  tests/test_review_privacy.py::test_no_agent_prompt_built_from_plan_and_check_holds_note_text \
  tests/test_review_privacy.py::test_no_marker_in_stdout_outside_the_named_fields \
  tests/test_review_privacy.py::test_no_marker_on_stderr_of_any_script \
  tests/test_review_privacy.py::test_review_digest_gave_every_answer_in_the_walk \
  tests/test_review_privacy.py::test_the_allowlist_is_exactly_the_stage_content_files_and_payloads_stays_apart \
  tests/test_review_privacy_docs.py::test_a_kado_stop_leaves_nothing_stored \
  tests/test_review_privacy_docs.py::test_an_interrupted_run_rests_until_one_of_those_moments \
  tests/test_review_privacy_docs.py::test_each_model_writes_its_own_transcript_in_the_container_home \
  tests/test_review_privacy_docs.py::test_names_every_place_read_content_rests \
  tests/test_review_privacy_docs.py::test_names_every_stage_file_that_holds_note_content \
  tests/test_review_privacy_docs.py::test_review_paragraph_names_the_previous_reviews_as_a_read_source \
  tests/test_review_privacy_docs.py::test_review_paragraph_names_the_three_models \
  tests/test_review_privacy_docs.py::test_setup_guide_names_the_three_models \
  tests/test_review_read.py::test_a_fresh_and_a_continued_read_carry_the_rendered_report_text \
  tests/test_review_read.py::test_a_month_without_weekly_notes_reports_none_found_and_stores_none \
  tests/test_review_read.py::test_a_new_read_leaves_no_material_of_the_old_one \
  tests/test_review_read.py::test_a_quarter_run_reads_the_quarter_and_marks_against_the_monthly_notes \
  tests/test_review_read.py::test_a_quarter_without_monthly_notes_reports_none_found_and_stores_none \
  tests/test_review_read.py::test_a_stop_or_nothing_to_review_writes_nothing_and_leaves_nothing_to_continue \
  tests/test_review_read.py::test_a_stored_read_that_cannot_continue_is_discarded_and_read_anew \
  tests/test_review_read.py::test_continued_read_makes_no_kado_call \
  tests/test_review_read.py::test_fresh_and_a_stop_leave_nothing_to_continue \
  tests/test_review_read.py::test_injected_429s_give_retried_waited_and_the_advice \
  tests/test_review_read.py::test_kado_unreachable_stops_the_run_and_writes_nothing \
  tests/test_review_read.py::test_no_daily_with_content_is_nothing_to_review_without_the_access_hint_and_no_file \
  tests/test_review_read.py::test_one_client_per_run_built_once_before_the_first_call_under_one_pacer \
  tests/test_review_read.py::test_the_stage_holds_only_the_periods_days_and_the_day_after_gives_its_yesterday_fields \
  tests/test_review_read_previous.py::test_a_quarterly_folder_without_the_note_is_missing \
  tests/test_review_read_previous.py::test_one_summary_covers_the_period_and_the_previous_notes \
  tests/test_review_read_previous.py::test_the_month_reads_its_previous_month_and_quarter \
  tests/test_review_read_previous.py::test_the_quarter_reads_its_previous_quarter \
  tests/test_review_read_text.py::test_a_continued_read_starts_with_the_continue_line_naming_read_at \
  tests/test_review_read_text.py::test_one_line_per_day_with_every_daily_and_its_state \
  tests/test_review_read_text.py::test_one_line_per_previous_entry \
  tests/test_review_sections.py::test_a_carried_section_item_is_accepted_with_its_carried_value_and_its_mark \
  tests/test_review_sections.py::test_an_off_limits_heading_is_never_a_section_so_no_carried_item_lands_there \
  tests/test_review_sections.py::test_the_same_normalised_text_in_a_section_and_a_group_is_refused_on_the_later_one \
  tests/test_review_sections.py::test_the_same_text_in_two_sections_is_refused_on_the_later_one \
  tests/test_review_stage.py::test_a_day_that_three_recuts_cannot_fit_gets_the_hard_cut \
  tests/test_review_stage.py::test_a_file_still_over_the_ceiling_after_every_cut_is_named_in_the_manifest \
  tests/test_review_stage.py::test_a_new_read_discards_all_earlier_material_first \
  tests/test_review_stage.py::test_a_quarter_day_file_holds_the_week_reads_day_entry \
  tests/test_review_stage.py::test_a_recut_day_is_partly_read_in_the_manifest_report_and_the_callers_result_unchanged \
  tests/test_review_stage.py::test_an_oversized_day_is_recut_at_a_section_boundary_and_partly_read \
  tests/test_review_stage.py::test_can_continue_only_when_layout_period_kind_and_digest_match \
  tests/test_review_stage.py::test_context_aggregates_each_field_per_period_and_unit \
  tests/test_review_stage.py::test_context_holds_link_differences_fields_and_growth_counts_only \
  tests/test_review_stage.py::test_discard_leaves_only_meta_and_payloads \
  tests/test_review_weeks.py::test_a_single_day_over_the_budget_is_a_unit_alone_and_named \
  tests/test_review_weeks.py::test_every_day_of_a_split_quarter_is_in_exactly_one_unit \
  tests/test_review_weeks.py::test_month_under_iso_clips_its_edge_weeks \
  tests/test_review_weeks.py::test_non_iso_week_rule_clips_under_that_rule \
  tests/test_review_weeks.py::test_quarter_under_iso_gives_fourteen_clipped_units \
  tests/test_review_weeks.py::test_week_over_budget_splits_in_date_order_with_every_day_once \
  tests/test_tomo_session_stats.py::test_each_step_lists_cost_at_its_model_rate_time_and_peak \
  tests/test_tomo_session_stats.py::test_subagent_transcripts_are_deduplicated_too \
  tests/test_tomo_session_stats.py::test_the_report_carries_counts_only_never_message_text \
  tests/test_tomo_session_stats.py::test_the_total_sums_the_per_model_costs
```

</details>

## 2. Trace

One row per PRD criterion, in PRD order. A `test_pin[...]` id is a prose pin (Standing rule); the model part and its live evidence are in §4.

| Criterion | Evidence (node ids, `tests/` and `.py` dropped) | Falsifies |
|---|---|---|
| F1-AC1 | `test_review_weeks::test_every_day_of_a_split_quarter_is_in_exactly_one_unit`<br>`test_review_weeks::test_week_over_budget_splits_in_date_order_with_every_day_once`<br>`test_review_weeks::test_a_single_day_over_the_budget_is_a_unit_alone_and_named`<br>`test_review_stage::test_a_day_that_three_recuts_cannot_fit_gets_the_hard_cut`<br>`test_review_stage::test_a_file_still_over_the_ceiling_after_every_cut_is_named_in_the_manifest`<br>`test_review_digest::test_each_digest_fixture_produces_exactly_its_error`<br>`test_047_t4_4_condense_gate::test_write_refuses_a_unit_still_open`<br>`test_047_agents::test_pin[review-digester-every-day-file]`<br>`test_047_agents::test_pin[review-digester-days-exactly]`<br>`test_047_skill_contract::test_pin[strict-3]` | a split or recut that drops a day; a digest whose `days` differ from its unit (`days-mismatch`); `write` before every unit is condensed |
| F1-AC2 | `test_review_weeks::test_month_under_iso_clips_its_edge_weeks`<br>`test_review_weeks::test_quarter_under_iso_gives_fourteen_clipped_units`<br>`test_review_weeks::test_non_iso_week_rule_clips_under_that_rule`<br>`test_review_stage::test_a_quarter_day_file_holds_the_week_reads_day_entry`<br>`test_047_baseline_e2e::test_a_quarter_day_reaches_the_proposer_with_the_material_of_a_week_read` | units clipped wrongly at the period edge or under another week rule; a quarter day file that differs from the week read's; a quarter digester job with other material than the week's |
| F1-AC3 | `test_047_close_out_gaps::test_a_theme_on_two_days_in_different_weeks_of_a_month_is_written_as_a_theme`<br>`test_review_doc::test_a_theme_naming_fewer_than_two_days_is_rejected`<br>`test_047_agents::test_pin[review-proposer-themes-over-the-period]` | a two-day theme rule counted per week (gap test, RED-proven) |
| F1-AC4 | `test_047_agents::test_pin[review-proposer-open-against-later-weeks]` | the proposer imperative deleted or reworded (prose pin only) |
| F1-AC5 | `test_047_agents::test_pin[review-proposer-one-item-across-weeks]`<br>`test_047_agents::test_pin[review-proposer-one-place]`<br>`test_review_sections::test_the_same_normalised_text_in_a_section_and_a_group_is_refused_on_the_later_one`<br>`test_review_sections::test_the_same_text_in_two_sections_is_refused_on_the_later_one` | the `double-placement` check removed; the proposer imperatives deleted |
| F1-AC6 | `test_review_read::test_the_stage_holds_only_the_periods_days_and_the_day_after_gives_its_yesterday_fields`<br>`test_045_close_out_gaps::test_a_month_reads_the_day_after_it_for_the_last_days_yesterday_fields`<br>`test_review_digest::test_plan_march_dispatches_six_digesters_and_the_carryover_of_the_found_note`<br>`test_review_digest::test_a_unit_without_a_taking_part_day_is_not_dispatched`<br>`test_review_digest::test_each_digest_fixture_produces_exactly_its_error` | a day file of the day after the period, or a field of it beyond the yesterday fields; a unit dispatched with a day outside the period |
| F1-AC7 | `test_review_day::test_cut_at_boundary_keeps_whole_units_and_reports_partly_read_as_read_day_did`<br>`test_review_day::test_a_day_over_the_cap_is_cut_at_a_section_boundary_and_partly_read`<br>`test_review_stage::test_an_oversized_day_is_recut_at_a_section_boundary_and_partly_read`<br>`test_review_stage::test_a_recut_day_is_partly_read_in_the_manifest_report_and_the_callers_result_unchanged` | a day over the limit kept whole, cut inside a section, or not marked partly read |
| F2-AC1 | `test_047_baseline_e2e::test_baseline`<br>`test_047_baseline_e2e::test_the_new_flow_adds_only_what_spec_047_adds`<br>`test_047_baseline_e2e::test_a_key_outside_allowed_fails_and_the_set_is_never_allowed`<br>`test_047_baseline_e2e::test_the_quarter_baseline_carries_a_mark_suffix_and_every_kind_its_set`<br>`test_047_e2e_failures::test_vault_growth_never_reaches_the_proposer_and_is_the_group_the_read_lists` | any fingerprint key other than the previous-note top lines and the carried parts changing against the spec 046-era golden; the growth group not the one the read lists |
| F2-AC2 | `test_047_baseline_e2e::test_baseline`<br>`test_047_baseline_e2e::test_the_new_flow_adds_only_what_spec_047_adds`<br>`test_047_baseline_e2e::test_a_key_outside_allowed_fails_and_the_set_is_never_allowed` | any line of the instruction set or its MD peer changing against the golden (strict compare) |
| F2-AC3 | `test_review_stage::test_context_holds_link_differences_fields_and_growth_counts_only`<br>`test_review_read::test_a_quarter_run_reads_the_quarter_and_marks_against_the_monthly_notes`<br>`test_047_agents::test_pin[review-proposer-child-marks-over-the-period]`<br>`test_047_agents::test_pin[review-proposer-child-lists-from-context-files]` | `only_in_weekly_links` / `dailies_not_in_weekly` missing from `context.json`; quarter marks not read against the monthly notes; the proposer imperatives deleted |
| F2-AC4 | `test_046_t4_5_quarter_read::test_the_habits_count_and_average_every_day_of_the_quarter_that_carries_a_value`<br>`test_review_stage::test_context_aggregates_each_field_per_period_and_unit` | habits counted or averaged over fewer than every valued day of the quarter; aggregates per unit only |
| F2-AC5 | `test_review_read::test_no_daily_with_content_is_nothing_to_review_without_the_access_hint_and_no_file`<br>`test_review_read::test_kado_unreachable_stops_the_run_and_writes_nothing`<br>`test_review_read::test_a_stop_or_nothing_to_review_writes_nothing_and_leaves_nothing_to_continue`<br>`test_review_read::test_a_month_without_weekly_notes_reports_none_found_and_stores_none`<br>`test_review_read::test_a_quarter_without_monthly_notes_reports_none_found_and_stores_none`<br>`test_review_read_text::test_one_line_per_day_with_every_daily_and_its_state` | a stage written on a stop or on nothing to review; missing weekly/monthly notes not reported `none-found`; the per-day report line changed |
| F2-AC6 | `test_review_period_previous::test_one_summary_covers_the_period_and_the_previous_notes`<br>`test_review_read_previous::test_one_summary_covers_the_period_and_the_previous_notes`<br>`test_review_read::test_one_client_per_run_built_once_before_the_first_call_under_one_pacer`<br>`test_review_read::test_injected_429s_give_retried_waited_and_the_advice` | a second client or pacer per run; the previous notes' retries outside the one summary |
| F3-AC1 | `test_review_previous::test_previous_periods_per_kind`<br>`test_review_previous::test_previous_periods_week_under_sunday_one_day_rule`<br>`test_review_previous::test_week_previous_month_is_decided_by_the_week_start`<br>`test_047_e2e_failures::test_w14_reads_w13_and_the_month_before_the_month_it_starts_in` | the previous month taken from the week's end, not its start; W14 reading 2026-03 |
| F3-AC2 | `test_review_previous::test_previous_periods_per_kind`<br>`test_review_read_previous::test_the_month_reads_its_previous_month_and_quarter` | a month's previous quarter or month wrong; the month read missing it |
| F3-AC3 | `test_review_previous::test_previous_periods_per_kind`<br>`test_review_read_previous::test_the_quarter_reads_its_previous_quarter` | the quarter's previous quarter wrong or not read |
| F3-AC4 | `test_review_previous::test_found_flat`<br>`test_review_previous::test_found_in_the_year_subfolder`<br>`test_review_previous::test_note_under_another_name_is_missing_and_never_searched`<br>`test_review_read_previous::test_a_quarterly_folder_without_the_note_is_missing` | the year-subfolder lookup removed; a search by name added |
| F3-AC5 | `test_review_previous::test_every_state_is_one_of_five_and_the_read_continues`<br>`test_review_previous::test_each_state_once_per_note_and_review_continues` | a sixth state, a note without a state, or the read stopping on one note's state |
| F3-AC6 | `test_review_doc::test_one_top_line_per_previous_note`<br>`test_review_doc::test_a_missing_unset_or_unread_previous_note_stays_plain_text`<br>`test_review_doc::test_a_found_previous_note_is_linked_by_the_stem_of_its_path_en_and_de`<br>`test_review_period_previous::test_the_report_lists_the_previous_notes_without_text`<br>`test_review_read_text::test_one_line_per_previous_entry`<br>`test_047_skill_contract::test_pin[report-previous]` | a top line missing, linked when not found, worded with error words, or the run report differing |
| F3-AC7 | `test_review_previous::test_skeleton_only_note_is_empty`<br>`test_review_previous::test_any_user_text_is_found`<br>`test_review_previous::test_only_a_tomo_block_is_found` | the skeleton check removed (skeleton read as found) or a Tomo block alone read as empty |
| F3-AC8 | `test_review_previous::test_no_folder_or_format_is_not_set_up_without_a_call`<br>`test_review_period_previous::test_a_kind_not_set_up_costs_no_call`<br>`test_047_skill_contract::test_step4_5_ask_no_new_question` | a Kado call for a kind not set up; a setup question added to steps 4–5 |
| F3-AC9 | `test_review_previous::test_forbidden_read_is_not_read_refused`<br>`test_review_previous::test_forbidden_listing_is_not_read_refused`<br>`test_review_previous::test_still_pending_after_the_end_pass_is_failed`<br>`test_review_previous::test_empty_listing_is_missing`<br>`test_review_period_previous::test_a_refused_previous_note_does_not_stop_the_read`<br>`test_review_period_previous::test_the_report_names_the_cause_of_a_note_not_read`<br>`test_review_doc::test_one_top_line_per_previous_note` | the FORBIDDEN catch removed; an empty listing read as not read; the cause missing from the line |
| F3-AC10 | `test_review_previous::test_note_over_the_limit_cut_at_a_heading_boundary`<br>`test_review_period_previous::test_previous_rows_use_the_day_settings_limit`<br>`test_review_doc::test_one_top_line_per_previous_note` | a previous note over the limit kept whole or cut mid-section; "read in part" missing |
| F3-AC11 | `test_047_e2e_failures::test_a_found_note_that_carried_nothing_is_written_found_carried_zero`<br>`test_review_doc::test_previous_rows_count_the_accepted_carried_items_linking_each_found_note`<br>`test_review_doc::test_one_top_line_per_previous_note` | "nothing carried" / `carried: 0` missing for a found note |
| F4-AC1 | `test_047_agents::test_pin[review-carryover-user-text-and-tomo-blocks]`<br>`test_047_agents::test_pin[review-carryover-types]`<br>`test_047_agents::test_pin[review-proposer-every-id-once]`<br>`test_047_agents::test_pin[review-proposer-marks]`<br>`test_review_previous::test_only_a_tomo_block_is_found`<br>`test_review_carried::test_row11_a_carryover_id_left_out_is_missing`<br>`test_review_carried::test_a_full_document_covers_every_id_once`<br>`test_047_t5_4_carried_write::test_coverage_refuses_a_carryover_id_no_item_lists` | a carryover id no item lists accepted (`carried-missing`); a Tomo block alone not read as found; the carryover/proposer imperatives deleted |
| F4-AC2 | `test_047_agents::test_pin[review-proposer-marks]`<br>`test_review_carried::test_row1_done_in_done_with_both_notes_and_a_day_is_accepted`<br>`test_review_carried::test_row3_not_mentioned_with_a_day_is_gone_has_day`<br>`test_review_carried::test_carried_needs_day` | `carried-gone-has-day` or `carried-needs-day` removed; the marks imperative deleted |
| F4-AC3 | `test_047_agents::test_pin[review-proposer-theme-never-done]`<br>`test_review_carried::test_carried_theme_done`<br>`test_review_carried::test_row5_done_in_themes_is_not_allowed` | `carried-theme-done` or the themes value rule removed |
| F4-AC4 | `test_047_agents::test_pin[review-proposer-carried-placement]`<br>`test_review_carried::test_group_value_combinations`<br>`test_review_carried::test_row2_not_mentioned_in_open_with_its_note_only_is_accepted`<br>`test_review_carried::test_row6_still_open_with_not_in_weekly_in_a_section_is_accepted`<br>`test_review_sections::test_a_carried_section_item_is_accepted_with_its_carried_value_and_its_mark` | the group/value table changed; a carried section item refused |
| F4-AC5 | `test_047_agents::test_pin[review-proposer-never-off-limits]`<br>`test_review_sections::test_an_off_limits_heading_is_never_a_section_so_no_carried_item_lands_there`<br>`test_review_previous::test_off_limits_heading_kept_as_text` | an off-limits heading becoming a section (`unknown-section` gone); off-limits text dropped from the read |
| F4-AC6 | `test_047_agents::test_pin[review-proposer-one-carried-item]`<br>`test_review_carried::test_a_carried_item_the_days_also_hold_is_one_item_with_note_and_days`<br>`test_review_carried::test_row12_an_id_in_a_group_and_in_a_section_is_carried_twice` | an id in two places accepted (`carried-twice`); a carried item with days refused |
| F4-AC7 | `test_047_agents::test_pin[review-carryover-both-notes-one-item]`<br>`test_review_carried::test_one_item_over_ids_from_both_previous_notes_is_accepted_once`<br>`test_review_carried::test_previous_sources_a_proper_subset_of_the_ids_sources_are_accepted` | one item over both notes' ids refused; an id whose sources miss its note accepted |
| F4-AC8 | `test_047_agents::test_pin[review-proposer-carried-again-no-age]` | the proposer imperative deleted or reworded (prose pin only) |
| F4-AC9 | `test_review_previous::test_note_is_read_as_it_stands_now`<br>`test_047_agents::test_pin[review-carryover-as-it-stands]`<br>`test_047_e2e_failures::test_a_start_over_reads_the_previous_notes_anew_and_never_the_period_itself` | the read taking an earlier state of the previous note; a removed line still in the material |
| F4-AC10 | `test_review_carried::test_row9_overflow_moves_the_carried_item_of_a_full_section_to_done`<br>`test_review_carried::test_row10_an_over_cap_section_without_a_carried_item_is_still_refused`<br>`test_review_carried::test_overflow_moves_to_group_of_mark`<br>`test_review_carried::test_overflow_stops_once_the_section_fits_and_moves_the_last_carried_first`<br>`test_review_carried::test_overflow_leaves_non_carried_items_over_the_cap`<br>`test_047_t5_4_carried_write::test_overflow_moves_a_carried_item_of_a_full_section_before_over_cap`<br>`test_047_t5_4_carried_write::test_a_full_section_without_a_carried_item_is_still_over_cap`<br>`test_047_agents::test_pin[review-proposer-same-mark-merge]` | `overflow` dropping, merging or not moving a carried item; a full section without carried items no longer `over-cap` |
| F4-AC11 | `test_047_agents::test_pin[review-proposer-review-language]`<br>`test_047_agents::test_pin[review-carryover-language]` | the language imperatives deleted (prose pin only) |
| F5-AC1 | `test_review_doc::test_carried_labels_owner_wording_en_de_and_english_otherwise`<br>`test_review_doc::test_a_group_item_renders_its_carried_label`<br>`test_047_t5_4_carried_write::test_a_carried_group_item_is_written_with_its_label_and_counted_at_the_top` | a label worded otherwise in EN/DE or not falling back to EN |
| F5-AC2 | `test_review_doc::test_the_carried_label_comes_before_the_child_mark_both_sdd_lines_byte_exact`<br>`test_047_baseline_e2e::test_a_carried_section_item_shows_the_carried_mark_before_the_child_mark` | the carried label after the child mark, or one of them missing |
| F5-AC3 | `test_review_carried::test_carried_needs_previous_note`<br>`test_review_carried::test_row4_a_previous_note_outside_its_ids_sources_is_refused`<br>`test_047_t5_4_carried_write::test_a_carried_group_item_is_written_with_its_label_and_counted_at_the_top` | a carried item without its previous note accepted (`carried-needs-previous-note`); the link not named by the note's stem |
| F5-AC4 | `test_review_doc_parse::test_a_ticked_carried_line_keeps_its_mark_as_item_text`<br>`test_review_doc_parse::test_a_carried_mark_the_user_edited_or_deleted_is_kept_as_left_and_is_no_edit`<br>`test_review_doc_parse::test_both_marks_and_a_trailing_done_date_read_the_date_only_as_the_done_mark`<br>`test_047_baseline_e2e::test_the_new_flow_adds_only_what_spec_047_adds` | the text after " · " cut on parse, a changed mark read as an edit, the mark read as a done tick |
| F5-AC5 | `test_review_doc_parse::test_an_unticked_or_deleted_carried_item_is_absent`<br>`test_047_baseline_e2e::test_the_new_flow_adds_only_what_spec_047_adds` | an unticked or deleted carried item delivered |
| F5-AC6 | `test_047_e2e_failures::test_rereview_replaces_block_with_carried_items`<br>`test_047_e2e_failures::test_a_broken_section_checkbox_still_stops_the_second_delivery` | a second block or instruction set on a re-review; a broken section checkbox not stopping delivery |
| F6-AC1 | `test_047_e2e_failures::test_a_unit_failing_twice_is_named_and_its_days_are_no_sources`<br>`test_review_digest::test_digest_naming_a_day_outside_its_unit_is_retried_then_failed`<br>`test_047_t4_4_condense_gate::test_a_failed_unit_is_not_waited_for`<br>`test_047_t4_4_condense_gate::test_an_item_on_a_failed_units_day_is_rejected_as_spec_045_rejects_one`<br>`test_review_doc::test_not_condensed_and_carry_failed_lines_en_and_de`<br>`test_047_skill_contract::test_pin[report-not-condensed]` | a failed unit's days used as sources, not named at the top or in `written`, or waited for |
| F6-AC2 | `test_047_e2e_failures::test_a_carryover_failing_as_a_whole_carries_nothing_and_says_so_once`<br>`test_047_e2e_failures::test_one_of_two_notes_failing_carries_the_other_and_names_the_failed_one`<br>`test_review_digest::test_a_carryover_failing_as_a_whole_after_the_retry_is_carry_failed`<br>`test_review_digest::test_one_notes_invalid_items_fail_that_note_only_and_leave_carryover_json`<br>`test_047_t5_4_carried_write::test_a_carryover_not_passed_writes_the_carry_failed_line_and_no_carried_label`<br>`test_047_t5_4_carried_write::test_one_of_two_notes_failing_its_carry_is_named_and_the_others_item_stays`<br>`test_047_skill_contract::test_pin[report-carry-failed]` | a carried mark after a whole carryover failure; the other note's items dropped with the failed one |
| F6-AC3 | `test_047_e2e_failures::test_proposals_invalid_twice_write_no_document_and_show_the_errors`<br>`test_047_skill_contract::test_pin[rewrite]`<br>`test_047_agents::test_pin[review-proposer-rewrite]`<br>`test_047_agents::test_the_rewrite_names_a_fix_for_every_section_error_and_the_carried_errors` | a document written after the second `proposals-invalid`; the rewrite imperatives deleted |
| F6-AC4 | `test_047_e2e_failures::test_a_resumed_run_continues_the_stored_read_and_equals_an_uninterrupted_one`<br>`test_047_e2e_failures::test_a_kado_stop_after_the_discard_leaves_nothing_to_continue`<br>`test_review_read::test_continued_read_makes_no_kado_call`<br>`test_review_read::test_a_fresh_and_a_continued_read_carry_the_rendered_report_text`<br>`test_review_read_text::test_a_continued_read_starts_with_the_continue_line_naming_read_at`<br>`test_review_digest::test_plan_on_a_continued_read_validates_present_files_without_an_attempt`<br>`test_review_digest::test_plan_leaves_an_invalid_present_file_pending`<br>`test_047_skill_contract::test_continued_and_new_reads_show_report_text_and_render_no_field_themselves`<br>`test_047_skill_contract::test_pin[strict-read]`<br>`test_047_skill_contract::test_pin[read-staged-resume]` | a Kado call on a continued read; passed units dispatched again; the continue line without `read_at`; a Kado stop leaving a stage to continue |
| F6-AC5 | `test_review_stage::test_a_new_read_discards_all_earlier_material_first`<br>`test_review_stage::test_can_continue_only_when_layout_period_kind_and_digest_match`<br>`test_review_read::test_a_stored_read_that_cannot_continue_is_discarded_and_read_anew`<br>`test_review_read::test_a_new_read_leaves_no_material_of_the_old_one`<br>`test_review_read::test_fresh_and_a_stop_leave_nothing_to_continue`<br>`test_047_e2e_failures::test_a_changed_section_mapping_reads_anew_and_plans_every_unit`<br>`test_047_skill_contract::test_pin[fresh]` | earlier material kept on a new read; a changed mapping continuing the stored read |
| F6-AC6 | `test_047_e2e_failures::test_a_pass1_abort_after_the_read_leaves_only_meta_and_payloads`<br>`test_review_e2e_cleanup::test_no_content_file_is_left_after_a_pass1_abort`<br>`test_047_skill_contract::test_pin[pass1-abort]` | content files left after a Pass 1 abort; the run continuable after it |
| F6-AC7 | `test_review_previous::test_target_note_is_never_a_previous_note`<br>`test_047_e2e_failures::test_a_start_over_reads_the_previous_notes_anew_and_never_the_period_itself` | the target note read as a previous note; the period's own note in the material on a start over |
| F6-AC8 | `test_047_e2e_failures::test_every_unit_failing_stops_with_every_week_named_and_no_document`<br>`test_review_digest::test_every_unit_failed_stops_nothing_condensed_and_keeps_the_stage`<br>`test_047_skill_contract::test_pin[nothing-condensed]` | a document written, or the stage deleted, when every unit failed |
| F7-AC1 | `test_review_e2e_cleanup::test_no_content_file_is_left_after_the_document_is_written`<br>`test_review_e2e_cleanup::test_no_content_file_is_left_after_a_pass1_abort`<br>`test_review_e2e_cleanup::test_no_content_file_is_left_after_a_drop_of_a_written_review_with_a_new_read`<br>`test_review_e2e_cleanup::test_no_content_file_is_left_after_a_drop_of_a_delivered_review`<br>`test_review_e2e_cleanup::test_no_content_file_is_left_after_a_drop_of_a_delivered_review_with_a_new_read`<br>`test_review_stage::test_discard_leaves_only_meta_and_payloads`<br>`test_review_doc::test_after_write_only_meta_is_left_and_growth_is_gone`<br>`test_review_doc::test_replace_abort_keeps_only_meta_and_payloads`<br>`test_review_privacy::test_the_allowlist_is_exactly_the_stage_content_files_and_payloads_stays_apart` | any of the nine content files left after write, Pass 1 abort, or the three drops |
| F7-AC2 | `test_review_privacy_docs::test_an_interrupted_run_rests_until_one_of_those_moments`<br>`test_review_privacy_docs::test_a_kado_stop_leaves_nothing_stored`<br>`test_047_e2e_failures::test_a_resumed_run_continues_the_stored_read_and_equals_an_uninterrupted_one`<br>`test_047_e2e_failures::test_a_kado_stop_after_the_discard_leaves_nothing_to_continue`<br>`test_047_e2e_failures::test_every_unit_failing_stops_with_every_week_named_and_no_document`<br>`test_review_stage::test_a_new_read_discards_all_earlier_material_first` | the stage deleted by another period's run; a Kado stop leaving material; the privacy sentences gone |
| F7-AC3 | `test_review_privacy_docs::test_names_every_place_read_content_rests`<br>`test_review_privacy_docs::test_names_every_stage_file_that_holds_note_content`<br>`test_review_privacy_docs::test_review_paragraph_names_the_previous_reviews_as_a_read_source`<br>`test_review_privacy_docs::test_review_paragraph_names_the_three_models`<br>`test_review_privacy_docs::test_setup_guide_names_the_three_models`<br>`test_review_privacy_docs::test_each_model_writes_its_own_transcript_in_the_container_home` | a place, the previous notes, a model or the transcripts missing from PRIVACY.md / setup.md |
| F7-AC4 | `test_review_privacy::test_no_marker_on_stderr_of_any_script`<br>`test_review_privacy::test_no_marker_in_stdout_outside_the_named_fields`<br>`test_review_privacy::test_no_agent_prompt_built_from_plan_and_check_holds_note_text`<br>`test_review_privacy::test_a_cost_record_of_a_marked_session_holds_no_marker`<br>`test_review_privacy::test_review_digest_gave_every_answer_in_the_walk`<br>`test_tomo_session_stats::test_the_report_carries_counts_only_never_message_text`<br>`test_review_digest::test_no_error_string_holds_note_text` | a marker on stderr, outside the named stdout fields, in an agent prompt, an error string or a cost record |
| F7-AC5 | `test_047_agents::test_tools_are_read_and_write_only`<br>`test_047_agents::test_pin[review-digester-stage-only]`<br>`test_047_agents::test_pin[review-carryover-stage-only]`<br>`test_047_agents::test_pin[review-proposer-stage-only]`<br>`test_047_agents::test_pin[review-digester-never-kado]`<br>`test_047_agents::test_pin[review-carryover-never-kado]`<br>`test_047_agents::test_pin[review-proposer-never-kado]`<br>`test_047_skill_contract::test_allowed_tools_add_agent`<br>`test_047_skill_contract::test_pin[strict-3]`<br>`test_047_skill_contract::test_pin[strict-8]`<br>`test_eval_review_no_stage_read::test_each_model_turns_exactly_its_graders_red`<br>`test_eval_review_no_stage_read::test_read_day_file_injects_a_main_session_read_grader_1_sees`<br>`test_047_close_out_gaps::test_plan_and_check_make_no_kado_call_and_only_write_writes_the_document`<br>`test_047_close_out_gaps::test_the_digest_script_names_no_kado_client_module_or_tool`<br>`test_review_e2e::test_every_write_attempted_so_far_was_under_the_inbox_prefix` | a tool other than Read/Write for an agent; `plan`/`check` reaching Kado or writing (gap tests, RED-proven); a write outside the inbox; a main-session stage read the grader misses |
| F8-AC1 | `test_tomo_session_stats::test_each_step_lists_cost_at_its_model_rate_time_and_peak`<br>`test_tomo_session_stats::test_the_total_sums_the_per_model_costs`<br>`test_tomo_session_stats::test_subagent_transcripts_are_deduplicated_too`<br>`test_tomo_session_stats::test_the_report_carries_counts_only_never_message_text` | a step without cost, time or peak; message text in the report |
| F8-AC2 | §5 (live runs over a limit completed) | — (no code reads a cost or time limit; evidence is §5) |

## 3. Gaps the trace found

Two criterion parts had no test that could fail. Both were closed by tests in `tests/test_047_close_out_gaps.py` (0.1.0), each proven RED by applying the named mutation to production code, running, and restoring it (`git status` clean, `PYTHONDONTWRITEBYTECODE=1`, no `.pyc` left). No production code changed.

| Gap | Criterion part | Test | Mutation → result |
|---|---|---|---|
| G1 | F7-AC5 "any step other than the read has no access to Kado of its own; nothing but the document write writes to the inbox" — `review-digest.py plan`/`check` run between read and write, and no test counted their Kado calls; `test_047_e2e_failures` asserts `vault.recorded == []` after a `check` stop, which catches a write but not a read | `test_plan_and_check_make_no_kado_call_and_only_write_writes_the_document` (run time over the e2e walk: no call, no event, no write while `plan` and `check` run, also on a condensed stage; `write` writes the document alone); `test_the_digest_script_names_no_kado_client_module_or_tool` (source) | `plan` calls `KadoClient().list_dir("/")` → both RED (33 vs 31 calls); `check` writes `100 Inbox/x-<ns>.md` → both RED (the write recorded); `review-digest.py` imports `KadoClient` → the source test RED; `review-doc.py write` also writes `<doc>.copy.md` → the run-time test RED (two paths recorded) |
| G2 | F1-AC3 "two days in different weeks count as a recurring theme; the two-day rule over the whole period, not per week" — the script half (`theme-needs-two-days`, `lib/review_doc.py`) was tested on days of one week only | `test_a_theme_on_two_days_in_different_weeks_of_a_month_is_written_as_a_theme` (2026-03-01 in unit 2026-W09, 2026-03-23 in 2026-W13, condensed in two digests, written as a theme) | the rule counts days per ISO week → RED (`theme-needs-two-days` rejection); `tests/test_review_doc.py` stays green under the same mutation, which is the gap |

`lib.kado_client` is still imported by `review-digest.py` transitively (`lib.review_doc` → `lib.review_period`); the script never builds a client from it. G1's source test pins the script's own names, not the import graph.

## 4. Live walk and the model parts

Runs R1a–R6 (2026-11-26 … 2026-11-30, 16 container sessions, `tomo-instance`, test vault) are recorded in [`live-walk.md`](live-walk.md) with their findings F-R1-1 … F-R6-2, all fixed with a test or closed by an owner decision there. Counted for this close-out from the container transcripts (counts only, no text):

| Row | Count |
|---|---|
| Review sessions / agent runs | 16 / 128 (98 `review-digester`, 17 `review-carryover`, 13 `review-proposer`) |
| Agent tool calls | Read 1,185, Write 130, `SubagentHandback` 123; no other tool |
| Agent Reads / Writes outside `tomo-tmp/review/<stem>/` | 0 / 0 |
| Main-session Kado MCP calls in a review session | 0 |
| Main-session Read/Grep/Bash on stage files (`review-no-stage-read` grader-1 rule, recorded per run) | 0 in every run (one Bash passes `proposals.json` to `review-doc.py write`, which the rule allows) |
| Carryover writes with the stage path as `notes[].path` | 2 of 18 writes (R1a, R6); `check` / `plan` caught both (F-R6-2) |

The F7-AC5 rows (T9.2 carry-over 2): no step but the read, `review-doc.py write`/`replace` and delivery reached Kado — the agents had no Kado tool and the main session made no MCP call; the agents wrote only inside the stage. Peak context is input + cache_read throughout (T9.2 carry-over 3); spec 046's peaks counted cache_write too and are not compared.

Model parts with live evidence:

| Criterion | What the walk shows |
|---|---|
| F1-AC1 | 7/7, 31/31, 90/90 days read, 0 not read because of size, 0 sample or grep fallbacks in every run; every passed digest held exactly its unit's days (`days-mismatch` never fired) |
| F3-AC6 | every written document from R1b on carries one top line per previous note with its state; the owner read them (F-R1-2 changed them to links) |
| F4-AC1 | carryover items found in every run with a found note (R1b 25, R1c 21, R2 22, R3c 14, R4 29, R5b 29, R6 25); counts per type not recorded |
| F4-AC2 | R1c 20 carried items: done 1, still open 12, not mentioned again 7; the owner (R1d): "ok for now — wrong marks show only over time" — no per-item check |
| F4-AC4 | R1c 20 placed; R2b places more carried items in sections than R2 (owner comparison) — no per-item check |
| F4-AC6 | R1d: carried items placed twice 0, without a previous-note link 0 (owner) |
| F6-AC1 | R3: W04a not condensed after two `schema (/growth)` failures, named at the top; the review was written from the other 14 units |
| F6-AC4 | R5, R5b, R5c, R6: the second session continued the stored read (same `read_id`, no Kado call), showed the continue line (after F-R5-1), dispatched only the jobs not passed (R5c: one of six; R6: three of five plus the carryover) |
| F6-AC8 | R1a: the one unit failed twice → `nothing-condensed`, no document, the stage kept |
| F7-AC5 | the transcript rows above |

Not walked, prose pin alone (with what the script side does prove): F1-AC3 (G2), F1-AC4, F1-AC5 (`double-placement`), F2-AC3 (context link lists), F3-AC8 (no question pinned), F4-AC3 (`carried-theme-done`), F4-AC5 (an off-limits heading is never a section), F4-AC7 (one item over both notes' ids accepted), F4-AC8, F4-AC10 (`overflow`), F4-AC11, F6-AC2 (no carryover failed as a whole live; R1a's retry passed), F6-AC3 (no run met `proposals-invalid`), F6-AC6 (no Pass 1 abort walked).

The consumer side (Hashi applies the delivered sets): R1d, R2, R3c (14/14 actions applied, one block, one marker) and R4 (new note, one marker) were applied by the owner with Hashi; F2-AC2 adds no Hashi change (instruction-set format unchanged, the baseline's strict compare).

## 5. KPIs

Cost at `tomo-session-stats.py`'s per-model rates (the `PRICE` table of `scripts/tomo-token-usage.py`); time is machine time without the owner's answers; peak = input + cache_read. Per-step costs, times and peaks are in `live-walk.md` per run (F8-AC1).

| KPI | Limit | Kind | Result |
|---|---|---|---|
| Days not read because of size | 0 | hard | 0 in every run |
| Sample / grep fallbacks | 0 | hard | 0 in every run |
| Main-session reads of stage files | 0 | hard | 0 in every run |
| Carried items placed twice / without previous link | 0 / 0 | quality | 0 / 0 (R1d, owner); not counted in later runs |
| Content files left after write, abort, drop | 0 | quality | 0 after every write and replace (R1–R6), after the R5b discard; abort and drop not walked live (tests §2, F7-AC1) |
| Owner: at least as useful as the spec 046 document | yes/no | quality | yes (R3c quarter, 2026-11-28); not asked for week and month |

Overruns of the guidance limits (F8-AC2: each run completed like any other; none blocks anything):

| Limit | Run | Cost / time | Over by |
|---|---|---|---|
| Weekly Pass 1 ≤ $0.80 | R1b / R1c / R1d (opus proposer) | $2.80 / $2.84 / $2.40 | $2.00 / $2.04 / $1.60 |
| | R4 (sonnet proposer) | $1.05 / 2.2 min | $0.25 |
| | R1a (failed, no document) | $1.25 | $0.45 |
| Monthly Pass 1 ≤ $2.00 / 7 min | R2 (opus) | $6.27 / 8.3 min | $4.27 / 1.3 min |
| | R2b (sonnet) | $2.83 / 7.3 min | $0.83 / 0.3 min |
| | R5 / R5b / R5c / R6 (two sessions each) | $2.76 / 6.8 · $2.65 / 6.6 · $3.14 / 7.6 · $3.10 / 8.0 min | $0.76 · $0.65 · $1.14 / 0.6 min · $1.10 / 1.0 min |
| Quarterly Pass 1 ≤ $5.00 / 20 min | R3 | $6.48 / 15.2 min | $1.48 |
| | R3c | $4.93 / 9.9 min | within |
| Pass 2 ≤ $0.85 | R3c (same session, Pass 1 context carried, peak 171,768) | $1.03 | $0.18 |
| | R1d / R2 / R4 | $0.34 / $0.52 / $0.33 | within |

Where the money goes: the proposer is the largest step of every Pass 1 (opus $1.50–$4.45; sonnet $0.31 (week) to $1.34 (quarter), about half of a month's $0.93 thinking at `effort: high`, which the owner kept, F-R5-4); the main session adds one turn per agent notification because the CLI runs every review agent in the background (F-R6-1, accepted). The monthly guidance is missed by every month run on sonnet; no limit was changed by this close-out.

Walk spend: $51.60 over R1a–R6 (the runs recorded in `live-walk.md` $44.72; R3b $6.53 and its retry $0.35 computed from sessions `27684b9f` and `63e0739c` for this close-out). Logged in `docs/evolution/inbox-cost-log.md` (spec 047 section).

## 6. Validation

- The single invocation of §1: 305 passed.
- Full suite in one invocation with the gap file: 12,543 passed, 18 skipped, 1 failed — `tests/ide_bridge/test_configure_ide_bridge.py::test_install_smoke_ide_bridge_block_exists`, the known baseline failure.
- `ruff check tests/test_047_close_out_gaps.py`: clean.
- No eval-gated file (`synthesis-conductor.md`, `suggestion-conductor.md`, `suggest-handling/SKILL.md`, `commands/inbox.md`, `settings.json`) in `git diff main...HEAD --name-only` (186 files).
- Drift check, spec vs code, once: no code bug; the SDD (v1.14) is stale in four places the walk fixes changed after its last amendment —
  1. CON-2, the `Agent()` format line, the deployment line "foreground (`run_in_background: false`)", ADR-8 and the `commands/inbox.md:57-69` pattern describe a foreground dispatch; since F-R6-1 (owner 2026-11-30) the review agents run in the background and the STRICT is gone (`periodic-review` 0.3.11); the templates still carry the bare `false`;
  2. ADR-4's F-R3-2 amendment (`growth-dropped`, the cap measured without the growth `notes`) predates F-R3b-4, which removed `growth` from the digest; the code has no `growth-dropped` (`tests/test_review_digest.py::test_the_growth_drop_is_gone_from_the_lib`);
  3. the error table has no row for `review-doc.py discard` and its stops (`doc-missing`, `doc-changed`, `kado-failed`, `not-a-review`; F-R5-2), though the file tree lists `lib/review_discard.py`;
  4. the growth group's folder rule (`calendar_base`: Calendar folders as counts, other folders as links up to 10 notes; F-R3b-4) is not in the SDD.
  Recorded as backlog R-47h for an SDD v1.15; `solution.md` was not edited here. Closed the same day: SDD v1.15 (owner 2026-12-01), R-47h removed from the backlog.

## 7. Open items

- R-47h: SDD v1.15 for the four drifts of §6 — closed 2026-12-01 (SDD v1.15).
- The monthly Pass 1 cost: every sonnet month $2.65–$3.14 against $2.00 (§5); the owner kept the proposer's `effort: high`. No limit changed.
- Model parts with a prose pin alone (§4): 14 criteria, among them F4-AC5's next-section placement, F4-AC10's same-mark merge and F6-AC3's real correction, which no run met.
- `review-carryover` 0.1.2 (F-R6-2) is committed but not synced to `tomo-instance` and not walked live.
- The walk's planned per-criterion yes/no rows were not recorded (§4 lists what the counts show instead); the "at least as useful" row was asked for the quarter only.
- R-47g (backlog, from F-R2-2): the unexplained first `doc-name-taken` refusal on R2b.
