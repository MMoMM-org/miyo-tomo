# Live walks

A live walk plays one real Tomo workflow from the first message to the delivered document, and grades what it did. One command builds a throw-away world, runs the dialogue through Claude, checks the result and removes the world again. This page is for maintainers; nothing here is part of a Tomo instance.

A walk is a JSON file that holds the period to work on, the messages to send, the answers to give when Tomo asks, and the limits. Next to it sit the graders that decide the verdict. A review walk plays `/review`; an amend walk plays `/amend` on a note the walk seeds itself; an inbox walk plays `/inbox` on notes the walk puts into an emptied inbox; a garden-audit walk plays `/garden-audit` and the `/inbox` run that builds its set.

A real run costs model time. Start it yourself, from a host terminal that is not sandboxed. An agent session must not start it.

## What you need

- macOS, Node 22 or newer, and Obsidian installed at `/Applications/Obsidian.app`. Set `OBSIDIAN_BIN` to the binary of another install.
- Docker running, and the Tomo image built. Start Tomo once with `begin-tomo.sh` to build it. The command never builds the image.
- The repo's Python environment at `./venv/bin/python`. Set `LIVE_WALK_PYTHON` to use another Python.
- For the token login: the 1Password command line tool (`op`), signed in.
- A repo dev instance at `tomo-instance/` whose `config/vault-config.yaml` holds the `review:` block. Each run copies the review setup from it, read only, and with it the inbox folder an amend walk writes to. Without it the run stops at the install step. A walk with a `setup` of its own does not read it.
- A golden copy of your test vault (see below).
- Optional: a sibling `Hashi/` checkout. When it exists, the check of the delivered instruction set also uses Hashi's own vendored schema.

If the platform, Node version or Obsidian binary is wrong, the command exits with 2 and prints `live walk cannot run here; missing: …` naming each of them. A missing image, golden copy or unignored results area also exits 2, each with its own message.

## One-time setup

### The Claude login

A walk logs in to Claude with its own token, so it never uses your copied session.

1. Run `claude setup-token` and copy the token it prints.
2. Store the token in a password manager item, in 1Password for example.
3. Write the `op://` reference to that item, and nothing else, into `~/.tomo/live-walk/claude-token.ref`. The file holds exactly one line, like `op://<vault>/<item>/<field>`.

At the start of a run, `op read` unlocks the token once; 1Password may ask for Touch ID or a password. The token lives in memory only and reaches the container by variable name. It is never written to a file, and the secret scan checks that it is not in the results.

Without that file the run uses the fallback login. The installer copies your Claude login into the walk's own home, and the run only starts when that login stays valid longer than the walk's longest possible duration (`max_turns` times `turn_timeout_s`). If it expires sooner, the run stops before the first turn and says so. The copy is removed at the end of every run.

### The golden copy

Every run starts from one prepared copy of your test vault, never from the vault itself.

```bash
node scripts/live-walk/walk.mjs snapshot --source <folder>     # copy your test vault
```

- `--source <folder>` is the vault to copy. It must be an absolute path; a relative one exits with 2. Pass it on every snapshot.

The copy goes to `~/.tomo/live-walk/golden`, with a manifest `golden.json` next to it. The command refuses a destination that is not empty: remove an old golden folder yourself first. It keeps only Kado, Hashi, Templater and Linter from the plugins, leaves out caches, logs, trash, archives and old review documents, replaces Kado's keys with a placeholder, switches Hashi's bridge off and sets Hashi's inbox folder to `100 Inbox`. A search for the source's secrets runs over the copy, and a hit refuses the snapshot.

## Run a walk

```bash
node scripts/live-walk/walk.mjs list                     # the walks, with period and step count
node scripts/live-walk/walk.mjs run <walk>               # one run
node scripts/live-walk/walk.mjs run <walk> --keep        # keep the vault, instance and home
node scripts/live-walk/walk.mjs run <walk> --hold        # keep the run's Obsidian open after the grading
node scripts/live-walk/walk.mjs run <walk> --runs 3      # three runs, one after the other
```

