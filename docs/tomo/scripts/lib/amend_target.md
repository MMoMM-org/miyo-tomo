# WHY: lib/amend_target.py

> Rationale for decisions in `tomo/scripts/lib/amend_target.py`.
> The module runs the target checks of `amend-instructions.py new` (spec 051,
> #299): the inbox check, the one full Kado read, the `unreadable` mapping,
> the heading lookup, the marker check, replace availability (ADR-5), and the
> `section.md` slice.

## WHY the Checks Live Here and Not in the Script

The SDD caps `amend-instructions.py` at argparse, dispatch and the output
contract (about 400 lines). The check order is the main logic of `new`, so it
lives in a module that tests can call without argparse. `deliver` also has to
re-read the note, and it reuses `read_target`. That keeps the `unreadable`
mapping in one place.

## WHY the Pre-Read Problems Are Collected and Need No Kado

Three problems can be told from the arguments alone:

- `in-inbox`: the target lies inside `concepts.inbox` (PRD F1-AC4). Inbox notes
  are changed through `/inbox` or `/note`.
- `anchor-templater`: the requested heading contains `<%` (ADR-6). The heading
  text lands in the readable inbox `.md`, and Templater would run it there. A
  heading that matches the argument contains the same text, so checking the
  argument is enough.
- `replace-unavailable`: a replace while the shipped wire lacks the fingerprint
  (ADR-5).

They are reported together, so the user fixes everything at once, and they make
no Kado call. The SDD says "nothing read" for an inbox target, and a read that
cannot lead anywhere costs a request against Kado's rate limit for nothing.
After the read, the first failing check wins: `unreadable`, then
`anchor-missing` or `anchor-duplicate`, then `marked-section`. Each one depends
on the step before it.

## WHY NOT_FOUND and Tool Errors Both Become `unreadable`

Kado answers NOT_FOUND both for a path that does not exist and for one outside
the key's read scope. A FORBIDDEN or another tool error leaves Tomo just as
blind. Tomo cannot tell these cases apart, so it never claims that a note "does
not exist" (PRD F2-AC2). It says the note may not exist or the key may lack
read access.

A `KadoConflictError` is a `KadoToolError` subclass but is left out of this
mapping. A conflict on a read means something unexpected happened at the
gateway, not that the note is out of sight, so it exits 1 like transport, auth,
rate-limit (`KadoRateLimitError`) and budget (`KadoBudgetExhausted`) errors.
Mapping those to `unreadable` would tell the user to check the note when Kado
itself is the problem.

`visible` holds this rule for any read. `/connect` uses it for the note, its
frontmatter and the waiting sets (spec 053).

## WHY One Full Read (CON-7)

`new` hashes the note text (`note_sha256`) and `deliver` compares it later. Kado
returns `app.vault.read(file)` unchanged only on a full read, so a partial or
section read would hash a different string. One call per `new` also keeps
`/amend` cheap against Kado's per-IP limit. The client is built only after the
pre-read checks pass, so a refused inbox target never touches Kado.

## WHY the Heading Lookup Goes Through hashi_anchor

Hashi resolves the heading again when the user applies the set. Every decision
made here (missing, duplicate, which section, marker) uses `hashi_anchor`,
which mirrors Hashi 0.34.4's parser: frontmatter and fenced lines skipped, one
trailing `\r` ignored, `## X` and `## X ##` treated as the same heading. A CRLF
note is located exactly like its LF twin (PRD F2-AC5). The emitted anchor is the
note's own Hashi heading text, not the raw argument.

`occurrences[].line` is 1-based for the user. `headings` and `occurrences` keep
Hashi's text with any closing hashes, so the user sees what Hashi will match.

## WHY a Marked Section Is Refused (ADR-7)

A section that holds a `/review` start or end marker belongs to `/review`. A
replace would delete the marker, and an insert would be wiped by `/review`'s
next `replace_section`. Both kinds are refused, and the skill points to
`/review`.

## WHY Replace Availability Comes From the Schema Copy (ADR-5)

The schema copy moves only after Hashi has released the matching wire (ADR-3),
so the copy is the capability. `replace_available` returns True only when
`instructions.schema.json` declares `expected_section_sha256` on
`replace_section`. There is no runtime Hashi probe. A missing or broken schema
is a local install problem and exits 2. `_schemas_dir` is a function, as in
`wire_version`, so tests can point it at a fixture directory.

## WHY section.md Holds the Section Plus Its Neighbours

The model needs the target section and a little context to draft from: the
heading block before it, and the heading block after the section's subtree. It
never gets the full note. The full text is never stored in `tomo-tmp/`
(privacy), and the frontmatter is never part of the slice. Lines come from
`hashi_lines` (no `\r`), which matches what Hashi will see.

## WHY `amend_config` Takes the Parsed Configuration

`/connect` needs the inbox and the profile too, and more of the same file. It reads the file once and asks for these two.
