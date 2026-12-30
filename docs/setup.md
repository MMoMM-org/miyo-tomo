# Tomo Setup Guide

This guide walks through Tomo's interactive setup, the launcher, post-install configuration, and operational tasks like authentication and cleanup. For prerequisites and the bare install command, see [Installation](installation.md).

## Install Script Walkthrough

The install script guides you through setup step by step.

### Create new vs. update an existing instance

Tomo supports several self-contained instances side by side (typically one per vault). At the top of the run, the installer reads the instance registry (`~/.tomo/instances.json`):

- **No instances registered yet** — it goes straight to creating your first instance.
- **One or more registered** — it lists them by name and path and asks:

  ```
  Registered instances:
    privat  (/Users/you/MiYo/Tomo/privat)
    work    (/Users/you/MiYo/Tomo/work)

    n. Create a new instance
    Or type the name of an instance to update.
  Choice (n / <name>) [n]:
  ```

  Press `n` (or Enter) to create a new one; type an existing name to re-run setup against that instance. Registry entries whose directory has gone missing are flagged `[stale]` so you can spot them.

When creating a new instance you'll be asked for:

- **Instance directory name** (default `tomo-instance`) — must be unique; the installer re-prompts if the name is already registered.
- **Instance parent directory** (default `~/MiYo/Tomo`) — the parent that will hold `<name>/`. A leading `~` is expanded. If the parent doesn't exist, the installer creates it and notes that it did.

The instance is then created at `<parent>/<name>/`, holding `instance/`, `home/`, `tomo-install.json`, and `begin-tomo.sh`.

### 1. Vault Path

Point Tomo at your Obsidian vault directory. The script validates the path exists and checks for `.obsidian/`.

### 2. Framework Profile

Choose your PKM framework:
- **miyo** — Marcus's vault conventions (LYT-derived with customizations)
- **lyt** — Standard LYT/Ideaverse Pro conventions

