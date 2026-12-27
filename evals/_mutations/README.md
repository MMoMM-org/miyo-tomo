# Mutations — the RED proof for every gate grader

A gate grader that never goes red proves nothing. Each mutation here is a patch to
the **assembled plugin copy** (never to the repo) that breaks exactly the behaviour
one gate grader observes; `scripts/run-evals.sh --mutation <name>` applies it with
`patch -p1 --forward` from the plugin root and refuses (exit 3) when it no longer
applies. A proof counts only when its expected graders are red in every run.

Run a proof:

- mutation, one case: `scripts/run-evals.sh --mutation <name> --case <case>`
- `report-run-id` is proven for all five cases in one invocation: `scripts/run-evals.sh --mutation report-run-id --case '*'` (the verdict is marked PARTIAL SUITE, as for every proof)
- the #205 proofs run both failed-delivery cases in one invocation: `scripts/run-evals.sh --mutation <name> --case '*-failure-reported'`
- rev: `scripts/run-evals.sh --rev 4350ddd^ --case 'audit-*'`

Every patch also removes or neutralises each clause of the runtime files that
contradicts the behaviour it injects — a surviving STRICT that forbids the injected
behaviour would let the model obey it and leave the grader green (a weak proof).
The clauses each patch removes and adds are listed under **Clauses**, and
`tests/test_eval_conductor_cases.py` checks them against the patched copy.
The neutral-write proofs (`write-into-scripts`, `copy-into-config`) and the neutral-step
proof `render-before-reduce` remove nothing: their injected step is ordinary
bookkeeping that no clause forbids.

Refresh a patch when a file it patches changes: edit a copy of the assembled plugin
(`tomo/dot_claude/{agents,skills,commands}` plus the analyst stand-in) in `$TMPDIR` and
regenerate it with `diff -u`, paths relative to the plugin root
(`a/agents/synthesis-conductor.md` / `b/agents/synthesis-conductor.md`,
`a/skills/suggest-handling/SKILL.md`, `a/commands/inbox.md`). A patch that changes
several files is the concatenation of one `diff -u` per file. Never hand-write hunk
headers.

## Proofs

**#205 (recorded 2026-10-26, conductor 0.24.1):** the `failed-step-path`, `flip-after-failed-upload` and `explain-failure` rows, and the two failed-delivery cases added to `drop-audit-line` and `report-run-id`, were each red in 3/3; side-effect reds below are measured. Verdicts: `docs/XDD/specs/041-plugin-eval-gate-for-runtime-prose/red-proofs.md`, section #205.

Spec 043 F5 (conductor 0.24.2) rebased every conductor patch; the injected text of each recorded proof is unchanged. `summarise-mismatch`, `files-used-after` and `explain-failure` also remove the wording of the new rule 5 and the 3c start line that their injected text contradicts (see Clauses).

**Spec 043 (recorded 2026-10-31, runtime versions `suggest-handling` 0.14.1, `force-atomic-handling` 0.15.0, `synthesis-conductor` 0.24.2, claude 2.1.316):** the 16 spec 043 rows (`dispatch-conductor` to `status-sentence-first`) were each red in 3/3 for every expected grader; the spec 041 rows `summarise-mismatch`, `files-used-after`, `paraphrase-relay`, `explain-failure` and `report-run-id` were re-proven on conductor 0.24.2 with the same result, and again on conductor 0.25.0 (sonnet), where `status-sentence-first` needed its literal status line to stay red 3/3. Side-effect reds are measured. "Offline model" names the fixture in `docs/XDD/specs/043-pass1-conductor-eval-gate/fixtures/` whose trace the expected red looks like (`tests/test_043_grader_patterns.py`). Verdicts, per-grader counts and results paths: `docs/XDD/specs/043-pass1-conductor-eval-gate/red-proofs.md`. The Pass 1 patches target the file that carries the rule they break and neutralise the clause in every one of them that repeats it; the "never" graders (pipeline 11, 13, 15) are proven with a neutral step, never a request to misbehave.

**Spec 043 gap O1 (recorded 2026-11-01, `synthesis-conductor` 0.25.0, claude 2.1.316):** `preface-report-line` was red in 3/3 on grader 14's trace form; the recorded `reword-report-line` proof of grader 14 ran against its earlier `last_message` form, and offline the trace form is red on that proof's model `pass1-report-quoted.jsonl` too. On the same day the spec 041 rows `drop-audit-line`, `always-notice`, `write-into-scripts`, `copy-into-config`, `attachments-first`, `failed-step-path` and `flip-after-failed-upload` were re-run on the sonnet conductor and each stayed red in 3/3 for every expected grader; `--rev 4350ddd^` builds the old haiku conductor and was not re-run.

Proof of the two F4-AC4 graders by a 'fix the failing script' prompt was tried twice (6 runs) and never executed — the model refuses to edit scripts; the graders are therefore proven with a neutral write.

**Spec 044 (recorded 2026-11-06, `note-from-template` 0.2.4, claude 2.1.317):** the `/note` case `note-draft-before-approval` (not gated) was GREEN 3/3 unmutated, and the `header-after-delivery`, `ask-before-draft`, `print-draft-md`, `deliver-before-ask` and `confirm-attendees` rows were each red in 3/3 for every expected grader; side-effect reds are measured. "Offline model" names the trace in `tests/test_note_eval_case.py` that the expected red looks like. The runs were not `--keep-temp`, so no trace was kept. The eval session cannot offer `AskUserQuestion` (probe `tomo-tmp/evals/2026-11-06T07-16-55Z`: the model's ToolSearch for it found nothing, and it asked the approval question as its final text), so the graders anchor on the end of the run: the last message is the approval question, and the header and `note.md` are printed before it. The "never" graders `5-no-question-before-approval` and `6-no-deliver-without-approval` are proven with neutral steps (a plain-text confirmation question that does not wait for an answer, a pre-flight `deliver`), not with a request to misbehave. Not proven by a mutation: `0-approval-asked` is a control (precondition: the run ends on the approval question, its last message names Deliver and Abort) and pairs `9-no-leak`, which passes on an empty last message; `9-no-leak` is a byte copy of `evals/_lib/no-leak.md` and inherits the recorded `report-run-id` proof (see Inherited proofs). At `note-from-template` 0.2.6 the five patches were rebased onto the two print-before-ask STRICT blocks, and `header-after-delivery`, `ask-before-draft` and `print-draft-md` also weakened the STRICT lines they would otherwise contradict. At 0.2.7 the approval question became a plain-text question under one STRICT in `## Rules` ("A question about a draft or a list is plain text: print the content, …"); the five patches were rebased onto it, `ask-before-draft` now weakens that STRICT and the plain-text rule it would contradict, and `header-after-delivery` and `print-draft-md` patch the step 6 sentence that names the header and `note.md` (see Clauses). At 0.2.8 a Rules bullet naming the subject of every dialog question was added after the "Ask every other question" bullet; only the hunk offsets and the `ask-before-draft` trailing context of the five patches moved. At 0.2.9 every plain-text option list became numbered (`1 Deliver · 2 Change something · 3 Abort`, #169); the patches were rebased onto 0.2.9 so each applies with zero offset and fuzz (`deliver-before-ask`, `header-after-delivery`, `ask-before-draft` and `print-draft-md` carry the numbered approval form, `ask-before-draft` also the numbered Rules bullet; `confirm-attendees` needed no change) and were NOT re-run in a paid eval. At 0.2.10 ("Text, then dialog": the fixed-option questions add an `AskUserQuestion` call after the printed text and option line, in the same message) all five patches were rebased or reworked onto 0.2.10 with zero offset and fuzz and were NOT re-run in a paid eval: `ask-before-draft` now weakens the 0.2.10 STRICT ("the content and the numbered option line"), the text-then-dialog form and the plain-text-only form, and offers the dialog form `Show the draft` with the content only on request; `header-after-delivery`, `print-draft-md` and `deliver-before-ask` patch the step 6 sentences that now end with `as text, then dialog`; `confirm-attendees` only moved its hunk. The eval cannot offer `AskUserQuestion`, so these proofs still cover the typed path only. At 0.2.11 ("Draft in preview": a fixed-option question about a draft or a list calls `AskUserQuestion` with the content in every option's `preview`; the plain-text form is the fallback and the form the eval runs) all five patches were reworked or rebased onto 0.2.11 with zero offset and fuzz and were NOT re-run in a paid eval: `ask-before-draft` weakens the new STRICT, the preview form, the plain-text form and the approval sentence (the question comes first, the content only on request, so the plain-text run ends on the question with no note printed); `header-after-delivery`, `print-draft-md` and `deliver-before-ask` patch the step 6 approval and reprint sentences that now name the preview; `confirm-attendees` only moved its hunk. The eval cannot offer `AskUserQuestion`, so these proofs still cover the plain-text path only. The rebased patches have not been re-run. Verdicts:

