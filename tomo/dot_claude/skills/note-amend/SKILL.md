---
name: note-amend
description: MUST BE USED when the user runs /amend, or asks in plain words to add something to or replace a section of a named existing note in the vault (for example "add a section on X under Y in my Z note"). NOT for a new note from a template (/note), inbox notes (/inbox, inbox-author), /review sections, templates or frontmatter.
user-invocable: true
allowed-tools: Read, Write, Bash, AskUserQuestion
argument-hint: "the note, the heading, and what to add or replace"
---
# Note Amend
# version: 0.1.12

Amend one section of an existing vault note with the user, then deliver the change to the inbox as an instruction set for Hashi. Run the steps in order. Run every script from the session's working directory (the instance root), never from the skill's base directory. Write only `tomo-tmp/amend/<stem>/draft.md` yourself; every other change goes through `python3 scripts/amend-instructions.py`. Never write to the target note.

## Rules

- The step 4 approval question is the only dialog question. It calls AskUserQuestion with the options Deliver, Change something and Abort, in that order, and every option carries the full `view.md` in its `preview`, copied from the Read result, never a summary.
- Every other question is plain text: the kept-draft question, the missing parts, the vault path, the heading lists, the findings of a refused check and every other numbered choice.
- A plain-text question goes in the visible reply text: first the content, copied from the Read or Bash result, then the question, with its numbered option line such as `1 Resume · 2 Drop` as the last line when it has fixed options. Then end the turn.
- Ask the approval question in plain text, in that form, with the full `view.md` before it, when AskUserQuestion is not available, and when the user says they cannot see the draft (for example "show me the draft").
- The next user message is the answer: the dialog choice, or a typed number or option word; when it is unclear, ask again in plain text.
- Write the draft in the language of the target note.
- Keep the note's headings verbatim.

# STRICT — fix the reply language once, from the user's request text (the `/amend` arguments or the plain-words request), before your first reply, and use it for every question, reply and option label until the run ends; the option words and sentences quoted in this skill are their English form. When the request has no language of its own, such as only the name of a note, take that of the user's earlier messages in this session; when there is none, take English until the user writes a message that has one, and then that one. An answer with no language of its own (a number, an option word, a heading, a path) never changes it, and the note's language never decides it. Why: replies followed the German note's language although the request was English.

- On Abort at any question once a stem exists, except at a frozen stop's `1 Drop` question in step 5, run `python3 scripts/amend-instructions.py drop --stem <stem>`, say in one line that the draft was discarded, then report the drop.
- Report a drop: name each path in `landed` and say the user can delete it in Obsidian. When `landed` is empty and the draft had `frozen` true, say that a file of the set may still be in the inbox with a name starting `<stem>_` and that the user should check the inbox and delete it in Obsidian if it is there. When `landed` is empty and `frozen` was never true, say that nothing landed in the inbox.
- Exit 1 of any call without a JSON answer: say that Kado failed, show the error verbatim, write nothing and stop; a kept draft stays for the next `/amend`.
- Exit 2 of any call: show the error verbatim and stop; do not drop the stem.
- Never run `deliver` before `stage` answered `ok` for the current `draft.md`.
- Show script error text verbatim.

## 1. Kept drafts

Run `python3 scripts/amend-instructions.py drafts` before anything else.

For each stem in `stale`: say in one line that a draft whose state could not be read was discarded, then run `python3 scripts/amend-instructions.py drop --stem <stem>`.

For each entry in `drafts`, print its target, its heading (`anchor`) and its `created` time, then ask `1 Resume · 2 Drop`. Never drop a kept draft without asking.
- Resume with `frozen` true: run step 5 for that stem.
- Resume with `frozen` false: read `tomo-tmp/amend/<stem>/section.md` and take `level` from the number of `#` of the `anchor` heading line in it. Then run `python3 scripts/amend-instructions.py stage --stem <stem>` and go on from the `stage` answer in step 3b.
- Drop: run `python3 scripts/amend-instructions.py drop --stem <stem>`, then report the drop.

After the kept drafts, go on to step 2 with the new request. When the request is empty, stop if a kept draft was resumed; otherwise ask in step 2 for all three parts.

## 2. The request

Take the note, the heading and the kind (add or replace) from the request.

Ask in plain text for exactly the missing part — the note, the heading, or whether to add or replace — and write nothing until all three are known.

When the user names a note without its vault path, ask in plain text for the vault path. The path is relative to the vault root, ends in `.md`, has no leading `/`, no segment starting with `.` and no `..`; ask again for any other path.

An add goes "at the end of the section" (`--placement inside`) or "above the heading" (`--placement before`); when the user names no placement, it goes at the end of the section. Say the placement in these words, never `inside` or `before`. A replace takes no `--placement`; say that subsections under the heading are replaced too.

## 3. Check the note

```bash
python3 scripts/amend-instructions.py new --target "<path>" --anchor "<heading>" --kind insert --placement inside
```

