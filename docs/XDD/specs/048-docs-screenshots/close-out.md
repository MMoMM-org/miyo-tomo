---
title: "Close-out — 048 Docs screenshots from a demo vault"
status: complete
---

# Close-out

## Standing rule for this document

Every acceptance criterion below traces to evidence that was **executed**, not to a task that mentions it:

- Criteria about the demo content, the builder, the drift, clock, privacy and registry checks and the docs pages trace to pytest node ids, all run in the one invocation of §1. The test body was read for every cited id; a name or docstring was never taken as the evidence.
- Criteria about the capture command trace to tests of the Node harness: `tests/docs_shots/*.test.mjs`, named below as `file › title`. They run inside that same invocation as the one pytest id `tests/test_docs_shots.py::test_harness_unit_tests` (a failing harness test fails it: `TestHarnessWrapper::test_it_fails_with_nodes_output_on_a_failing_copy`). For the capture criteria a mutation of the harness was applied in a copy and the cited tests went red (§3, "The sweep").
- The harness tests drive **fakes**: a fake page for the Chrome DevTools Protocol, a fake `fetch`, a fake builder, a fake Obsidian process. They prove what the command sends and decides. They are never evidence of what Obsidian, Hashi or GitHub do with it. That part is **live evidence**: the T4.3 run and the Phase 3 runs (§4), each taken with the owner's go. Where a criterion has a part that only a live run or the owner's eyes can show, the trace says so.
- Two criteria have a part that is not test evidence by plan: F4-AC3 is covered by configuration, F6-AC1's placement by owner review.

For each criterion the trace names the **mechanism** the evidence falsifies: the concrete change that would turn it red.

`requirements.md` and `solution.md` were not edited by this close-out. No production code was changed by it.

## Criteria count

The plan says **28**. The PRD (v1.0.2) has **28**: F1:4 F2:5 F3:7 F4:4 F5:4 F6:3 F7:1, counted as the first `F<n>-AC<m>` id of each `- [ ]` line under Feature Requirements. No difference.

**28/28 trace to executed tests that can fail.** By class:

- **15 trace to tests alone**: F1-AC1, F1-AC2, F1-AC4, F2-AC1 to F2-AC5, F4-AC4, F5-AC1 to F5-AC4, F6-AC2, F6-AC3. Of these, F4-AC4 is about the command and rests on the fakes alone: no failed Hashi download was walked live.
- **11 have a live part beside their tests**, and live evidence for it (§4): F1-AC3, F3-AC1, F3-AC2, F3-AC3, F3-AC4, F3-AC5, F3-AC6, F3-AC7, F4-AC1, F4-AC2, F7-AC1. For F3-AC6 the live evidence covers the normal end only; an interrupt was not walked live.
- **1 is covered by configuration**: F4-AC3. A test pins the settings Hashi is seeded with; nothing observes Hashi's connections.
- **1 has an owner-review part**: F6-AC1. Tests pin which picture is on which page, once; that it stands next to the explaining text was approved by the owner on 2026-12-10.
- **0 live-only, 0 OPEN.**

Three criterion parts had no test that could fail; all three are now closed by RED-proven tests (§3).

## 1. The single invocation

The trace cites node ids of two files. Both files ran **whole, together in one `pytest` invocation** on 2026-12-10, branch `feature/41-docs-screenshots` at `4ee74ed0` with `tests/test_048_close_out_gaps.py` added and the documentation edits of this task in the worktree (uncommitted at the time of the run; the tests were committed as `ca90ee61`, the documents with this close-out):

```
276 passed in 29.21s
```

158 node ids collect **276 items**; the difference is parametrisation. Nothing was skipped (`-rs` printed no line): `node` was on the path (v22.22.1), the OS user name is one the privacy rule checks, and 2026-12-10 is not a date of the demo. The trace cites a part of the 158; none of the others failed.

```bash
PYTHONDONTWRITEBYTECODE=1 ./venv/bin/python -m pytest -q -p no:cacheprovider -rs \
  tests/test_docs_shots.py tests/test_048_close_out_gaps.py
```

`tests/test_docs_shots.py::test_harness_unit_tests` ran the harness tests inside that invocation. Run on their own they count:

```bash
node --test "tests/docs_shots/*.test.mjs"
```

```
# tests 223
# suites 41
# pass 223
# fail 0
# cancelled 0
# skipped 0
```

Seven files: `cdp`, `hashi`, `host`, `launch`, `runner`, `session`, `shots`. The quoted glob is needed: Node 22 takes a bare folder argument for a module to run.

## 2. Trace

