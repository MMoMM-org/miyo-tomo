# WHY: amend (command)

> Rationale for decisions in `tomo/dot_claude/commands/amend.md`.
> Spec 051 (issue #299). The flow itself is explained in [note-amend](../skills/note-amend.md).

## Command Is a Thin Shim Over the Skill

WHY: The `/amend` command file only hands `$ARGUMENTS` to the `note-amend` skill. The skill is the one source of
truth for the flow; anything else in the command file would be a second copy that drifts from it. The command exists
so the flow has a discoverable `/` entry point; the skill also fires on plain words without it. Same pattern as
[note](note.md) and [hashi-hook](hashi-hook.md).

## Why /amend Runs in the Main Session, Never as a Dispatched Subagent

WHY: The flow asks the user questions (missing parts, resume or drop, approval) in plain text and with
`AskUserQuestion`. A dispatched subagent cannot ask the user, and subagents cannot use the Agent tool, so an `/amend`
run dispatched as a subagent would have to guess every answer. The command therefore invokes the skill directly in
the session the user is typing in. Revisit only if the platform lets subagents ask the user.
