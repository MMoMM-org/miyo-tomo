#!/usr/bin/env python3
# version: 0.0.1
"""live_walk_kado.py — STUB for T2.4 of spec 049: probe, vault-action. Replace this file whole.

Contract: see the docstring of live_walk.py (`register(subparsers)`, `func(args) -> dict`, `Refusal` → exit 2).
"""
from __future__ import annotations

import argparse

from live_walk_common import Refusal

COMMANDS = ('probe', 'vault-action')


def _not_implemented(args: argparse.Namespace) -> dict:
    raise Refusal(f"{args.command}: not implemented yet (T2.4)")


def register(subparsers) -> None:
    for name in COMMANDS:
        parser = subparsers.add_parser(name, help="not implemented yet (T2.4)")
        parser.add_argument("rest", nargs=argparse.REMAINDER)
        parser.set_defaults(func=_not_implemented)
