# Context — Tomo
<!-- Current sprint focus, active work, known blockers. Updated: 2026-12-21 -->
<!-- This file is short-lived — prune entries older than 2 weeks via /memory-cleanup -->

## Status (2026-12-16)

No active blockers. **GitHub is the source of truth for status**: issues, epics #16–#26,
and `docs/XDD/backlog.md`. Older context lives in `archive/2026-06/context.md` and in git history.

Recently shipped: spec 049 automated live walks (#289, PR #293). One command per live check:
`node scripts/live-walk/walk.mjs run <walk>`. Before that: specs 045–048 (`/review` weekly/monthly,
template sections, chunked read, docs pictures).

## Current focus (2026-12-16)

Done today: D-08 (epic #25, PR #295). `suggestion-parser.py` went from 3280 to 1755 LOC; its markdown
walkers now live in `tomo/scripts/lib/*_doc.py`. #298 (2026-12-21) split `lib/moc_proposal_doc.py` (773 LOC)
into `lib/proposed_moc_block.py` (295) + `lib/moc_proposal_doc.py` (494). The spec 049 abort-before-scan gap turned out to be fixed already (close-out, "Fixed after the close-out").

Nothing is in progress. Pick the next item from the open issues.

Parked: **#286** Backup/config space inside the vault. New owner issue with no plan yet; start it with `/brainstorm`.

Note: the board (Project #3) cannot be read with the bot token `gh` uses here, so `/pickup` falls back to `gh issue list`.
