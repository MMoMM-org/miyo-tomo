# WHY: connect (command)

> Rationale for decisions in `tomo/dot_claude/commands/connect.md`.
> Spec 053 (issue #300). The flow itself is explained in [note-connect](../skills/note-connect.md).

## Why the Command Is a Thin Shim Over the Skill

WHY: The `/connect` command file only hands `$ARGUMENTS` to the `note-connect` skill. The skill is the one source of
truth for the flow; anything else in the command file would be a second copy that drifts from it. The command exists so
the flow has a `/` entry point; the skill also fires on plain words without it, and both enter the same steps (F1-AC1).
Same pattern as [amend](amend.md) and [note](note.md).

## Why /connect Runs in the Main Session, Never as a Dispatched Subagent

WHY: The flow asks the user questions, and a dispatched subagent cannot
([note-connect](../skills/note-connect.md), "Why /connect Runs in the Main Session").
