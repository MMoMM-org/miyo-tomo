# WHY: lib/cli_parser.py

> Rationale for decisions in `tomo/scripts/lib/cli_parser.py`.
> The argument parser of every script of `/amend`, `/connect`, `/note` and `/review`: their calls carry text of the user.

## WHY an Own Parser for Bad Calls

`argparse` repeats what it does not understand. `--target Atlas/My Note.md` without quotes puts a word of a note name on
stderr, and `--anchor` does the same with a heading. stderr carries the class of a problem only (spec 051 CON-5, spec 044
CON-3), because it ends in logs and transcripts. So the message ends before the words of the call.

Which flag is missing, has no value or has a wrong one is still said: that comes from the script, not from the call, and
the skill needs it to correct the call.

That includes the two messages about flags that exclude each other. Their names come from the definition of the flags:
argparse writes `-t/--template` also when the call said `--temp x`.

"ambiguous option", "unrecognized arguments" and "invalid choice" end there. What follows holds typed text, and the usage
line above the message lists the flags and the choices.

## WHY a List of What May Be Said

`Parser` knows every message `argparse` of Python 3.11 and 3.14 gives for a bad call, by its words, and prints the part that
is free of typed text. A message of any other form, for example from a later Python, becomes `bad arguments`. Up to 0.2.1
every message that began with small letters was printed up to its first colon or quote, whatever it said.
Two messages of its code are not in the list, "unknown parser" and "unexpected option string": other checks come first, so no
call gets them. Cutting out the typed words instead would print whatever the list of cuts forgot.

After `argument <flag>: expected` the whole message is printed. `argparse` ends such a message itself, and the argument
types of `/review` (`lib/review_instructions_args.py`) use the same word for a fixed text. An argument type that puts the
value into a message starting with "expected" would break the promise.

`refuse` is for a check the script makes after the parsing, such as two flags that belong together. `error` would take
its text for a message of an unknown form.

## WHY a Library of Its Own

Every script of the four commands needs it, also one that takes a stem or a file only: a caller can put words without
quotes behind any call. `tests/test_cli_parser.py` reads from the commands which scripts there are, so a new one with
plain `argparse` fails. The scripts share no other library for the command line. Subcommands need nothing extra: `argparse`
builds their parsers from the class of the main one.