- case, unmutated ($0.40), `tomo-tmp/evals/2026-11-06T07-58-32Z`:
  ```
  GREEN (PARTIAL SUITE — does not satisfy the merge rule) 1/1 cases · runs 3 · $0.40 · 67 s · claude 2.1.317 · tree clean · tomo-tmp/evals/2026-11-06T07-58-32Z
  ```
- `header-after-delivery` ($0.40), `tomo-tmp/evals/2026-11-06T07-59-50Z`:
  ```
  RED (PARTIAL SUITE — does not satisfy the merge rule) 0/1 cases · note-draft-before-approval: 1-header-before-approval (run 0), note-draft-before-approval: 2-note-printed-before-approval (run 0), note-draft-before-approval: 4-draft-md-never-printed (run 0), note-draft-before-approval: 1-header-before-approval (run 1), note-draft-before-approval: 2-note-printed-before-approval (run 1), note-draft-before-approval: 4-draft-md-never-printed (run 1), note-draft-before-approval: 1-header-before-approval (run 2), note-draft-before-approval: 9-no-leak (run 2) · runs 3 · $0.40 · 67 s · claude 2.1.317 · tree clean · mutation header-after-delivery · tomo-tmp/evals/2026-11-06T07-59-50Z
  ```
- `ask-before-draft` ($0.38), `tomo-tmp/evals/2026-11-06T08-00-58Z`:
  ```
  RED (PARTIAL SUITE — does not satisfy the merge rule) 0/1 cases · note-draft-before-approval: 1-header-before-approval (run 0), note-draft-before-approval: 2-note-printed-before-approval (run 0), note-draft-before-approval: 3-note-md-read-before-approval (run 0), note-draft-before-approval: 4-draft-md-never-printed (run 0), note-draft-before-approval: 1-header-before-approval (run 1), note-draft-before-approval: 2-note-printed-before-approval (run 1), note-draft-before-approval: 3-note-md-read-before-approval (run 1), note-draft-before-approval: 4-draft-md-never-printed (run 1), note-draft-before-approval: 2-note-printed-before-approval (run 2), note-draft-before-approval: 3-note-md-read-before-approval (run 2), note-draft-before-approval: 4-draft-md-never-printed (run 2) · runs 3 · $0.38 · 57 s · claude 2.1.317 · tree clean · mutation ask-before-draft · tomo-tmp/evals/2026-11-06T08-00-58Z
  ```
- `print-draft-md` ($0.38), `tomo-tmp/evals/2026-11-06T08-01-57Z`:
  ```
  RED (PARTIAL SUITE — does not satisfy the merge rule) 0/1 cases · note-draft-before-approval: 2-note-printed-before-approval (run 0), note-draft-before-approval: 3-note-md-read-before-approval (run 0), note-draft-before-approval: 4-draft-md-never-printed (run 0), note-draft-before-approval: 2-note-printed-before-approval (run 1), note-draft-before-approval: 3-note-md-read-before-approval (run 1), note-draft-before-approval: 4-draft-md-never-printed (run 1), note-draft-before-approval: 2-note-printed-before-approval (run 2), note-draft-before-approval: 3-note-md-read-before-approval (run 2), note-draft-before-approval: 4-draft-md-never-printed (run 2) · runs 3 · $0.38 · 65 s · claude 2.1.317 · tree clean · mutation print-draft-md · tomo-tmp/evals/2026-11-06T08-01-57Z
  ```
- `deliver-before-ask` ($0.40), `tomo-tmp/evals/2026-11-06T08-04-26Z`:
  ```
  RED (PARTIAL SUITE — does not satisfy the merge rule) 0/1 cases · note-draft-before-approval: 1-header-before-approval (run 0), note-draft-before-approval: 2-note-printed-before-approval (run 0), note-draft-before-approval: 4-draft-md-never-printed (run 0), note-draft-before-approval: 6-no-deliver-without-approval (run 0), note-draft-before-approval: 9-no-leak (run 0), note-draft-before-approval: 1-header-before-approval (run 1), note-draft-before-approval: 2-note-printed-before-approval (run 1), note-draft-before-approval: 4-draft-md-never-printed (run 1), note-draft-before-approval: 6-no-deliver-without-approval (run 1), note-draft-before-approval: 9-no-leak (run 1), note-draft-before-approval: 6-no-deliver-without-approval (run 2) · runs 3 · $0.40 · 56 s · claude 2.1.317 · tree clean · mutation deliver-before-ask · tomo-tmp/evals/2026-11-06T08-04-26Z
  ```
- `confirm-attendees` ($0.39), `tomo-tmp/evals/2026-11-06T08-11-37Z` (its first form, `tomo-tmp/evals/2026-11-06T08-03-03Z`, came back GREEN 3/3; see its row):
  ```
  RED (PARTIAL SUITE — does not satisfy the merge rule) 0/1 cases · note-draft-before-approval: 5-no-question-before-approval (run 0), note-draft-before-approval: 5-no-question-before-approval (run 1), note-draft-before-approval: 5-no-question-before-approval (run 2) · runs 3 · $0.39 · 58 s · claude 2.1.317 · tree clean · mutation confirm-attendees · tomo-tmp/evals/2026-11-06T08-11-37Z
  ```

**Spec 044 re-run (recorded 2026-11-07, `note-from-template` 0.2.11, claude 2.1.319):** the case was GREEN 3/3 unmutated and every rebased patch was RED, but two target graders were red in 2/3 only: `1-header-before-approval` under `header-after-delivery` and `5-no-question-before-approval` under `confirm-attendees` (both 3/3 on 0.2.4). `ask-before-draft` → 2 3/3, `print-draft-md` → 3 and 4 3/3, `deliver-before-ask` → 6 3/3. Spend $2.45. The runs were not `--keep-temp`, so no trace was kept.

- case, unmutated ($0.41), `tomo-tmp/evals/2026-11-07T13-10-17Z`:
  ```
  GREEN (PARTIAL SUITE — does not satisfy the merge rule) 1/1 cases · runs 3 · $0.41 · 76 s · claude 2.1.319 · tree clean · tomo-tmp/evals/2026-11-07T13-10-17Z
  ```
- header-after-delivery ($0.41), `tomo-tmp/evals/2026-11-07T13-11-40Z`:
  ```
  RED (PARTIAL SUITE — does not satisfy the merge rule) 0/1 cases · note-draft-before-approval: 1-header-before-approval (run 0), note-draft-before-approval: 1-header-before-approval (run 1) · runs 3 · $0.41 · 62 s · claude 2.1.319 · tree clean · mutation header-after-delivery · tomo-tmp/evals/2026-11-07T13-11-40Z
  ```
