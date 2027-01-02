# WHY: lib/stage_cli.py

> Rationale for decisions in `tomo/scripts/lib/stage_cli.py` (spec 053 T3.2).
> What the commands with a stage share on the command line: `/amend` and `/connect`.

## WHY Shared

Both scripts promise the same: one JSON object on stdout, problem classes on stderr, exit 1 for Kado and 2 for the call,
the configuration and local files. In two copies, one of them would some day print the text of an error, and
that text can hold note text.

`note-instructions.py` is not moved here. Its errors have other texts and `/note` has to stay as it is.

## WHY the Functions of the Stage Are Passed In

`/amend` and `/connect` keep their runs in different folders. `existing` takes the two functions that differ.

## WHY the Parser Is Only Passed On

Every script with text of the user in its calls needs it, also those without a stage. So it is a library of its own, with its
reasons: [cli_parser.md](cli_parser.md).
