# Troubleshooting

> A note that moved before Hashi applied the set, a note with two frontmatter blocks, or a write refused because the note is open with unsaved changes usually comes from a template or a vault plugin. See [Vault Compatibility](vault-compatibility.md). What each refused write means: [Blocked Writes (Kado Conflicts)](#blocked-writes-kado-conflicts).

## Authentication

### Browser Auth Callback Fails (String Too Long)

**Symptom:** After authenticating in the browser, the callback URL doesn't work.

**Cause:** The auth callback string is very long and some browsers wrap it across two lines.

**Solution:**
1. Copy the entire callback string from the browser URL bar
2. Paste into a plain text editor
3. Remove the line break so it becomes one continuous string
4. Paste the fixed string back and press Enter

### No .credentials.json Found

**Symptom:** Install script warns about missing `.credentials.json`.

**Solution:** Run `claude login` inside the container on first start.

## Kado Connection

### Container Can't Reach Kado

**Symptom:** MCP connection errors when running `/inbox` or `/explore-vault`.

**Check:**
1. Kado is running: `curl http://localhost:23026/mcp` (should respond, not timeout)
2. Correct host/port in `tomo-install.json` and `.mcp.json` — Kado binds `127.0.0.1:23026` by default
3. Bearer token is valid (starts with `kado_`)

**Platform-specific:**
- **macOS:** `host.docker.internal` resolves automatically
- **Linux:** `host.docker.internal` may not resolve — use your host's IP address or add `--add-host=host.docker.internal:host-gateway` to Docker run

### Kado Permission Denied

**Symptom:** "Permission denied" or "gate: scope" errors from Kado.

**Cause:** Your API key doesn't have access to the requested vault path.

**Solution:** Check Kado's API key configuration — ensure the key's whitelist includes the folders Tomo needs (inbox, notes, maps, calendar, templates).

### /note Cannot See Any Templates

**Symptom:** `/note` says the template folder is empty or not readable, or that a listed template cannot be read.

**Cause:** `/note` needs read access to your template folder, and your Kado API key does not have it. An empty result from Kado can mean the folder is empty or that the key is not permitted to read it.

**Solution:** Either grant the key read access to the template folder in Kado, or do not use `/note`.

### Blocked Writes (Kado Conflicts)

**Symptom:** a write to your vault is refused, and Tomo tells you why in its own words. Kado refuses a write instead of overwriting something you have not seen, and with Kado 1.5.0 or newer it names the cause. Nothing was overwritten in any of these cases.

| Cause | What it means | What you do |
|-------|---------------|-------------|
| Changed since read | The note changed after Tomo read it, for example you or a plugin edited it | Retry. Tomo reads the note again first |
| Heading moved | A heading Tomo writes under moved after Tomo read the note | The same as changed since read: Retry |
| Open with unsaved changes | The note is open in Obsidian and has changes that are not saved yet | Save it (Cmd+S) or close it, or wait about two seconds for Obsidian's auto-save, then Retry |
| Name already taken | A note with that name already exists | Retrying unchanged fails again. Decide in Obsidian what happens to the existing note; in `/review`, choose Drop |
| Required check missing | Tomo wrote without the check Kado requires | Nothing to fix in your vault. This is a Tomo problem: please [report it](https://github.com/MMoMM-org/miyo-tomo/issues) |

With a Kado older than 1.5.0 Tomo cannot tell the causes apart and treats every refusal as changed since read. Update Kado to 1.5.0 or newer.

When you drop a review and its document is open with unsaved changes, its name is already taken, or the required check is missing, Tomo stops instead of trying again. Do what the table says for that cause, then run `/review` again and choose Drop.

A plugin that stamps open notes causes "open with unsaved changes" even when you typed nothing; see [Vault Compatibility](vault-compatibility.md#plugins-that-stamp-open-notes).

## Tomo Context (IDE Bridge)

*Tomo Context* is the live editor-context bridge between Obsidian (via the [Tomo Hashi](https://github.com/MMoMM-org/miyo-tomo-hashi) plugin) and Claude Code in the container. The Tomo side is only a `socat` TCP proxy plus an IDE lock file — the bridge itself lives in Hashi.

### The Green Hashi Icon Only Means "Connected"

A green Tomo Context icon in Obsidian confirms the **socket connection** is up — it does **not** confirm that editor context is flowing or that Hashi is otherwise functioning. Read it as "the pipe is open," not "everything works." If the icon is green but Claude doesn't see your active note, selection, or cursor, the problem is downstream of the connection — start with Hashi's [context guide](https://github.com/MMoMM-org/miyo-tomo-hashi/blob/main/docs/context.md).

### The `橋:<port>` Statusline Indicator Can Lag Behind Reality

Claude Code's statusline shows a Hashi segment — `橋:<port> ✓` (green) when Hashi is reachable, `橋:<port> ✗` (red) when it isn't. This indicator probes the **real host upstream** (`host.docker.internal:<port>`), so green genuinely means Hashi is answering — but it can be **stale for a short window** in two compounding ways:

1. **It is cached for 60 seconds.** A reachability probe on every render would be wasteful, so the result is reused for up to 60s. Toggling Hashi on or off won't flip the indicator until the cache expires.
2. **It only refreshes when Claude Code re-renders the statusline — i.e. on activity.** While Claude sits idle at the prompt, nothing re-renders, so the segment can show a value older than 60s. Type a message or run a tool and it refreshes (subject to the cache above).

**This is expected, not a bug.** If the indicator disagrees with reality after you've toggled Hashi, do something in the session (or wait past the 60s cache) and it will catch up. The actual bridge connection is unaffected by what the indicator shows.

### socat "Connection refused" / Port Mismatch

**Symptom:** The proxy log at `~/.claude/ide/socat.log` inside the container (`tomo-home/.claude/ide/socat.log` on the host) shows repeated lines like:

```
2026/05/31 10:02:50 socat[1769] E connect(5, AF=2 192.168.65.254:23027, 16): Connection refused
```

These are written to the logfile, **not** the interactive session — a dead upstream no longer floods the terminal (fixed in #48).

**Cause:** The container proxy tried to reach Hashi at `host.docker.internal:<port>` (here port `23027`) but nothing was listening there. Almost always this is a **port mismatch** — Tomo Context and Hashi are set to different ports — or Hashi isn't running / isn't listening yet.

> If the address in the error is in the `0.x.x.x` range (e.g. `0.250.250.254`) rather than a real gateway IP, `host.docker.internal` isn't resolving — relaunch with an up-to-date `begin-tomo.sh` (`update-tomo.sh`), which maps `host.docker.internal:host-gateway` on the container (#48). An old launcher without that mapping is the usual cause of a *permanent* connection-refused loop.

**Fix:**
1. Check the port Hashi is actually listening on in its plugin settings (Hashi's default is `23027`).
2. Re-run `install-tomo.sh` or `update-tomo.sh` and set the Tomo Context port to **the same value** — the two must match.
3. Make sure Obsidian + Hashi are running *before* you launch the container, so the proxy has something to connect to.
4. Relaunch `begin-tomo.sh`.

### Full Troubleshooting Lives on the Hashi Side

Tomo only owns the proxy and the lock file. For anything past the connection — context not updating, handshake/version mismatches, the bridge dropping — see Hashi's authoritative guide: **<https://github.com/MMoMM-org/miyo-tomo-hashi/blob/main/docs/context.md>**.

## Vault Explorer

### /explore-vault Finds No Notes

**Symptom:** Structure scan shows 0 notes for all concepts.

**Check:**
1. Vault-config concept paths match your actual vault folders
2. Kado can read those folders (test: `kado-search listDir` on a concept path)
3. Vault is not empty

### Discovery Cache Is Empty

**Symptom:** `discovery-cache.yaml` has zero MOCs.

**Possible causes:**
- No files in configured `map_note.paths`
- MOC tag not matching (check `map_note.tags` in vault-config)
- Kado can't read the maps folder

### Frontmatter Detection Shows Wrong Fields

**Symptom:** `/explore-vault` proposes incorrect required/optional fields.

**Solution:** When prompted, edit the proposed fields. You can also manually edit `vault-config.yaml` `frontmatter:` section after discovery.

## Inbox Processing

### /inbox Shows "Nothing to Process"

**Symptom:** `/inbox` reports idle, but you have files in the inbox.

**Check:**
1. Files are Markdown notes. A note needs no frontmatter, but an attachment on its own is not picked up.
2. Files are in the configured inbox folder, `concepts.inbox` in `vault-config.yaml`
3. Files carry no `tomo.state` in their frontmatter. `tomo.state: captured` means Pass 1 has already seen the file, so `/inbox` skips it. Never add it by hand. To suggest such a file again, run `/inbox --pass1 --force`.
4. Kado can list and read the inbox folder

### /inbox Does Not Know Your Inbox Folder

**Symptom:** `/inbox` stops with a message that `config/vault-config.yaml` is missing, cannot be read, or names no usable inbox folder.

**Cause:** Tomo reads your inbox folder from `concepts.inbox` in that file. Without it, Tomo stops instead of guessing a folder.

**Solution:** The file is `tomo-instance/config/vault-config.yaml`.
- **Missing:** restore it from a [backup](setup.md#backup-and-restore), or run `bash scripts/install-tomo.sh` again.
- **Cannot be read:** correct the YAML near the line the message names.
- **No usable folder:** set the folder, relative to your vault:
  ```yaml
  concepts:
    inbox: "100 Inbox/"
  ```
  The whole vault (`/`) cannot be the inbox.

### Suggestions Document Not Generated

**Symptom:** Pass 1 runs but no suggestions file appears.

**Check:**
1. Kado can write to the inbox folder
2. Check stderr output for errors during analysis

### Token Rendering Fails

**Symptom:** Instruction set has `{{unresolved}}` tokens.

**Check:**
1. Template files exist at the configured paths (verify via Kado)
2. Required tokens (uuid, datestamp, title) should always resolve
3. Config-sourced tokens need matching `frontmatter.optional` entries with defaults

### instructions.json Missing or Malformed

**Symptom:** Pass 2 finished but `*_instructions.json` wasn't written, or the JSON looks wrong.

**Check:**
1. `instruction-render.py` stderr output — it logs each rendered file plus the final paths for `manifest.json`, `instructions.json`, and `instructions.md`.
2. Validate the JSON is machine-consumable:
   ```bash
   python3 scripts/instructions-dryrun.py /path/to/YYYY-MM-DD_HHMM_instructions.json
   ```
   This flags everything Tomo Hashi would refuse the set for, and prints a one-line summary per action. Exit 0 = ready for Tomo Hashi / manual apply.
   Tomo runs the same check before it delivers a set. When it fails, nothing is delivered and the line `this is not a valid instruction set for Hashi` names the action and the field. That is a fault in Tomo, not in your notes: please report it with those lines.
3. `instructions.json` should conform to `tomo/schemas/instructions.schema.json`. The `actions[]` array covers every action the human-readable `instructions.md` references.

### Tracker / Daily-Log Update Skipped for an Inbox Item

**Symptom:** A fleeting note (e.g. `Sport.md`) ends up in the **Suggestions** section of the suggestions doc instead of triggering a tracker update or daily-log entry. The analyst marks it `create_atomic_note` even though the content clearly belongs in a daily note.

**Cause:** The note's date is older than `daily_log.cutoff_days` (default `30`). The analyst protects you from accidentally rewriting old daily notes during catch-up runs — items past the cutoff get *no* daily-note action, only an atomic-note proposal as fallback.

**Check:**
1. Inspect the item's analyst result in the instance:
   ```bash
   cat tomo-instance/tomo-tmp/items/<stem>.result.json | python3 -m json.tool | grep -A2 issues
   ```
   Look for: `"Date YYYY-MM-DD is older than cutoff (N days before TODAY = …). Daily note update skipped."`
2. Verify your `vault-config.yaml`:
   ```yaml
   daily_log:
     cutoff_days: 30   # items with content/filename date older than this are skipped
   ```

**Fix options:**
- **Update the note's date** to within the cutoff (edit content / filename so the analyst's date heuristic returns a recent date).
- **Increase `cutoff_days`** to cover your testing window. Recommended for capture-then-batch-process workflows where you accumulate fleeting notes for weeks before running `/inbox`.
- **Effectively disable the cutoff** by setting `cutoff_days: 9999`. Removing the field does not help, because Tomo then uses the default of 30. Trade-off: you lose the safety guard against editing very old daily notes.

The cutoff is set during install via `tomo-daily-log-wizard` (`/tomo-setup`) or by editing `vault-config.yaml` directly. Re-run `/tomo-setup` to walk through the wizard's defaults.

### Operational Tip: `/clear` Between Passes Saves Context

**When:** Multi-pass `/inbox` runs in the same Claude Code session.

`/inbox` is split into Pass 1 (analyze) and Pass 2 (render instructions), with optional Step 2.5 fan-resolve in between. Each phase dispatches subagents whose final messages get folded back into the parent session's context — and the parent context is **cumulative across phases** until the session ends or `/clear` is run.

**Concrete numbers from a measured run** (sonnet, 200k context window):

| Phase | Cumulative context |
|---|---|
| Pass 1 dispatch + reduce | 41% (82k of 200k) |
| Pass 2 Step-2.5 trigger | 46% (93k) |
| Pass 2 reconciliation | **49% (98k)** |

Without `/clear`, peak parent context grows roughly +5-15k per `/inbox` re-trigger. On larger inboxes or multiple Step-2.5 loops it can hit 70-80% — close to the compaction zone where Claude starts summarizing your conversation.

**Recommendation:** Run `/clear` between phases when you're not actively chatting about previous results.

| After phase | Safe to `/clear`? | Why |
|---|---|---|
| Pass 1 (suggestions doc in vault) | Yes | All state lives in `tomo-tmp/` + the vault. `/inbox` re-resumes by reading state files. |
| Step 2.5 (fan doc in vault) | Yes | Fan doc is in vault; `tomo-tmp/inbox-state.jsonl` + `items/` carry the rest. |
| Pass 2 (instructions in vault) | Yes | Instructions ready for Hashi or manual apply. |

**Caveat:** `/clear` cleans the conversation history — anything you wanted to ask Claude about (e.g. "why was Sport.md skipped?") loses context. Inspect `tomo-tmp/items/<stem>.result.json` directly afterward; the issue field there tells the same story.

`/clear` works well when the workflow is: trigger `/inbox` → review the doc in Obsidian → `/clear` → trigger `/inbox` again. For interactive debugging sessions, keep the context.

---

### `/inbox` Keeps Running the Same Pass

**Symptom:** Running `/inbox` repeatedly does the same thing — re-runs Pass 1 instead of advancing to Pass 2, or rebuilds an instruction set you already have.

**Cause:** `/inbox` is state-driven — it inspects inbox contents to decide what's next. If the expected marker is missing, it falls back to an earlier pass.

**Check:**
1. **Pass 1 → Pass 2 transition** — the `*_suggestions.md` doc must contain `- [x] Approved` at the top (the whole-document approval). Without it, `/inbox` assumes Pass 1 is still pending and re-runs it.
2. **Pass 2 re-running** — this is about **coverage**, not checkboxes. An approved suggestions doc is considered done when some instruction set in the inbox names it under `tomo.sources[].path`. Two things break that: the instruction set was deleted while its suggestions doc stayed, or the suggestions doc's body changed since the set was built (a checksum mismatch, reported as a `checksum_mismatch` drift indicator). Either un-covers it, and the next `/inbox --pass2` builds its set again. A plain `/inbox` does not look at a document whose set was already built.
3. **The `- [x] Applied` checkboxes do not affect `/inbox` at all.** Nothing in Tomo reads them, and Hashi only ticks them. Ticking or un-ticking them will not change what the next run does, so do not debug routing by editing them.
4. **Source items** carry their state in the `tomo.state` frontmatter field (`tomo.state: captured` for inbox items). Tomo writes it once at Pass 1 and never changes it — `captured` is the only state a source item has, so it is never a routing signal you need to inspect.
5. If Obsidian is syncing, give the frontmatter changes a moment to propagate before re-running `/inbox`.

### Hashi Refused a Change Because the Note Changed

**Symptom:** after you applied an instruction set, Hashi says that a change was refused because the note "changed since Tomo read it". The other changes were applied.

**Cause:** the note no longer holds what Tomo read. Nothing was written for this change, and your text is as you left it. It does not have to be your own edit: a plugin may have changed the text, or Obsidian adjusted a link because you renamed another note.

**Solution:** decide in Hashi; you do not have to run Tomo again.

1. Click **Open instruction fixer** in Hashi's summary, or run the command of that name. The refused change is marked `needs your decision`.
2. Compare **Current in note** with **Tomo proposes**.
3. Choose **Apply anyway** to overwrite the current text, or **Drop** to keep it. For an inbox note, **Apply anyway** deletes the note. A change you dropped is not tried again, and changes that need it are skipped too.
4. Apply the set again to carry out changes that waited for this one. What was already done is not done twice.

Some refusals offer only **Drop**: a new line for a note that has one by now, and a change to a property.

Until you decide, every new run of the set checks the note again. If you took your edit back, the change is then applied.

What is protected and what is not: [Process inbox items → If you edit a note before you apply](workflows/inbox.md#if-you-edit-a-note-before-you-apply).

### Hashi Refuses a Whole Instruction Set

**Symptom:** Hashi applies nothing and says `This set predates the guard update — have Tomo rebuild it`.

**Cause:** the set was built by a Tomo from before this check, so it does not say what Tomo read. Nothing in your vault was changed.

**Solution:** have Tomo build the set again. Do not edit its files by hand.

- Before you run `/inbox --pass2`, delete the suggestions documents you are done with: it builds a set for every approved one that has none.
- For a set from an inbox suggestions document, delete both of its files, the `_instructions.md` and the `_instructions.json`, keep the document and run `/inbox --pass2`. A plain `/inbox` does not build it again.
- From a `/garden-audit` report or a `/moc-propose` proposal Tomo builds a set only once. For a proposal, first note its **Trigger** line. Then delete the set and the document and run the command again: `/garden-audit audit` for a report, `/moc-propose` with the same words as in the **Trigger** line for a proposal.
- For a delivered review, delete both files of the set, keep the review document and run `/review`. Tomo offers the review again: choose `Continue`. Your edits in the document stay.

The full steps, also for a set from `/note` and for a delivered review, are in [Release notes → Rebuild a set that was refused](release-notes.md#rebuild-a-set-that-was-refused).

If the message says that the set may target a newer Tomo, update Hashi instead.

### Something You Approved Is Not in the Instruction Set

**Symptom:** the instruction set, or the report of `/inbox`, has a line that starts with **Not deleted**, **Not changed**, **Not filed**, **Not created** or **Not extended**.

**Cause:** Tomo leaves a change out when it cannot make it safely, and names it with the reason in the instruction set and in its report.

- **Not deleted** — the inbox note stays, and the line says why. Either you asked for it, for example with `Keep source files`, or Tomo is not certain that all of its text was filed. In the second case check the note, then delete it yourself.
- **Not changed** — for example the note could not be read, has no certain place for a new line, or two approved entries set the same tracker to different values. Make the change by hand if you still want it. When Tomo cannot find the merged text of tagged notes any more, the suggestions document still shows it.
- **Not filed** or **Not created** — for example there is already a note at that place. Links to it are left out too.
- **Not extended** — the MOC that was to get more notes was not found, its name exists more than once, or Tomo could not check it. Nothing was changed for its notes.

### An Attachment Move Was Refused — "Inconsistent state"

**Symptom:** Applying the instruction set, one action fails:

```
move_asset | 100 Inbox/Scans/karte.png → Atlas/.../karte.png | failed
Inconsistent state — both source and destination present
```

> **Check the action kind first.** Hashi emits this same message for
> `move_note` as well (confirmed by Hashi, 2026-09-29 — both come from one
> branch). The rest of this entry is about **`move_asset`** only. A failing
> `move_note` means a NOTE name is taken at the destination; that has no
> Attachment-Conflicts section and none of the remedies below apply — resolve
> it by renaming the note or clearing the destination, then re-run `/inbox`.

**Cause:** A file of that name is already in your attachments folder, and the
attachment was sent anyway. This is what **Ignore** does — Tomo warned about it
in the suggestions document and again on the action itself.

It can also happen if you picked **Rename** and the name was free when Pass 1
looked, but something took it before you applied. Pass 2 looks at the vault
again for the final path and reports a taken path as **occupied** (see "Pass 2
Says a Target Is Occupied or Not Checked" below), so in most cases you hear
about it before applying. A change made after Pass 2 ran is the one thing
nothing can see in advance.

**What the failure leaves behind:** the occupying file is untouched, and the
attachment stays in your inbox. But **the note was filed anyway** — the refusal
stops the file move, not the rest of the run — so the filed note now embeds a
path back into your inbox. The link still resolves, because the file really is
still there.

**Fix:**
1. Decide which of the two files you want under that name, and free the name if
   that is the inbox one.
2. The attachment has no note in the inbox pointing at it any more, and a lone
   file in the inbox is not picked up by `/inbox`. File it by hand, or move it
   back beside a note that embeds it and run `/inbox`.

**Avoid it next time:** leave the pre-ticked **Rename** in place. It is the only
remedy that files the attachment and rewrites the embed in your note to match.

### Pass 2 Says a Target Is Occupied or Not Checked

Before Pass 2 writes a move, it looks in your vault at the exact path the
attachment would be filed under — your typed name and folder included, not
just the folder Pass 1 looked at. It reports what it found in the instruction
set and in your terminal: an occupied target under "Attachments still in the
inbox" (no move is written for it), the other findings in the block of the
move that is written. [#185](https://github.com/MMoMM-org/miyo-tomo/issues/185)

**"target occupied:"** — something is already at that path: a file, a folder, or
a file whose name differs only in upper/lower case (some filesystems treat
those as one). The attachment is **not** filed over it. It stays in the inbox,
and so does every note that embeds it, listed under "Attachments still in the
inbox".

1. Decide what you want: free the target in the vault, or pick another name or
   folder in the suggestions document.
2. Before you apply: run `/inbox --pass2 --force`. If you already applied: run
   `/inbox --recover`.
3. If the target is still taken, the suggestions document offers the name (or
   folder) again; if you freed it, the attachment is filed there.

**"Target not checked:"** — the vault did not answer for that path, so Tomo
cannot say whether it is free, and it does not call it free. The move is still
written. You can apply it as it is: if the path turns out to be taken, the
move fails, and the attachment and its note stay in the inbox. To be sure
first, look in the vault for the path named in the message.

**"New folder … will be created on apply"** and **"Embed written with path"**
are information, not problems: the folder you typed on the Folder line in the
markdown doesn't exist yet, or another file has the same name so your note links by full path.

### I Typed a Name or Folder Pass 2 Could Not Use

> **Not the same entry as "Inconsistent state" above.** That one is about a
> move Pass 2 already emitted and Hashi tried and failed to apply — you see a
> specific `failed` action with an error message. This entry is earlier: Pass
> 2 never emits a move at all, nothing fails when you apply, and the only
> trace is a line naming the attachment in the instruction set and in Pass 2's
> own report. If you're looking at a `failed` action, go to the entry above
> instead.

**Symptom:** Nothing errors. You apply the instruction set normally, but
afterward an attachment you typed a replacement name or folder for — and the
note that embeds it — are both still sitting in your inbox. Looking back at
Pass 2's report, or at the instruction set under **"Attachments still in the
inbox"**, you find a line starting `typed name refused` or `typed folder
refused`, naming what you typed and why.

**Cause:** What you typed over the computed name (the Rename line) or folder
(the Folder line) in the suggestions document, or the name in Tomo Hashi's
Suggestions Editor, couldn't be used. Hashi's editor only lets you pick a folder
from your existing folders (the inbox is not offered), so a refused folder can
only come from the Folder line in the markdown. Tomo never corrects it to make it fit — it either
files it exactly as typed, or refuses it. A name is refused when it is blank,
contains `/`, starts or ends with a space or other whitespace such as a tab,
contains a control character, `{{`
or `<%`, or contains one of `\ : * ? " < > |` or `# ^ [ ]`. A folder is
refused when it is blank, leaves the vault (starts with `/`, `~` or `./`,
contains `..`, uses `\` or a drive letter), has an empty part (`//`), has a
part with a space or other whitespace at either end, ends in `/`, contains one of the characters
above, or is the inbox or inside it (upper/lower case and Unicode form are
ignored, so `100 inbox/x` is refused too). [Process inbox items](workflows/inbox.md) lists every rule. When it happens, the
attachment is not filed, and neither is any note in this run that embeds it —
both are held back on purpose, so you get another chance rather than ending up
with a silently mangled filename or a file in the wrong place.

**Fix:**
1. **If you haven't applied yet:** correct the name or folder in the
   suggestions document, then run `/inbox --pass2 --force`.
2. **If you've already applied:** the attachment and its note are still in
   the inbox regardless — run `/inbox --recover`. The re-run proposes the
   default name or folder again; it offers yours again only if that target is
   still taken.

**Avoid it next time:** type a plain filename in the Rename line and put any
folder on the Folder line. Watch for stray leading or trailing spaces: Tomo
refuses a padded name rather than trimming it, so a space you didn't mean to
type will hold the attachment back.

---

## Docker

### Image Build Fails

**Symptom:** `docker build` fails during `npm install -g @anthropic-ai/claude-code`.

**Solution:** Check internet connection and Docker DNS. If behind a proxy, configure Docker proxy settings.

### UID 1000 Is Not Unique

**Symptom:** `docker build` fails at `useradd -u 1000 coder` with `UID 1000 is not unique`.

**Cause:** Recent `node:22-bookworm-slim` base images ship with a `node` user already at UID 1000. The Dockerfile removes it before creating `coder` — if you see this error, you're on an older Dockerfile.

**Solution:** Pull the latest Tomo changes (`git pull`) and rebuild the image. The fix is in `docker/Dockerfile` — the base image's existing UID-1000 user is removed via `userdel -r node || true` before `coder` is created.

### Container Exits Immediately

**Symptom:** `begin-tomo.sh` starts but container exits.

**Check:**
1. `tomo-home/entrypoint.sh` exists and is executable
2. Docker image was built successfully
3. Check logs: `docker logs <container_name>`

### Stale Docker Image

**Symptom:** Claude Code or other container tools behave oddly after a Tomo update, or the image is several days old.

**Solution:** Force a rebuild:
```bash
bash begin-tomo.sh --rebuild-image
```

This rebuilds `miyo-tomo:latest` from `<tomo-repo>/docker/Dockerfile` before launching. Useful after pulling Dockerfile changes or dependency updates.

### OAuth Re-authentication

**Symptom:** Claude Code credentials expired, or you want to switch accounts without touching your instance state.

**Solution:**
```bash
bash begin-tomo.sh --auth-port
```

This launches the container with port 10000 exposed for the OAuth callback. Run `claude login` inside the container and complete the browser login flow. You need the flag only for this launch. Your new credentials are saved to `home/.claude/.credentials.json` in the instance folder. No cleanup or re-install needed.

## `@` File Picker

### Empty Picker / No Results

**Symptom:** Typing `@` shows nothing, or `@<query>` returns no matches.

**Check:**
1. `tomo/dot_claude/scripts/file-suggestion.sh` exists in the instance at
   `.claude/scripts/file-suggestion.sh` and is executable.
2. `.claude/settings.json` has `fileSuggestion` wired to the script.
3. Kado is reachable (the picker falls back to cache but the first run
   needs Kado for `listDir` + `kado-open-notes`).
4. Check the cache directory at `cache/` inside the instance — the picker
   writes `inbox-cache`, `vault-cache`, and `open-notes-cache` files there.

The picker always exits 0 by design. A non-zero exit hides the picker
silently and there's no error banner, so failures surface as "empty
results" rather than stack traces. Run the script manually with a query
to see its stderr:

```bash
echo "catan" | bash .claude/scripts/file-suggestion.sh
```

### Picked Note Doesn't Resolve

**Symptom:** `@Calendar/301 Daily/2026-03-26.md` ends up as a quoted literal
or Claude says it can't find the file.

**Cause:** Kado returns vault-relative paths. Claude Code tries `Read`
locally first, hits `ENOENT`, and the session is expected to fall back to
`kado-read`. If your session doesn't have Kado MCP tools in scope, the
fallback can't happen.

**Check:**
1. The current agent/command has `mcp__kado__kado-read` in its tool list.
2. Kado connection is live (see "Container Can't Reach Kado" above).

### Open Notes Not Appearing

**Symptom:** `@` doesn't surface currently-open Obsidian notes — only
inbox + vault files show up.

**Cause:** `kado-open-notes` requires Kado v0.7.0+. Older Kado versions
return `FORBIDDEN` or no such tool, and the picker silently skips open
notes.

**Solution:** Upgrade Kado to v0.7.0+ (check the Kado plugin version in
Obsidian's Community Plugins pane).

## YAML Errors

### vault-config.yaml Won't Parse

**Symptom:** Scripts fail with YAML parse errors.

**Solution:** Run the YAML fixer:
```bash
python3 scripts/yaml-fixer.py config/vault-config.yaml
```

Common fixes: tabs→spaces, unquoted strings with colons, indentation errors.

### Profile YAML Invalid

**Symptom:** Install script fails loading a profile.

**Check:** Validate profile syntax:
```bash
python3 -c "import yaml; yaml.safe_load(open('tomo/profiles/miyo.yaml'))"
```

## Re-Install / Clean State

### Starting Over After a Bad Config

**Symptom:** You picked wrong concept paths, the wrong profile, or want to reset everything.

**Solution:** Use the cleanup script to remove install artifacts, then re-run the installer:
```bash
bash scripts/cleanup-tomo.sh --instance <name> --dry-run    # preview
bash scripts/cleanup-tomo.sh --instance <name>              # interactive
bash scripts/install-tomo.sh                                # fresh install
```

To preserve your Claude Code auth between re-runs:
```bash
bash scripts/cleanup-tomo.sh --instance <name> --delete-disk --force --keep-home
```

See [Cleanup / Re-install](setup.md#cleanup--re-install) for what each option does.

### An inbox item fails with `shared_ctx_unavailable`

**Symptom:** After `/inbox`, an item is listed under needs-attention with `shared_ctx_unavailable` and a message such as `shared-ctx belongs to run …, expected …` or `context predates spec 040`.

**Cause:** The item's analysis found no usable shared context for this run. It refuses to classify against a context from another run, or one built by an older Tomo, so it stops instead of linking to the wrong MOCs.

**Solution:** Run `/inbox` again. Every run rebuilds the context first. If it keeps failing, check the start of the run for a `shared-ctx-builder` error (for example a missing discovery cache — run `/explore-vault`), and make sure the instance is up to date (`update-tomo.sh`).

### Resetting Working State Between Test Runs

**Symptom:** You're iterating on Pass 1 / Pass 2 changes and need a clean `tomo-tmp/` between runs without re-installing the whole instance.

**Solution:** Use `scripts/reset-tomo-tmp.sh` with the appropriate scope.

```bash
bash scripts/reset-tomo-tmp.sh              # default: --pass2 (clear only Pass-2 outputs)
bash scripts/reset-tomo-tmp.sh --pass1      # full reset for fresh Pass 1
bash scripts/reset-tomo-tmp.sh --all        # nuclear (also clears archive/ and voice/ models)
bash scripts/reset-tomo-tmp.sh --dry-run --pass1   # preview what would be removed
```

What each mode clears:

| Mode | Removes | Keeps |
|------|---------|-------|
| `--pass2` | `parsed-suggestions.json`, `rendered/` | Pass 1 state, suggestions doc, voice transcripts |
| `--pass1` | All Pass-1 + Pass-2 outputs (`items/`, `shared-ctx.json`, `inbox-state.jsonl`, all `suggestions*` files, `.run_id`, `voice/summary.json`) | `archive/` (run history), `voice/` (transcript models), `tag-handler-runs.json` (texts of tag handlers for open suggestions documents) |
| `--all` | Everything in `tomo-tmp/` including `archive/` and `voice/` | (nothing) |

Use `--pass2` between iterations of suggestions.md edits + Pass 2 testing. Use `--pass1` when changing analyst behavior (skill edits, prompt changes, config that affects Pass-1 emission). Use `--all` only when you want true zero state.
