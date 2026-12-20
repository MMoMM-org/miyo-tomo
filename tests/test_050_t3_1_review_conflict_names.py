#!/usr/bin/env python3
# version: 0.1.0
"""test_050_t3_1_review_conflict_names.py — lib/review_kado_conflict: a /review conflict, its Tomo name, its error fields
(spec 050 T3.1; SDD ADR-3, Internal API Changes; PRD F1-AC3, F1-AC5, F4-AC1).

Every conflict is built by tests/kado_conflict_payloads.conflict_error, through the client's real parser.

Mechanisms a mutation falsifies:
- the SDD table in ``conflict_name``: any row mapped elsewhere fails ``test_conflict_name_maps_every_cause``;
- ``conflict_name`` reading Kado's message instead of the reason fails
  ``test_conflict_name_never_reads_the_message`` (every cause carries every other cause's message);
- ``is_conflict`` matching text instead of the class fails ``test_a_tool_error_saying_conflict_is_no_conflict``;
- ``error_of`` dropping the code, or keeping a code that is not a closed uppercase token, fails the
  ``test_error_of_*`` cases; ``conflict_of`` adding a key to a non-conflict fails
  ``test_conflict_of_is_empty_for_any_other_failure``.

All data is synthetic.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR))

from kado_conflict_payloads import KADO_MESSAGES, conflict_error  # noqa: E402
from lib import review_kado_conflict as rkc  # noqa: E402
from lib.kado_client import KadoAuthError, KadoError, KadoNotFoundError, KadoToolError  # noqa: E402

SDD_TABLE = {
    "editor-unsaved": "open-unsaved",
    "modified-mismatch": "changed-since-read",
    "heading-moved": "changed-since-read",
    "already-exists": "name-taken",
    "modified-required": "guard-missing",
}
UNKNOWN_REASONS = [None, "", "new-thing", "EDITOR-UNSAVED"]
NAMES = {"open-unsaved", "changed-since-read", "name-taken", "guard-missing"}


@pytest.mark.parametrize("reason", list(SDD_TABLE))
def test_conflict_name_maps_every_cause(reason):
    assert rkc.conflict_name(conflict_error(reason)) == SDD_TABLE[reason]


@pytest.mark.parametrize("reason", UNKNOWN_REASONS, ids=["missing", "empty", "unrecognised", "wrong-case"])
def test_an_unknown_cause_is_changed_since_read(reason):
    assert rkc.conflict_name(conflict_error(reason)) == "changed-since-read"


@pytest.mark.parametrize("reason", list(SDD_TABLE))
@pytest.mark.parametrize("message_of", list(KADO_MESSAGES))
def test_conflict_name_never_reads_the_message(reason, message_of):
    exc = conflict_error(reason, message=KADO_MESSAGES[message_of])
    assert rkc.conflict_name(exc) == SDD_TABLE[reason]


def test_the_names_are_the_four_of_adr_3():
    assert set(SDD_TABLE.values()) == NAMES
    assert set(rkc.NAMES) == NAMES


@pytest.mark.parametrize("reason", list(SDD_TABLE) + [None])
def test_every_conflict_is_a_conflict(reason):
    assert rkc.is_conflict(conflict_error(reason)) is True


@pytest.mark.parametrize("exc", [
    KadoToolError('kado-write returned an error: {"code":"CONFLICT","message":"x"}'),
    KadoToolError('kado-write returned an error: {"code":"IO_ERROR","message":"CONFLICT while writing"}',
                  code="IO_ERROR"),
    KadoToolError("kado-write returned an error: frontmatter mismatch, unsaved", code="VALIDATION_ERROR"),
    KadoError("503"),
    KadoNotFoundError("kado-write: CONFLICT not found"),
], ids=["conflict-text-without-class", "io-error-saying-conflict", "validation-saying-mismatch", "plain", "not-found"])
def test_a_tool_error_saying_conflict_is_no_conflict(exc):
    assert rkc.is_conflict(exc) is False
    assert rkc.conflict_of(exc) == {}


@pytest.mark.parametrize("reason", list(SDD_TABLE))
def test_conflict_of_names_the_conflict(reason):
    assert rkc.conflict_of(conflict_error(reason)) == {"conflict": SDD_TABLE[reason]}


@pytest.mark.parametrize("exc", [KadoError("503"), KadoAuthError("401"),
                                 KadoToolError("x", code="FORBIDDEN")], ids=["plain", "auth", "forbidden"])
def test_conflict_of_is_empty_for_any_other_failure(exc):
    assert rkc.conflict_of(exc) == {}


def test_error_of_a_conflict_is_its_class_and_code():
    assert rkc.error_of(conflict_error("editor-unsaved")) == {"kind": "KadoConflictError", "code": "CONFLICT"}


@pytest.mark.parametrize("exc,error", [
    (KadoToolError("kado-write returned an error: denied", code="FORBIDDEN"),
     {"kind": "KadoToolError", "code": "FORBIDDEN"}),
    (KadoToolError('kado-write returned an error: {"code":"FORBIDDEN","message":"private"}'),
     {"kind": "KadoToolError"}),
    (KadoToolError("x", code="Forbidden by the user's private rule"), {"kind": "KadoToolError"}),
    (KadoToolError("x", code="lower_case"), {"kind": "KadoToolError"}),
    (KadoError("503 private"), {"kind": "KadoError"}),
    (KadoAuthError("401 private"), {"kind": "KadoAuthError"}),
], ids=["code-attribute", "code-only-in-text", "free-text-code", "lowercase-code", "plain", "auth"])
def test_error_of_takes_the_code_from_the_attribute_only(exc, error):
    assert rkc.error_of(exc) == error


@pytest.mark.parametrize("reason", list(SDD_TABLE))
def test_no_field_carries_kados_message(reason):
    exc = conflict_error(reason)
    fields = repr((rkc.error_of(exc), rkc.conflict_of(exc)))
    for text in KADO_MESSAGES.values():
        for word in text.split():
            if len(word) > 8:
                assert word not in fields, (word, fields)


def test_the_removed_readers_are_gone():
    for name in ("conflict_reason", "tool_error_payload", "tool_error_code", "EDITOR_PHRASE", "GUARD_PHRASE",
                 "UNKNOWN_CONFLICT", "KadoConcurrencyError"):
        assert not hasattr(rkc, name), name
