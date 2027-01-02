# WHY: lib/review_instructions_args.py

> Rationale for decisions in `tomo/scripts/lib/review_instructions_args.py`.
> The module holds the argparse pieces of `review-instructions.py`: the
> `--stem` type and the flags `preview` and `deliver` share —
> `--place-anchor`, `--section-choice <key>=skip|review|keep|replace` and
> `--confirm-moved <key>` (spec 046 ADR-12, T5.5; split out at T6.2).

## WHY a Module of Its Own (spec 046 T6.2)

`review-instructions.py` stood at 536 lines against its 540-line cap. The
flag parsing is the one part of the script with no Kado, no plan and no
`Run`: it turns argv into `args.choices`. Moving it leaves the script its
four subcommands, the context of one run and `build_parser`, which stays
in the script because it names the script's defaults (profiles directory,
`tomo-tmp/review`) and because tests and the CLI contract read the parser
from there.

## WHY the Two Choice Flags Fill One Mapping

`--section-choice` and `--confirm-moved` answer the same stops, one key
each; `ChoiceFlag` collects both into one `{key: choice}` under `choices`,
so the planner gets one dict and a key answered twice — also across the
two flags — is caught where it is parsed. A malformed value, a key that is
no section key (`review_doc_parse.SECTION_KEY`) and a doubled key are a bad
invocation, exit 2: they are the skill's mistakes, not the vault's state
(docs/tomo/scripts/review-instructions.md, "WHY Every Section Stop Refuses
Until a Choice Answers It"). Both are raised as an `ArgumentError` with a fixed text
that starts with "expected": that is the form [cli_parser.md](cli_parser.md) prints
in full, with the flag's name in front.

## WHY `tomo-review` Is a Key of Its Own (spec 052 T2.5)

The "Tomo Review" section has no row in the mapping and so no `s<n>` key, but it stops as `block-edited` like a
mapped section. Its key takes `keep` and `replace` only: `skip` and `review` answer stops it never has, so they are
the skill's mistake (exit 2) and not a changed note.

## WHY `--doc-path` (spec 052 T5.0)

`preview` and `deliver` take the listed path as `parse` does; see [review_doc_read.md](review_doc_read.md), "WHY a Record
Can Be Made From the Document". `drop` and `status` do not: without a record there is nothing to withdraw.
