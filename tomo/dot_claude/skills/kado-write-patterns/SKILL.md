---
name: kado-write-patterns
description: "Use PROACTIVELY when composing or WRITING artifacts to the vault — kado-write-file.py (.md→note, non-.md→file, --no-overwrite), validate-json.py parse-gate, write_frontmatter, token-render.py, read-config-field.py, sanitize_stem. The read/query side is in kado-discovery-patterns."
user-invocable: true
model: sonnet
effort: low
---
# Kado Write Patterns
# version: 0.2.1

## Write a .md Note

```bash
python3 scripts/kado-write-file.py \
  --local tomo-tmp/rendered.md \
  --vault "100 Inbox/2026-06-28_note-title.md"
```

`.md` target → `operation=note` (UTF-8 text). Stdin variant:

```bash
python3 scripts/kado-write-file.py --vault "100 Inbox/my-note.md" < tomo-tmp/rendered.md
```

## Write a Non-.md Artifact (.base / .canvas)

Gate by extension before writing (exit 1 = malformed — STOP, do not write):

```bash
# .canvas — JSON format
python3 scripts/validate-json.py tomo-tmp/staged-artifact.canvas
# exit 0 → proceed; exit 1 → surface error, recompose

# .base — YAML format (NOT JSON — do not run validate-json.py on .base)
python3 scripts/validate-yaml.py tomo-tmp/staged-artifact.base
# exit 0 → proceed; exit 1 → surface error, recompose
```

Then write (same command for any non-.md extension):

```bash
python3 scripts/kado-write-file.py \
  --local tomo-tmp/staged-artifact.base \
  --vault "100 Inbox/my-view.base"

python3 scripts/kado-write-file.py \
  --local tomo-tmp/staged-artifact.canvas \
  --vault "100 Inbox/my-board.canvas"
```

Non-`.md` target → `operation=file` (base64). Gate: `validate-json.py` for `.canvas`, `validate-yaml.py` for `.base`.

## Collision Check (--no-overwrite)

```bash
python3 scripts/kado-write-file.py --no-overwrite \
  --local tomo-tmp/staged-artifact.base \
  --vault "100 Inbox/my-view.base"
```

## kado-write-file.py Exit Codes

- `0` — written successfully
- `1` — Kado error → surface the stderr line to the user; do not retry
- `2` — I/O or argument error → fix the input or arguments, then re-run
- `3` — vault path already exists; stdout: `EXISTS:<vault-path>`
- `4` — Kado conflict; stderr: `error: kado-write operation=<op>: conflict (<cause>) on the vault path`

On exit 3 → warn the user and AskUserQuestion (overwrite / rename / cancel). To overwrite, re-run without `--no-overwrite`.

On exit 4 → read `<cause>` from the stderr line:
- `modified-mismatch`, `heading-moved` or `unknown` → re-read the vault note, rebuild the content from it, re-run the write ONCE. A second exit 4 → report the path and cause to the user and stop.
- `editor-unsaved` → tell the user to save or close the note in Obsidian; re-run only after they confirm.
- `already-exists` or `modified-required` → report the path and cause to the user; do not retry.

## Update Note Frontmatter

Write a script to `tomo-tmp/update_fm.py` then run it:

```python
# tomo-tmp/update_fm.py
import sys
sys.path.insert(0, 'scripts')
from lib.kado_client import KadoClient

client = KadoClient()
result = client.write_frontmatter(
    "100 Inbox/note.md",
    {"tomo.state": "approved"},
    mode="merge",           # deep-merge: untouched keys survive
)
print(result["modified"])   # int timestamp for concurrency guard
```

```bash
python3 tomo-tmp/update_fm.py
```

For concurrent-safe updates, pass `expected_modified=<timestamp from prior read>`:

```python
result = client.write_frontmatter(
    path,
    {"tomo.state": "done"},
    mode="merge",
    expected_modified=prior_modified,
)
```

On `KadoConflictError` → branch on the cause as in Error Handling below.

## Render a .md Template (token-render.py)

```bash
python3 scripts/token-render.py \
  --template tomo-tmp/template.md \
  --tokens tomo-tmp/tokens.json \
  > tomo-tmp/rendered.md
```

Tokens file is a JSON object: `{"title": "My Note", "tags": ["type/note/normal"], ...}`.

Inline tokens JSON (skip file write):

```bash
python3 scripts/token-render.py \
  --template tomo-tmp/template.md \
  --tokens-json '{"title": "My Note", "uuid": "20260628120000"}' \
  > tomo-tmp/rendered.md
```

Exit 0 = success, stdout = rendered content. Exit 1 = required token unresolvable.

## Resolve Config Fields (read-config-field.py)

Single field:

```bash
python3 scripts/read-config-field.py --field concepts.inbox
# → "100 Inbox/"

python3 scripts/read-config-field.py --field templates.mapping.default --default ""
```

Batch (saves tool calls):

```bash
python3 scripts/read-config-field.py \
  --fields concepts.inbox,profile,templates.mapping.atomic_note
# → one key=value per line

python3 scripts/read-config-field.py \
  --fields concepts.inbox,profile \
  --format json
```

Exit 1 if `--field` is used and the field is missing with no `--default`. With `--fields`, missing fields are silently omitted.

## Sanitise a Stem (obsidian_filename.py)

Apply to the **stem only** — then append the extension separately:

```bash
# CLI (for agent shell-outs):
python3 scripts/lib/obsidian_filename.py "memo 11:48:29"
# → memo 11-48-29
```

```python
# Python import (for scripts):
from lib.obsidian_filename import sanitize_stem
vault_path = sanitize_stem(raw_stem) + ".base"  # NOT sanitize_stem(raw_stem + ".base")
```

Replaces Obsidian-forbidden characters (`\ / : * ? " < > |`) with `-`. Idempotent.

## Error Handling

Write a script to `tomo-tmp/write_safe.py` then run it:

```python
# tomo-tmp/write_safe.py
import sys
sys.path.insert(0, 'scripts')
from lib.kado_client import KadoClient, KadoConflictError, KadoConnectionError, KadoError
from lib.kado_conflict import cause_of, retries

path = "100 Inbox/note.md"
fields = {"tomo.state": "done"}

try:
    client = KadoClient()
except KadoConnectionError:
    print("Kado unreachable", file=sys.stderr)
    sys.exit(1)


def write(modified):
    return client.write_frontmatter(path, fields, mode="merge", expected_modified=modified)


try:
    result = write(client.read_note(path)["modified"])
except KadoConflictError as exc:
    cause = cause_of(exc)
    if not retries(cause):
        print(f"conflict ({cause}) on {path}", file=sys.stderr)
        sys.exit(4)
    try:
        result = write(client.read_note(path)["modified"])
    except KadoConflictError as again:
        print(f"conflict ({cause_of(again)}) on {path} after one retry", file=sys.stderr)
        sys.exit(4)
    except KadoError as e:
        print(f"kado-write failed for {path}: {type(e).__name__}", file=sys.stderr)
        sys.exit(1)
except KadoError as e:
    print(f"kado-write failed for {path}: {type(e).__name__}", file=sys.stderr)
    sys.exit(1)
```

Never match on the exception's message text — branch on `cause_of(exc)` only.

```bash
python3 tomo-tmp/write_safe.py
```

For `kado-write-file.py` errors use exit codes (0/1/2/3/4 — see kado-write-file.py Exit Codes). Do not redirect stderr to stdout or the exit-code signal is lost.
