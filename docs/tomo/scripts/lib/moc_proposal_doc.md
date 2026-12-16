# WHY: lib/moc_proposal_doc.py

> Rationale for decisions in `tomo/scripts/lib/moc_proposal_doc.py`.
> The module reads the MOC parts of an approved document: the `### Proposed MOC:`
> blocks of a suggestions document and the `### MOCxx — …` sections of a MOC
> proposal document.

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

The rationale for the behaviour itself stays in `docs/tomo/scripts/suggestion-parser.md`:
"`_merge_proposed_mocs_by_name` Folds Its Key", "The Merge Says What It Did",
"Link Member Lines Are Children but Never Candidate Stems", "`around:` Sections
Never Reach the Squelch Registry", "Extension Sections Are Skipped Entirely".