- `--keep` leaves the run's vault copy, instance and home on disk and prints their paths, for looking at a failed run. Delete them when you are done. The credentials file is removed anyway.
- `--hold` keeps the run's own Obsidian (its profile, its vault copy, its own Kado, Hashi) open after the grading, so you can apply the delivered instruction set by hand: an insert applied, a replace refused after you edit the section, a replace applied with its fingerprint. Apply it only in the run's Obsidian window, never in your own Obsidian. The command prints the verdict so far, the vault path and the delivered files (or that none was delivered), then waits for Enter or Ctrl-C; the container and the credentials file are gone before the wait starts. Ctrl-C ends the hold like Enter and the normal teardown runs, so the report is written as usual, with `held: yes`; the verdict and exit code are those of the grading, and nothing you do during the hold reaches them or the owner-state check. It needs a terminal (exit 2 otherwise), holds any verdict, combines with `--keep` (the kept vault shows what you applied) and is not with `--runs` above 1.
  Keys pressed before the hold (an Enter typed during the turns) are ignored: the first 250 ms of the wait discard what the terminal buffered, a Ctrl-C in that time included, so press it again after that.
  A real SIGINT or SIGTERM during a hold (a `kill`, or a Ctrl-C in the moment before the wait reads the terminal) gets the emergency teardown instead: Obsidian and the folders go, but there is no final report and no `held: yes` line.
  Hashi's execute command lists the sets of its inbox folder. A golden copy taken before that folder was set has an empty list there (open the set file itself instead); run `snapshot` again into an empty destination to pick it up.
  A hold has no timeout: a forgotten hold keeps the run's Obsidian, its Kado and the key file up until you end it, so end it with Enter when you are done.
- `--runs N` repeats the walk N times, each in a fresh world, and prints one tally at the end. N is at most 20, because every run spends model time.
- `list` prints `<name>  <period>  <n> steps` for each file in `walks/`, or `invalid: <reason>` for a file that cannot be run.

One run does this:

1. It checks the host, the walk file, the results area, the image and the golden copy.
2. It unlocks the login.
3. It hashes your own Tomo state.
4. It builds the world: a vault copy, its own Kado with its own key, a second Obsidian with a temporary profile, its own Tomo instance and home, and a container.
5. It plays the dialogue and prints one line per turn.
6. It grades the run, copies the transcripts, writes the report and scans the results for secrets.
7. It tears the world down: container, Obsidian, credentials file, folders. With `--hold` the container and the credentials file go first, then the command waits for you, then Obsidian and the folders go.
8. It hashes your own Tomo state again and writes the verdict.

## The walk file

A walk is `scripts/live-walk/walks/<name>.json`. The name is lowercase letters, digits and `-`. The loader refuses a file that could only fail, before anything is built.

| Field | Meaning |
|---|---|
| `name` | the walk's name, as in `run <name>` |
| `kind` | `review` (the default), `amend`, `inbox` or `garden-audit`; it decides the checks after the dialogue |
| `period` | `YYYY-Www`, `YYYY-MM` or `YYYY-Qn`; always explicit, "today" never decides it. A review walk needs one; an amend walk may leave it out, and so may the others |
| `seed` | notes to create before Obsidian starts; may be empty. Daily notes: `{"kind": "dailies", "from": "YYYY-MM-DD", "to": "YYYY-MM-DD"}`, inside the period. A filed note: `{"kind": "note", "path": "<vault path>.md", "fixture": "<file>"}`. A source for `/inbox`: `{"kind": "inbox", "path": "100 Inbox/<path>", "fixture": "<file>"}`, a `.md` note or a `.png` picture |
| `setup` | the name of a folder in `walks/_setup/`: the whole configuration of the run's instance. An inbox or garden-audit walk needs one, a review walk may have one |
| `link_updates` | optional, `ask` or `always`: Obsidian's setting "Automatically update internal links" in the vault copy |
| `sets` | how many instruction sets an inbox or garden-audit walk delivers; 1 when left out |
| `steps` | the dialogue, in order; the first is a `send` |
| `end` | a regex for the line that marks a finished run |
| `limits` | `max_turns`, `max_cost_usd`, `turn_timeout_s` |
| `set_check` | `required`, `if-delivered` or `none`: whether a delivered instruction set is checked. A review walk is always `required`; every other walk must name it |
| `disallowed_tools` | optional tool names, passed to every turn as `--disallowedTools` |
| `shared_graders` | optional grader groups from `walks/_graders/<group>/`, graded after the walk's own |

A step is exactly one of:

