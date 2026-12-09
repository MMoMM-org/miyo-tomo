# Author a Hashi hook

[Tomo Hashi](https://github.com/MMoMM-org/miyo-tomo-hashi) can run your own `.cjs` hooks before or after each action of an instruction set, for example to stamp a frontmatter field on every note it moves. `/hashi-hook` drafts such a hook with you, checks how risky its code is, and delivers it to your inbox. Tomo never places code in your hooks folder itself.

```
/hashi-hook                          # full guided flow
/hashi-hook "stamp moved notes"      # start with the behaviour you want
```

> ⚠️ Hashi hooks run **unsandboxed on your host** with full vault, filesystem, and network access. Tomo drafts the code; reviewing it, testing it, and all liability are yours. **Back up your vault** before moving a hook into place, and again before the next Hashi run.

## Write a hook

1. **Accept the disclaimer.** Without it, nothing happens.
2. **Confirm the hooks folder.** The default is `.tomo-hashi/hooks`. Tomo saves your choice in its config and checks through Kado whether it can see the folder and which hooks already sit there. If Kado cannot see it, the run goes on and the handoff document says access was not verified.
3. **Choose the phase and the action.**
   - `before` runs before the action. If it returns an error, the action is not carried out.
   - `after` runs once the action has changed the vault.
   - The actions: `create_moc`, `move_note`, `link_to_moc`, `add_relationship`, `update_tracker`, `update_log_entry`, `update_log_link`, `delete_source`, `skip`.
4. **Describe what the hook should do,** in your own words.
5. **Tomo drafts the hook.** It prefers the Obsidian API (`app.vault`, `app.fileManager.processFrontMatter`, `app.metadataCache`) and adds no shell commands, file writes outside Obsidian, network calls or environment access unless you insist.
6. **Tomo checks the code** and gives it a risk tier.

## Risk tiers

| Tier | Meaning | What Tomo does |
|---|---|---|
| 🟢 Green | Obsidian API only | Delivers the hook |
| 🟡 Yellow | Touches the filesystem or the environment | Delivers it with a warning block in the handoff document |
| 🔴 Red | Shell, network or filesystem writes | Advises against it and recommends you write it by hand; delivers only if you choose "Generate anyway" |

A hook that could change many notes in one run gets the same warning block, whatever its tier.

## Put the hook in place

Tomo writes two files to your inbox:

- `<timestamp>_<phase>-<action>.cjs`: the hook
- `<timestamp>_hashi-hook-handoff.md`: the handoff document. It opens with the backup reminders and the disclaimer, then says what the hook does, its tier and findings, and gives a review checklist.

Then:

1. Read the code and work through the checklist. Try it on a backup copy of your vault first.
2. Back up your vault.
3. Move the hook to `<hooks folder>/<phase>-<action>.cjs`, without the timestamp. Hashi loads only that name. If a hook of that name already exists, the handoff document says so: moving the new one replaces it.
4. In Hashi, set the hook policy to `Ask` (prompts on the first run) or `Enabled`. `Disabled` blocks all hooks.
5. Back up again before the next Hashi run, and watch Hashi's run log.
