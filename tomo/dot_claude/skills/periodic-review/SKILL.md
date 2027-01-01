---
name: periodic-review
description: MUST BE USED when the user runs /review, or asks for a weekly, monthly or quarterly review of their periodic notes (the last finished week, month or quarter, a named period such as 2026-W13, 2026-03 or 2026-Q1, an @-picked periodic note), to continue, deliver or drop an open review, or to set up or change the review setup (/review setup). NOT for inbox triage (/inbox) and NOT for a single note from a template (/note).
user-invocable: true
allowed-tools: Read, Write, Bash, Agent
argument-hint: "a period (2026-W13, W13, 2026-03, 2026-Q1), month, quarter, setup, an @-picked periodic note, or nothing"
---
# Periodic Review
# version: 0.6.0

Review one finished week, month or quarter with the user: Pass 1 writes a review document to the inbox, Pass 2 turns the edited document into an instruction set. Run the steps in order. Run every script from the session's working directory (the instance root), never from the skill's base directory. Write only `tomo-tmp/review/confirmed-<kind>.json` yourself; the review agents of step 5 write their own files (the digests, `carryover.json`, `proposals.json`), and every other change goes through the scripts below.

Step 2 is in `reference/setup.md` and steps 6 to 9 are in `reference/pass2.md`, beside this file in the skill's base directory. Read the file before you run a step that lives in it; the Rules below apply there too.

## Rules

- Every script prints one JSON object. Read its `status` first and branch on it before any other key; a `stopped` or `refused` output is never read for `nothing_to_review`, `open_reviews`, `approved` or a plan.
- `status` `stopped` with `error`: show `error.kind` and `error.detail` verbatim and stop; nothing was written.
- A non-zero exit: show the output and the stderr line verbatim and stop.
- Every question is plain text in the visible reply: first the content, copied from the Read or Bash result, then the question, numbered on one line as `1 First · 2 Second` as the last line. Then end the turn.
- The next user message is the answer: a typed number or option word; when it is unclear, ask again in plain text.
- Show the `error`, `expected`, `example` and `errors` of a script verbatim, and the `hints` of step 2 and the `problems` of step 4; never paraphrase them. Every other `problems` entry, `warnings` entry and `notices` entry is said by the line its step gives it; without one, verbatim.
- Never quote a stage file (a file under `tomo-tmp/review/<stem>/`), a daily note, a journal answer or a tracker value in your reply; print the scripts' reports and `section_md` only.
- Never say a folder is empty or a note does not exist: `kado-none`, `kado_empty` and an empty result may mean the Kado key cannot read the folder; say so.
- On Abort at any question, run no further script and write nothing, except the Pass 1 Abort below; say in one line what stays as it is.
- When the user writes that they want to abort or stop after step 4 read the period and before step 5 wrote the document, that is the Pass 1 Abort: run `python3 scripts/review-doc.py replace --stem <stem> --abort` and nothing else, and say in one line that the read is discarded and no document was written.
- Ask in the language the user writes in.

## 1. Start

Run:

```bash
python3 scripts/review-session.py start --args='<request>'
```

