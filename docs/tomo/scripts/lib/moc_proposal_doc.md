# WHY: lib/moc_proposal_doc.py

> Rationale for decisions in `tomo/scripts/lib/moc_proposal_doc.py`.
> The module reads the `### MOCxx — …` sections of an approved MOC proposal
> document and enumerates them for the squelch registry.

## Split Out of `suggestion-parser.py` (D-08, epic #25)

WHY: the parser had grown to 3280 lines (Constitution L2, ~300–500 LOC). The MOC
walkers were its largest self-contained block, depending only on the shared line
primitives (`lib/suggestion_md.py`). `suggestion-parser.py` re-exports every name,
so `main()`, `lib/squelch_persist.py` and the tests keep reaching them as parser
attributes.

WHY the name is not `moc_proposal_parser.py`: `tomo/scripts/moc-proposal-parser.py`
already exists. It is a separate CLI that turns an approved MOC proposal into
instruction-render input. A module of nearly the same name would invite edits to
the wrong file.

## Split Again Along Its Two Parsers (#298)

WHY: after D-08 the module was 773 lines, still above the L2 guidance. It held two
parsers that only shared a file: the `### Proposed MOC:` block inside a suggestions
document and the standalone MOC proposal document. Neither calls the other. The
suggestions-document block, with the structured-doc JSON helpers it needs, moved to
`lib/proposed_moc_block.py`; this module keeps the proposal document. The split was
behaviour-neutral: `suggestion-parser.py` output over the `tests/**/*.md` fixtures
stayed byte-identical.

The rationale for the behaviour itself stays in `docs/tomo/scripts/suggestion-parser.md`:
"Link Member Lines Are Children but Never Candidate Stems", "`around:` Sections
Never Reach the Squelch Registry", "Extension Sections Are Skipped Entirely".
