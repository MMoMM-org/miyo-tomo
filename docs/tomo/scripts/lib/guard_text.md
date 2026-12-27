# WHY: lib/guard_text.py

> Rationale for decisions in `tomo/scripts/lib/guard_text.py` (spec 052 T1.1, stale-write guards).
> The module defines the two texts Tomo and Hashi compare by hash: a block between markers and
> the body of a note. No Kado, no clock, no file I/O.

## WHY One Module for the Texts

An approved change may only be applied while its place is as Tomo read it. For long texts the
instruction set carries a SHA-256 instead of the text (ADR-1), and a hash cannot say why it
differs: one byte of disagreement between the two sides refuses every change. So the rule stands
once here, and `tests/fixtures/052-guard-vectors/texts.json` pins it for both repos. Where the
wording of the spec and a vector seem to differ, the vector decides.

Each vector holds the canonical text next to the hash, so a failure can be explained. The
canonical texts were written by hand and hashed with `shasum`, and
`tests/guard_vectors/texts.test.mjs` runs them through a separate JavaScript implementation.
The hashes therefore do not come from the module they test.

## WHY Two Rules

- **Block:** exact, apart from one trailing `\r` per line. Hashi overwrites the whole block, so
  every edit in it matters. It is the text of `expected_section_sha256` (spec 051), which Hashi
  already computes. An empty block and a block of one blank line hash alike, as they do there.
- **Body:** tolerant. The hash decides whether a source may be deleted, and frontmatter is
  written by plugins and by Tomo itself between reading and applying. Trailing spaces and blank
  lines at the ends change without the user meaning an edit. Nothing a reader would miss is
  ignored: indentation, blank lines inside the text and every word count.

## WHY Never `str.strip()` or `str.splitlines()`

`splitlines` also splits on form feed, U+0085, U+2028 and others; `split("\n")` is what Hashi
does. `strip` removes U+001C to U+001F and U+0085, which JavaScript's `trim` keeps, and keeps
U+FEFF, which `trim` removes. Only space, tab and `\r` are named, so both languages agree.

## WHY the Fence Is Matched Before Stripping

Obsidian takes only an exact `---` as the frontmatter fence. Stripping first would turn `--- `
into a fence and drop text the user sees as part of the note. The CRLF step comes earlier
still, because otherwise no fence in a CRLF note would match. A fence that never closes is
body: dropping the rest of the note would hide every edit in it.

## WHY Not the Existing Helpers

Triage's `_compute_checksum` and `body_after_frontmatter` use `strip` and `splitlines`. They
serve Tomo alone and stay as they are; a hash Hashi has to repeat cannot follow them.

## WHY `after_frontmatter` Is Public (v0.2.1)

`render_io.note_body` fills `{{body}}` with the text of a source that may be deleted afterwards. When it cut
the frontmatter by its own rule, text was missing in the filed note that the hash counted as filed. The function
returns the raw text, because the filed note keeps its line ends and trailing spaces; only the canonical body
normalises them.

## WHY `body_lines` Is Public (v0.2.0)

`certain_deletions` asks whether a filed note holds the body of its source. That must be the same body whose
hash Hashi compares, so it uses these lines instead of cutting the text again.