- `{"send": "<text>"}`: send the text as a turn.
- `{"expect": "<regex>", "answer": {"option": "<regex>"}}` or `{"answer": {"free": "<text>"}}`: when Tomo asks a question matching the regex, choose the option matching the second regex, or type the text.
- `{"expect_end_of_pass": "<regex>"}`: wait for the end of a pass, on the last line of the reply.
- `{"expect_in_reply": "<regex>"}`: the same, on any line. A report of `/inbox` can end on a warning.
- `{"vault": {"tick" | "replace" | "create": {…}}}`: change the vault copy through Kado, inside `100 Inbox/` only. A `tick` then waits, at most two minutes, until Kado's search lists the review document: Obsidian's index lags behind in a vault that was just opened, and the next `/review` finds its document through it.

- `{"vault": {"tick_box": {"file", "below", "label"}}}` and `{"vault": {"replace_lines": {"file", "find", "with", "count"}}}`: change a document of `/inbox` through Kado. `file` is a regex on the name of a file in the inbox, because the name holds the time; the newest match is meant. A box is searched below the first line that holds `below`, up to the next heading. `find` is a regex on whole lines, and any other number of lines than `count` stops the walk; without `count` any number is right.
- `{"vault": {"edit_seed": {"path", "find", "with"}}}` and `{"vault": {"occupy_destination": {"source"}}}`: what the user does outside the inbox after the set was delivered. They change the files of the run's vault copy, because the run's Kado key may not write there. `edit_seed` takes only a note the walk seeded itself. `occupy_destination` puts a note where the set files the note made from `source`, and never over an existing one.

A vault path must lie strictly below `100 Inbox/`. It may not be absolute, hold `..` or a backslash. A `replace` looks for literal text, not a regex.

A note seed writes the file `walks/_seed/<fixture>` to `path` in the run's vault copy. The path ends in `.md`, lies outside `100 Inbox/` and has no segment that starts with `.`. A path the golden copy already holds is refused, so a seed never overwrites a note of your test vault. Seed only invented text: the fixtures are in the repo.

An inbox and a garden-audit walk start with an empty inbox: everything below `100 Inbox/` is removed from the run's vault copy before the seeds are written, because `/inbox` analyses every note it finds. The golden copy keeps its own.

A setup folder may hold `vault-config.yaml` (needed; each of its top-level keys replaces the installed one whole), `discovery-cache.yaml`, `moc-structure-cache.yaml`, `garden-audit-exclusions.yaml` and `review-blocks.json`, and nothing else. A fresh instance has no trackers and no caches, so a walk that needs them brings them. Before the first turn the run reads every seeded note through its own Kado. It stops with `the run's Kado key cannot read seeded notes: …` when the golden copy's Kado settings hide one.

An amend walk sets `"disallowed_tools": ["AskUserQuestion"]`. The note-amend skill then asks its approval question in plain text with a numbered option line, which a step can answer.

Two amend walks accept more than one outcome:

- `amend-templater-draft` ends on the approval question, on `stage`'s refusal, or on the question the skill asks when it refuses `<%` before drafting, which is what it did live. `stage` may never run, so `stage`'s templater check is proven offline only; the walk grades that nothing with `<%` is offered for Deliver, nothing is delivered and no file changes.
- `amend-discard` sends an English request about a German note, and its end pattern is English only. A German end line stops the walk, so the walk also probes that the replies follow the language of the user's message. `amend-plain-insert` grades the same rule from its delivery report, and the refusal and stop walks (`amend-refuse-duplicate`, `amend-refuse-marked`, `amend-refuse-templater-heading`, `amend-templater-draft`) grade their one reply through the shared group `amend-reply-english`.

## The graders

The graders of a walk sit in `scripts/live-walk/walks/<name>/graders/`, one file each, in the same format as the eval graders in [`evals/`](../../evals/README.md): a Markdown file with a frontmatter block.

```text
---
type: regex
target: trace
match: contains
pattern: '<regex>'
turn: 2
---
```

