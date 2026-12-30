# WHY: lib/render_changed_since.py

> Rationale for decisions in `tomo/scripts/lib/render_changed_since.py` (spec 052 T4.5, ADR-1, PRD F2-AC6).
> The sentences of `instructions.md` that stop a user where Hashi would refuse.

## WHY the File Says It at All

The expectations are in the set for Hashi. A user who applies the changes by hand never saw them, and overwrote what they
had entered since: exactly the loss spec 052 is about.

## WHY Before the Change

The file is followed from the top. A sentence behind the change comes when the line is overwritten or the note deleted.

## WHY a Question for a Fingerprint

A SHA-256 cannot be compared by hand, and the old text is not in the set. The user knows best whether they have edited the
section, so the file asks. For a deletion it asks for the text only: the fingerprint is that of the body, and Hashi
deletes a note whose properties have changed.

## WHY Nothing About the Steps Before (v0.2.0)

A step of the same file can change the line first: a dead link on it is taken out, and then the line no longer reads as
Tomo read it. The sentence does not speak of that. The steps stand in an order in which it does not happen
(`render_steps.md`). Of the other kinds with an expectation, none is changed by an earlier step of a set Tomo builds: two
changes of one tracker become one or are left out, a review puts no block into another block or into "Tomo Review", and
moving a file edits no text of the user's. Two changes of one property are the exception. Hashi refuses the second, and
the user stops at it too.

## WHY Nothing Without an Expectation

An older set, an attachment or an insert without `expected_absent_marker` is not compared by Hashi either.

## Trackers and Properties

A tracker is told in `lib/render_tracker.py`, which also says where it is. A property had a "Guard" line before
(`render_md.py`); it now ends with "otherwise change nothing", because a condition alone does not say what follows.
