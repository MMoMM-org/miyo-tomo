"""test_052_user_docs.py — the user pages and PRIVACY.md on edits made before a set is applied (spec 052 T4.2).

F8-AC1 to F8-AC3: the pages say what is protected, what a refusal means and where to decide it, how to rebuild, what
is not covered, and which old values, fingerprints and state files Tomo keeps. PRIVACY.md is pinned as a whole: what
reaches the model, what stays on the machine and for how long, and every connection. Every pin is a whole sentence that
must stand exactly once, under its heading. `test_a_page_without_the_sentence_fails` takes each one out, or writes it twice,
and shows that the pin notices. What the sentences say about an instruction set is checked by the other test_052_*
files and by Hashi's own. What PRIVACY.md says about readers, files, connections and Claude Code is checked by review only,
against the code and the documentation of Claude Code.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
FLOWS = REPO / "docs" / "workflows"
INBOX, REVIEW, GARDEN, NOTE, AMEND = (FLOWS / f"{n}.md" for n in ("inbox", "review", "garden-audit", "note", "amend"))
TROUBLE = REPO / "docs" / "troubleshooting.md"
FAQ = REPO / "docs" / "faq.md"
MOC = FLOWS / "moc-propose.md"
EXPLORE = FLOWS / "explore-vault.md"
USAGE = REPO / "docs" / "usage.md"
CONCEPTS = REPO / "docs" / "concepts.md"
ROUTING = REPO / "docs/XDD/reference/tier-2/workflows/inbox-change-detection.md"
SETUP = REPO / "docs" / "setup.md"
CONFIG = REPO / "docs" / "configuration.md"
README = REPO / "README.md"
PRIVACY = REPO / "PRIVACY.md"

EDITED = "If you edit a note before you apply"
REFUSED = "Hashi Refused a Change Because the Note Changed"
WHOLE_SET = "Hashi Refuses a Whole Instruction Set"
LEFT_OUT = "Something You Approved Is Not in the Instruction Set"
SHORT = "In short"
REACHES = "What vault content reaches the LLM"
RECORDS = "What Tomo records (metadata only)"
RESTS = "Where read content rests"
SECRETS = "Credentials"
NETWORK = "Summary of network surfaces"
OWN = "What Claude Code sends, and how to turn it off"
LAUNCHER = "`begin-tomo.sh` — host-side launcher"

PINS = [
    # The Delete box below the daily entries, and what an accepted entry does (T5.6)
    (INBOX, "Process inbox items", "Once you accept an entry, the inbox note it came from is deleted when you apply, also when you decline the suggestion made from that note."),
    (INBOX, "Process inbox items", "To keep the note, tick `Keep source files` at its suggestion."),
    (INBOX, "Process inbox items", "If you decline a suggestion but accept the link to it for the daily note, the link leads nowhere."),
    (INBOX, "Process inbox items", "If a note is outdated and you want none of its entries, tick `Delete [[…]]` below them instead: the note is deleted and nothing is written into the daily note. The note stays in your inbox when you accept none of its entries, do not tick `Delete` and approve no suggestion made from it."),
    (INBOX, "Process inbox items", "The `Delete` box exists only in the suggestions document: once you have saved the run in Tomo Hashi's Suggestions Editor, a tick there has no effect."),
    # F8-AC1: what is protected
    (INBOX, EDITED, "For a change that replaces text or deletes a note, Tomo writes into the set what it read,"),
    (INBOX, EDITED, "Changes that only add an entry, such as a MOC link or a log line, or that take out or redirect one link, are not compared: they work on the note as it stands then and leave the rest of it alone. A new `up::` or `related::` line is checked: Hashi refuses it when the note has one by now."),
    (INBOX, EDITED, "Where the two differ, Hashi keeps your text, refuses that one change and applies the rest."),
    (INBOX, EDITED, "| The `up::` or `related::` line of a note | The line stays as you left it. If you added such a line where there was none, no second one is written. |"),
    (INBOX, EDITED, "| A tracker value in a daily note | Your value stays. |"),
    (INBOX, EDITED, "| The text of an inbox note that is to be deleted | The note is kept. |"),
    (INBOX, EDITED, "Changes to the frontmatter alone, or to spaces and blank lines at the end, do not keep it."),
    (INBOX, EDITED, "A note that cannot be moved, for example because its place was taken meanwhile, gets no link in any MOC, and its inbox note is kept."),
    (INBOX, EDITED, "When the daily note already holds another value, the suggestion shows both, for example `6` (currently `7`), and is not ticked."),
    (INBOX, EDITED, "`(current value unknown)` means that Tomo could not tell."),
    (REVIEW, EDITED, "If you edited a block or the \"Tomo Review\" section since `/review` read the note, Hashi keeps it as it is, refuses that one change and applies the others."),
    (REVIEW, EDITED, "Your text outside Tomo's blocks is never compared and never changed."),
    (GARDEN, EDITED, "If you change the line after that, Hashi keeps your line and refuses a fix that adds or replaces a parent."),
    (GARDEN, EDITED, "A fix that only removes a broken parent from an `up::` line is not refused: it takes just that link out of the line as it stands then."),
    (GARDEN, EDITED, "If the parent stands in the note's properties, Tomo expects the value from the scan, so any edit since the scan is kept and the fix is refused."),
    (GARDEN, EDITED, "A fix for a dead link changes only that link, in the note as it stands then."),
    (NOTE, EDITED, "If you change the text of the source after `/note` read it, Hashi keeps the source and refuses only the deletion; the new note is still filed."),
    # F8-AC1: what a refusal means and where to decide it
    (INBOX, EDITED, "**Apply anyway** makes this one change after all. For an inbox note that means: the note is deleted, with the text you added."),
    (INBOX, EDITED, "**Drop** keeps your text. The change is not tried again, and changes that need it are skipped too."),
    (INBOX, EDITED, "You decide in Tomo Hashi's Instruction Fixer; a new `/inbox` run is not needed."),
    (REVIEW, EDITED, "You decide in Hashi's Instruction Fixer with **Apply anyway** or **Drop**"),
    (REVIEW, EDITED, "**Apply anyway** replaces the whole block, your edits in it included."),
    (GARDEN, EDITED, "You decide in Hashi's Instruction Fixer with **Apply anyway** or **Drop**. Only **Drop** is offered for a parent in the properties, and for a new `up::` line when the note has one by now."),
    (NOTE, EDITED, "You decide in Hashi's Instruction Fixer: **Apply anyway** deletes the source with your new text in it, **Drop** keeps it."),
    (AMEND, "What Tomo refuses", "You decide in Hashi's Instruction Fixer: **Apply anyway** replaces the section with Tomo's text, **Drop** keeps yours."),
    (TROUBLE, REFUSED, "**Cause:** the note no longer holds what Tomo read. Nothing was written for this change, and your text is as you left it."),
    (TROUBLE, REFUSED, "It does not have to be your own edit: a plugin may have changed the text, or Obsidian adjusted a link because you renamed another note."),
    (TROUBLE, REFUSED, "Click **Open instruction fixer** in Hashi's summary, or run the command of that name."),
    (TROUBLE, REFUSED, "Compare **Current in note** with **Tomo proposes**."),
    (TROUBLE, REFUSED, "Choose **Apply anyway** to overwrite the current text, or **Drop** to keep it."),
    (TROUBLE, REFUSED, "Some refusals offer only **Drop**: a new line for a note that has one by now, and a change to a property."),
    (TROUBLE, REFUSED, "Apply the set again to carry out changes that waited for this one."),
    (TROUBLE, REFUSED, "Until you decide, every new run of the set checks the note again."),
    # F8-AC1: the /review question
    (REVIEW, "Pass 2: preview and deliver", "If you edited the block, or Tomo cannot tell whether you did, `/review` asks first whether to keep or replace it."),
    (REVIEW, "Pass 2: preview and deliver", "If you edited the section, or Tomo cannot tell whether you did, `/review` asks first whether to keep or replace it."),
    (REVIEW, "Pass 2: preview and deliver", "Tomo cannot tell for a block it delivered before this check existed, or from another instance."),
    # rebuild
    (TROUBLE, WHOLE_SET, "**Cause:** the set was built by a Tomo from before this check, so it does not say what Tomo read. Nothing in your vault was changed."),
    (TROUBLE, WHOLE_SET, "For a set from an inbox suggestions document, delete both of its files, the `_instructions.md` and the `_instructions.json`, keep the document and run `/inbox --pass2`."),
    (TROUBLE, WHOLE_SET, "A plain `/inbox` does not build it again."),
    (TROUBLE, WHOLE_SET, "From a `/garden-audit` report or a `/moc-propose` proposal Tomo builds a set only once."),
    (TROUBLE, WHOLE_SET, "The full steps, also for a set from `/note` and for a delivered review, are in [Release notes → Rebuild a set that was refused](release-notes.md#rebuild-a-set-that-was-refused)."),
    (TROUBLE, "`/inbox` Keeps Running the Same Pass", "A plain `/inbox` does not look at a document whose set was already built."),
    (INBOX, "Process inbox items", "If you remove it and leave its approved suggestions doc behind, a plain `/inbox` stays idle, but the next `/inbox --pass2` builds the instruction set again."),
    (INBOX, "What a re-run redoes (and what it leaves alone)", "a plain `/inbox` stays idle; `/inbox --pass2` detects the change and re-synthesises just that one."),
    (FAQ, "Why does `/inbox` run the same pass again?", "`/inbox --pass2` builds a set again if you deleted it but kept its suggestions document, or edited that document afterwards."),
    (FAQ, "Can I delete old suggestions documents and instruction sets?", "If you remove only the instruction set, the next `/inbox --pass2` builds it again."),
    (ROUTING, "4. The change classes (what triage catches, and how)", "a plain `/inbox` does not read a document in state `approved` and stays **idle**"),
    (ROUTING, "5b. When multiple changes are pending at once", "| drifted-covered doc **+** new note, plain `/inbox` | **suggest** (the doc is in state `approved` and is not read) | the re-render → `/inbox --pass2` |"),
    (GARDEN, "Work through a report", "Tomo builds an instruction set from a report only once;"),
    (MOC, "Work through a proposal", "Tomo builds an instruction set from a proposal only once;"),
    (TROUBLE, WHOLE_SET, "If the message says that the set may target a newer Tomo, update Hashi instead."),
    # left out by Tomo
    (TROUBLE, LEFT_OUT, "Tomo leaves a change out when it cannot make it safely, and names it with the reason in the instruction set and in its report."),
    (TROUBLE, LEFT_OUT, "**Not deleted** — the inbox note stays, and the line says why. Either you asked for it, for example with `Keep source files`, or Tomo is not certain that all of its text was filed. In the second case check the note, then delete it yourself."),
    (TROUBLE, LEFT_OUT, "**Not changed** — for example the note could not be read, has no certain place for a new line, or two approved entries set the same tracker to different values."),
    (TROUBLE, LEFT_OUT, "When Tomo cannot find the merged text of tagged notes any more, the suggestions document still shows it."),
    (TROUBLE, LEFT_OUT, "**Not extended** — the MOC that was to get more notes was not found, its name exists more than once, or Tomo could not check it."),
    # F8-AC2: what is not covered
    (INBOX, EDITED, "**Audio files and attachments.** Hashi has no text to compare there and deletes such a file without a check."),
    (INBOX, EDITED, "**Trackers that are a checkbox.** A box is ticked or not, so no value can get lost."),
    (INBOX, EDITED, "**An edit in the same moment.** A change that reaches the note within the milliseconds in which Hashi itself writes or deletes can be missed."),
    (INBOX, EDITED, "Hashi can compare only what Obsidian has saved. After you typed in an open note, wait about two seconds before you apply."),
    (INBOX, EDITED, "With **Clean up after full apply** turned on, Hashi removes the suggestions document and the instruction set after the last change, without checking whether you edited them."),
    (INBOX, "Process inbox items", "One run carries out all actions: you approved them in step 2, so Hashi does not ask for each one. Its setting **Execution mode** decides what you see. **Confirm before run**, the default, lists the actions and waits for **Execute**. **Auto-run with preview** starts at once and shows the progress. **Silent** only shows a notice at the end."),
    (USAGE, "What Tomo never writes", "'s instruction-set executor, in the **Execution mode** you set there."),
    (INBOX, EDITED, "They go where Obsidian's **Deleted files** setting sends them; that can be for good."),
    (INBOX, EDITED, "**Changes you make by hand.** If you follow the readable instructions yourself, nothing compares for you: look at the note before you replace or delete something."),
    *((page, heading, "Hashi removes them only if you turn on its setting **Clean up after full apply**, which is off by default.") for page, heading in (
        (INBOX, "Process inbox items"), (USAGE, "What Tomo never writes"), (CONCEPTS, "The documents Tomo writes"), (FAQ, "Can I delete old suggestions documents and instruction sets?"))),
    (README, "Cleanup", "or Tomo Hashi does with its setting **Clean up after full apply** (off by default)."),
    (PRIVACY, RESTS, "Hashi removes an applied instruction set and the document it was built from only if you turn on its setting **Clean up after full apply**."),
    # The required version of Hashi is pinned in test_amend_docs.py.
    # F8-AC3: the new reads
    (PRIVACY, REACHES, "A script reads the whole daily note of every day a tracker value is proposed for, to find the value that stands there now."),
    (PRIVACY, REACHES, "A script also reads every inbox note in full before the analysis and keeps only a fingerprint of its text."),
    (PRIVACY, REACHES, "When `/inbox` builds the instruction set of an approved `/garden-audit` report, a script reads in full each note whose parent line a fix adds to or rewrites; the same goes for the notes that a new or an extended MOC is to list."),
    (PRIVACY, REACHES, "It reads the note again when it builds the instruction set and writes the new note from it."),
    (PRIVACY, REACHES, "When it builds an instruction set, a script reads the whole MOC to find the place for the entry."),
    (PRIVACY, REACHES, "A script reads the whole target note to look for the place the handler names. If the handler has an output format, the model reads the section at that place too."),
    (PRIVACY, REACHES, "**`/note`** — the template and the inbox note you name reach the model in full."),
    (PRIVACY, REACHES, "the model gets the first 800 characters. A script reads the notes of a proposed MOC in full to find the parent they have now."),
    (PRIVACY, REACHES, "a script reads every MOC and every note in the folders you configured in full and keeps their titles, topic words, tags and parents for later runs, of MOCs also the headings and the first lines of callouts."),
    (PRIVACY, REACHES, "the scan reads no note text: it uses that data and the list of links Kado gives it."),
    (PRIVACY, REACHES, "a script copies the audio file into the container and turns it into text there; the model writes that text into your inbox."),
    (PRIVACY, REACHES, "The scripts hand none of these texts and values to the model. What the model reads itself is named above."),
    # F8-AC3: old values and fingerprints in a set
    (PRIVACY, RESTS, "**Old values in an instruction set.** So that Hashi can compare, the set holds as text what Tomo read in short places: the whole `up::` or `related::` line, the tracker value, and the value of a property it changes."),
    (PRIVACY, RESTS, "The readable instructions can name such a value too, and the suggestions document and its `.json` show the current tracker values."),
    (PRIVACY, RESTS, "To say where an entry goes, the set and its readable instructions quote the note: a heading, the first line of a callout, the head of a table, or the last line or lines of a MOC. A fix for a link names that link."),
    (PRIVACY, RESTS, "**Fingerprints in an instruction set.** Of these longer texts the set holds only a fingerprint (SHA-256), from which the text cannot be read back: the inbox note to delete, the block or section of a `/review`, and the section an `/amend` replaces."),
    (PRIVACY, RESTS, "When you choose **Apply anyway**, Hashi puts the value or the fingerprint of the text it showed you into the set."),
    # F8-AC3: state/
    (PRIVACY, RESTS, "**The folder `state/`** in the instance workspace. It holds no note text:"),
    (PRIVACY, RESTS, "`source-baselines.json` — the path of each inbox note Tomo analysed, with the run, the time and the fingerprint. Entries older than 180 days are removed at the next write."),
    (PRIVACY, RESTS, "`review-blocks.json` — the path of each periodic note, Tomo's section markers in it and up to five fingerprints per block."),
    (PRIVACY, RESTS, "`moc-squelch.json` — the topic words of MOC proposals you declined, so that they do not come back at once. A topic is removed after a few more runs of `/moc-propose`."),
    (PRIVACY, RESTS, "Tomo deletes only its own working files, among them the drafts of `/note`, `/amend` and `/connect`, and the entries in `state/` that expire as described."),
    (PRIVACY, RESTS, "Tomo does not remove the rest, above all the transcripts and the documents in your inbox; whether and when to remove it is **your choice**."),
    (PRIVACY, RESTS, "`inbox-cost-history.jsonl` — run ids, times and counts of `/inbox` runs."),
    # PRIVACY.md against the code: what else reaches the model
    (PRIVACY, REACHES, "vault content reaches the Claude model only when you run a command such as `/inbox` or send Claude a message."),
    (PRIVACY, REACHES, "with each inbox item the model also gets the tags Tomo may propose, your trackers with their descriptions and keywords, and the names of MOCs that your MOCs link to but that do not exist yet."),
    (PRIVACY, REACHES, "If you ask it to put an entry somewhere else, it also opens what Tomo has stored about all your MOCs and notes"),
    (PRIVACY, REACHES, "The first time, the model also sees the names of all templates in your template folder."),
    (PRIVACY, REACHES, "the model sees the names, paths, topic words and parents of all candidate notes."),
    (PRIVACY, REACHES, "In every run the model sees your folder names with note counts, the titles of up to ten MOCs, example tags and the full text of the templates you mapped."),
    (PRIVACY, REACHES, "In the **setup**, which is the first run and every run with `--confirm`, the model also reads: - the names of all tags your Kado key allows, - up to seven recent daily notes in full, to find your trackers, - about 20 notes in full, sampled from the inbox and your note folders, to find the callouts you use. When your templates show no relationship markers such as `up::`, it looks for them in such a sample too."),
    (PRIVACY, REACHES, "The model sees how many problems each folder has and the exclusions you set; a script writes the report with the names of your notes into your inbox."),
    (PRIVACY, REACHES, "the model reads in full the templates you mapped, or the template you name and the notes it includes."),
    (PRIVACY, REACHES, "The copy of the audio file is deleted afterwards."),
    (PRIVACY, REACHES, "the model searches your vault through Kado and reads the notes it finds in full. It does not ask you before each note: your Kado key decides what it can reach."),
    (PRIVACY, REACHES, "Which notes these are follows from your request; Tomo is told to ask first when the request is unclear or large."),
    (PRIVACY, REACHES, "that template's content reaches the model, including any text you wrote into it."),
    (PRIVACY, REACHES, "Of the daily note after the period, only the fields that describe the day before are used."),
    (PRIVACY, REACHES, "**Your settings** — the model reads from `config/` what a command needs: your folders, tags, trackers and rules."),
    (PRIVACY, REACHES, "**Claude's memory** — Claude may note down what could help in later sessions, and Claude Code loads these notes again at the start of a session. `/memory` turns this off."),
    (PRIVACY, REACHES, "During longer tasks it rereads the conversation from time to time, with the note text in it, and warns you about something you may have missed. Each time is one more request to the same model."),
    (PRIVACY, REACHES, "`/plugin disable cc-plugin-you-should-know@builtin` turns it off."),
    (PRIVACY, REACHES, "**Tomo Context** — off unless you turned it on during the install or an update. While it is connected, every message you send carries the path of the note that is open in Obsidian and the text you have selected there, up to 100,000 characters. This comes from Tomo Hashi, not through Kado, so **Kado's deny rules do not apply to it**."),
    (PRIVACY, RECORDS, "carry **metadata only**: paths, names, dates, counts and states."),
    (PRIVACY, RECORDS, "One line per instruction set is about the places Tomo found for links in your MOCs. It holds the **counts** per kind of place, the numeric confidence **values** and the vault **paths** of the MOCs."),
    (PRIVACY, RECORDS, "The error output of a script is part of what the model sees, so the paths and names in it reach the Anthropic API with the rest of the session."),
    # what else stays on the machine, and for how long
    (PRIVACY, RESTS, "Claude Code deletes each one after 30 days, unless you set another number with `cleanupPeriodDays` in `home/.claude/settings.json`."),
    (PRIVACY, RESTS, "In a `/review` run each of the three models writes its own session transcript in the container home as well, beside the transcript of the session you work in. So do the sub-agents of `/inbox`."),
    (PRIVACY, RESTS, "`history.jsonl` holds everything you typed, and a folder `memory/` beside the transcripts holds the notes of Claude's memory. Both stay until you delete them. Earlier versions of files that Claude changed lie in `file-history/`, for 30 days like the transcripts."),
    (PRIVACY, RESTS, "`items/` holds a summary of each item with the proposed entries, and of a long note sometimes the whole text. The next Pass 1 deletes it. The files behind the last suggestions document stay until the next one replaces them."),
    (PRIVACY, RESTS, "`tag-handler-runs.json` keeps the texts that tag handlers put together for each suggestions document, because you can approve an older one later. Entries older than 180 days are removed at the next write."),
    (PRIVACY, RESTS, "`note/` holds the template, your inbox note in full and the draft, until the draft is delivered or dropped. An interrupted run keeps them for the next `/note`."),
    (PRIVACY, RESTS, "**Other commands** keep their last lists, reports and drafts until the next run replaces them, for example the names of your MOCs, the results of an audit or an overview you asked for."),
    (PRIVACY, RESTS, "**What piles up** — copies of the Tomo documents in your inbox (`inbox-cache/`), the new notes of past runs (`rendered/`), and the candidate notes, topics and proposals of every `/moc-propose` run. These files stay until you delete them. Do that only when no suggestions document, draft or review is waiting, because Tomo may still need them then."),
    (PRIVACY, RESTS, "Whatever Tomo delivers rests here: suggestions documents with summaries of your notes, new notes, MOC proposals and audit reports with the names of your notes, the text of voice memos, templates and overviews you asked for."),
    (PRIVACY, RESTS, "`moc-structure-cache.yaml` — for every MOC and every note in the folders you configured the path, the title, topic words, the tags and the parent as the note names it; for MOCs also the headings, the first line of each callout Tomo may write into, and the links that lead to no note. It stays until the next `/explore-vault` or `/moc-propose` replaces it."),
    (PRIVACY, RESTS, "`discovery-cache.yaml` — the same about your MOCs only, and your folder names with note counts. It stays until the next `/explore-vault` replaces it."),
    (PRIVACY, RESTS, "`vault-config.yaml`, its readable copy `vault-config.md` with some MOC titles, `user-rules/`, `tag-handlers/`, `note-processes/` and `garden-audit-exclusions.yaml`. They stay until you change or delete them."),
    (PRIVACY, RESTS, "`garden-audit-pushback.yaml` — the path of each note whose audit advice you put off, and until when. An entry that has run out is removed at the next write."),
    (PRIVACY, RESTS, "`vault-files.txt` and `inbox-files.txt` hold the paths of all notes your Kado key allows. When you use `@`, Tomo renews a list that has become too old. `picker-debug.log` records what you typed after `@` and the first five paths it offered; it grows until you delete it."),
    (PRIVACY, RESTS, "`backup-tomo.sh` archives `config/` and the whole Docker home, so a backup holds the transcripts too, and with them your Kado token and your Claude sign-in. The archives lie in `tomo-backups/` beside `instance/` unless you name another place, and the ten newest are kept unless you set another number. `tomo-tmp/`, `cache/` and `state/` are not in them."),
    (PRIVACY, RESTS, "give it the same backup and sync rules, and do not share or commit it. The same goes for every backup."),
    (PRIVACY, SECRETS, "anyone who can read the instance directory or a backup can use them:"),
    (PRIVACY, SECRETS, "The Kado **bearer token** in `instance/.mcp.json`. It authenticates Tomo to the Kado gateway and is not transmitted anywhere else."),
    (PRIVACY, SECRETS, "Your **Claude sign-in** in `home/.claude/.credentials.json`. The installer copies it from your own `~/.claude/` if it finds one there."),
    (PRIVACY, SECRETS, "With Tomo Context, the **token of Tomo Hashi** in `tomo-install.json` and in `home/.claude/ide/`."),
    # the summary at the top
    (PRIVACY, SHORT, "**Note text goes to Anthropic.** When you run a command or ask something, the note text that Claude reads for it is sent there: [which text that is](#what-vault-content-reaches-the-llm)."),
    (PRIVACY, SHORT, "**Kado's rules decide what Tomo can reach.** The one exception you turn on yourself: with [Tomo Context](#in-every-session), Tomo Hashi hands Claude what you select in the Obsidian editor."),
    (PRIVACY, SHORT, "**Copies stay in the instance folder**, so protect it like your vault: [where they are and how long they stay](#where-read-content-rests)."),
    (PRIVACY, SHORT, "**Tomo sends no usage data, Claude Code does:** [what it sends, and how to turn it off](#what-claude-code-sends-and-how-to-turn-it-off)."),
    (PRIVACY, SHORT, "**In your vault, Tomo's commands write only into the inbox folder.** They write their documents there, set a state property in your inbox notes and delete nothing: [the full list](docs/usage.md#what-tomo-does-and-doesnt-change). Only your Kado key enforces this, so [give it write access to the inbox alone](docs/setup.md#4-kado-connection)."),
    # every connection
    (PRIVACY, OWN, "**Tomo itself** has no telemetry, analytics or crash reporting. **Claude Code**, the program Tomo runs in, sends usage figures and error reports of its own, and Tomo does not turn that off. According to its documentation, the usage figures never hold prompts or file paths, and known patterns of secrets, file paths, email addresses and other personal information are redacted in the error reports."),
    (PRIVACY, NETWORK, "| when you run a command, send a message or type `@`; while a session is open, the status line checks the connection about once a minute |"),
    (PRIVACY, NETWORK, "| Anthropic API | HTTPS | the Claude model that drives the workflows | when you run a command or send a message |"),
    (PRIVACY, NETWORK, "| Claude Code's own services | HTTPS | usage figures, to Anthropic and a logging service; error reports, to an error-tracking service; the connectors of your claude.ai account | while a session is open |"),
    (PRIVACY, NETWORK, "| Notifier on your machine | `127.0.0.1:9998` | shows Claude Code's notices on your desktop, such as \"Claude needs your permission\" | when Claude waits for you |"),
    (PRIVACY, NETWORK, "| Tomo Hashi, only with Tomo Context | `127.0.0.1:23027` by default | the path of the open note and the text you select | while a session is open |"),
    (PRIVACY, NETWORK, "| Docker Hub, Debian, npm; with voice also PyPI and `huggingface.co` | HTTPS | the parts of the container and the speech model | when the container image is built, and when you turn on voice |"),
    (PRIVACY, NETWORK, "| Web pages and web search | HTTPS | what Claude looks up for your request | when Claude uses Claude Code's web tools, see below |"),
    (PRIVACY, OWN, "If you sign in with a claude.ai subscription, the connectors of that account, such as mail or calendar, are there in a Tomo session too. Claude can pass note text to a connector, or put it into a web search, when it uses one for your request."),
    (PRIVACY, OWN, "Whether you are asked before Claude Code opens a web page or searches depends on the permission mode. Manual mode asks, except for some documentation sites. Auto mode checks the request itself instead, and `--yolo` skips the question. Unless you [choose a mode](docs/usage.md#launcher-flags-and-slash-commands) for the launcher, Tomo sets none, and current versions of Claude Code then start in auto mode where it is available. Before it opens a page, Claude Code sends the name of the site to Anthropic for a safety check."),
    # 5, 8: how to turn the optional ones off
    (PRIVACY, OWN, "The usage figures, the error reports, the connectors and the web tools can be turned off in `home/.claude/settings.json`. The file exists already: add the three keys below inside its outer braces and keep the rest. If it has an `env` or a `permissions` key, put the entries into that one. An update of Tomo keeps them."),
    (PRIVACY, OWN, "`DISABLE_TELEMETRY` also turns off \"You should know\" and [some other features](https://code.claude.com/docs/en/env-vars#features-that-need-feature-flag-fetching); Remote Control can become unavailable. If you keep the web tools, `\"skipWebFetchPreflight\": true` turns off only the safety check."),
    (PRIVACY, OWN, "If you say yes when Claude Code asks whether Anthropic may look at your session, or if you send `/feedback`, the conversation is uploaded with the note text in it. How long Anthropic keeps what it receives, and whether it may train models with it, depends on your Claude account and its privacy settings."),
    (PRIVACY, NETWORK, "Port 10000 is open only while a session runs that you started with `--auth-port` or with `exposeAuthPort` set, for the sign-in inside the container. Only your own machine can reach that port too."),
    (PRIVACY, NETWORK, "The live walks (`scripts/live-walk/`) and the evals (`scripts/run-evals.sh`) are maintainer tooling too: they run Claude on test notes and use the Anthropic API."),
    # the same facts on the other pages
    (README, "MiYo Tomo (友)", "It reads and writes your vault through [MiYo Kado](https://github.com/MMoMM-org/miyo-kado) — no direct filesystem access to your Obsidian vault."),
    (README, "Security Model", "Tomo's vault access goes through Kado MCP (5-gate permission chain). One exception, off by default: the IDE Bridge hands Claude the text you select in Obsidian, past Kado"),
    (README, "What Tomo Does", "the audio and the speech model stay on your machine, and the transcript is then processed like any other inbox note"),
    (README, "What Tomo Does", "The selected text comes from Hashi, not through Kado, so Kado's deny rules do not apply to it, see [PRIVACY.md](PRIVACY.md#in-every-session)"),
    (CONCEPTS, "Where your notes go", "When you run a command such as `/inbox` or ask about your vault, the text of the notes Tomo reads for it is sent to the Anthropic API, along with MOC names and some MOC structure."),
    (CONCEPTS, "Where your notes go", "Tomo itself has no telemetry. Claude Code, the program it runs in, sends usage figures of its own, and you can turn that off."),
    (EXPLORE, "What a run does", "The model reads up to seven recent daily notes for the trackers and about 20 notes from the inbox and your note folders for the callouts, and in such a sample it also looks for relationship markers when your templates show none."),
    (EXPLORE, "What it writes", "| `config/moc-structure-cache.yaml` | Every run: titles, topic words, tags and parents of your notes, headings and callouts of your MOCs |"),
    (EXPLORE, "What it writes", "In your vault nothing changes, except a starter template in your inbox if you asked for one."),
    (USAGE, "Re-run a setup wizard", "In your vault they write nothing but starter templates, into the inbox and only if you ask for them."),
    (USAGE, "What Tomo writes itself", "`config/discovery-cache.yaml`, `config/moc-structure-cache.yaml`, `config/vault-config.md` — what Tomo learned about your vault, written by every `/explore-vault`."),
    (USAGE, "What Tomo writes itself", "New notes, MOC proposals, audit reports, review documents, transcripts of voice memos, hook drafts and whatever else you ask Tomo to write."),
    (USAGE, "What Tomo writes itself", "[PRIVACY.md](../PRIVACY.md#where-read-content-rests) says what these files hold from your notes and how long they stay."),
    (USAGE, "What Tomo never writes", "Any other file outside the inbox folder."),
    (USAGE, LAUNCHER, "Reading and writing through Kado does not ask for permission: your Kado key decides what Tomo can reach."),
    (USAGE, LAUNCHER, "| *(none)* | Interactive session. Tomo sets no permission mode here, so Claude Code starts in its own: auto mode in current versions, where it is available. |"),
    (SETUP, "Protect the instance like your vault", "Claude Code deletes a transcript after 30 days, and Tomo deletes some of its working files. The rest stays until you remove it."),
    (SETUP, "Backup and Restore", "`tomo-tmp/`, `state/` and `cache/` are left out too, so finish open suggestions, drafts and reviews before you move to a restored instance."),
    (SETUP, "Instance Git Repository", "`config/`, `cache/` and `state/` are not on that list. They hold titles and paths of your notes, so keep the repository private or add them."),
    (CONFIG, "Generated runtime state (not config)", "and the voice block. With Tomo Context it also holds the port and token of Tomo Hashi."),
    (CONFIG, "Generated runtime state (not config)", "**`tomo-instance/state/`** and **`tomo-instance/cache/`** — what has to outlast a run, and the note lists of the `@` picker."),
]

GONE = [
    (REVIEW, "Edits you made inside the block are replaced"),
    (REVIEW, "it is replaced, not added to"),
    *((page, "0.35.0") for page in (AMEND, SETUP, README, TROUBLE, INBOX, REVIEW, GARDEN, NOTE)),
    # A plain /inbox never reads a document whose set was built (inbox-triage.read_approval_state).
    (INBOX, "and the next `/inbox` run sees an approved doc nothing covers"),
    (FAQ, "the next `/inbox` builds it again"),
    (TROUBLE, "and run `/inbox`. This also holds"),
    (GARDEN, "Hashi keeps your line and refuses the fix"),
    (INBOX, "nothing does it for you"),
    (PRIVACY, "Other devices in your network can reach"),
    (USAGE, "neither does Hashi today"),
    (README, "nothing is archived automatically"),
    (PRIVACY, "Tomo does not remove any of this"),
    (AMEND, "an older Hashi refuses instruction sets"),
    # Not true of every set: one without a change that is compared applies in 0.35.0 as well.
    (AMEND, "older Hashi releases refuse every instruction set"),
    (SETUP, "refuse every instruction set this version of Tomo writes"),
    # Untrue once read against the code: more connections, more readers, more files.
    (PRIVACY, "resolution telemetry"),
    (PRIVACY, "No background network calls"),
    (PRIVACY, "both only when you initiate a command"),
    (PRIVACY, "During the setup the model reads your templates and up to seven recent daily notes"),
    (PRIVACY, "that fall within the scope you confirm"),
    (PRIVACY, "Templates contain structural markup, not personal data"),
    (PRIVACY, "No additional endpoints are contacted"),
    (PRIVACY, "never to any external service"),
    (PRIVACY, "lives only in the instance's local"),
    (PRIVACY, "No other inbound or outbound network surfaces exist"),
    (PRIVACY, "opens no listening ports"),
    (PRIVACY, "current versions do not ask you first"),
    (PRIVACY, "known personal data is removed"),
    (PRIVACY, "You can turn all of this off"),
    (INBOX, "Changes that only add a line"),
    # Hashi 0.36.0: three execution modes, no approval per action, and no such action kinds.
    *((INBOX, phrase) for phrase in ("Preview on", "Preview off", "No confirmation", "each row a checkbox", "write_file, link, tag, archive")),
    (USAGE, "your chosen preview mode"),
    (README, "All vault access"),
    (README, "no cloud round-trips"),
    (README, "vault content still flows solely through Kado"),
    (CONCEPTS, "Tomo sends nothing on its own"),
    (EXPLORE, "Nothing else changes"),
    (USAGE, "They never touch the vault"),
    (USAGE, "Any vault file other than the suggestions and instructions documents"),
    (USAGE, "every vault-touching action prompts for permission"),
    (USAGE, "Claude Code prompts for every permission"),
    (USAGE, "`write_file`, `link`, `tag`, `archive`"),
    (SETUP, "Tomo does not clean these up"),
]

# The parts written for this spec. Older parts quote messages of Hashi that hold action names.
NEW_PARTS = [(INBOX, EDITED), (REVIEW, EDITED), (GARDEN, EDITED), (NOTE, EDITED),
             (TROUBLE, REFUSED), (TROUBLE, WHOLE_SET), (TROUBLE, LEFT_OUT)]
INNER_NAMES = re.compile(
    r"[a-z]+_(?!instructions)[a-z_]+|sha256|\bv[345]\b|schema|wire|\.py\b|state/|baseline|Pass-?2 script|depends|"
    r"block-edited|fingerprint field|handler|executor")


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _section(text: str, heading: str) -> str:
    """The body of the one heading of this text, up to the next heading of its level or above."""
    found = list(re.finditer(rf"^(#+) {re.escape(heading)}$", text, re.M))
    assert len(found) == 1, f"{len(found)} headings {heading!r}, expected one"
    rest = text[found[0].end():]
    end = re.search(rf"^#{{1,{len(found[0][1])}}} ", rest, re.M)
    return rest[:end.start()] if end else rest


def _problem(text: str, heading: str, sentence: str) -> str | None:
    """Why the pin fails on this page text, or None."""
    count = _flat(text).count(sentence)
    if count != 1:
        return f"stands {count} times, expected once"
    return None if sentence in _flat(_section(text, heading)) else f"does not stand under {heading!r}"


def _name(value: object) -> str:
    return value.stem if isinstance(value, Path) else str(value)[:40]


@pytest.mark.parametrize("page, heading, sentence", PINS, ids=_name)
def test_the_page_says_it_once(page, heading, sentence):
    assert _problem(page.read_text(encoding="utf-8"), heading, sentence) is None, sentence


@pytest.mark.parametrize("page, heading, sentence", PINS, ids=_name)
def test_a_page_without_the_sentence_fails(page, heading, sentence):
    text = page.read_text(encoding="utf-8")
    pattern = r"\s+".join(map(re.escape, sentence.split()))
    without, cut = re.subn(pattern, "", text)
    assert cut == 1
    assert _problem(without, heading, sentence) == "stands 0 times, expected once"
    assert _problem(f"{text}\n{sentence}\n", heading, sentence) == "stands 2 times, expected once"


@pytest.mark.parametrize("page, phrase", GONE, ids=_name)
def test_an_outdated_statement_is_gone(page, phrase):
    assert phrase not in _flat(page.read_text(encoding="utf-8"))


@pytest.mark.parametrize("page, heading", NEW_PARTS, ids=_name)
def test_no_inner_name_of_hashi_or_tomo(page, heading):
    part = re.sub(r"\]\([^)]*\)", "]", _section(page.read_text(encoding="utf-8"), heading))
    assert (hit := INNER_NAMES.search(part)) is None, hit


@pytest.mark.parametrize("name", ["expected_line", "update_tracker", "body_sha256", "schema_version 5", "state/x.json"])
def test_an_inner_name_would_be_found(name):
    assert INNER_NAMES.search(f"The set carries {name} here.")


SWITCHES = {
    "env": {"DISABLE_TELEMETRY": "1", "DISABLE_ERROR_REPORTING": "1"},
    "disableClaudeAiConnectors": True,
    "permissions": {"deny": ["WebFetch", "WebSearch"]},
}


def _settings_block(text: str) -> dict:
    """The one JSON block of that section, read as Claude Code reads it."""
    blocks = re.findall(r"^```json\n(.*?)^```$", _section(text, OWN), re.M | re.S)
    assert len(blocks) == 1, f"{len(blocks)} JSON blocks, expected one"
    return json.loads(blocks[0])


def test_the_settings_to_copy_are_valid_and_complete():
    assert _settings_block(PRIVACY.read_text(encoding="utf-8")) == SWITCHES


@pytest.mark.parametrize("old, new", [('"1" },', '"1", },'), ('"WebSearch"', '"Websearch"'), ("true,\n", "true\n"),
                                      ('"DISABLE_TELEMETRY": "1", ', "")], ids=["comma", "name", "no-comma", "missing"])
def test_a_broken_settings_block_is_noticed(old, new):
    text = PRIVACY.read_text(encoding="utf-8")
    assert text.count(old) == 1
    try:
        assert _settings_block(text.replace(old, new)) != SWITCHES
    except json.JSONDecodeError:
        pass


def _anchors(path: Path) -> set[str]:
    heads = re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.M)
    return {re.sub(r"[^\w\- ]", "", re.sub(r"\]\([^)]*\)", "", h).lower()).replace(" ", "-") for h in heads}


PAGES = [FAQ, MOC, EXPLORE, CONFIG, USAGE, CONCEPTS, INBOX, REVIEW, GARDEN, NOTE, AMEND, TROUBLE, SETUP, README, PRIVACY]


@pytest.mark.parametrize("page", PAGES, ids=_name)
def test_links_resolve(page):
    """File and heading."""
    broken = []
    for target, _, anchor in re.findall(r"\]\((?!https?:|mailto:)([^)#\s]*)(#([^)\s]+))?\)", page.read_text(encoding="utf-8")):
        path = (page.parent / target).resolve() if target else page
        if not path.exists() or (anchor and path.suffix == ".md" and anchor not in _anchors(path)):
            broken.append(f"{target}#{anchor}")
    assert broken == []
