# Audit your vault

`/garden-audit` scans the whole vault for structural problems and writes a review report to your inbox. It changes no note. You tick the fixes you want and apply them through `/inbox`, the same way as any other proposal.

```
/garden-audit            # works out what to do next
/garden-audit audit      # force a fresh scan
/garden-audit configure  # manage exclusions
/garden-audit suggest    # find targets for the findings you ticked
/garden-audit stats      # read-only overview in chat, nothing is written
```

The bare command picks the mode for you. The first time, it starts the exclusion wizard. If your newest report has ticked **Suggest targets** boxes that haven't run yet, it runs `suggest`. Otherwise it runs a fresh scan.

## What it checks

| Check | Group | What it finds |
|---|---|---|
| `broken_up` | Integrity | A note's `up` link points at something that doesn't resolve |
| `dead_link` | Integrity | A wikilink points at a note that doesn't exist |
| `unparented` | Structure | A note has no parent |
| `orphan` | Structure | A note has no links to or from it |
| `duplicate_stem` | Advisory | Two notes share a filename |
| `stale_moc` | Advisory | A MOC hasn't changed for a long time, 90 days by default |
| `parent_not_moc` | Advisory | A note's parent exists but isn't tagged as a MOC |

Advisory findings are for reading. They have no fix to tick.

## Work through a report

1. Run `/garden-audit`. It writes `<inbox>/<YYYY-MM-DD_HHMM>_garden-audit.md`, plus a `.json` file of the same name that Tomo and Tomo Hashi use.
2. Open the report. Findings are sorted by severity.
3. Tick **Apply** on each fix you want. Where a finding offers **Replace with:** or **Repoint to:**, fill it in.
4. Not sure what to link to? Tick **Suggest targets** on the finding and run `/garden-audit` again. Tomo adds a list of candidates to that finding and re-uploads the report. It doesn't scan again.
5. Tick `Approved` at the top of the report, then run `/inbox`.
6. `/inbox` turns the ticked fixes into an instruction set. Apply it like any other, see [Process inbox items](inbox.md). Tomo builds an instruction set from a report only once; if you need it again, see [Release notes → Rebuild a set that was refused](../release-notes.md#rebuild-a-set-that-was-refused).

![A garden-audit report in Obsidian: the Approved box, a summary of three findings, then an unparented note and an orphan note under Structure, each with Apply and Suggest targets checkboxes, and a stale MOC under Advisory.](../images/garden-audit-report.png)

Nothing happens until `Approved` is ticked. Approving also pauses the report's advisory findings, 30 days by default. They come back if they are still unresolved.

## If you edit a note before you apply

Tomo reads a note's `up::` line when `/inbox` builds the instruction set, and adds or replaces only the parent you approved; other links on the line stay. If you change the line after that, Hashi keeps your line and refuses a fix that adds or replaces a parent. A fix that only removes a broken parent from an `up::` line is not refused: it takes just that link out of the line as it stands then. If the parent stands in the note's properties, Tomo expects the value from the scan, so any edit since the scan is kept and the fix is refused. A fix for a dead link changes only that link, in the note as it stands then.

You decide in Hashi's Instruction Fixer with **Apply anyway** or **Drop**. Only **Drop** is offered for a parent in the properties, and for a new `up::` line when the note has one by now. See [Troubleshooting → Hashi Refused a Change](../troubleshooting.md#hashi-refused-a-change-because-the-note-changed).

When Tomo cannot read a note, or finds no certain place for a new line, it leaves the fix out and names it in the instruction set. What else is protected and what is not: [Process inbox items](inbox.md#if-you-edit-a-note-before-you-apply).

## Exclude parts of your vault

Some folders are meant to look unusual. Daily notes, for example, rarely have a parent. `/garden-audit configure` shows where findings cluster and asks what to do with each cluster:

- **Exclude permanently**, for all checks or only some.
- **Push back temporarily**, for example for 90 days while you tidy up a folder.
- **Keep it in the audit.**

Your choices go to `config/garden-audit-exclusions.yaml` in the instance, not through `/inbox`. To check what is open, excluded or pushed back, run `/garden-audit stats`.
