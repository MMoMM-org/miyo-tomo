# Docs pictures

The pictures in the documentation (`docs/images/`) show the documents Tomo delivers, opened in Obsidian. One command retakes them from an invented demo vault, so they look the same on every run and show no real notes. This page is for maintainers; nothing here is part of a Tomo instance.

## What you need

The command runs on macOS only, with Obsidian installed and Node 22 or newer.

- Obsidian is expected at `/Applications/Obsidian.app`. Set `OBSIDIAN_BIN` to the binary of another install.
- The repo's Python environment at `./venv/bin/python`. Set `DOCS_SHOTS_PYTHON` to use another Python.
- Nothing to install: no `npm install`, no extra Python package.
- A normal terminal. Obsidian cannot start inside a sandboxed shell (in Claude Code's Bash sandbox it dies with SIGTRAP), so do not run the command from there.

Your own Obsidian is not touched and may stay open. The command starts a second Obsidian with its own temporary profile, and that Obsidian knows only the demo vault.

## Retake the pictures

Run `node scripts/docs-shots/shoot.mjs` from the repo root to retake every picture.

```bash
node scripts/docs-shots/shoot.mjs                                        # all pictures
node scripts/docs-shots/shoot.mjs --only review-document                 # one picture
node scripts/docs-shots/shoot.mjs --only inbox-suggestions,inbox-instructions
node scripts/docs-shots/shoot.mjs --keep                                 # keep the demo vault
```

One run does this:

1. It builds the demo vault in a temporary folder: the invented notes from [`demo/`](demo/), plus the documents that Tomo's own renderers make from them.
2. It starts the second Obsidian on that vault.
3. It takes each picture and writes it to `docs/images/<name>.png`.
4. It stops that Obsidian and removes the temporary folder (with `--keep`, the vault stays).

A picture is written to a temporary file first and then renamed. A picture that fails keeps its file from the last good run.

### Options

- `--only <name>[,<name>…]` takes only the named pictures and leaves the others as they are. An unknown name stops the run and prints the registered names.
- `--keep` leaves the demo vault on disk and prints its path. Open that folder as a vault in Obsidian to look at the demo yourself, and delete it when you are done.

### The pictures

| Name | Docs page | Shows |
|---|---|---|
| `inbox-suggestions` | `docs/workflows/inbox.md` | the suggestions document |
| `inbox-instructions` | `docs/workflows/inbox.md` | the instruction set |
| `inbox-hashi-preview` | `docs/workflows/inbox.md` | Hashi's preview of the instruction set |
| `review-document` | `docs/workflows/review.md` | a weekly review |
| `garden-audit-report` | `docs/workflows/garden-audit.md` | the garden audit report |
| `moc-propose-proposal` | `docs/workflows/moc-propose.md` | a MOC proposal |

The list itself lives in [`shots.json`](shots.json). Every picture uses the light theme, is 1200 px wide at 1x, and ends 24 px under its content (at most 2000 px tall).

### Output and exit codes

```text
✓ inbox-suggestions → docs/images/inbox-suggestions.png
✗ inbox-instructions: <reason>
vault unchanged
✓ inbox-hashi-preview → docs/images/inbox-hashi-preview.png
Hashi <version>
Demo vault kept: <absolute path>
<n> written, <m> failed in <s> s
```

- One `✓` or `✗` line per picture, in the order of the table above. A failed picture does not stop the others.
- `vault unchanged` and `Hashi <version>` appear only when the Hashi picture was selected. `vault unchanged` comes just before that picture's own `✓` or `✗` line, when its preview closed with the vault as it was. `Hashi <version>` comes after all pictures, when Hashi was installed.
- `Demo vault kept: <absolute path>` appears only with `--keep`.
- The last line counts the pictures and gives the duration. It is printed only when pictures were taken: if Obsidian fails before any picture, the run prints `Obsidian run failed: <reason>` on stderr and no count, and exits with 1.

| Code | Meaning |
|---|---|
| 0 | every selected picture was written |
| 1 | a picture, the demo builder or Obsidian failed |
| 2 | wrong arguments, or this machine cannot run the command (not macOS, no Obsidian, Node too old) |

## The network call

The download of Hashi's latest release from GitHub is the only network call the command makes. It fetches `main.js`, `manifest.json` and `styles.css` from `github.com/MMoMM-org/miyo-tomo-hashi` into the demo vault, and only when `inbox-hashi-preview` is one of the selected pictures. If the download fails, only that picture fails.

For that picture the command opens Hashi's preview and closes it with Escape. It never presses Execute, and it checks afterwards that the demo vault did not change.

The command also talks to the second Obsidian through a debug port on `127.0.0.1`, which is open only while the run lasts. The second Obsidian starts with app updates off, signed in to no account, with no community plugin other than Hashi, and with Hashi's IDE bridge off. Anything else that Obsidian contacts is Obsidian's own traffic, not the command's.

The download and the debug port are listed in [`PRIVACY.md`](../../PRIVACY.md) as maintainer tooling.

## When the drift test fails

The documents in the pictures are checked in as text, and a test compares them with what Tomo's renderers produce today. When you change a renderer, `tests/test_docs_shots.py::test_demo_documents_match_expected` fails. Its message names the document and the pictures taken from it.

If the change is meant:

1. Refresh the checked-in documents. `./venv/bin/python scripts/lib/docs_demo.py refresh` rewrites the checked-in demo documents in `tests/fixtures/048-docs-shots/expected/`.
2. Read the diff of that folder. It is what the reader of the docs will see.
3. Retake the pictures the test named, with `--only`.
4. Commit the documents and the pictures together.

If the change is not meant, fix the renderer; do not refresh.

## Run the tests

```bash
./venv/bin/python -m pytest -q tests/test_docs_shots.py    # demo content, documents, registry, this page
node --test "tests/docs_shots/*.test.mjs"                  # the command's own logic
```

Pytest runs the Node tests too, and skips them where `node` is missing. No test starts Obsidian or uses the network.

## Add a picture

1. Add an entry to [`shots.json`](shots.json) with exactly these six fields:
   - `name`: the name for `--only`, and the file name
   - `file`: `docs/images/<name>.png`, directly in that folder
   - `page`: the docs page that shows the picture; it must exist
   - `document`: the demo document to open, one of `suggestions`, `instructions_md`, `review_week`, `garden_audit`, `moc_proposal`
   - `view` and `region`: `note` with `note-content` for a document in the note pane, or `hashi-preview` with `modal` for Hashi's preview
2. Add the name to the list in `test_registry_is_complete` in [`tests/test_docs_shots.py`](../../tests/test_docs_shots.py), and a row to the table on this page.
3. Take it: `node scripts/docs-shots/shoot.mjs --only <name>`.
4. Put the picture on its docs page, next to the text that explains the document. Write alt text that says what the picture shows.

A picture of a document the demo does not have yet needs that document first: add its input under [`demo/inputs/`](demo/inputs/), render it in [`scripts/lib/docs_demo.py`](../lib/docs_demo.py), then run the refresh command from above. Keep every note, name and path in the demo invented.
