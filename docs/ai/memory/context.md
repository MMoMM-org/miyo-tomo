# Context — Tomo
<!-- Current sprint focus, active work, known blockers. Updated: 2026-12-16 -->
<!-- This file is short-lived — prune entries older than 2 weeks via /memory-cleanup -->

## Status (2026-12-16)

No active blockers. **GitHub is the source of truth for status**: issues, epics #16–#26,
and `docs/XDD/backlog.md`. Older context lives in `archive/2026-06/context.md` and in git history.

Recently shipped: spec 049 automated live walks (#289, PR #293). One command per live check:
`node scripts/live-walk/walk.mjs run <walk>`. Before that: specs 045–048 (`/review` weekly/monthly,
template sections, chunked read, docs pictures).

## Current focus (agreed order, 2026-12-16)

1. **D-08** (epic #25): extract `moc_proposal_parser.py` from `tomo/scripts/suggestion-parser.py`.
   The file is now 3280 LOC; the epic still says 1397. Check whether the eval gate applies before merging.
2. **Spec 049 open gap:** an abort after the first turn file but before the scan leaves the turn
   files unscanned (`secret scan: not run`). See the spec 049 close-out.

Parked: **#286** Backup/config space inside the vault. New owner issue with no plan yet; start it with `/brainstorm`.

Note: the board (Project #3) cannot be read with the bot token `gh` uses here, so `/pickup` falls back to `gh issue list`.