`--kind` is `insert` for an add and `replace` for a replace; omit `--placement` for a replace. Pass the heading text without the `#` marks.

- `ok`: keep `stem`, `level` and `section_file`, then step 3b.
- `refused`: answer every entry of `problems`. When `in-inbox` is among them, answer it alone.
  - `in-inbox`: say that inbox notes are changed through `/inbox` or `/note`, and that nothing was read or written. Stop.
  - `anchor-templater`: say that a heading with Templater syntax (`<%`) cannot be amended, then ask in plain text for another heading, or Abort.
  - `replace-unavailable`: say that replacing a section is not available yet, then ask `1 Add instead · 2 Abort`. Add instead: rerun `new` with `--kind insert` and the placement the user names, at the end of the section when they name none; say the placement in words.
  - `unreadable`: say the note may not exist or the Kado key may lack read access; never say that it does not exist. Ask in plain text for another path, or Abort.
  - `anchor-missing`: print `headings` as a numbered list with each level, then ask in plain text which heading, or 0 Abort; rerun `new` with it.
  - `anchor-duplicate`: print each entry of `occurrences` with its level and line, say that this heading occurs more than once and cannot be the target, and never pick one. Ask in plain text for another heading, or Abort.
  - `marked-section`: say that this section is maintained by `/review` and changes to it go through `/review`. Stop.

## 3b. Draft

Read `section_file`. Write `tomo-tmp/amend/<stem>/draft.md`: for an add, only the new text; for a replace, the section's new body without its heading line. Every heading in the draft is deeper than level `level`; write no `<%`. Then run:

```bash
python3 scripts/amend-instructions.py stage --stem <stem>
```

- `ok`: step 4.
- `refused` whose only finding is `draft-changed`: say that the text changed after it was shown for approval, then rerun `stage` without asking; step 4 shows it again.
- `refused`: print each entry of `check.findings` with its `fix` in plain text, then ask `1 Change something · 2 Abort`; never offer Deliver. Change something: rewrite `draft.md` and rerun `stage`.
  - `blank`: say that the text is empty.
  - `already-present`: say that the text is already in the note word for word.
  - `heading-level` and `open-fence`: say that the text would break the note's structure.
  - `templater`: say that Templater syntax cannot be amended into a note, and ask for the text without it.

## 4. Approval

After every `stage` that answered `ok`, read `tomo-tmp/amend/view.md` fresh from disk. Ask `1 Deliver · 2 Change something · 3 Abort` with the full `view.md` in the preview of every option.
- Change something: apply the change to `draft.md`. For an add, a new placement goes in `python3 scripts/amend-instructions.py stage --stem <stem> --placement before` (or `inside`); a replace has no placement. Rerun `stage`, read `view.md` again and show the full section again, never only the changed lines; then ask `1 Deliver · 2 Change something · 3 Abort` again.
- Deliver: step 5.
- Abort: drop.

## 5. Deliver

```bash
python3 scripts/amend-instructions.py deliver --stem <stem>
```

From here on, take the stem from the `stem` of the last `deliver` answer.

- `delivered`: name `instructions_json`, `instructions_md`, the `target` and the heading (`anchor`), then say, in the reply language: "Next: review and apply the instruction set in Hashi. The note stays unchanged until you apply it."
- `delivered` with `already_applied` true: instead of the report above, say that the change to the `target` under the heading (`anchor`) was already applied or dropped in Hashi and that the draft is finished. List no files and do not ask the user to apply anything.
- `changed` with `frozen` false: say that the note changed since the draft and nothing was written, then ask `1 Draft again · 2 Abort`. Draft again: run `drop`, rerun step 3 with the same note, heading, kind and placement, then step 3b from the current section.
- `changed` with `frozen` true: say that the note changed since the draft, that part of the set may already be in the inbox and that this set can no longer be completed, then ask `1 Drop`. Drop: run `drop`, then report the drop. Any other answer, Abort included: the draft stays; say that the next `/amend` offers it again.
- `refused` with `problems`: say the note may not exist or the Kado key may lack read access, and that nothing was written in this run; with `frozen` true, also say that part of the set may already be in the inbox. Ask `1 Retry later · 2 Drop`. Retry later: the draft stays for the next `/amend`. Drop: run `drop`, then report the drop.
- `refused` with `check`: answer it as a refused `stage` in step 3b.
- `exists` with `frozen` false: say that `exists_path` is already in the inbox and nothing was overwritten, then ask `1 Rename · 2 Abort`. Rename: run `python3 scripts/amend-instructions.py deliver --stem <stem> --restem` and answer it as this step.
- `exists` with `frozen` true: say that `exists_path` is already in the inbox, that part of the set may already be in the inbox and that this set can no longer be completed under another name, then ask `1 Drop`. Drop: run `drop`, then report the drop. Any other answer, Abort included: the draft stays; say that the next `/amend` offers it again.
- `failed`: name the failed `step` (`kado_config`: Kado is not configured) and say the draft is kept for the next `/amend`.