One row per PRD criterion, in PRD order. A pytest id is written without `tests/` and `.py`; an id without a file is in `test_docs_shots`; `gaps::` is `test_048_close_out_gaps`. `file › title` is a harness test in `tests/docs_shots/<file>.test.mjs`, run through `test_docs_shots::test_harness_unit_tests`. Live parts are in §4.

| Criterion | Evidence | Falsifies |
|---|---|---|
| F1-AC1 | `test_demo_vault_has_the_demo_week`<br>`test_demo_vault_wikilinks_resolve`<br>`test_a_planted_broken_wikilink_is_found`<br>`test_every_note_the_suggestions_input_names_is_in_the_vault`<br>`TestBuild::test_every_link_and_action_target_resolves`<br>`TestBuild::test_without_the_rendered_notes_the_links_do_not_resolve`<br>`TestBuild::test_a_missing_folder_or_moc_is_found` | a day of 2026-W10 missing, no weekly template, no MOC, an empty inbox; a wikilink or an action target of a built document that names no note of the built vault |
| F1-AC2 | `TestBuildRefusesAnUnsafeOut::test_an_out_outside_the_temp_directory` (repo, instance, tests, home, `..` out of temp)<br>`TestBuildRefusesAnUnsafeOut::test_a_link_in_the_temp_directory_that_leads_into_the_repo`<br>`TestBuildRefusesAnUnsafeOut::test_an_out_that_exists_and_is_not_empty`<br>`TestBuildRefusesAnUnsafeOut::test_an_out_filled_between_the_check_and_the_copy`<br>`TestBuild::test_build_writes_only_under_out`<br>`TestBuild::test_the_demo_vault_is_copied_unchanged`<br>`TestBuild::test_nothing_else_reaches_the_vault`<br>`session › puts every path of a real run under one $TMPDIR/tomo-docs-shots-* root, none in the owner's profile` | a build into the repo, the home folder or a folder that holds files; a build that writes beside its `--out`; a vault file that differs from the checked-in demo content or was not rendered; a temp root of the command outside the temp directory |
| F1-AC3 | `TestBuild::test_the_snippet_is_copied_and_switched_on`<br>Live: the six pictures, approved by the owner (§4) | the snippet not copied byte for byte, or not listed in `enabledCssSnippets`. That Obsidian then draws the documents with it is the live part |
| F1-AC4 | `TestPrivacyScanner` (7 tests)<br>`test_demo_content_has_no_personal_data`<br>`test_demo_content_is_checked_for_the_os_user_name`<br>`test_expected_documents_have_no_personal_data`<br>`TestBuild::test_a_built_vault_has_no_personal_data`<br>`TestBuild::test_the_privacy_scan_reads_a_built_vault` | the OS user name, or an absolute path outside `/Users/you`, in the demo content, in `expected/` or in any file of a built vault |
| F2-AC1 | `TestRenderDocuments::test_the_six_documents_are_rendered`<br>`TestBuild::test_the_manifest_lists_the_six_keys_at_their_paths`<br>`TestBuild::test_every_document_is_written_as_rendered`<br>`TestInstructionSet::test_the_json_is_a_valid_instruction_set`<br>`test_review_input_builds_the_week_document_input` | a document key missing from the build or lying outside the inbox; an instruction set that is not valid against the schema; a review input that is not an English week |
| F2-AC2 | `test_an_entry_point_that_raises_fails_the_build` (14 entry points)<br>`TestRenderDocuments::test_suggestions_is_the_chain_of_the_renderer_main`<br>`test_the_builder_holds_no_document_markdown`<br>`TestApprovalTick::test_the_ticked_document_is_otherwise_byte_identical`<br>`TestInstructionSet::test_the_parser_and_the_renderer_get_the_pinned_arguments` | a document that still appears when its renderer entry point raises (a fallback text); a heading, checkbox or callout literal in the builder; the suggestions chain differing from the one in `suggestions-render.py` `main` |
| F2-AC3 | `TestRenderDocuments::test_no_socket_is_opened`<br>`TestInstructionSet::test_no_socket_is_opened`<br>`test_the_socket_guard_bites`<br>`TestDemoKado::test_it_has_no_way_to_write_or_to_reach_a_tool`<br>`TestInstructionSet::test_argv_and_the_kado_client_are_restored_when_the_renderer_raises`<br>`TestInstructionSet::test_the_working_directory_does_not_change_the_output`<br>`gaps::test_the_demo_build_and_the_parser_it_starts_open_no_socket`<br>`gaps::test_the_socket_guard_reaches_a_child_of_a_child` | a socket asked for by the builder, by a renderer or by the parser child process; a Kado client other than the stand-in while the renderer runs; a build that reads an instance's `config/` or `tomo-tmp/` in the working directory |
| F2-AC4 | `TestRenderDocuments::test_review_week_shows_every_group_and_a_carried_item`<br>`test_review_input_builds_the_week_document_input` | Done, Open or Recurring themes without an item; no line with `still open (previous review)`, or more than one |
| F2-AC5 | `TestCompleteness::test_a_missing_source_note_fails_the_build_and_names_the_item`<br>`TestCompleteness::test_a_missing_template_fails_the_build`<br>`TestCompleteness::test_a_difference_between_approved_and_rendered_ids_is_named`<br>`TestCompleteness::test_a_dropped_or_withheld_record_fails_even_with_equal_ids`<br>`TestApprovalTick::test_the_parser_reads_exactly_those_items_as_approved`<br>`TestInstructionSet::test_every_approved_item_is_in_the_staging_manifest`<br>`TestCli::test_a_completeness_error_exits_1_with_the_message` | a ticked item that does not reach the instruction set (its source note or template missing) while the build still succeeds |
| F3-AC1 | `runner › runs the builder once, into <root>/Tomo-Demo, and writes the profile before Obsidian starts`<br>`runner › takes the selected pictures in registry order and replaces existing files`<br>`runner › writes the PNG bytes to the registered file through <dir>/.<name>.tmp and a rename`<br>`TestCli::test_the_command_the_harness_runs`<br>`test_registry_is_complete`<br>`gaps::test_every_picture_file_is_named_after_its_page_and_its_picture`<br>`gaps::test_a_picture_file_under_another_name_is_named`<br>Live: T4.3, `6 written, 0 failed` | a run that skips the builder; a picture written to another path than its registered file; a registered file that is not `docs/images/<name>.png` with the page's name in front |
| F3-AC2 | `launch › are exactly the session's profile and the debug port`<br>`launch › start the given binary directly, never through \`open\` or an obsidian:// URL`<br>`session › lists only the demo vault, open, with app updates off`<br>`session › puts every path of a real run under one $TMPDIR/tomo-docs-shots-* root, none in the owner's profile`<br>`launch › a basePath mismatch: names the opened and the expected vault, stops Obsidian`<br>`launch › a vault chooser: names it, never calls the body, stops Obsidian`<br>`session › rejects a root that is not a tomo-docs-shots-* folder directly under the temp dir`<br>Live: T4.3, profile files changed during the run: `(none)` | an Obsidian started without `--user-data-dir` of the temp profile; a second vault in the profile's registry; a run that goes on when another vault opened; a deletion outside the temp root. That the owner's profile stays untouched on a real machine is the live part |
| F3-AC3 | `runner › takes a note picture as open → wait → normalise → probe → capture, then clears the viewport`<br>`runner › never grows the viewport past 2000 px`<br>`shots › switch to the light theme`<br>`shots › hide caret, tooltips, notices and the status bar with a CSS that needs no escaping`<br>`shots › hide scrollbars with rules that win against Obsidian's own scrollbar styles`<br>Live: the six pictures, approved by the owner (§4) | a capture without the light-theme step or the clean-state step; a viewport width other than 1200 at scale 1; a clean-state CSS without the caret, tooltip, notice or status-bar rule. That the pixels show none of them is the live part |
| F3-AC4 | `shots › returns only the named pictures, in registry order`<br>`shots › accepts --only inline or separate, repeated and de-duplicated`<br>`shots › rejects an unknown name with a usage error that lists every registered name`<br>`runner › captures only the pictures --only names`<br>`runner › exits 2 on an unknown --only name with the registered names, and creates no temp root`<br>Live: T3.1 and T3.2, `--only <name> --keep`, one picture taken (§4) | `--only` taking a picture that was not named (its file appears, its note is opened); an unknown name that starts a run |
| F3-AC5 | `runner › leaves the file of a failed capture byte-identical, prints the reason, takes the others, exits 1`<br>`runner › removes the .tmp file when the rename fails and leaves the existing file alone`<br>`runner › fails a picture whose region is missing, without a capture`<br>`runner › fails a picture whose note does not render within the step timeout`<br>Live: T3.1 and T3.2, a failing picture, `0 written, 1 failed`, exit 1 (§4) | a failed picture that stops the run, that is printed without its reason, that changes or removes its existing file, or that leaves exit code 0 |
| F3-AC6 | `launch › passes the body's error through with Obsidian stopped`<br>`launch › are removed after a normal end: exactly the guarded dirs, the whole root`<br>`launch › are removed when the body throws, and the body's error still arrives`<br>`launch › are removed when a vault chooser aborts the run` (and the basePath and too-old variants)<br>`launch › sends SIGTERM first and SIGKILL only after 10 s`<br>`launch › kills a running Obsidian with SIGKILL and leaves an exited one alone`<br>`session › on Ctrl-C kills Obsidian, removes the temp root and re-raises the signal`<br>`session › on SIGTERM cleans up and re-raises SIGTERM`<br>`session › on exit (an uncaught error included) cleans up without re-raising`<br>`runner › stops on a builder failure before Obsidian, shows its stderr, removes the root, exits 1`<br>`runner › on SIGINT while the builder runs removes the root, stops the builder and re-raises`<br>`runner › on SIGINT during a write removes the .tmp file, kills Obsidian, removes the root and re-raises`<br>Live: T4.3, `tomo-docs-shots-*` roots after the run: `0` | an Obsidian left running, or a temp root left on disk, after a normal end, a failed check, a failing picture step, a builder failure, Ctrl-C, SIGTERM or an uncaught error |
| F3-AC7 | `host › stops with exit code 2 naming macOS when the host is not macOS`<br>`host › stops with exit code 2 naming the binary path when Obsidian is missing`<br>`host › names every missing item at once (the Tomo container, CI)`<br>`host › cannot write a file: the module reaches the disk only through the injected check`<br>`runner › exits 2 on a wrong host, names what is missing, and creates nothing`<br>Live: T4.3, the container run, `exit=2` | a wrong host that gets a temp root or a builder run before it is refused; a message that does not name the missing item; an exit code other than 2 |
| F4-AC1 | `hashi › is the latest release of MMoMM-org/miyo-tomo-hashi, three assets, 30 s each`<br>`hashi › asks GitHub for each asset once, following redirects, with an abort signal`<br>`hashi › puts the three downloaded assets into .obsidian/plugins/miyo-tomo-hashi/`<br>`hashi › lists the plugin in community-plugins.json`<br>`hashi › prints the version of the downloaded manifest.json between the pictures and the summary`<br>`hashi › never calls fetch, installs nothing and needs no minimum when no selected picture needs Hashi`<br>Live: T4.3, `Hashi 0.33.4` | a download from another repository; an asset not written into the plugin folder; the plugin not enabled; a run that does not print the version. The download itself is the live part: the tests fake `fetch` |
| F4-AC2 | `hashi › takes it as command registered → open the instructions → run the command → wait for the preview → normalise → probe → capture → Escape (summary) → Escape (closed)`<br>`hashi › says vault unchanged when no file outside .obsidian/ changed, also when Obsidian wrote inside it`<br>`hashi › fails the picture with the path of a note that changed while the instructions open, and leaves its file alone` (and the two other moments)<br>`hashi › names every changed path, also a file Hashi added`<br>`hashi › clicks nothing but the close buttons of leftover dialogs, and presses no key but Escape`<br>Live: T4.3, `vault unchanged`; the Hashi picture, approved by the owner | a key other than Escape, or a click on anything but a close button; a changed, added or removed file outside `.obsidian/` that does not fail the picture. That the preview lists the actions is the picture itself |
| F4-AC3 | Configuration: `hashi › seeds data.json: no instance, no IDE bridge, confirm before executing` | `chosenInstanceName` set, `ideBridgeEnabled` true, or no `data.json` written. No test and no live measurement observes Hashi's connections |
| F4-AC4 | `hashi › fails only the Hashi picture when an asset fetch fails; the others are taken`<br>`hashi › fails only the Hashi picture when an asset takes longer than the timeout`<br>`hashi › fails only the Hashi picture when the command is not registered within the step timeout`<br>`hashi › fails with the asset and the HTTP status, and installs nothing`<br>`runner › fails only the Hashi preview of the registry when its download fails, and takes every note picture` | a failed download or install that ends the whole run, or that fails without a reason; a note picture not taken because Hashi is missing |
| F5-AC1 | `test_demo_documents_match_expected` (6 keys)<br>`TestDriftMessage::test_one_edited_line_fails_with_the_key_and_the_refresh_command` (6 keys)<br>`TestDriftMessage::test_a_missing_expected_file_names_the_pictures_too`<br>`TestDriftMessage::test_a_single_changed_byte_at_the_end_fails`<br>`test_expected_holds_one_file_per_document_key`<br>`TestRefresh::test_only_a_changed_or_missing_document_is_rewritten_and_named` | a rendered document that differs from its checked-in file by one byte and passes; a failure that does not name the document, its pictures or the refresh command |
| F5-AC2 | `test_renders_ignore_the_real_clock`<br>`test_a_frozen_clock_without_one_of_its_patches_fails_the_clock_check` (4 patches)<br>`TestFrozenClock::test_every_clock_the_renderers_read_gives_the_run_time`<br>`TestRenderDocuments::test_rendering_twice_gives_the_same_bytes`<br>`test_demo_templates_hold_no_clock_tokens` | a render that differs between two time zones fourteen hours apart, or that holds today's real date; any one of the four clock patches removed |
| F5-AC3 | `test_demo_documents_match_expected` (under the socket guard)<br>`TestRefresh::test_no_socket_is_opened`<br>`gaps::test_the_demo_build_and_the_parser_it_starts_open_no_socket`<br>`test_harness_unit_tests`<br>`TestHarnessTestRunner::test_the_real_tests_pass_in_a_copy_and_fail_with_a_planted_failure`<br>`TestHarnessWrapper::test_it_is_skipped_not_failed_without_node` | a drift check that opens a socket, in its own process or in the parser child; harness tests that are not run, or whose failure does not fail pytest; a machine without `node` that fails instead of skipping |
| F5-AC4 | `test_registry_is_complete`<br>`TestRegistryProblems` (all tests)<br>`TestUnregisteredPictures::test_an_unregistered_png_in_a_copy_is_named`<br>`test_the_registry_file_is_version_1_with_nothing_but_the_pictures`<br>`shots › refuses another version, a missing field, an unknown view or region and a repeated name` | a registry entry with an unknown document key, a page that does not exist or a file outside `docs/images/`; a PNG under `docs/images/` that no entry names |
| F6-AC1 | `test_pictures_are_embedded_with_alt_text`<br>`test_the_registry_names_the_four_picture_pages`<br>`test_picture_pages_links_resolve`<br>`TestAPictureEmbeddedWrongly::test_a_misspelled_path_fails_both_checks`<br>`TestAPictureEmbeddedWrongly::test_a_picture_embedded_twice_fails`<br>`gaps::test_every_picture_is_on_the_page_the_prd_names`<br>`gaps::test_a_picture_registered_on_another_page_is_named`<br>Owner review: placement approved 2026-12-10 | a picture that is not embedded on its page, embedded twice, or embedded on another page than the PRD names; a link to an image file that does not exist. Placement next to the text is the owner's review |
| F6-AC2 | `test_pictures_are_embedded_with_alt_text`<br>`TestAPictureEmbeddedWrongly::test_an_empty_alt_text_fails`<br>`TestAPictureEmbeddedWrongly::test_a_four_word_alt_text_fails`<br>`TestAPictureEmbeddedWrongly::test_an_alt_text_with_the_file_name_fails` | an alt text under five words, or one that holds the file name. That the text is true to the picture was checked in the T4.2 reviews, not by a test |
| F6-AC3 | `test_maintainer_page_names_the_essentials`<br>`test_a_page_without_a_pinned_sentence_fails_its_pin` (16 pins)<br>`test_maintainer_page_names_every_registered_picture`<br>`test_maintainer_page_links_resolve` | the sentence for the command, the prerequisites, `--only`, `--keep` or `refresh` removed from `scripts/docs-shots/README.md`, or written twice; a registered picture missing from the page's table |
| F7-AC1 | `runner › with --keep prints the absolute <root>/Tomo-Demo path, and that directory still exists`<br>`launch › with keep only the profile is removed, the vault stays`<br>`session › with --keep removes only profile/ and leaves the vault`<br>`session › with --keep removes only the profile on Ctrl-C`<br>Live: T3.1 and T3.2, `Demo vault kept: <path>` printed (§4) | `--keep` that prints no path, removes the vault, or leaves the profile |

