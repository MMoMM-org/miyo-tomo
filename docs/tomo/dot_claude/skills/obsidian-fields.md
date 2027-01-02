# WHY: obsidian-fields skill

> Rationale for decisions in `tomo/dot_claude/skills/obsidian-fields/SKILL.md`.

## Why there is no `frontmatter.strict` flag

WHY: The flag promised that Tomo refuses a note with missing required fields, or warns and proceeds. No script ever read it, and neither the installer nor a profile set it, so it was a switch with no effect. Removed in 0.1.2 rather than built, because a real gate would be new blocking behaviour in Pass 2 that nobody has asked for.

A `strict` key left in an existing `vault-config.yaml` stays harmless: nothing reads it.

## Why the skill no longer says Tomo never breaks the required schema

WHY: That was a guarantee no code backs. `token-render.py` reads `frontmatter.optional` for default values and stops on tokens a template requires, but it does not read `frontmatter.required`. Owner decision (2026-11-02): Tomo does not enforce that list.

The rule that an empty value counts as missing stays, unconditionally. It was the behaviour under the default `strict: true`, and it is guidance for the model, not a script check.

## Why the connect callout is only created in a new note

WHY: The line on `connect_callout` said to create the callout when it does not exist. That describes rendering a new note. `/connect` changes a note that exists, and there a missing `up::` or `related::` line goes directly below a heading the user names (spec 053, ADR-4): the user sees the place before approving, and no callout appears that they did not ask for. Limited to new notes in 0.1.3, so that the two rules do not contradict each other when both are loaded. The section on creating an editable callout further down has the same limit since 0.1.4: it said "when it doesn't exist" of every callout, also of this one. The two agents that load this skill, `inbox-analyst` and `moc-architect`, need no more: an entry in a MOC goes into a callout that is there, under a heading or at a line.
