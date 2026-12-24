# WHY: amend (command)

> Rationale for decisions in `tomo/dot_claude/commands/amend.md`.
> Spec 051 (issue #299). The flow itself is explained in [note-amend](../skills/note-amend.md).

## Why the Command Is a Thin Shim Over the Skill

WHY: The `/amend` command file only hands `$ARGUMENTS` to the `note-amend` skill. The skill is the one source of
truth for the flow; anything else in the command file would be a second copy that drifts from it. The command exists
so the flow has a discoverable `/` entry point; the skill also fires on plain words without it. Same pattern as
[note](note.md) and [hashi-hook](hashi-hook.md).

## Why /amend Runs in the Main Session, Never as a Dispatched Subagent

WHY: The command invokes the skill in the session the user is typing in, because the flow asks the user questions and
a dispatched subagent cannot ([note-amend](../skills/note-amend.md), "Why /amend Runs in the Main Session, Not as a
Subagent").