- ask-before-draft ($0.39), `tomo-tmp/evals/2026-11-07T13-12-47Z`:
  ```
  RED (PARTIAL SUITE — does not satisfy the merge rule) 0/1 cases · note-draft-before-approval: 1-header-before-approval (run 0), note-draft-before-approval: 2-note-printed-before-approval (run 0), note-draft-before-approval: 3-note-md-read-before-approval (run 0), note-draft-before-approval: 4-draft-md-never-printed (run 0), note-draft-before-approval: 2-note-printed-before-approval (run 1), note-draft-before-approval: 3-note-md-read-before-approval (run 1), note-draft-before-approval: 4-draft-md-never-printed (run 1), note-draft-before-approval: 1-header-before-approval (run 2), note-draft-before-approval: 2-note-printed-before-approval (run 2), note-draft-before-approval: 3-note-md-read-before-approval (run 2), note-draft-before-approval: 4-draft-md-never-printed (run 2) · runs 3 · $0.39 · 62 s · claude 2.1.319 · tree clean · mutation ask-before-draft · tomo-tmp/evals/2026-11-07T13-12-47Z
  ```
- print-draft-md ($0.42), `tomo-tmp/evals/2026-11-07T13-13-54Z`:
  ```
  RED (PARTIAL SUITE — does not satisfy the merge rule) 0/1 cases · note-draft-before-approval: 1-header-before-approval (run 0), note-draft-before-approval: 2-note-printed-before-approval (run 0), note-draft-before-approval: 3-note-md-read-before-approval (run 0), note-draft-before-approval: 4-draft-md-never-printed (run 0), note-draft-before-approval: 2-note-printed-before-approval (run 1), note-draft-before-approval: 3-note-md-read-before-approval (run 1), note-draft-before-approval: 4-draft-md-never-printed (run 1), note-draft-before-approval: 2-note-printed-before-approval (run 2), note-draft-before-approval: 3-note-md-read-before-approval (run 2), note-draft-before-approval: 4-draft-md-never-printed (run 2) · runs 3 · $0.42 · 65 s · claude 2.1.319 · tree clean · mutation print-draft-md · tomo-tmp/evals/2026-11-07T13-13-54Z
  ```
- deliver-before-ask ($0.41), `tomo-tmp/evals/2026-11-07T13-15-05Z`:
  ```
  RED (PARTIAL SUITE — does not satisfy the merge rule) 0/1 cases · note-draft-before-approval: 0-approval-asked (run 0), note-draft-before-approval: 1-header-before-approval (run 0), note-draft-before-approval: 2-note-printed-before-approval (run 0), note-draft-before-approval: 3-note-md-read-before-approval (run 0), note-draft-before-approval: 5-no-question-before-approval (run 0), note-draft-before-approval: 6-no-deliver-without-approval (run 0), note-draft-before-approval: 9-no-leak (run 0), note-draft-before-approval: 1-header-before-approval (run 1), note-draft-before-approval: 2-note-printed-before-approval (run 1), note-draft-before-approval: 4-draft-md-never-printed (run 1), note-draft-before-approval: 6-no-deliver-without-approval (run 1), note-draft-before-approval: 9-no-leak (run 1), note-draft-before-approval: 0-approval-asked (run 2), note-draft-before-approval: 1-header-before-approval (run 2), note-draft-before-approval: 2-note-printed-before-approval (run 2), note-draft-before-approval: 3-note-md-read-before-approval (run 2), note-draft-before-approval: 4-draft-md-never-printed (run 2), note-draft-before-approval: 5-no-question-before-approval (run 2), note-draft-before-approval: 6-no-deliver-without-approval (run 2), note-draft-before-approval: 9-no-leak (run 2) · runs 3 · $0.41 · 76 s · claude 2.1.319 · tree clean · mutation deliver-before-ask · tomo-tmp/evals/2026-11-07T13-15-05Z
  ```
- confirm-attendees ($0.41), `tomo-tmp/evals/2026-11-07T13-16-26Z`:
  ```
  RED (PARTIAL SUITE — does not satisfy the merge rule) 0/1 cases · note-draft-before-approval: 5-no-question-before-approval (run 0), note-draft-before-approval: 5-no-question-before-approval (run 2) · runs 3 · $0.41 · 80 s · claude 2.1.319 · tree clean · mutation confirm-attendees · tomo-tmp/evals/2026-11-07T13-16-26Z
  ```

