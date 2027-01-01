# WHY: lib/hashi_page.py

> Rationale for decisions in `tomo/scripts/lib/hashi_page.py`: whether Tomo Hashi wrote a suggestions page itself.

## WHY a Mark Is Needed

When the user saves a run in Hashi's Suggestions Editor, Hashi writes the JSON and replaces the page by a summary. Tomo
told the two apart by the digest alone: JSON edited, so the JSON counts; otherwise the page does. A run that was saved
without a change has an unedited JSON and a page without a single section. Tomo read the page and every decision was
lost, with no more than a line on stderr.

The digest cannot tell this case from "never opened in Hashi". So Hashi 0.37.0 sets `tomo-hashi-rendered: true` in the
properties (agreed 2026-12-31, miyo-tomo-hashi#255).

## Decisions

- **With the mark the JSON counts, edited or not.** `suggestion-parser.load_changed_wire` and
  `inbox-triage._load_edited_wire` ask the same function, so both passes decide alike.
- **Without the mark nothing changes.** Pages of an older Hashi are read as before. Their text is not used to recognise
  them: it is no contract.
- **Only the properties are read.** A note that quotes the key in its text is not marked. Quotes and capitals are
  accepted, because linters rewrite them.
- **A marked page without usable JSON is skipped** and reported as `wire_sibling_unreadable`. WHY not fall back to the
  page: it holds no decision, so the fallback would be an empty run that looks like a finished one. This is checked in
  triage, because the conductor has no step for a parser that stops.

Not solved: of two documents, one saved in Hashi and one not. See `docs/XDD/backlog.md`, "A saved editor run is
discarded when its sibling fan document was not also saved".