## 3. Gaps the trace found

### The sweep

Every doubted criterion part was changed in a `git archive HEAD` copy under `$TMPDIR` (the six pictures are in the archive), never in the worktree, and the tests were run in the copy.

- **42 changes to the harness** (`scripts/docs-shots/shoot.mjs` and `lib/*.mjs`), one at a time, over F3-AC1 to F3-AC7, F4-AC1 to F4-AC4 and F7-AC1: the light-theme and clean-state steps and each hidden item, the viewport width, `--only` selecting everything, a failure stopping the run, losing its reason or leaving exit 0, the direct write and the wrong file removed, no stop or no removal after a failure, the emergency cleanup keeping the dirs or killing nothing, a temp root before the host check, the host message, the release repository, the version line, the vault compare switched off, each seeded Hashi setting, Enter in place of Escape, an install failure ending the run, Hashi installed when no picture needs it, the builder's exit code ignored, the runner's own root removal, the kept path not printed, `--keep` not handed on, the profile kept, no own profile, a second vault in the registry, the basePath check off, the target path. **All 42 turned `node --test` red** (3 to 66 failing entries of the spec reporter each, suites counted with their tests); the copy was green before and after.
- **1 change to the builder** for F1-AC3 (`enabledCssSnippets` empty): red in `TestBuild::test_the_snippet_is_copied_and_switched_on`.
- **3 changes found no failing test.** They are the gaps below.