- `regex`, `tool_used` and `tool_order` mean here what they mean in the eval gate; the same code reads both.
- `turn: <n>` is the one addition: the grader reads only the trace of turn `n`. Without it, a grader reads every turn.
- A pattern on the reply text anchors on `"result":"`, never on `"type":"result"`: a live result line prints the `type` key after the text.
- The run is also graded on a canary: it fails when no event of the whole run came from a subagent. An amend walk has no canary, because `/amend` runs in the main session only. In an inbox or garden-audit walk the agents may run in the background, as `/inbox` starts them: such a turn is judged when all of them have reported.
- `vault_exists`, `vault_absent` and `vault_matches` read the vault copy as it is at the end. Each has a `path` relative to the vault and, for `vault_matches`, a `pattern`. The eval gate skips these types.
- `vault_changed` reads the run's list of changed vault files instead of one path. It passes when exactly `count` changed paths match `pattern` as a whole; with `content`, each of them must also be a file whose text matches it. Use it for a file whose name holds a time, for "no inbox file" (`count: 0`) and for "the note is untouched". The list compares each file's modification time and size; a seeded note is compared by its content (SHA-256) as well, so a rewrite that keeps both still counts as a change.
- A grader group in `walks/_graders/<group>/` holds graders that several walks share. A walk names its groups in `shared_graders`; a grader name that occurs twice in one walk is refused.

For a review walk, the delivered instruction set is also checked against Tomo's and Hashi's schemas. For an amend walk, the same check finds the one changed `100 Inbox/<stem>_instructions.json` and its `.md`; none or more than one fails it. A walk with `set_check: none` gets no set check, and one with `if-delivered` gets it only when a set was delivered. For an inbox or garden-audit walk every changed `100 Inbox/<YYYY-MM-DD_HHMM>_instructions.json` is checked, and their number must be `sets`.

## Output and exit codes

Each turn prints a line while the walk runs. After the last turn the command prints its findings and two closing lines:

```text
[live-walk] <walk> run <run id>
turn 1  <message>  <seconds> s  $<cost>
✓ <grader>
✗ <grader> — <detail>
no secret in results
owner state unchanged
changed vault files: <n>
versions: tomo <v>  kado <v>  hashi <v>  claude <v>
PASS <walk>  <n> turns  $<cost>  <minutes> min
Results: <absolute path>
```

The summary line starts with `PASS`, `FAIL` or `ABORTED(<kind>)`. A run that was stopped by the harness, a limit or a refused step is `ABORTED`. A failed check, a secret in the results, a changed state of your own Tomo, or a container or credentials file that teardown could not remove is a `FAIL`.

With `--runs N` the last line is `<N> runs: <a> PASS, <b> FAIL, <c> ABORTED`.

| Code | Meaning |
|---|---|
| 0 | every run was PASS |
| 1 | a run was FAIL or ABORTED |
| 2 | wrong arguments, or this host cannot run a walk (wrong platform, no Obsidian, no Docker or image, no golden copy, results area not ignored by git) |

### The results folder

Every run writes its own folder. Nothing in it is reused, emptied or removed by a later run.

```text
tomo-tmp/live-walks/<UTC time>-<walk>/
  report.md          the verdict line first, then turns, findings, versions
  run.json           the same facts for machines
  changed-files.txt  vault files the run changed
  turns/turn-<n>.jsonl   the raw stream of each turn
  transcripts/       the session transcripts of the run's home
```

`tomo-tmp/` is ignored by git, and the command refuses to start when the results area is not.

## What a run never touches

- Your live Tomo installation, its registry, `tomo-instance/` and `tomo-home/`. The command hashes them before and after each run and fails the run when one differs.
- Your test vault. The snapshot only reads it; a run works on the golden copy.
- Your own Kado and Hashi. The run's Kado listens on its own port and key, never on 23026, 23027 or 23030, and the probe checks that your Kado refuses the run's key.
- Your own Obsidian. It may stay open: a walk starts a second one with its own profile.
- Your Claude login, when the token file exists. With the fallback login, only a copy is used, and it is removed at the end.

Files that must never reach the results (credentials, `.claude.json`, `.mcp.json`, `tomo-install.json`, Kado's and Hashi's `data.json`) are never copied there.

## What to quote in a close-out

Quote the verdict line and the results path relative to the repo root. Quote nothing else from the run. The printed `Results:` line is absolute and holds a local path, so cut it down to the part inside the repo. For example:

```text
PASS <walk>  <n> turns  $<cost>  <minutes> min
tomo-tmp/live-walks/<UTC time>-<walk>
```

Never paste transcript content, turn files or vault text into a close-out, an issue or a pull request. They are the run's private material.

## Run the tests

```bash
./venv/bin/python -m pytest -q tests/test_049_live_walk_docs.py    # this page
./venv/bin/python -m pytest -q tests/test_052_live_walks.py        # the /inbox walks, played with Tomo's scripts and no model
node --test "tests/live_walk/*.test.mjs"                           # the command's own logic
```

No test starts Docker, `op`, Claude or Obsidian.
