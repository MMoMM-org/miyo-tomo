# review_instructions_args.py — the argparse pieces of review-instructions.py: the stem and the plan flags.
# version: 0.3.1
"""Argument types and flags of ``review-instructions.py`` (spec 045 T4.2; spec 046 ADR-12, T5.5; split out of the
script at spec 046 T6.2).

``stem_arg`` is the ``--stem`` type (``review_state.safe_stem``). ``add_plan_flags(cmd)`` adds what ``preview``
and ``deliver`` share: ``--doc-path``, ``--place-anchor`` and the section choices — ``--section-choice <key>=skip|review|keep|replace``
and ``--confirm-moved <key>``, both collected by ``ChoiceFlag`` into one ``{key: choice}`` under ``choices``. The key
``tomo-review`` takes ``keep`` and ``replace`` only. Another value, a key that is neither that nor
``review_doc_parse.SECTION_KEY`` and a key given twice (also
across the two flags) are a bad invocation (exit 2).

No Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/review_instructions_args.md
"""
from __future__ import annotations

import argparse

from lib import review_section_plan as rsp
from lib import review_state as rs
from lib.review_doc_parse import SECTION_KEY

_EDIT_CHOICES = (rsp.KEEP, rsp.REPLACE)
_CHOICES = (rsp.SKIP, rsp.REVIEW, *_EDIT_CHOICES)


def stem_arg(text: str) -> str:
    if not rs.safe_stem(text):
        raise argparse.ArgumentTypeError("expected a plain stem like 2026-W13_review (not empty, . or .., no / or \\)")
    return text


class ChoiceFlag(argparse.Action):
    """``--section-choice <key>=<choice>`` and ``--confirm-moved <key>`` into one ``{key: choice}``; a malformed
    value or a key given twice is a bad invocation."""

    def __call__(self, parser, namespace, value, option_string=None):
        if option_string == "--confirm-moved":
            key, choice = value, rsp.CONFIRM_MOVED
        else:
            key, _, choice = value.partition("=")
            if choice not in _CHOICES:
                raise argparse.ArgumentError(self, f"expected <key>={'|'.join(_CHOICES)}")
        choices = dict(getattr(namespace, self.dest) or {})
        known = choice in _EDIT_CHOICES if key == rsp.REVIEW_KEY else SECTION_KEY.fullmatch(key)
        if not known or key in choices:
            raise argparse.ArgumentError(self, "expected a section key, each key at most once")
        choices[key] = choice
        setattr(namespace, self.dest, choices)


def add_plan_flags(cmd: argparse.ArgumentParser) -> None:
    """``--place-anchor`` and the two section choice flags of ``preview`` and ``deliver``."""
    cmd.add_argument("--doc-path", help="The document's vault path as listed (default: the recorded one)")
    cmd.add_argument("--place-anchor", help="The heading the user chose instead of the configured anchor")
    cmd.add_argument("--section-choice", action=ChoiceFlag, dest="choices", metavar="KEY=CHOICE",
                     help="Answer a section stop: skip (leave it out), review (put it into Tomo Review), keep or "
                          "replace (an edited block)")
    cmd.add_argument("--confirm-moved", action=ChoiceFlag, dest="choices", metavar="KEY",
                     help="Replace a moved block where it sits now")
