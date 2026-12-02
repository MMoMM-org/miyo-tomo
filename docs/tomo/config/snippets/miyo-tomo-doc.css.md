# miyo-tomo-doc.css — WHY

Runtime file: `tomo/config/snippets/miyo-tomo-doc.css`. Issue #275.

## WHY the snippet exists

A checked box in a Tomo document means "accepted" (a suggestion, a MOC proposal member, an instruction, a review item). Obsidian's core CSS (1.15.1) sets `--checklist-done-decoration: line-through` and `--checklist-done-color: var(--text-muted)`, and applies both to checked items in reading view (`li.task-list-item[data-task=x]`) and live preview (`.HyperMD-task-line[data-task=x]`). Themes override the same variables (Underwater: `line-through`, `--text-faint`). The Tasks plugin adds no strike-through of its own. So a crossed-out line read as the opposite of what the tick means.

## WHY a class plus the two variables

- CSS cannot see frontmatter; `cssclasses` is the only frontmatter key Obsidian turns into a class on the view, so it is the one hook that limits the change to Tomo's documents.
- Setting the two variables on `.miyo-tomo-doc` overrides both core and theme values for everything inside the view, in both modes, without restating Obsidian's selectors.
- `--text-normal` keeps the line at the normal text colour instead of the theme's faded "done" colour.

## WHY only Tomo's working documents

The class goes on the documents that stay in the inbox: suggestions (and fan-resolve), MOC proposal, instruction set (from `/inbox`, `/note` and `/review`), review document, garden audit. Notes that Hashi moves into the vault (Pass 2 notes, `/note` output, the new periodic note from `/review`, inbox-author documents, templates, transcripts) get no class: they are the user's notes, and the class would travel into the vault with them. Owner decision 2026-12-01.

The class name lives once, as `TOMO_DOC_CSSCLASS` in `tomo/scripts/lib/doc_frontmatter.py`; the five producers import it. No producer merges a user template into these documents, so there is no existing `cssclasses` to keep.

## WHY Tomo ships the file but does not install it

Tomo writes only to the inbox (MVP execution boundary). The user copies the file into `.obsidian/snippets/` and enables it. Hashi ships the same rule in its `styles.css`, so Hashi users need nothing extra.