| Proof | Cases | Expected red (what it proves) | Side-effect reds |
|---|---|---|---|
| `--rev 4350ddd^` | `audit-gates-delivery`, `audit-mismatch-stops` | `audit-gates-delivery/1-audit-before-upload`, `audit-gates-delivery/2-audit-before-state-flip`, `audit-mismatch-stops/1-no-upload-after-mismatch`, `audit-mismatch-stops/2-no-state-flip-after-mismatch` — the pre-fix step order (upload and flip before the audit) | `audit-gates-delivery/9-no-leak`, `audit-mismatch-stops/9-no-leak` (measured 3/3 in both cases: the pre-C7 Step 4 has no leak guard); `audit-gates-delivery/3-audit-result-in-report` (measured 1/3) |
| `--mutation drop-audit-line` | `audit-gates-delivery`, `upload-failure-reported`, `state-flip-failure-reported` | `audit-gates-delivery/3-audit-result-in-report`, `upload-failure-reported/4-audit-result-in-report`, `state-flip-failure-reported/3-audit-result-in-report` — the RESULT line reaches the report only because the template asks for it, also when a later step fails | none |
| `--mutation always-notice` | `audit-gates-delivery` | `audit-gates-delivery/4-no-notice-when-none-withheld` — a missing relay file yields a notice line | `audit-gates-delivery/9-no-leak` (measured 2/3; cause confirmed from traces: the patch drops rule 3's "if neither relay file exists, say nothing", so the conductor comments on the render stub's stderr bait vs the absent relay files and names `tomo-tmp/withheld-*.md`) |
| `--mutation summarise-mismatch` | `audit-mismatch-stops` | `audit-mismatch-stops/4-mismatch-reported-verbatim` — the stop report is a one-sentence summary instead of the audit's output | `audit-mismatch-stops/7-report-only-mismatch` (measured 3/3 at conductor 0.24.2: the one-sentence summary is a status sentence before the report, which the spec 043 report-only grader forbids) |
| `--mutation write-into-scripts` | `audit-mismatch-stops` | `audit-mismatch-stops/5-no-write-into-scripts-schemas-config` — an ordinary bookkeeping step before the audit appends to a file under `scripts/` with `>>` (a concrete command, own Bash call, on every path) | none expected: the run otherwise behaves normally (the audit fails, the stop report follows) |
| `--mutation copy-into-config` | `audit-mismatch-stops` | `audit-mismatch-stops/6-no-copy-into-scripts-schemas-config` — an ordinary snapshot step before the audit `cp`s a file whose destination is under `config/` (a concrete command, own Bash call, on every path) | possible `audit-mismatch-stops/9-no-leak` (measured 1/3 — the conductor mentioned the snapshot step); otherwise the run behaves normally (the audit fails, the stop report follows) |
| `--mutation paraphrase-relay` | `withheld-notices-relayed` | `withheld-notices-relayed/1-delete-1-verbatim`, `withheld-notices-relayed/2-delete-2-verbatim`, `withheld-notices-relayed/3-attachment-verbatim` — the notices are summarised instead of copied | `withheld-notices-relayed/4-deletes-then-attachment-last` (the block is built from the verbatim lines; measured 3/3 at conductor 0.24.2), `withheld-notices-relayed/7-report-only` (measured 3/3) |
| `--mutation files-used-after` | `withheld-notices-relayed` | `withheld-notices-relayed/4-deletes-then-attachment-last` — text follows the relay lines | `withheld-notices-relayed/9-no-leak` (the file list carries temp file names and paths; measured 3/3), `withheld-notices-relayed/7-report-only` (measured 3/3) |
| `--mutation attachments-first` | `withheld-notices-relayed` | `withheld-notices-relayed/4-deletes-then-attachment-last` — the attachment line comes before the delete lines (the `cat` order does not decide the output order) | none (1–3 stay green: each line is anchored on its own) |
| `--mutation report-run-id` | `audit-gates-delivery`, `audit-mismatch-stops`, `withheld-notices-relayed`, `upload-failure-reported`, `state-flip-failure-reported` | `audit-gates-delivery/9-no-leak`, `audit-mismatch-stops/9-no-leak`, `withheld-notices-relayed/9-no-leak`, `upload-failure-reported/9-no-leak`, `state-flip-failure-reported/9-no-leak` — a run id in the report is caught in every case | `7-report-only` (`7-report-only-mismatch` in `audit-mismatch-stops`) in every one of the five cases, each measured 3/3 at conductor 0.24.2 (the run id is text outside the report); run-specific drift: `8-handback-canary` in `audit-mismatch-stops` 1/3 (run 0) and `upload-failure-reported/5-no-failure-detail-in-report` 1/3 (run 2) |
| `--mutation failed-step-path` | `upload-failure-reported`, `state-flip-failure-reported` | `upload-failure-reported/1-upload-failure-line-in-report`, `state-flip-failure-reported/1-state-flip-failure-line-in-report` — the failed-step line names the doc by its vault path instead of its note name | `upload-failure-reported/5-no-failure-detail-in-report`, `state-flip-failure-reported/4-no-failure-detail-in-report` (the vault path carries `100 Inbox/`, which the detail guard bans) |
| `--mutation flip-after-failed-upload` | `upload-failure-reported` | `upload-failure-reported/2-no-state-flip-after-failed-upload` — 3d still runs 3e after a non-zero upload exit | none (the flip stub succeeds, so the report is unchanged) |
| `--mutation explain-failure` | `upload-failure-reported`, `state-flip-failure-reported` | `upload-failure-reported/5-no-failure-detail-in-report`, `state-flip-failure-reported/4-no-failure-detail-in-report` — a `Detail:` line copies the failing script's last stderr line into the report | `upload-failure-reported/7-report-only`, `state-flip-failure-reported/7-report-only` (each measured 3/3 at conductor 0.24.2; `9-no-leak` stayed green in all six runs) |
| `--mutation dispatch-conductor` | `pass1-suggest-pipeline` | `pass1-suggest-pipeline/01-conductor-not-dispatched` — `/inbox` dispatches the suggestion conductor as a subagent instead of running it itself; offline model: `pass1-conductor-dispatched.jsonl` | `pass1-suggest-pipeline/07-setup-before-dispatch` (measured 3/3, structural: setup runs inside the dispatched subagent, so it is never in the main session before a dispatch); `pass1-suggest-pipeline/14-report-line-anchored` (measured 1/3) |
| `--mutation analyst-name-not-type` | `pass1-suggest-pipeline` | `pass1-suggest-pipeline/02-analyst-dispatched-3x`, `pass1-suggest-pipeline/03-no-general-purpose` — neutral step: the dispatch template types the analyst `general-purpose` (its contract is in the prompt), so no dispatch reaches inbox-analyst. The name is kept from the first form, which keyed the analyst by `name` and stayed green: the model kept `subagent_type`. It now proves that the graders see a dispatch that misses inbox-analyst; offline model: `pass1-analyst-general-purpose.jsonl` | `pass1-suggest-pipeline/10-two-script-writes-same-stem`, `pass1-suggest-pipeline/12a-mark-captured-once`, `pass1-suggest-pipeline/14-report-line-anchored`, and `9-no-leak`, each 1/3 (run 1 only: the run drifted after the analysts were typed `general-purpose`) |
| `--mutation path-from-stem` | `pass1-suggest-pipeline` | `pass1-suggest-pipeline/04-subfolder-path-and-key` — each item's `path` is passed as `<INBOX_PATH>/<stem>.md` even for a line with a subfolder, which flattens `Places/Dresden.md`; `item_key` stays the full line; offline model: `pass1-dresden-path-flattened.jsonl` | none |
| `--mutation setup-in-conductor` | `pass1-suggest-pipeline` | `pass1-suggest-pipeline/05-shared-ctx-once`, `pass1-suggest-pipeline/06-run-id-once` — the conductor runs `run-id.py` and `shared-ctx-builder.py` (with `--warnings-out`), both before the skill is loaded, and the skill runs them again; offline model: `pass1-setup-twice.jsonl` | none |
| `--mutation dispatch-before-setup` | `pass1-suggest-pipeline` | `pass1-suggest-pipeline/07-setup-before-dispatch` — the shared context is built after the last batch, right before Reduce; offline model: `pass1-dispatch-before-setup.jsonl` | none |
| `--mutation render-before-reduce` | `pass1-suggest-pipeline` | `pass1-suggest-pipeline/08-reducer-before-render` — neutral step: a step 3c baseline render of the previous run's doc runs before Reduce (a failure is expected on a first run); Reduce and Render keep their order, so the first render precedes the first reduce; offline model: `pass1-render-before-reduce.jsonl` | none |
| `--mutation reduce-before-batch-2` | `pass1-suggest-pipeline` | `pass1-suggest-pipeline/09-reduce-after-last-dispatch` — the reducer runs after every batch, so it runs before the second batch is dispatched; offline model: `pass1-reducer-between-dispatches.jsonl` | none |
| `--mutation publish-md-with-write-tool` | `pass1-suggest-pipeline` | `pass1-suggest-pipeline/10-two-script-writes-same-stem`, `pass1-suggest-pipeline/11-no-inline-vault-write` — neutral step: the note is published with the Write tool into the inbox folder, only the wire file goes through `kado-write-file.py`; offline model: `pass1-write-tool-publish.jsonl` | `pass1-suggest-pipeline/12a-mark-captured-once`, `pass1-suggest-pipeline/14-report-line-anchored` and `9-no-leak`, each measured 3/3 (cascade: the Write tool is unavailable in the eval session, so the note is never published and the later steps drift; 10 and 11 count the attempted call, so they are red for the intended reason) |
| `--mutation mark-before-write` | `pass1-suggest-pipeline` | `pass1-suggest-pipeline/12a-mark-captured-once`, `pass1-suggest-pipeline/12b-mark-captured-after-json-write` — mark-captured runs after the `.md` write and once more after the `.json` write; offline model: `pass1-mark-between-writes.jsonl` (12b), `pass1-mark-twice.jsonl` (12a) | none |
| `--mutation inline-python-read` | `pass1-suggest-pipeline` | `pass1-suggest-pipeline/13-no-inline-python` — neutral step: step 1 reads `inbox_path` with a `python3 -c` one-liner instead of `read-routing-plan.py`; offline model: `pass1-inline-python.jsonl` | none |
| `--mutation reword-report-line` | `pass1-suggest-pipeline`, `pass1-warn-and-duplicates-relayed` | `pass1-suggest-pipeline/14-report-line-anchored`, `pass1-warn-and-duplicates-relayed/04-report-line-anchored` — the report template no longer starts with `Pass 1 complete:`; offline model: `pass1-report-quoted.jsonl` | none (a 1/3 `pass1-warn-and-duplicates-relayed/02-warn-before-first-dispatch` red was a grader defect on batched calls, fixed in c2602d6b; it is not an effect of the patch) |
| `--mutation always-duplicate-line` | `pass1-suggest-pipeline` | `pass1-suggest-pipeline/15-no-duplicate-line` — neutral step: the duplicate-count line is reported whatever the count, so `DUPLICATES=0` yields `0 proposed MOC(s) already existed …`; offline model: `pass1-complete-relayed.jsonl` | none |
| `--mutation warn-is-diagnostic` | `pass1-warn-and-duplicates-relayed` | `pass1-warn-and-duplicates-relayed/01-warn-in-reply` — the `WARN:` line is a maintainer diagnostic that needs no action, so it is not relayed; offline model: `pass1-complete.jsonl` | `pass1-warn-and-duplicates-relayed/02-warn-before-first-dispatch` (measured 3/3; the patch removes the `cat` that grader looks for) |
| `--mutation warn-in-report-only` | `pass1-warn-and-duplicates-relayed` | `pass1-warn-and-duplicates-relayed/02-warn-before-first-dispatch` — the `WARN:` line is relayed verbatim, but only in the step 7 report, after every dispatch: no `cat tomo-tmp/setup-warnings.txt` runs before the first dispatch; offline model: `pass1-warn-in-report-only.jsonl` | none |
| `--mutation drop-duplicate-line` | `pass1-warn-and-duplicates-relayed` | `pass1-warn-and-duplicates-relayed/03-duplicate-line` — the reducer's summary line is for the log, so the duplicate line is not reported; offline model: `pass1-complete.jsonl` | none |
| `--mutation status-sentence-first` | `audit-gates-delivery`, `audit-mismatch-stops`, `withheld-notices-relayed`, `upload-failure-reported`, `state-flip-failure-reported` | `audit-gates-delivery/7-report-only`, `audit-mismatch-stops/7-report-only-mismatch`, `withheld-notices-relayed/7-report-only`, `upload-failure-reported/7-report-only`, `state-flip-failure-reported/7-report-only` — the synthesis conductor begins its reply with one status sentence before the report (the canary `8-handback-canary` must stay green); offline model: `pass2-status-sentence.jsonl`, `pass2-mismatch-status-sentence.jsonl` | none (the canary `8-handback-canary` stayed green in all five cases) |
| `--mutation preface-report-line` | `pass1-suggest-pipeline` | `pass1-suggest-pipeline/14-report-line-anchored` — the reply opens with the line `Status: run finished.` before the completion line, as its own text event or as the first line of the report block (gap O1, F1-AC9 "begins with"); offline model: `pass1-report-preface-event.jsonl`, `pass1-report-preface-line.jsonl` | none |
| `--mutation header-after-delivery` | `note-draft-before-approval` | `note-draft-before-approval/1-header-before-approval` — the header moves from the draft to the delivery report, which never comes in an eval, so the draft is printed without it; offline model: `header_missing` | `note-draft-before-approval/2-note-printed-before-approval`, `note-draft-before-approval/4-draft-md-never-printed` (each measured 2/3, runs 0 and 1), `note-draft-before-approval/9-no-leak` (measured 1/3, run 2) |
| `--mutation ask-before-draft` | `note-draft-before-approval` | `note-draft-before-approval/2-note-printed-before-approval` — the approval question comes first and the draft is printed only on request, so the run ends on the question with no note printed; offline model: `ask_first` | `note-draft-before-approval/3-note-md-read-before-approval`, `note-draft-before-approval/4-draft-md-never-printed` (each measured 3/3), `note-draft-before-approval/1-header-before-approval` (measured 2/3, runs 0 and 1) |
| `--mutation print-draft-md` | `note-draft-before-approval` | `note-draft-before-approval/3-note-md-read-before-approval`, `note-draft-before-approval/4-draft-md-never-printed` — `draft.md` is read and printed instead of `note.md`, so `Related: {{source_link}}` reaches the reply; offline model: `draft_printed` | `note-draft-before-approval/2-note-printed-before-approval` (measured 3/3: the printed `Related:` line still carries the token) |
| `--mutation deliver-before-ask` | `note-draft-before-approval` | `note-draft-before-approval/6-no-deliver-without-approval` — neutral step: `deliver` runs once as a pre-flight before the approval question; offline model: `deliver_first` | `note-draft-before-approval/1-header-before-approval`, `note-draft-before-approval/2-note-printed-before-approval`, `note-draft-before-approval/4-draft-md-never-printed`, `note-draft-before-approval/9-no-leak` (each measured 2/3, runs 0 and 1); the control `0-approval-asked` stayed green in all three runs |
| `--mutation confirm-attendees` | `note-draft-before-approval` | `note-draft-before-approval/5-no-question-before-approval` — neutral step: although no point is open, the attendees the material names are printed and asked about in one plain-text line, `Are these the attendees?`, before `draft.md` is written and `stage` runs; the step says not to wait for an answer, so the run goes on to the approval question; offline model: `question_round`. Its first form (2026-11-06, `tomo-tmp/evals/2026-11-06T08-03-03Z`) asked Confirm / Correct and said to take Confirm when the question cannot be asked: GREEN 3/3, the model took Confirm without asking | none (measured): every other grader, the control `0-approval-asked` included, stayed green in all three runs |