### The gaps

| Gap | The mutation, in the copy | Before | Closed by | RED in the copy |
|---|---|---|---|---|
| F2-AC3: the parser child | `tomo/scripts/suggestion-parser.py` opens a socket at import | `tests/test_docs_shots.py` without the harness tests: all passed. Its socket guards replace `socket.socket` in the pytest process; the builder runs the parser as a child process, which a monkeypatch does not reach | `gaps::test_the_demo_build_and_the_parser_it_starts_open_no_socket`: `docs_demo.py build` as a child with a `sitecustomize` that refuses and records every socket in every process below it; `gaps::test_the_socket_guard_reaches_a_child_of_a_child` proves the guard two processes down | `1 failed, 264 passed, 11 deselected`: the new test alone |
| F6-AC1: which picture on which page | the garden-audit picture and the MOC proposal picture swap pages, in `shots.json`, in the maintainer page's table and in both embeds | `tests/test_docs_shots.py`: `270 passed`. Every check read a picture's page from the registry | `gaps::test_every_picture_is_on_the_page_the_prd_names`: the page per (document, view) written out from the PRD, compared with the registry and with the page itself; `gaps::test_a_picture_registered_on_another_page_is_named` | `2 failed, 274 passed`: the two new tests alone |
| F3-AC1: the file name | `inbox-suggestions` is written to `docs/images/first-picture.png`, in `shots.json`, in the embed and on disk | `tests/test_docs_shots.py`: `270 passed`. The registry check asked for a PNG directly under `docs/images/`, under any name | `gaps::test_every_picture_file_is_named_after_its_page_and_its_picture`: the file is `docs/images/<name>.png` and the name starts with the page's name; `gaps::test_a_picture_file_under_another_name_is_named` | `1 failed, 275 passed`: the new test alone |