`<request>` is the skill's arguments (`$ARGUMENTS`) verbatim inside single quotes, each `'` written as `'\''`. Keep the request text in the conversation.

- `status` `stopped` → the stopped rule.
- `problems` holds `inbox-not-configured` → say the inbox folder is not configured and stop.
- `error` set → show `error.kind`, `expected` and `example` verbatim (`invalid-period`, `not-periodic-note`, `unknown-argument`); for `unfinished-period` say that only finished periods can be reviewed and name `last_finished`. Stop; nothing is written.

Say one line per entry of `skipped_review_docs` with its `doc_path` and `reason` (`frontmatter-unreadable`, `period-missing`, `stem-unsafe`); never drop one silently.

Handle every entry of `open_reviews` before the new request, in the order listed. Print each by `period`, `kind` and `state`, then branch on `state`:
- `failed-delivery` → ask `1 Resume · 2 Drop`. Resume → step 8 with the entry's `stem`. Drop → step 9 with the entry's `stem`.
- `open` with `delivered_before` → first say in one line that this review was delivered before, that its instruction set is partly applied or gone and Tomo does not find all of it in the target note, that Continue builds a new set from the document as it is now with only what is missing, and that Discard ends a review the user is done with; then the `open` line below that fits the entry.
- `open` without `new_read` and without `read_staged` → ask `1 Continue · 2 Start over · 3 Discard · 4 Abort`. Continue → step 6 with the entry's `stem`. Start over → step 4 with the entry's `period` and `kind` (the `write` there refuses with `review-exists` and step 5 asks before replacing). Discard → the Discard line below. Abort → say in one line that the document stays as it is and end the run: no further entry, not the new request.
- `open` with `new_read` → say that a newer read of the period is staged whose document was not written, and that replacing the document with it discards the user's edits in it; ask `1 Replace with the new read · 2 Continue · 3 Start over · 4 Discard · 5 Abort`. Replace with the new read → Read `<language>` and `<section heading>` as step 5 defines them, then run `python3 scripts/review-doc.py replace --stem <stem> --confirm` with the entry's `stem` and branch on its `status` by the list of step 5's `write`, `replaced` as `written`. Continue, Start over, Discard and Abort → as for `open` without `new_read` and without `read_staged`.
- `open` with `read_staged` → say in one line that a newer read of the period was interrupted before its document was written; ask `1 Resume the new read · 2 Continue · 3 Start over · 4 Discard · 5 Abort`. Resume the new read → step 4 with the entry's `period` and `kind`, without `--fresh`, then step 5 (its `write` refuses with `review-exists` and step 5 asks before replacing). Continue, Start over, Discard and Abort → as at an `open` entry without `new_read` and without `read_staged`.
- Discard at an `open` entry → run `python3 scripts/review-doc.py discard --stem <stem> --doc-path "<doc_path>"` with the entry's `stem` and `doc_path`, and branch on its `status`. `discarded` → say in one line that the document was marked discarded, stays in the inbox for the user to delete, and is no longer listed; then go on with the next entry. `stopped` → say in one line by `reason`, and for `doc-changed` by its `conflict`, then end the run: no further entry, not the new request; nothing was marked and the read stays:
  - `doc-changed` with `conflict` `name-taken` or `guard-missing` → the sentence of `conflict` (Conflict sentences of `reference/pass2.md`; Read it).
  - `doc-changed` otherwise → the sentence of `conflict` (Conflict sentences of `reference/pass2.md`; Read it), then that the user runs `/review` again.
  - `doc-missing` → no review document was found at `doc_path`.
  - `not-a-review` → the note at `doc_path` is not Tomo's review document.
  - `kado-failed` → Kado refused or failed the mark; show `error` verbatim.
- `delivered` → say in one line that its instruction set waits for Hashi, or for the user to apply it by hand; no second set is delivered.
- `move-refused` → say in one line that the target note existed when Hashi applied the move, so the inbox copy is still there; the user decides in Obsidian.
- `target-missing` → say in one line that the target note is gone since delivery; the user decides in Obsidian.
- `applied` → say in one line that the review is finished in Hashi, every change applied or dropped. When `notices` holds `applied-not-recorded`, add that the line will show once more next time.

Continue with the next entry, then with the new request, after each one ends without an Abort; an Abort at any question of an entry ends the whole run: no further entry, not the new request. When the request names the same `period` as an open review, that open review is the request: stop after it.

`request` is null (`request_withheld` `open-reviews`) → there is no new request: say in one line that a bare `/review` starts no new period while a review is listed, and that `/review <period>` (`2026-W13`, `2026-03`) or `/review month` names one; end the run after the last entry.

Then the new request, by `request.kind`:
- `setup` → step 2 for `week`, then for `month`, then for `quarter`, each starting from `current.<kind>`; then stop.
- `week`, `month` or `quarter` with `setup.<kind>` `missing` → step 2 for that kind, then rerun the `start` call above (skip the open reviews already handled) and continue here.
- Otherwise → step 3.

## 3. The request

`<period>` is `request.period`, `<kind>` is `request.kind` and `<stem>` is `<period>_review`. When `request.year_inferred` is true, say in one line which year was chosen (the year of `request.period`) before reading. Then step 4.

## 4. Read the period

```bash
python3 scripts/review-read.py --period <period> --kind <kind> --stem <stem>
```

Pass the Bash tool `timeout: 600000` on this call. Add `--fresh` to the call when this step follows a Start over answer or a `read-stale` refusal of step 5.

Branch on `status` first:
- `stopped` with `error` → the stopped rule. `stopped` with `problems` → show them verbatim (`setup-missing`, `setup-invalid` with `errors`, `daily-not-configured`, `dailies-not-read`) and the `report` when present, and stop; nothing is written. Never read `nothing_to_review` from a `stopped` output.
- `ok` with `nothing_to_review` true → say that no daily note of the period holds content and name the days of `report.days`; when `advice` holds `check-key-access`, add that Kado answered with nothing for the `kado_empty` sources and that the Kado key may not reach those folders. Stop; nothing is written.
- `ok` otherwise → show `report_text` to the user verbatim, one line per entry; ask no setup question for a `not-set-up` line. Then step 5.

# STRICT — before any command of step 5 runs, show the lines of `report_text` to the user as text in your reply. Why: the read result was summarised only in thinking, and the run went on to `plan` with nothing shown.

## 5. Propose and write the document

`<language>` is the value of `review.language` in `config/vault-config.yaml`; Read it. `<section heading>` of a key is the `heading` of the row with that `id` under `review.<weekly|monthly|quarterly>.sections` (the kind's) in the same file. Then run:

```bash
python3 scripts/review-digest.py plan --stem <stem>
```

Run `plan` once after each run of step 4; the only other `plan` calls are the `condense-incomplete` line and the Replace path of the `proposals-invalid` line below. Branch on `status` first:
- `refused` with `read-stale` → run step 4 with `--fresh`, once per run, counted over `plan`, `check` and `write` together, and continue there; a second `read-stale` → show it and stop.
- `refused` with `stage-missing` or `stage-invalid` → run step 4 again, once, and continue there; a second refusal → show `problems` verbatim and stop.
- `ok` → `<read_id>` is its `read_id`. Send each entry of `rounds`, in order, as one message that holds one `Agent()` call per job, built by the template of the job's `agent` below. After the last round run `check`. `rounds` empty → run no agent and go to the proposer with this output's `proposer`.

# STRICT — send every `Agent()` call of a round in ONE message. Why: one call per message runs the agents one after another, a quarter's digesters sixteen times as long.
# STRICT — every `Agent()` call names `subagent_type` with the job's `agent`. Why: a call without it starts a general-purpose agent with every tool and none of the review agent's rules.

```text
Agent(subagent_type: "review-digester", run_in_background: false, description: "Condense <unit>", prompt:
stem: <stem>
unit: <unit>
read_id: <read_id>
days: <days>
day_files: <day_files>
weekly_note: <weekly_note>
sections: <sections>
section_files: <section_files>
out: <out>
cap_bytes: <cap_bytes>
language: <language>)
```

```text
Agent(subagent_type: "review-carryover", run_in_background: false, description: "Carry the previous reviews", prompt:
stem: <stem>
read_id: <read_id>
previous_files: <previous_files>
out: <out>
cap_bytes: <cap_bytes>
language: <language>)
```

Each `<key>` is the job's value of that key, written as JSON; `<stem>`, `<read_id>` and `<language>` are this run's. Every path stays as the job names it. Put nothing else in a prompt: no note text, no part of the report.

```bash
python3 scripts/review-digest.py check --stem <stem>
```

# STRICT — never read a stage file or search the day files with `grep` or Bash in this session, and never start an agent `plan` did not list; a unit without a passed digest is named as not condensed. Why: a grep fallback and self-started helpers reviewed a sample of the period while claiming the whole.

Run `check` at most twice after each `plan`. Branch on `status` first:
- `refused` → the `refused` lines of `plan` above.
- `stopped` with `nothing-condensed` → say that no week of the period could be condensed and name every entry of `not_condensed` with its `unit` and `days`; stop as for a period with no content: no document is written.
- `ok` with a non-empty `retry` from the first `check` → send the job of each entry again, the job of `plan`'s `rounds` with the same `agent`, and the same `unit` when the entry has one, by its template with the line `errors: <errors>` added last, `<errors>` the entry's `errors` verbatim as JSON, all in one message; then run `check` once more and branch on it by this list.
- `ok` with a non-empty `retry` from the second `check` → send no agent; those units are not condensed. Go on with the next bullet.
- `ok` with an empty `retry`, or after the second `check` → dispatch `review-proposer` once with the `proposer` of this output.

```text
Agent(subagent_type: "review-proposer", run_in_background: false, description: "Propose the review", prompt:
stem: <stem>
inputs: <inputs>
out: <out>
carried: <carried>
language: <language>)
```

A reply other than `<out> written` → show it and stop; the read stays for the next `/review`. Then run:

```bash
python3 scripts/review-doc.py write --stem <stem> --proposals tomo-tmp/review/<stem>/proposals.json
```

Branch on `status` first:
- `stopped` → the stopped rule; `problems` `kado-write-failed` → say nothing was written and, with `conflict`, the sentence of `conflict` (Conflict sentences of `reference/pass2.md`; Read it); stop.
- `refused` with `proposals-invalid` → show `errors` verbatim, dispatch `review-proposer` once more by its template with the line `errors: <errors>` added last, `<errors>` the `errors` of `write` verbatim as JSON, and rerun `write`; a second `proposals-invalid` → show it and stop; no document is written. On the Replace path of step 1, where no `plan` ran in this session, run `python3 scripts/review-digest.py plan --stem <stem>` before that dispatch, branch a `refused` by the `refused` lines of `plan` above, and build the proposer from the `proposer` of its output.
- `refused` with `condense-incomplete` → run this step again from `plan`, once: a new `plan` with its own rounds and at most two `check` calls; a second `condense-incomplete` → show it and stop.
- `refused` with `read-stale` → the `read-stale` line of `plan` above.
- `refused` with `doc-name-taken` → say `doc_path` is a note that is not Tomo's review document and nothing was overwritten; stop.
- `refused` with `review-exists` → say Tomo's review document for the period already exists at `doc_path` and that replacing it discards the user's edits in it; ask `1 Replace · 2 Keep it`. Replace → run `python3 scripts/review-doc.py replace --stem <stem> --confirm` and branch on its `status` by this list, `replaced` as `written`. Keep it → run `python3 scripts/review-doc.py replace --stem <stem> --abort` and say in one line that the document is kept.
- `refused` with `sections-changed` → say the section setup changed since the read; run step 4 again, once, and continue there; a second `sections-changed` → show it and stop.
- `refused` with any other problem (`read-missing`, `read-invalid`, `setup-missing`, `setup-invalid`, `inbox-not-configured`) → show `problems` and `errors` verbatim and stop.
- `written` → report `doc_path`, `target` and `target_exists`, `target_found_elsewhere` when set, `counts` per group and per section (by `<section heading>`), and every `rejected` item with its `group` or `section`, `index` and `reason`. Then one line per entry of `previous`: its `kind`, `name` and `state` as step 4 said them (on the Replace path of step 1, as `write` gives them), and that its items could not be carried when `carry_failed` is set on it. One line per entry of `not_condensed`: the week `unit` and its `days` could not be condensed and are missing from the review. When `carry_failed` is true, one line that the previous reviews could not be taken into account. One line per entry of `carried_moved`: `count` carried items of the section `<section heading>` of its `key` moved to the group `to`. Then say: edit the document in Obsidian, tick `- [x] Approved` and run `/review` again. End the turn.
