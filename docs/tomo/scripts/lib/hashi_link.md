# WHY: lib/hashi_link.py

> Rationale for decisions in `tomo/scripts/lib/hashi_link.py` (spec 052 T3.5, ADR-4, consumer contract 5).
> What Hashi 0.37.1 makes of a MOC when it applies one `link_to_moc` action. No Kado, no clock, no file I/O.

## WHY Tomo Applies the Actions Itself

Tomo names an anchor; Hashi finds it again when it writes, and takes the first match. By then the earlier actions of the
same set have changed the note. A place that is right in the note Tomo read can be another place then:

- `## Sleep` is written before `# B`, and the line anchor `- ` of the next entry now matches a line of the new section.
- An entry and a section both go after the last line. Which one stands above depends on which one runs first.
- A section goes before the footer callout, and an entry goes below that callout: into the section.

Each of these was once a rule in the resolver, and each rule knew one kind of entry. Two review rounds found a set that
fell between two rules. `apply` replaces them by the thing itself: `moc_entry_place` applies the whole set as Hashi
would and looks at the result.

## WHAT Is Mirrored

`linkToMoc.ts` with `processResolved.ts`, `anchorResolver.ts`, `sectionPlacement.ts` and `blockInsert.ts` at 06f29c0
(Hashi 0.37.1), on a text:

- The four anchors: a callout by type and title without regard to case, outside code and the properties; a heading by
  its exact text at any level; a line by a part of it; a block by whole lines without the spaces at their end. Always
  the first match.
- `new_section`: the first visible heading with that text (without `%%` comments, trimmed, closing `#` removed, lower
  case) takes the entry after its last visible list item; without one `## <text>`, a blank line, the entry and a blank line go to the anchor.
- "Already there" for an entry, in the whole note or in its section; `inside` only for a callout, never with a new
  heading.
- Windows line ends, as `processResolved.ts` handles them for every handler (since v0.2.0). A note that has them
  throughout is edited with plain line ends and gets its own back afterwards. So its last line gets one too when
  something is written below it, and an entry that brings `\r\n` itself keeps one `\r`. "Throughout" is Hashi's test:
  the note has `\r\n`, no line feed without a return, and no `\r\r\n`. Any other note is edited as it is, and each
  new line gets a `\r` when the note has `\r\n` anywhere (`matchLineEndings`).

Since v0.3.0 (Hashi 0.37.1) hidden lines count: which ones is in `hashi_hidden_text`. Two entries fail that used to be
written: one whose place under the heading would be hidden, and a new heading that could not be found again. With Hashi
0.36.x such an entry still lands in the hidden text. The places Tomo chooses are visible ones in both versions
(`moc_hidden_text`); the difference shows only when the section Tomo names exists in hidden text alone.

WHY v0.1.0 was wrong here: it added the `\r` to the new lines only, in every note with `\r\n`. For a note that ends
without a line break that is not what Hashi writes. `# N\r\n\r\n### Head` with an entry after `Head` became
`…### Head\n- [[New]]\r`; Hashi writes `…### Head\r\n- [[New]]`. The line numbers were the same, so no place was
chosen wrongly by it, but the text was another one.

Headings and code come from `hashi_anchor`, which /amend already checks against Hashi. ECMAScript's `\s`, `\w` and `.`
are spelled out, because Python's differ.

WHY `apply` says where it wrote and where it found the anchor: the check must tell the lines of the note from the lines
of each entry, and must know that the anchor was found at the line Tomo meant, not at another one with the same text.

## HOW It Is Kept True

`tests/fixtures/052-guard-vectors/link-to-moc-applied.json` holds 55 cases with the result of Hashi's own code, and
`tests/test_052_hashi_link.py` runs them. The file is plain JSON, so Hashi's tests can run it too. `link-to-moc-hidden-heading.json` next to it is the
other way round: Hashi's file, run here. All 55 older cases give the same result in 0.37.1. Five of the cases are
for the line ends: Windows ends without a final line break (an entry, and a section that is joined and one that is
written), an entry with its own `\r\n`, mixed ends, and a doubled return.

The first comparison over 40,000 random sets was reported as without a difference. That was wrong: a later one found
38 differences in 6,000 sets, all of them notes with Windows line ends and no final line break. With v0.2.0 a
comparison over 37,000 random sets, 517 of them such notes, found none.

Not mirrored: whether the MOC exists (`vault.exists`), and the reasons Hashi gives for a failure.
