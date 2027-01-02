# cli_parser.py — an argument parser whose errors repeat nothing that was typed.
# version: 0.3.0
"""``Parser`` is an ``argparse.ArgumentParser`` for scripts whose calls carry names, titles or headings of the user.

    parser = Parser(description=...)                 # add_subparsers() gives the subcommands the same class

A bad call prints the usage and one line, and exits with 2. The line names the class of the problem and the flag:
``argument --kind: invalid choice``, ``unrecognized arguments``, ``the following arguments are required: --stem``.
A message of a form it does not know becomes ``bad arguments``. An argument type or action may say what it takes with
``argument <flag>: expected <fixed text>``, and a check after the parsing with ``parser.refuse(<fixed text>)``. Both texts
are printed as they are, so they must not hold the value.

Stdlib only. Design notes: docs/tomo/scripts/lib/cli_parser.md
"""
from __future__ import annotations

import argparse
import re
import sys

# The messages that repeat nothing, whole; then those that do, each up to where argparse repeats what was typed.
_PROBLEM_RE = re.compile(r"(?:the following arguments are required: |one of the arguments "
                         r"|argument \S+: (?:expected|not allowed with argument) ).*"
                         r"|(?:unrecognized arguments|ambiguous option|unexpected option string)(?=: )"
                         r"|argument \S+: (?:invalid choice(?=: )|invalid \S+ value(?=: )|ignored explicit argument(?= )|unknown parser(?= ))")


class Parser(argparse.ArgumentParser):
    """Names the class of a bad call. A name or a heading without quotes would else go to stderr."""

    def error(self, message: str):
        problem = _PROBLEM_RE.match(message)
        self.refuse(problem[0].strip() if problem else "bad arguments")

    def refuse(self, text: str):
        """Exit 2 with a fixed text of the script, which holds nothing that was typed."""
        self.print_usage(sys.stderr)
        self.exit(2, f"{self.prog}: error: {text}\n")