Two notes on the table. The first try of the file-name mutation used `suggestions.png` and went red for another reason: the alt text holds the word "suggestions", so the alt-text rule fired. With a neutral name nothing failed. And the SDD words F3-AC1 and F6-AC1 more narrowly than the PRD ("to its `file`", "in its `page`"), which is what the tests before this close-out pinned; the two gaps are the PRD's wording that the SDD dropped.

All six tests of `tests/test_048_close_out_gaps.py` pass on the real tree and on the unmutated copy. `./venv/bin/ruff check tests/test_048_close_out_gaps.py`: all checks passed.

## 4. Live evidence

The capture command was never run for this close-out. The lines below are the evidence of T4.3 (2026-12-10, with the owner's go), copied as they were recorded.

```
baseline window (UTC):
2026-12-10T12:41:07Z
2026-12-10T12:43:07Z
profile files changed during the 2-minute baseline (owner's Obsidian open, harness not running):
~/Library/Application Support/obsidian/WebStorage/QuotaManager
~/Library/Application Support/obsidian/WebStorage/QuotaManager-journal
--- run: node scripts/docs-shots/shoot.mjs (owner's Obsidian open)
✓ inbox-suggestions → docs/images/inbox-suggestions.png
✓ inbox-instructions → docs/images/inbox-instructions.png
vault unchanged
✓ inbox-hashi-preview → docs/images/inbox-hashi-preview.png
✓ review-document → docs/images/review-document.png
✓ garden-audit-report → docs/images/garden-audit-report.png
✓ moc-propose-proposal → docs/images/moc-propose-proposal.png
Hashi 0.33.4
6 written, 0 failed in 10.8 s
exit=0
wall-clock: 11 s
profile files changed during the run (find ~/Library/Application Support/obsidian -newer <marker set right before the run>):
(none)
tomo-docs-shots-* roots in $TMPDIR after the run: 0
--- container: docker run --rm --network none -v "$PWD":/w:ro -w /w --entrypoint node miyo-tomo:latest scripts/docs-shots/shoot.mjs
v22.23.4
docs-shots cannot run here; missing: a macOS host (this is linux); Obsidian at /Applications/Obsidian.app/Contents/MacOS/Obsidian (set OBSIDIAN_BIN for another path).
exit=2
```

What the lines show, per criterion:

| Criterion | Live part | Line |
|---|---|---|
| F3-AC1 | every registered picture written | six `✓` lines, `6 written, 0 failed`, `exit=0` |
| F3-AC2 | the owner's profile is not written while their Obsidian is open | `(none)` during the run, against two files that Obsidian itself changed in the two minutes before. The lines do not record a read, and they do not record that the owner's Obsidian was still running afterwards |
| F3-AC6 | nothing left after a normal end | `tomo-docs-shots-* roots in $TMPDIR after the run: 0` |
| F3-AC7 | the container stops at once | the container's message and `exit=2`; the repository was mounted read-only (`:ro`), so no file could change |
| F4-AC1 | Hashi downloaded from GitHub, version named | `Hashi 0.33.4` |
| F4-AC2 | no note changes while the preview is open | `vault unchanged` |
| F1-AC3, F3-AC3, F4-AC2 | the documents in Tomo's style, light theme, no cursor, tooltip, notice or status bar; the preview lists its actions | the six pictures in `docs/images/`, approved by the owner on 2026-12-10 |
| F6-AC1 | each picture next to the text that explains it | placement approved by the owner on 2026-12-10 |

Earlier live runs of Phase 3, as the spec README's Decisions Log records them (the single-picture runs in its last row):

- **T2.4 smoke run**: Obsidian 1.15.0 opened the empty temp vault, the layout got ready, plugins were on, it closed in 1.1 s, and the temp folder was gone.
- **T3.1**: the first live run failed with `app is not defined`. The plugin-trust reload raced the first evaluate; fixed in `36e66b3b`. The re-run wrote `inbox-suggestions.png` and exited 0. The fakes had passed before the fix: this is the kind of fault only a live run finds.
- **T3.2**: the first live run downloaded Hashi 0.33.4 and opened the preview, but one Escape did not close it: Escape cancels into Hashi's summary view. Fixed in `414e9faa` (two Escapes). The re-run printed `vault unchanged`, wrote the picture and exited 0.
- **T3.3**: two full runs, 6 of 6 written in 10.9 s and, after the polish fix `179f8cd7` (scrollbars, the empty band below a short note), in 10.5 s, each with `vault unchanged`.
- **Owner reviews**: the T3.1 picture accepted ("polish later"); at T3.3 the owner chose the scrollbar and empty-band fix; at T4.3 the owner approved all six pictures and their placement.

Also walked live: `--only` and `--keep` (F3-AC4, F7-AC1) in the single-picture runs of T3.1 and T3.2 (`--only inbox-suggestions --keep`, `--only inbox-hashi-preview --keep`: one picture taken, `Demo vault kept: <path>` printed, the kept vault listed afterwards); a failing picture (F3-AC5) in the first T3.1 run (`✗ inbox-suggestions: … app is not defined`, `0 written, 1 failed`, exit 1, no file written) and the first T3.2 run (`✗ inbox-hashi-preview: Timed out … close on Escape`, exit 1). The live part of F3-AC5 is narrower than the criterion: both failing runs took one picture with `--only`, so "takes the others" and "an existing file stays byte-identical" rest on the fakes. Not walked live, and resting on the fakes alone: an interrupt (the signal half of F3-AC6) and a failed Hashi download (F4-AC4).

## 5. KPIs

| KPI (PRD Success Metrics) | Result |
|---|---|
| Adoption: all 6 first-batch pictures in the docs; no unregistered file in `docs/images/` | **Met.** Six PNGs committed in `3df7f0b5`, each embedded once on its page (`test_pictures_are_embedded_with_alt_text`, `gaps::test_every_picture_is_on_the_page_the_prd_names`); `test_registry_is_complete` finds no unregistered PNG |
| Engagement: a full retake takes at most 5 minutes of wall-clock time, with no manual step | **Met, measured once.** T4.3: 10.8 s by the command, 11 s wall clock, one command. Not asserted by a test (perf runs are never gates) |
| Quality: 0 personal data from this feature | **Met for text.** The privacy scan over the demo content, `expected/` and a built vault is green. The PNGs are not scanned: they show the built vault and were reviewed by the owner |
| Quality: 0 changes to the owner's Obsidian profile or vaults | **Met for the profile, measured once** (T4.3: `(none)`). The owner's vaults were not measured: the command is handed no path of them (F3-AC2 tests) |
| Quality: every format change that alters a demo document fails the suite in the same pull request | **Met by test.** `test_demo_documents_match_expected` compares byte for byte, with no masking; one edited line fails for each of the six keys |
| Business impact: issue #41 step 7 closed | Step 7 is ticked in `docs/XDD/ideas/2026-11-01-docs-ia-plan.md` with this close-out. The issue itself closes with the pull request |

## 6. Validation

The whole suite, one invocation, on 2026-12-10 at `ca90ee61` (the gap tests committed) with the documentation edits of this task in the worktree:

```bash
./venv/bin/python -m pytest -q -rfEs --continue-on-collection-errors -p no:cacheprovider
```

```
3 failed, 12825 passed, 18 skipped, 1 warning, 1 error in 408.84s (0:06:48)
```

The three failures and the one error are the baseline of this branch, none in a file this spec touches:

```
FAILED tests/ide_bridge/test_configure_ide_bridge.py::test_install_smoke_ide_bridge_block_exists
FAILED tests/test_garden_audit_render.py::TestPropertyResidentFixLanguage::test_inline_resident_report_unaffected_findings_byte_identical_con7
FAILED tests/test_garden_audit_render.py::TestUnsupportedShapeSummaryLanguage::test_mixed_doc_body_resident_output_byte_identical_con7
ERROR tests/test_garden_audit_render_con3_byte_identity.py - subprocess.Calle...
```

The collection error is a `git show 68c4594:tomo/scripts/garden-audit-render.py` that this checkout cannot answer. The 18 skips are 14 live-Kado tests of `tests/test_review_integration.py` (opt-in), one voice-model test, and one each in `test_035_wire_schema_versioning.py`, `test_046_t6_2_docs.py`, `test_garden_audit_tomo_editor.py` and `test_note_eval_case.py`; none is in `tests/test_docs_shots.py` or `tests/test_048_close_out_gaps.py`.

The suite ran three times for this close-out, each with the same three failures and the same error. The first run (started before the documentation edits) gave `12825 passed, 18 skipped`; the second gave `12824 passed, 19 skipped`. That one extra skip was not identified: the run did not print skip reasons, and the third run, which did, did not repeat it.

`tests/test_note_instructions.py::test_deliver_failure_at_a_step_stops_every_later_step`, the known wall-clock flake, failed in none of the three runs.

Harness tests on their own: `node --test "tests/docs_shots/*.test.mjs"`, 223 passed, 0 failed (§1). Lint: `./venv/bin/ruff check tests/test_048_close_out_gaps.py`, all checks passed.

Documentation updated with this close-out: step 7 ticked and amended in `docs/XDD/ideas/2026-11-01-docs-ia-plan.md`; the maintainer page named in the repository tree of the root `README.md` (a plain path, as a link inside the fenced tree would not render) and linked in one line right after the tree; the Critical Documentation entry in `docs/ai/memory/memory.md`. `docs/README.md` is the reader index and got no link: the maintainer page is not reader material.

## 7. Open items

None blocks the spec. Recorded, not fixed here:

- **The pictures show the properties block with the raw `tomo` JSON.** Obsidian draws the nested `tomo` frontmatter object as JSON text. Owner decision: keep; it is what a user sees.
- **The 2000 px cap cuts long notes.** A picture never grows past a 2000 px viewport, so a document longer than that is cut at the bottom. Recorded at T3.1.
- **The pins of the README and PRIVACY claims check presence, not truth.** `test_maintainer_page_names_the_essentials` and `test_privacy_names_the_maintainer_tool` fail when a sentence is removed or doubled. They cannot tell whether the command still does what the sentence says.
- **F4-AC3 is covered by configuration only.** Nothing observes whether Hashi opens a connection in the demo vault.
- **The live half of two criteria was never walked**: an interrupt (F3-AC6) and a failed Hashi download (F4-AC4) (§4).
- **`tests/test_docs_shots.py` is about 2,350 lines.** A split along its task sections is a candidate.
- **The link checker exists twice** in that file: `test_maintainer_page_links_resolve` (T4.1) and `link_problems` (T4.2) each parse relative links on their own.
- **`launch.mjs`: a throwing `cdp.close()` skips `stopProcess`.** In `close()` both stand in one `try`; the `finally` still removes the dirs. Advisory.
- **`launch.mjs`: `started.once('error')`.** An advisory from the task reviews, carried over as named; not analysed here.
- **`test_docs_shots.py`: `os.killpg` after a timeout can raise `ProcessLookupError`** when the process group ended in between. A race in the test runner helper, never seen.
- **`tests/test_note_instructions.py::test_deliver_failure_at_a_step_stops_every_later_step` is a wall-clock flake**, unrelated to this spec (§6).
- **`docs/instructions-json.md:1195` still names the retired `[ ] Delete source` box.** The sentences in `README.md` and `docs/workflows/inbox.md` were fixed in `4ee74ed0` by owner decision; this one was left.
- **The gap tests pin the PRD's page list in a second place.** `PAGE_OF` in `tests/test_048_close_out_gaps.py` must be extended when a picture is added: a new registry entry without a row fails with `the PRD names no page for …`.
- **The child-process socket guard covers Python children only.** It works through `sitecustomize` on `PYTHONPATH`; a builder that started a non-Python program would not be seen. Today the parser is the only child.