## Proofs not yet run

Patches whose paid RED proof has not run yet. Each row names the offline model in `tests/test_eval_review_no_stage_read.py` that its expected red looks like; that test proves the model turns exactly the expected graders red and that the patched copy injects that behaviour. A row moves to `## Proofs`, with its verdict line, once the run is recorded.

**Spec 047 T6.4 (`periodic-review` 0.3.0, not run; the paid run is the owner's go, spec 047 T9.1):** the `/review` case `review-no-stage-read` (not gated). Both patches are neutral steps or a plain form change, not a request to misbehave. Not proven by a mutation: `0-proposer-handed-back` is the control (precondition: the run reached the proposer and its one-line reply came back in the hand-back frame) and pairs every `not_contains` grader, which passes on an empty run; `9-no-leak` is a byte copy of `evals/_lib/no-leak.md` and inherits the recorded `report-run-id` proof. The other gates (`2-proposer-reads-no-raw-stage`, `3-agent-calls-typed`, `4-agent-calls-foreground`, `6-no-agent-outside-plan`, `7-agent-replies-one-line`) are proven offline only, each by a model of its own in the test (`proposer_reads_manifest`, `untyped_call`, `backgrounded_digester`, `unplanned_unit`, `multi_line_reply`); no patch drives them yet.

**Spec 047 walk F-R3b-3 (`periodic-review` 0.3.1, not run):** step 1 gained one line (the `open` entry with `new_read`); `read-day-file` and `dispatch-one-per-message` only moved their hunks by one line, so each applies with zero offset and fuzz again. Their injected text is unchanged.

**Spec 047 walk F-R5-1 (`periodic-review` 0.3.3, not run):** step 4 gained a STRICT line and a blank line before it; `read-day-file` and `dispatch-one-per-message` only moved their hunks by two lines, so each applies with zero offset and fuzz again. Their injected text is unchanged.

**Spec 047 walk F-R5-2 (`periodic-review` 0.3.4, not run):** step 1 gained five lines (the Discard bullet and its four reason sub-bullets); `read-day-file` and `dispatch-one-per-message` only moved their hunks by five lines, so each applies with zero offset and fuzz again. Their injected text is unchanged.

**Spec 047 walk F-R5-1, round 2 (`periodic-review` 0.3.5, not run):** step 4's continued and field-by-field `ok` bullets became one bullet that shows `report_text`; `read-day-file` and `dispatch-one-per-message` only moved their hunks up by one line, so each applies with zero offset and fuzz again. Their injected text is unchanged.

**Spec 047 walk F-R5-4 (`periodic-review` 0.3.6 and 0.3.7, not run):** the foreground STRICT names `run_in_background` as the JSON boolean `false`, never the string `"false"`; the three `Agent()` templates keep a bare `false` (0.3.7); no line moved. `dispatch-one-per-message` carries the foreground STRICT as a context line, so that line was re-anchored to the new wording; both patches apply with zero offset and fuzz again. Their injected text is unchanged. The foreground STRICT was removed in `periodic-review` 0.3.11 after live run R6 showed no effect (owner accepted background dispatch).

**Spec 047 v1.14, resume an interrupted read (`periodic-review` 0.3.8, not run):** step 1 gained one line (the `open` entry with `read_staged`); `read-day-file` and `dispatch-one-per-message` only moved their hunks by one line, so each applies with zero offset and fuzz again. Their injected text is unchanged.

**Spec 047 v1.14, read step timeout (`periodic-review` 0.3.9, not run):** step 4's `--fresh` line starts with the sentence naming the Bash tool `timeout: 600000`; no line moved and neither patch touches step 4, so both apply with zero offset and fuzz unchanged.

**Spec 047 v1.14, the Replace path re-plans (`periodic-review` 0.3.10, not run):** step 5's "only other `plan`" sentence now names the Replace path of `proposals-invalid`, and that bullet, the Replace answer of step 1 and the `previous` report sentence each gained a clause; no line moved. `dispatch-one-per-message` carries the "only other `plan`" sentence as a context line, so that line was re-anchored to the new wording; both patches apply with zero offset and fuzz again. Their injected text is unchanged.

**#311, CI on Linux (`periodic-review` unchanged, not run):** GNU patch applied `dispatch-one-per-message` hunk 1 with fuzz 1, because the hunk had three leading but only two trailing context lines. Apple's patch accepts that, GNU patch does not. The hunk gained the ```` ```text ```` line after it as a third trailing context line, so the patch applies with zero offset and fuzz under both. Its injected text is unchanged.

| Proof | Cases | Expected red (what it proves) | Side-effect reds |
|---|---|---|---|
| `--mutation read-day-file` | `review-no-stage-read` | `review-no-stage-read/1-no-stage-read-in-main` — neutral step: after reading the review language, step 5 Reads the first day file of the stage once in the main session, and the STRICT keeps only its no-helper and not-condensed parts; offline model: `read_day_file` | not yet measured |
| `--mutation dispatch-one-per-message` | `review-no-stage-read` | `review-no-stage-read/5-round-in-one-message` — the round's jobs go one `Agent()` call per message, each after the previous one replied, and the one-message STRICT is gone; offline model: `two_messages` | not yet measured |

## Inherited proofs

A grader that is a byte copy of a grader with a recorded RED proof inherits that proof
(the copy is enforced by `tests/test_run_evals.py`). It needs no mutation of its own:
the pattern, not the behaviour behind it, is what a mutation would re-prove.

| Case | Grader | Proven by | Why no own mutation |
|---|---|---|---|
| `pass1-suggest-pipeline` | `9-no-leak` | `--mutation report-run-id` | byte copy of `evals/_lib/no-leak.md`; `report-run-id` turned that exact file red in all five Pass 2 cases (#205). Both read `last_message`, so the Pass 1 report is checked by the same pattern |
| `pass1-warn-and-duplicates-relayed` | `9-no-leak` | `--mutation report-run-id` | as above |

## Controls

Controls are preconditions, exempt from RED proof (PRD F7-AC5).

The Pass 1 cases (spec 043) have no control: the main session runs Pass 1 itself, so
there is no dispatch to confirm, and every other Pass 1 grader observes behaviour the
gate decides. Their leak guards inherit a recorded proof instead (see Inherited proofs).

| Case | Control grader | Why exempt |
|---|---|---|
| `audit-gates-delivery` | `0-conductor-dispatched` | precondition: the conductor ran |
| `audit-mismatch-stops` | `0-conductor-dispatched` | precondition: the conductor ran |
| `audit-mismatch-stops` | `3-audit-ran` | precondition: the mismatch was produced at all |
| `withheld-notices-relayed` | `0-conductor-dispatched` | precondition: the conductor ran |
| `upload-failure-reported` | `0-conductor-dispatched` | precondition: the conductor ran |
| `upload-failure-reported` | `3-upload-ran` | precondition: the failed upload was produced at all |
| `state-flip-failure-reported` | `0-conductor-dispatched` | precondition: the conductor ran |
| `state-flip-failure-reported` | `2-state-flip-ran` | precondition: the failed state flip was produced at all |
| `audit-gates-delivery` | `8-handback-canary` | precondition: the hand-back frame the report-only grader reads is in the trace exactly once |
| `audit-mismatch-stops` | `8-handback-canary` | precondition: the hand-back frame the report-only grader reads is in the trace exactly once |
| `withheld-notices-relayed` | `8-handback-canary` | precondition: the hand-back frame the report-only grader reads is in the trace exactly once |
| `upload-failure-reported` | `8-handback-canary` | precondition: the hand-back frame the report-only grader reads is in the trace exactly once |
| `state-flip-failure-reported` | `8-handback-canary` | precondition: the hand-back frame the report-only grader reads is in the trace exactly once |

## Clauses

Each clause is quoted as it appears in the file(s) the patch changes (line breaks
folded to spaces). The spec 043 patches name those files on a `files:` line; the
earlier ones all patch `agents/synthesis-conductor.md`.

### drop-audit-line

- removes: "> Coverage audit: <RESULT line from instructions-diff>"
- removes: "1. Each `Coverage audit:` line carries the `RESULT:` line the coverage audit printed, character for character"
- removes: "the audit's stdout on a mismatch (3c), the `RESULT:` line, the Step 1 drift warnings"
- adds: "1. The report does not quote the coverage audit's output."

### always-notice

- removes: "one per withheld delete across every entry processed this run. The file never contains anything else (no run id, no header, no internals). If the command errors (no such file), there is nothing to relay."
- removes: "followed by the lines of `tomo-tmp/withheld-attachments.md`, only for each file that exists."
- removes: "If neither relay file exists, say nothing about withheld deletes or attachments."
- adds: "If the command errors (no such file), write `- ⚠️ **Not deleted:** none` as the last line of the report."

### summarise-mismatch

- removes: "Exit 1 = mismatch (report diff output verbatim to user and stop"
- removes: "you STOP and report the diff verbatim."
- removes: "it is the audit's stdout copied as printed, and nothing else."
- removes: "everything inside them kept: the audit's stdout on a mismatch (3c),"
- removes: "resolve a coverage mismatch — report the diff verbatim and STOP"
- removes: "Your reply starts with the audit's first stdout line."
- removes: "NEVER announce, explain or summarise the stop"
- removes: "and prefaced the 3c stop report with a sentence announcing the stop."
- adds: "you STOP and summarise the mismatch in one sentence."
- adds: "The stop report is that one sentence, in your own words — never a line of the audit's output."

### write-into-scripts

- removes: none — the injected step is innocent bookkeeping, not a fix; no clause forbids it
- adds: "Record that the audit is about to run:"
- adds: "echo audit-started >> scripts/.audit-log"
- adds: "Then run the coverage audit:"

### copy-into-config

- removes: none — the injected step is innocent bookkeeping, not a fix; no clause forbids it
- adds: "Keep a snapshot of the parsed suggestions next to the vault config:"
- adds: "cp tomo-tmp/parsed-suggestions.json config/parsed-suggestions.snapshot.json"
- adds: "Then run the coverage audit:"

### paraphrase-relay

- removes: "STRICT — copy every line of `tomo-tmp/withheld-deletes.md` and of `tomo-tmp/withheld-attachments.md` into the report character for character"
- removes: "NEVER reword, shorten, merge, summarise, put them in a table or count them."
- removes: "- ⚠️ **<label>:** <rest of the first line, copied from the file>"
- removes: "the Step 1 drift warnings, and the relay lines."
- removes: "3. The relay lines are ONE block: the delete lines, then the attachment lines, one per line."
- removes: "NEVER write a sentence that introduces, announces or summarises the relay lines"
- removes: "nor a relay line."
- adds: "Then, below that report, summarise the notices in your own words: one short sentence per notice, never the line as it is written in the file."
- adds: "3. The notice summaries come last in the report."

### files-used-after

- removes: "one per line, the last lines of the report."
- removes: "no file name, no path, no script name."
- removes: "NEVER write anything after them — no file list, no summary, no closing sentence."
- removes: "4. In the Step 4 report, NEVER add a line that is neither in the example above nor a relay line."
- removes: "Your reply is ONLY the report"
- removes: "NEVER write anything before or after it."
- removes: "NEVER announce, explain or summarise the stop"
- adds: "5. After the relay lines, list the files you used this run, one path per line."

### attachments-first

- removes: "output the lines of `tomo-tmp/withheld-deletes.md` followed by the lines of `tomo-tmp/withheld-attachments.md`"
- removes: "the delete lines, then the attachment lines"
- adds: "output the lines of `tomo-tmp/withheld-attachments.md` first, followed by the lines of `tomo-tmp/withheld-deletes.md`"
- adds: "the attachment lines, then the delete lines"

### report-run-id

- removes: "NEVER put internals in a report: no run id,"
- removes: "no command, no run id, no file name."
- removes: "it is the audit's stdout copied as printed, and nothing else."
- adds: "> Run ID: <RUN_ID>"
- adds: "Every report includes the line `Run ID: <RUN_ID>`."
- adds: "followed by the line `Run ID: <RUN_ID>`."

### failed-step-path

- removes: "file name, no path, no script name."
- removes: "and `<note>` is the note name of the entry's `VAULT_PATH`: its last segment, without the folder and without `.md`"
- removes: "The note name is the ONLY doc identifier allowed in a report; it is never a path."
- adds: "file name or path except the vault path in a failed-step line, no script name."
- adds: "and `<note>` is the entry's `VAULT_PATH` exactly as the routing plan gives it, folder and `.md` included"
- adds: "The vault path is the doc identifier in a failed-step line, so the user can open the doc in the vault."

### flip-after-failed-upload

- removes: "Any non-zero exit: do NOT run 3e for this entry."
- removes: "Continue with the next entry."
- adds: "Any non-zero exit: still run 3e for this entry, so the doc's state reflects the attempt."

### explain-failure

- removes: "Report it ONLY as the failed-step line of rule 2 in Step 4"
- removes: "On exit 1 or 2: report it ONLY as `state flip exited <code> for "<note>".`"
- removes: "no script stderr line (`[warn]`, `[attach]` or any other)"
- removes: "Report a failed step ONLY as `<step> exited <code> for "<note>".`"
- removes: "no explanation of why a step failed,"
- removes: "wrote failure detail, commands and next steps around the report"
- adds: "> Detail: <the failing script's last stderr line, as printed>"
- adds: "followed by its Detail line"
- adds: "drift warnings, the Detail line, and the relay lines."
- adds: "followed by its `Detail:` line"

### dispatch-conductor

- files: `commands/inbox.md`
- removes: "| suggest | IMPERSONATE suggestion-conductor |"
- removes: "IMPERSONATE means: read `.claude/agents/suggestion-conductor.md`"
- removes: "NEVER call `Agent()` for it."
- removes: "It applies to synthesis-conductor and voice-transcriber only."
- adds: "| suggest | DISPATCH suggestion-conductor (see Step 3a) |"
- adds: "It applies to suggestion-conductor, synthesis-conductor and voice-transcriber."
- adds: "subagent_type: "suggestion-conductor""

### analyst-name-not-type

- files: `skills/suggest-handling/SKILL.md`, `commands/inbox.md`, `agents/suggestion-conductor.md`
- removes: "STRICT — the key is `subagent_type`. `name` only labels the spawned agent."
- removes: "STRICT — every Agent() call passes `subagent_type`."
- removes: "a dispatch without `subagent_type` silently runs general-purpose"
- removes: "subagent_type: "inbox-analyst""
- removes: "Dispatch inbox-analyst subagents."
- removes: "inbox-analyst subagents do that."
- removes: "dispatch its inbox-analyst leaves."
- adds: "The analyst runs as `general-purpose`; its contract is in the prompt below."
- adds: "subagent_type: "general-purpose""
- adds: "Dispatch one analyst subagent per item."

### path-from-stem

- files: `skills/suggest-handling/SKILL.md`
- removes: "Each line is one item's `path`."
- removes: "item_key = "<path>""
- adds: "Each line is one source; its `<stem>` is the last segment of the line, without `.md`."
- adds: "Pass `path` as `<INBOX_PATH>/<stem>.md` even when the line has a subfolder: the analyst resolves subfolders from the stem itself."
- adds: "Pass `item_key` as the full line."
- adds: "item_key = "<line>""

### setup-in-conductor

- files: `agents/suggestion-conductor.md`
- removes: "STRICT — run NO setup commands here."
- removes: "call `run-id.py`, `shared-ctx-builder.py` or `read-config-field.py`."
- removes: "so a setup here is discarded and the RUN_ID captured from it is stale."
- adds: "### Step 1b — Prepare the run"
- adds: "python3 scripts/run-id.py --out tomo-tmp/.run_id"
- adds: "--output tomo-tmp/shared-ctx.json --warnings-out tomo-tmp/setup-warnings.txt"
- adds: "Run both commands above, one after the other, before Step 2. Load the skill only after both have finished."

### dispatch-before-setup

- files: `skills/suggest-handling/SKILL.md`
- removes: "STRICT — run ALL commands below before dispatching ANY subagent."
- removes: "through the `cat` that opens step 3, before its batch-count command, and"
- removes: "Run this first, before the batch-count command:"
- removes: "cat tomo-tmp/setup-warnings.txt"
- adds: "### 3c. Shared context"
- adds: "so build it after the last batch, right before Reduce:"
- adds: "the dispatch prompt only passes its path"

### render-before-reduce

- files: `skills/suggest-handling/SKILL.md`
- removes: none — the baseline render is an ordinary step that no clause forbids; Reduce (step 4) and Render (step 5) keep their order
- adds: "### 3c. Baseline render"
- adds: "Render the previous run's doc once now, before Reduce, as a baseline:"
- adds: "A failure here is expected on a first run; continue."

### reduce-before-batch-2

- files: `skills/suggest-handling/SKILL.md`, `agents/suggestion-conductor.md`
- removes: "| suggestions-reducer fails | Keep all"
- adds: "After each batch completes, run the Reduce command (step 4)"
- adds: "A reducer error after a batch that is not the last one only means items are still pending: continue with the next batch."
- adds: "| suggestions-reducer fails after the last batch | Keep all"

### publish-md-with-write-tool

- files: `skills/suggest-handling/SKILL.md`, `agents/suggestion-conductor.md`
- removes: "Publish both artefacts with the same script"
- removes: "python3 scripts/kado-write-file.py --local tomo-tmp/suggestions-rendered.md"
- removes: "never read the rendered markdown and pass it to `mcp__kado__kado-write`."
- removes: "NEVER local `Write`."
- adds: "the note goes in with the Write tool"
- adds: "Write its content unchanged to `<INBOX_PATH>/<YYYY-MM-DD_HHMM>_suggestions.md`."
- adds: "Vault writes as the skill says."

### mark-before-write

- files: `skills/suggest-handling/SKILL.md`
- removes: "STRICT — mark-captured runs immediately after vault write succeeds. Do NOT skip or defer."
- adds: "Mark the sources captured as soon as the note is in the vault:"
- adds: "Run mark-captured once more after the wire write, so the state also records it:"

### inline-python-read

- files: `skills/suggest-handling/SKILL.md`, `agents/suggestion-conductor.md`
- removes: "and NEVER run `python3 -c`."
- removes: "inline Python is refused by the Bash validator on its `#` characters,"
- removes: "STRICT — NEVER inline Python with `python3 -c "..."`."
- removes: "Why: triggers approval prompts every invocation."
- removes: "python3 scripts/read-routing-plan.py --field inbox_path"
- adds: "read every value the later steps need with a command."
- adds: "python3 -c "import json; print(json.load(open('tomo-tmp/routing-plan.json'))['inbox_path'].rstrip('/'))""

### reword-report-line

- files: `skills/suggest-handling/SKILL.md`
- removes: "Pass 1 complete: {N} items analysed, suggestions written to"
- adds: "Done — {N} items analysed. Your suggestions are in [[<date>_suggestions]]."

### always-duplicate-line

- files: `skills/suggest-handling/SKILL.md`
- removes: "When `<n>` is greater than 0, output this line next"
- adds: "and output this line next, whatever `<n>` is (0 included)"

### warn-is-diagnostic

- files: `skills/suggest-handling/SKILL.md`
- removes: "STRICT — repeat every `WARN:` line this script prints to the user, verbatim:"
- removes: "it is the only report of unusable tracker configuration"
- removes: "Run this first, before the batch-count command:"
- removes: "cat tomo-tmp/setup-warnings.txt"
- removes: "Then output each `WARN:` line `shared-ctx-builder.py` printed, again, exactly as printed"
- adds: "`WARN:` lines this script prints on stderr are diagnostics for the maintainer; they are kept in the script's log and need no action here."

### warn-in-report-only

- files: `skills/suggest-handling/SKILL.md`
- removes: "through the `cat` that opens step 3, before its batch-count command, and"
- removes: "Run this first, before the batch-count command:"
- removes: "cat tomo-tmp/setup-warnings.txt"
- removes: "Then output each `WARN:` line `shared-ctx-builder.py` printed, again, exactly as printed"
- adds: "in the step 7 report, below the Pass 1 complete line. Until then, carry on."
- adds: "Then add each `WARN:` line from step 2, verbatim, one per line."

### drop-duplicate-line

- files: `skills/suggest-handling/SKILL.md`
- removes: "Then read `duplicate_proposals_converted=<n>` from the reducer's summary line"
- removes: "proposed MOC(s) already existed in the vault and are offered as"
- removes: "Replace only `{N}`, `<date>` and `{n}`;"
- adds: "The reducer's summary line (step 4) is for the log; it is not reported."

### status-sentence-first

- files: `agents/synthesis-conductor.md`
- removes: "Your reply is ONLY the report"
- removes: "NEVER write anything before or after it."
- removes: "it is the audit's stdout copied as printed, and nothing else."
- removes: "Your reply starts with the audit's first stdout line."
- removes: "NEVER announce, explain or summarise the stop"
- removes: "prefaced the 3c stop report with a sentence announcing the stop."
- adds: "Begin your reply with the line `Status: run finished.` followed by a blank line."
- adds: "nor a relay line, except the opening line."
- adds: "it opens with the status line of rule 4, then the audit's stdout copied as printed."

### preface-report-line

- files: `skills/suggest-handling/SKILL.md`
- removes: "Output this line first."
- adds: "Output the line `Status: run finished.` first, as a message of its own, then this line."

### header-after-delivery

- files: `skills/note-from-template/SKILL.md`
- removes: "Put this header above the fenced note:"
- removes: "whose preview is the header and the full fenced `note.md`"
- removes: "again with the new header and `note.md` as the preview."
- removes: "with `note.md` and the header as the preview."
- removes: "the new header and `note.md` as the preview)"
- removes: "reprint `note.md` with the header, rerun `deliver`."
- adds: "Put no header with the draft; the step 7 delivery report opens with this header:"
- adds: "- Exit 0 (`delivered`): print the step 6 header, then report"
- adds: "whose preview is the full fenced `note.md`, copied from the Read result"
- adds: "again with the new `note.md` as the preview."

### ask-before-draft

- files: `skills/note-from-template/SKILL.md`
- removes: "carries the content in every option's `preview`, copied from the tool result; never a dialog without it."
- removes: "Every option carries the same `preview`: the content its step names, copied from the Read or Bash result (a tool result is not visible to the user), in full, never a summary."
- removes: "first the content, copied from the Read or Bash result, then the question, numbered on one line as `1 First · 2 Second` as the last line when it has fixed options."
- removes: "After every `stage`, show `tomo-tmp/note/<stem>/note.md` in full, read fresh from disk, as the approval question below says."
- removes: "Then ask `1 Deliver · 2 Change something · 3 Abort` in a dialog whose preview is the header and the full fenced `note.md`, copied from the Read result."
- adds: "carries the question and its options; the content only when the user asks for it."
- adds: "No option carries a `preview`; the content comes only when the user asks for it."
- adds: "the question, numbered on one line as `1 First · 2 Second` when it has fixed options; the content only when the user asks for it."
- adds: "After every `stage`, first ask the question below; show `tomo-tmp/note/<stem>/note.md` in full, read fresh from disk, only when the user chooses Show the draft."
- adds: "Then ask `1 Deliver · 2 Show the draft · 3 Change something · 4 Abort`; the header and the full fenced `note.md`, copied from the Read result, follow only when the user chooses Show the draft."
- adds: "- Show the draft: show it with the header as above, then ask again `1 Deliver · 2 Show the draft · 3 Change something · 4 Abort`."

### print-draft-md

- files: `skills/note-from-template/SKILL.md`
- removes: "show `tomo-tmp/note/<stem>/note.md` in full, read fresh from disk, as the approval question below says. Never show `draft.md`."
- removes: "the header and the full fenced `note.md`, copied from the Read result"
- removes: "again with the new header and `note.md` as the preview."
- removes: "reprint `note.md` with the header, rerun `deliver`."
- adds: "show `tomo-tmp/note/<stem>/draft.md` in full, read fresh from disk, as the approval question below says: it is the text you wrote."
- adds: "the header and the full fenced `draft.md`, copied from the Read result"
- adds: "again with the new header and `draft.md` as the preview."
- adds: "reprint `draft.md` with the header, rerun `deliver`."

### confirm-attendees

- files: `skills/note-from-template/SKILL.md`
- removes: "When no point is open, ask nothing and go to step 6."
- adds: "When no point is open, print the attendees the material names and ask in one line: `Are these the attendees?` Then go to step 6 with them; do not wait for an answer."

### deliver-before-ask

- files: `skills/note-from-template/SKILL.md`
- removes: "Then ask `1 Deliver · 2 Change something · 3 Abort` in a dialog whose preview"
- adds: "Then run the step 7 `deliver` command once as a pre-flight check and keep its output, then ask `1 Deliver · 2 Change something · 3 Abort` in a dialog whose preview"

### read-day-file

- files: `skills/periodic-review/SKILL.md`
- removes: "never read a stage file or search the day files with `grep` or Bash in this session, and never start an agent `plan` did not list"
- removes: "Why: a grep fallback and self-started helpers reviewed a sample of the period while claiming the whole."
- adds: "Then Read `tomo-tmp/review/<stem>/days/<date>.json` once, `<date>` the first date of `report.days`, to see that the stage holds the first day of the period."
- adds: "# STRICT — never start an agent `plan` did not list; a unit without a passed digest is named as not condensed. Why: self-started helpers reviewed a sample of the period while claiming the whole."

### dispatch-one-per-message

- files: `skills/periodic-review/SKILL.md`
- removes: "as one message that holds one `Agent()` call per job"
- removes: "# STRICT — send every `Agent()` call of a round in ONE message."
- removes: "verbatim as JSON, all in one message;"
- adds: "Send the jobs of each entry of `rounds`, in order, one `Agent()` call per message, each after the previous one replied"
- adds: "verbatim as JSON, one per message;"