For your own framework, start from one of these and copy its profile. See [Configuration](configuration.md#profilesnameyaml--framework-profiles-read-only).

The profile provides default folder mappings, classification categories, and relationship markers. Everything can be overridden later.

### 3. Concept Mapping

For each concept (inbox, notes, maps, calendar, projects, areas, sources, templates, assets) you have three options at each prompt:

- **`d`** — accept the profile default
- **`b`** — launch the directory browser to drill into your vault structure
- **Type a path directly** — for quick manual entry

The directory browser lets you navigate: number keys descend into a subfolder, `0` goes back up, `d` confirms the current path. After each concept, `[b]` takes you back to re-do the previous one, and a final summary lets you jump back to any concept before confirming all.

### 4. Kado Connection

- **Host** — where Kado runs (default: `host.docker.internal` for Docker)
- **Port** — Kado port (default: `23026`, matching Kado's desktop-only bind on `127.0.0.1:23026`)
- **Bearer token** — your Kado API key (must start with `kado_`)

Give Tomo's Kado key write access to your inbox folder only: Tomo writes nothing outside the inbox, and every change to a note elsewhere is applied by Tomo Hashi after you approve it. Read access can stay as wide as the workflows you use need, for example the notes you want `/amend` to change. A wider write scope adds risk without any use: a conversation in which no Tomo workflow runs could otherwise write a filed note directly.

### 5. Git User Configuration

Tomo sets up a git identity so commits made inside the Docker container are attributed correctly. The script reads your host's global git config and offers three options:

- **Use host values** (recommended) — reuses your `git config --global user.name/email`
- **Enter different values** — prompts for name and email
- **Skip** — no git config; you can set it manually later

The values are written to the instance's `home/.gitconfig` (global for the container user). The instance directory itself is **not** git-initialised.

### Tomo Context — live editor context (optional)

*Tomo Context* connects Claude Code inside the container to your live Obsidian editor through the [Tomo Hashi](https://github.com/MMoMM-org/miyo-tomo-hashi) plugin's IDE Bridge. When enabled, Claude can see your **active note, selection, and cursor position** in real time — so a request like "summarise the note I'm looking at" works without pasting a path.

The wizard step is labelled **Hashi IDE Bridge**. To enable it, grab two things from the Hashi plugin in Obsidian:

- **Auth token** — Hashi generates a `hashi_<uuid>` token; copy it from Hashi's settings. The wizard rejects anything not in `hashi_<uuid>` form.
- **Port** — must match the port Hashi listens on (Hashi's default is `23027`). If you change it on one side, change it on the other; a mismatch is the most common failure.

The wizard writes an IDE lock file to the instance home at `home/.claude/ide/<port>.lock` and records the choice in `tomo-install.json`. On the next launch the container spawns a `socat` proxy (container `localhost:<port>` → `host.docker.internal:<port>`) and auto-connects Claude Code to the bridge — no manual `/ide` needed.

> **The green Hashi icon means *connected*, not *working*.** It confirms the socket handshake only — it does **not** verify that editor context is actually flowing or that the rest of Hashi is healthy. If the icon is green but context isn't reaching Claude, see [Troubleshooting → Tomo Context](troubleshooting.md#tomo-context-ide-bridge) and Hashi's own [context guide](https://github.com/MMoMM-org/miyo-tomo-hashi/blob/main/docs/context.md).

Change or disable Tomo Context anytime by re-running `install-tomo.sh` or `update-tomo.sh`.

### 6. Instance Creation

The script creates your instance under `<parent>/<name>/instance/` with agents, commands, skills, and config files copied from `tomo/` source. It writes an instance-level `.gitignore` (excluding `.mcp.json` with your Kado token, and runtime state) for users who later choose to `git init` the instance themselves.

The instance is **not** git-initialised by the installer — it is bind-mounted infrastructure, not a code project, and a nested `.git/` inside a gitignored directory has caused accidental wipes in the past. Versioning lives in the host source repo.

### 7. Docker Home Setup + Launcher Generation

Sets up `<parent>/<name>/home/` as the Docker `/home/coder` mount, including Claude Code auth from your host (if available) and the `.gitconfig` from step 5. Then renders `scripts/lib/begin-tomo.sh.template` into `<parent>/<name>/begin-tomo.sh` with all paths baked in — this is the launcher you run to start sessions for this instance.

Tomo's branded Claude Code themes (`tomo/dot_claude/themes/tomo-*.json`) are also seeded into the home at `~/.claude/themes/`. Inside a session, select one with `/theme` (Tomo Ai 藍, Tomo Murasaki 紫, Tomo Cha 茶). They are home-level only — they never touch your host `~/.claude/`, and you can tweak any `.json` live (hot-reload) or drop in your own.

The home's `~/.claude/settings.json` gets Tomo's defaults from `docker/home-settings.json`: today that enables Claude Code's built-in **"You should know"** plugin (`cc-plugin-you-should-know@builtin`), a small side agent that reads along and warns you when it spots something you or Tomo might have missed — for example that applying an instruction set deletes the inbox source note (#183). Install and `update-tomo.sh` merge these defaults into the existing file, and every key already there wins: turn the plugin off with `/plugin disable cc-plugin-you-should-know@builtin` and it stays off on the next update; your `/theme` and `/model` choices are kept too. If the file is not valid JSON, both scripts leave it untouched and say so.

Why the home and not the instance `.claude/settings.json`: the instance file is eval-gated (`evals/README.md`), and a side agent reading along could change what an eval run sees. The home settings are outside the eval session.

### Statusline

The Tomo statusline (`tomo/scripts/tomo-statusline.sh`) renders as colored **pills**:
`✦ Model` · `友 Instance` · `🧠 Context` (fill bar, green→amber→red by load) ·
`門 Kado` (gate port + connectivity/tags) · `橋 Hashi` (IDE-bridge port, shown only when connected).
Pill colors are read **live from the active `/theme`** — switch theme and the statusline follows;
with no custom theme a built-in fallback palette is used.

Two knobs tune it — **style** and **caps**:

| Knob | Values | Default |
|------|--------|---------|
| style | `d` two-tone · `c` ghost · `b` powerline | `d` |
| caps | `round` · `square` · `none` | `round` |

Set them per instance in `~/.claude/tomo-statusline.conf` (`key = value` lines), which is
**hot-reloaded every render** — edit it and the next prompt updates, no relaunch:

```conf
style = c
caps  = square
```

A one-off override via the `TOMO_STATUSLINE_STYLE` / `TOMO_STATUSLINE_CAPS` environment
variables takes precedence over the file (useful for quickly trying a style).

Rounded caps need a **Nerd Font** in your host terminal (the container only emits bytes — your
terminal renders the glyphs). No Nerd Font? Set `TOMO_STATUSLINE_CAPS=square` (block caps `▌▐`,
render in any font) or `none`. See the styles and themes rendered side by side in
[`statusline-preview.html`](statusline-preview.html) (open in a browser).

### 8. Registry Update

Finally, the installer records the instance in `~/.tomo/instances.json` (name → path → source repo → version) so future install/update runs can find it. The registry is a rebuildable index: if it's lost, your instances still launch via their own `begin-tomo.sh`, and the next install re-creates the entry. A registry write failure does not abort an otherwise successful install.

## Launcher (begin-tomo.sh)

Each instance has its own launcher with hardcoded paths, generated at `<parent>/<name>/begin-tomo.sh` (default parent `~/MiYo/Tomo`). Run the launcher for the instance you want to start:

```bash
bash ~/MiYo/Tomo/<name>/begin-tomo.sh                 # start Claude Code in the container
bash ~/MiYo/Tomo/<name>/begin-tomo.sh --rebuild-image # force Docker image rebuild
bash ~/MiYo/Tomo/<name>/begin-tomo.sh --bash          # launch a bash shell (debugging)
bash ~/MiYo/Tomo/<name>/begin-tomo.sh --help          # show all options
```

**First run**: The launcher builds the Docker image from the source repo's `docker/` automatically. Subsequent runs reuse the existing image unless you pass `--rebuild-image`.

**Update check**: On every launch the launcher compares this instance's installed `tomoVersion` against the source repo's current version (via the source path baked in at install). If the instance is **behind**, it prints the installed and available versions and asks `Update now? [y/N]`:

- **`y`** — runs `update-tomo.sh --instance <name>` for you, then relaunches.
- **anything else** — launches the current version anyway.

The check is non-fatal: if the source repo or version info can't be read, it is skipped silently and never blocks launch.

**Tab title**: While the session runs, the launcher names the terminal tab `友 Tomo · <name>` so it is not labelled after the `docker` process, and clears the title when the session ends. Claude Code's own title updates are switched off inside the container so they do not overwrite it. The tab icon your terminal shows (in iTerm2 the Docker whale) comes from the host process and cannot be changed by the launcher. The title shows in iTerm2 and WezTerm with their default settings. If your terminal builds tab titles itself, it does not show unless that code uses the title the launcher sets. Examples: an iTerm2 profile with a title function, iTerm2's "Applications in terminal may change the title" switched off, or a WezTerm `format-tab-title` handler that ignores `pane.title`.

**Re-auth**: When your Claude Code credentials expire or you want to switch accounts, run `claude login` inside the container. Port 10000 (the OAuth callback) is not exposed by default — normal operation runs off the mounted credentials. Expose it for the in-container login by passing `--auth-port` for a single launch, or set `"exposeAuthPort": true` in `tomo-install.json` to make it persistent; the login then completes without restarting Tomo.

**Regenerating**: The launcher is regenerated every time you run `install-tomo.sh` or `update-tomo.sh` for that instance — re-run either if paths change.

## Non-Interactive Mode

For automated setups, `--non-interactive` uses defaults for every prompt (and requires at least `--vault`). Name and place the instance with `--instance-name` and `--instance-location` (the parent dir):

```bash
bash scripts/install-tomo.sh \
  --vault /path/to/vault \
  --profile miyo \
  --kado-host host.docker.internal \
  --kado-port 23026 \
  --kado-token kado_your_token \
  --instance-name work \
  --instance-location ~/MiYo/Tomo \
  --non-interactive
```

By default a `--instance-name` that already exists in the registry is rejected as a duplicate. To re-run setup against an existing instance non-interactively, add `--update` (which requires `--instance-name`):

```bash
bash scripts/install-tomo.sh --update --instance-name work --vault /path/to/vault --non-interactive
```

## After Installation

### First Session — Explore Your Vault

Start Tomo and run the vault explorer:

```
/explore-vault
```

This scans your vault via Kado to discover:
- Folder structure and note counts
- Frontmatter field patterns
- Tag taxonomy
- Relationship markers (up::, related::)
- Callout usage (editable vs protected)
- MOC hierarchy and topics

You confirm each discovery step. Results are written to `vault-config.yaml` and `discovery-cache.yaml`.

### Processing Inbox

Once exploration is complete:

```
/inbox
```

Tomo works out what to do next from what it finds in your inbox.

## Authentication

### Existing Claude Code User

The install script extracts auth from `~/.claude.json` and `~/.claude/.credentials.json` automatically.

### First-Time User

1. Run your instance's launcher: `bash ~/MiYo/Tomo/<name>/begin-tomo.sh`
2. Claude Code prompts for authentication
3. Follow the browser login flow
4. See [Troubleshooting](troubleshooting.md) if the auth callback fails

## Updating an Instance

Apply the instruction sets that are waiting, then update Tomo Hashi to 0.36.0, then Tomo; the [release notes](release-notes.md) say why.

The quickest way is the **`update-tomo.sh` shim** that install renders into each instance directory, beside `begin-tomo.sh`. From the instance directory just run:

```bash
./update-tomo.sh              # update this instance
./update-tomo.sh --dry-run    # show the plan, write nothing
./update-tomo.sh --yolo       # keep voice settings + skip the confirm
```

The shim delegates to the source repo's `scripts/update-tomo.sh` for this instance (it bakes in the repo path and its own `tomo-install.json`), so all the flags below work through it. It is regenerated on every install/update, like `begin-tomo.sh`.

Equivalently, from the source repo you can target a single instance by name; the path is resolved through the registry:

```bash
bash scripts/update-tomo.sh --instance <name>   # update the named instance
bash scripts/update-tomo.sh --instance <name> --dry-run   # show the plan, write nothing
```

The update runs in two passes — a no-write pre-flight scan that shows what will change (current / update / create / retire), then a confirmation before any writes. It overwrites managed files whose `# version:` changed, skips your user files, re-renders that instance's launcher, refreshes its `tomoVersion`, and updates the registry entry.

You normally don't run this by hand: each instance's `begin-tomo.sh` offers to update itself when it detects the instance is behind the source (see [Launcher → Update check](#launcher-begin-tomosh)).

`--config-file <path>` targets a `tomo-install.json` directly instead of resolving by name (used mainly for test isolation); it is mutually exclusive with `--instance`.

## Instance Git Repository

The installer does **not** git-initialise the instance directory. It is bind-mounted infrastructure, not a code project, and versioning lives in the host source repo. A nested `.git/` inside a gitignored directory has caused accidental wipes, so install avoids it deliberately.

The installer still writes a `.gitignore` at the instance so that if you choose to `git init` the instance yourself, sensible defaults apply. It excludes:
- `.mcp.json` — contains your Kado bearer token, never commit this
- `.claude/settings.local.json`, `.claude/*.log`, `.claude/cache/` — Claude Code runtime state
- `tomo-tmp/` — pipeline scratch
- OS cruft (`.DS_Store`, `Thumbs.db`)

`config/`, `cache/` and `state/` are not on that list. They hold titles and paths of your notes, so keep the repository private or add them.

## Backup and Restore

Pass `--instance <name>` for every instance created in its own folder. Without it, both scripts act on the repo-root dev instance.

```bash
bash scripts/backup-tomo.sh --instance <name>                    # archive to tomo-backups/ next to the instance
bash scripts/backup-tomo.sh --instance <name> --dry-run          # list what would be archived
bash scripts/backup-tomo.sh --instance <name> --output <path>    # choose a directory or file
bash scripts/backup-tomo.sh --instance <name> --keep 5           # keep the 5 newest archives, default 10, 0 keeps all
bash scripts/restore-tomo.sh <archive.tar.gz> --instance <name>  # asks before it overwrites
```

`bash scripts/cleanup-tomo.sh --list` shows the registered names.

The archive holds `tomo-install.json`, the instance's `config/`, `.mcp.json`, `.claude/settings.local.json`, `voice/config.json` and the Docker home with your Claude Code login and the transcripts of your sessions. Managed files and voice models are left out, because an update or a new download brings them back. `tomo-tmp/`, `state/` and `cache/` are left out too, so finish open suggestions, drafts and reviews before you move to a restored instance.

Your vault is not in the archive. Back it up separately.

The archive contains your Kado and Claude Code credentials. It is written readable by you only, so treat every copy the same way. It sits next to the instance and survives a cleanup, not a disk failure, so keep a copy on another device.

To restore, run the installer first so the instance exists, then `restore-tomo.sh`. `--dry-run` shows what would be restored, and `--force` skips the prompt. With `--instance`, the archive must come from that same instance, otherwise the restore stops before it writes anything.

### Protect the instance like your vault

The instance directory holds more than settings. Claude Code keeps a
transcript of every session in `home/.claude/projects/`, with everything the
model read — for a `/review` run that is your daily notes and journal entries
in full. A `/review` run hands its work to three Claude sub-agents — Haiku
condenses the period, Sonnet takes up what your previous reviews left open,
Sonnet also writes the proposals — and each of them leaves its own transcript
there too. `instance/config/` and `instance/cache/` hold titles, topics and
paths of your notes, and `instance/tomo-tmp/` keeps working files between
steps. Claude Code deletes a transcript after 30 days, and Tomo deletes some
of its working files. The rest stays until you remove it. Keep `instance/`,
`home/` and every backup archive on the same footing as your vault: an
encrypted disk, the same backup and sync rules, never shared or committed.
[PRIVACY.md → Where read content rests](../PRIVACY.md#where-read-content-rests)
names each place.

## Cleanup / Re-install

For a clean re-run (useful during testing or after config mistakes):

Cleanup is two separate operations. **registry-only** just drops the instance
from the registry (`~/.tomo/instances.json`) and prints the folder path for you
to delete yourself — it never touches your files. **delete-disk** also removes
the files. Interactive runs are asked which one; non-interactive runs default to
the safe registry-only action.

```bash
bash scripts/cleanup-tomo.sh --list                        # list registered instances
bash scripts/cleanup-tomo.sh --instance <name>             # ask r/d/N (registry-only if piped)
bash scripts/cleanup-tomo.sh --instance <name> --registry-only   # deregister; you delete the folder
bash scripts/cleanup-tomo.sh --instance <name> --delete-disk --force  # deregister AND delete files
bash scripts/cleanup-tomo.sh --instance <name> --dry-run   # preview; change nothing
```

`--keep-home` / `--keep-instance` preserve those dirs during a `--delete-disk`
run (e.g. keep Claude auth credentials). Omitting `--instance` targets the
repo-root dev instance.

A `--delete-disk` run removes the instance's files: `instance/`, `home/`, the launcher and `tomo-install.json`. As a safety check it refuses `/`, `$HOME`, the repo root, relative paths and shallow paths.
