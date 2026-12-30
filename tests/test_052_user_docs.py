"""test_052_user_docs.py — the user pages and PRIVACY.md on edits made before a set is applied (spec 052 T4.2).

F8-AC1 to F8-AC3: the pages say what is protected, what a refusal means and where to decide it, how to rebuild, what
is not covered, and which old values, fingerprints and state files Tomo keeps. Every pin is a whole sentence that must
stand exactly once, under its heading. `test_a_page_without_the_sentence_fails` takes each one out, or writes it twice,
and shows that the pin notices. What the sentences claim is checked by the other test_052_* files and by Hashi's own.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
FLOWS = REPO / "docs" / "workflows"
INBOX, REVIEW, GARDEN, NOTE, AMEND = (FLOWS / f"{n}.md" for n in ("inbox", "review", "garden-audit", "note", "amend"))
TROUBLE = REPO / "docs" / "troubleshooting.md"
FAQ = REPO / "docs" / "faq.md"
MOC = FLOWS / "moc-propose.md"
USAGE = REPO / "docs" / "usage.md"
CONCEPTS = REPO / "docs" / "concepts.md"
ROUTING = REPO / "docs/XDD/reference/tier-2/workflows/inbox-change-detection.md"
SETUP = REPO / "docs" / "setup.md"
README = REPO / "README.md"
PRIVACY = REPO / "PRIVACY.md"

EDITED = "If you edit a note before you apply"
REFUSED = "Hashi Refused a Change Because the Note Changed"
WHOLE_SET = "Hashi Refuses a Whole Instruction Set"
LEFT_OUT = "Something You Approved Is Not in the Instruction Set"
REACHES = "What vault content reaches the LLM"
RESTS = "Where read content rests"

PINS = [
    # F8-AC1: what is protected
    (INBOX, EDITED, "For a change that replaces text or deletes a note, Tomo writes into the set what it read,"),
    (INBOX, EDITED, "Changes that only add a line, or take out or redirect one link, are not compared: they work on the note as it stands then and leave the rest of it alone."),
    (INBOX, EDITED, "Where the two differ, Hashi keeps your text, refuses that one change and applies the rest."),
    (INBOX, EDITED, "| The `up::` or `related::` line of a note | The line stays as you left it. If you added such a line where there was none, no second one is written. |"),
    (INBOX, EDITED, "| A tracker value in a daily note | Your value stays. |"),
    (INBOX, EDITED, "| The text of an inbox note that is to be deleted | The note is kept. |"),
    (INBOX, EDITED, "Changes to the frontmatter alone, or to spaces and blank lines at the end, do not keep it."),
    (INBOX, EDITED, "A note that cannot be moved, for example because its place was taken meanwhile, gets no link in any MOC, and its inbox note is kept."),
    (INBOX, EDITED, "When the daily note already holds another value, the suggestion shows both, for example `6` (currently `7`), and is not ticked."),
    (INBOX, EDITED, "`(current value unknown)` means that Tomo could not tell."),
    (REVIEW, EDITED, "If you edited a block or the \"Tomo Review\" section since `/review` read the note, Hashi keeps it as it is, refuses that one change and applies the others."),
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
    (GARDEN, EDITED, "You decide in Hashi's Instruction Fixer with **Apply anyway** or **Drop**; for a parent in the properties only **Drop** is offered."),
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
    (TROUBLE, WHOLE_SET, "From a `/garden-audit` report or a `/moc-propose` proposal Tomo builds a set only once. Delete the set and the document and run the command again."),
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
    (TROUBLE, LEFT_OUT, "**Not deleted** — the inbox note stays, because Tomo is not certain that all of its text was filed. Check it, then delete it yourself."),
    (TROUBLE, LEFT_OUT, "**Not changed** — for example the note could not be read, has no certain place for a new line, or two approved entries set the same tracker to different values."),
    (TROUBLE, LEFT_OUT, "**Not extended** — the MOC that was to get more notes was not found, its name exists more than once, or Tomo could not check it."),
    # F8-AC2: what is not covered
    (INBOX, EDITED, "**Audio files and attachments.** Hashi has no text to compare there and deletes such a file without a check."),
    (INBOX, EDITED, "**Trackers that are a checkbox.** A box is ticked or not, so no value can get lost."),
    (INBOX, EDITED, "**An edit in the same moment.** A change that reaches the note within the milliseconds in which Hashi itself writes or deletes can be missed."),
    (INBOX, EDITED, "Hashi can compare only what Obsidian has saved. After you typed in an open note, wait about two seconds before you apply."),
    (INBOX, EDITED, "With **Clean up after full apply** turned on, Hashi removes the suggestions document and the instruction set after the last change, without checking whether you edited them."),
    (INBOX, EDITED, "They go where Obsidian's **Deleted files** setting sends them; that can be for good."),
    (INBOX, EDITED, "**Changes you make by hand.** If you follow the readable instructions yourself, nothing compares for you: look at the note before you replace or delete something."),
    *((page, heading, "Hashi removes them only if you turn on its setting **Clean up after full apply**, which is off by default.") for page, heading in (
        (INBOX, "Process inbox items"), (USAGE, "What Tomo never writes"), (CONCEPTS, "The documents Tomo writes"), (FAQ, "Can I delete old suggestions documents and instruction sets?"))),
    (README, "Cleanup", "or Tomo Hashi does with its setting **Clean up after full apply** (off by default)."),
    (PRIVACY, RESTS, "Hashi removes an applied instruction set and the document it was built from only if you turn on its setting **Clean up after full apply**."),
    # the required version
    (AMEND, "Before you start", "Update Tomo Hashi to 0.36.0 first: when your section changed in the meantime, that version lets you decide in Hashi, while an older one can only refuse the change."),
    (SETUP, "Updating an Instance", "Apply the instruction sets that are waiting, then update Tomo Hashi to 0.36.0, then Tomo; the [release notes](release-notes.md) say why."),
    (README, "Part of MiYo", "Tomo writes instruction sets in wire v5, which needs Tomo Hashi 0.36.0 or later; an older Hashi refuses sets that carry the new checks, so update Tomo Hashi first."),
    # F8-AC3: the new reads
    (PRIVACY, REACHES, "A script reads the whole daily note of every day a tracker value is proposed for, to find the value that stands there now."),
    (PRIVACY, REACHES, "A script also reads every inbox note in full before the analysis and keeps only a fingerprint of its text."),
    (PRIVACY, REACHES, "When `/inbox` builds the instruction set of an approved `/garden-audit` report, a script reads in full each note whose parent line a fix adds to or rewrites; the same goes for the notes that a new or an extended MOC is to list."),
    (PRIVACY, REACHES, "It reads the note again when it builds the instruction set and writes the new note from it."),
    (PRIVACY, REACHES, "When it builds an instruction set, a script reads the whole MOC to find the place for the entry."),
    (PRIVACY, REACHES, "A script reads the whole target note to look for the place the handler names. If the handler has an output format, the model reads the section at that place too."),
    (PRIVACY, REACHES, "**`/note`** — the template and the inbox note you name reach the model in full."),
    (PRIVACY, REACHES, "the model gets the first 800 characters. A script reads the notes of a proposed MOC in full to find the parent they have now."),
    (PRIVACY, REACHES, "a script reads every MOC and every note in the folders you configured in full and keeps their titles, tags, topics and links for later runs."),
    (PRIVACY, REACHES, "During the setup the model reads your templates and up to seven recent daily notes."),
    (PRIVACY, REACHES, "the scan reads no note text: it uses that data and the list of links Kado gives it."),
    (PRIVACY, REACHES, "a script copies the audio file into the container and turns it into text there; the model writes that text into your inbox."),
    (PRIVACY, REACHES, "The scripts hand none of these texts and values to the model. What the model reads itself is named above."),
    # F8-AC3: old values and fingerprints in a set
    (PRIVACY, RESTS, "**Old values in an instruction set.** So that Hashi can compare, the set holds as text what Tomo read in short places: the whole `up::` or `related::` line, the tracker value, and the value of a property it changes."),
    (PRIVACY, RESTS, "The readable instructions can name such a value too, and the suggestions document and its `.json` show the current tracker values."),
    (PRIVACY, RESTS, "To say where an entry goes, the set and its readable instructions quote the note: a heading, the first line of a callout, or the last line or lines of a MOC. A fix for a link names that link."),
    (PRIVACY, RESTS, "**Fingerprints in an instruction set.** Of these longer texts the set holds only a fingerprint (SHA-256), from which the text cannot be read back: the inbox note to delete, the block or section of a `/review`, and the section an `/amend` replaces."),
    (PRIVACY, RESTS, "When you choose **Apply anyway**, Hashi puts the value or the fingerprint of the text it showed you into the set."),
    # F8-AC3: state/
    (PRIVACY, RESTS, "**The folder `state/`** in the instance workspace. It holds no note text:"),
    (PRIVACY, RESTS, "`source-baselines.json` — the path of each inbox note Tomo analysed, with the run, the time and the fingerprint. Entries older than 180 days are removed at the next write."),
    (PRIVACY, RESTS, "`review-blocks.json` — the path of each periodic note, Tomo's section markers in it and up to five fingerprints per block."),
    (PRIVACY, RESTS, "`moc-squelch.json` — the topic words of MOC proposals you declined, so that they do not come back at once. A topic is removed after a few more runs of `/moc-propose`."),
    (PRIVACY, RESTS, "Tomo deletes only its own working files, among them the drafts of `/note` and `/amend`, and the entries in `state/` that expire as described."),
    (PRIVACY, RESTS, "Tomo does not remove the rest, above all the transcripts and the documents in your inbox; whether and when to remove it is **your choice**."),
    (PRIVACY, RESTS, "`inbox-cost-history.jsonl` — run ids, times and counts of `/inbox` runs."),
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
    (USAGE, "neither does Hashi today"),
    (README, "nothing is archived automatically"),
    (PRIVACY, "Tomo does not remove any of this"),
    (AMEND, "an older Hashi refuses instruction sets"),
    # Not true of every set: one without a change that is compared applies in 0.35.0 as well.
    (AMEND, "older Hashi releases refuse every instruction set"),
    (SETUP, "refuse every instruction set this version of Tomo writes"),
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


def _anchors(path: Path) -> set[str]:
    heads = re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.M)
    return {re.sub(r"[^\w\- ]", "", re.sub(r"\]\([^)]*\)", "", h).lower()).replace(" ", "-") for h in heads}


PAGES = [FAQ, MOC, USAGE, CONCEPTS, INBOX, REVIEW, GARDEN, NOTE, AMEND, TROUBLE, SETUP, README, PRIVACY]


@pytest.mark.parametrize("page", PAGES, ids=_name)
def test_links_resolve(page):
    """File and heading."""
    broken = []
    for target, _, anchor in re.findall(r"\]\((?!https?:|mailto:)([^)#\s]*)(#([^)\s]+))?\)", page.read_text(encoding="utf-8")):
        path = (page.parent / target).resolve() if target else page
        if not path.exists() or (anchor and path.suffix == ".md" and anchor not in _anchors(path)):
            broken.append(f"{target}#{anchor}")
    assert broken == []
