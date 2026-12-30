#!/usr/bin/env python3
# version: 0.1.0
"""test_kado_conflict.py — the shared reader of a Kado conflict's cause.

`cause_of` maps a KadoConflictError to one of the five Kado causes or
`unknown`; `retries` says which causes a fresh read can resolve. Every error
is built through `conflict_error`, i.e. through the client's real parser.

Spec: docs/XDD/specs/050-kado-conflict-reason/ (PRD F1-AC1, F1-AC2; SDD ADR-2)
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tomo" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from kado_conflict_payloads import CONFLICT_REASONS, KADO_MESSAGES, conflict_error  # noqa: E402
from lib.kado_conflict import CAUSES, UNKNOWN, cause_of, retries  # noqa: E402

FIVE = {"modified-mismatch", "heading-moved", "editor-unsaved", "already-exists", "modified-required"}
RETRYING = {"modified-mismatch", "heading-moved", UNKNOWN}
STOPPING = {"editor-unsaved", "already-exists", "modified-required"}


def test_causes_is_exactly_the_five_kado_values():
    assert CAUSES == frozenset(FIVE)
    assert isinstance(CAUSES, frozenset)
    assert set(CONFLICT_REASONS) == FIVE


def test_unknown_is_not_a_kado_cause():
    assert UNKNOWN == "unknown"
    assert UNKNOWN not in CAUSES


@pytest.mark.parametrize("reason", sorted(FIVE))
def test_cause_of_returns_each_kado_value_verbatim(reason):
    assert cause_of(conflict_error(reason)) == reason


@pytest.mark.parametrize("reason", [None, "new-thing", ""])
def test_cause_of_missing_or_unrecognised_is_unknown(reason):
    assert cause_of(conflict_error(reason)) == UNKNOWN


def test_cause_of_non_string_reason_is_unknown():
    exc = conflict_error("modified-mismatch")
    exc.reason = 42
    assert cause_of(exc) == UNKNOWN


@pytest.mark.parametrize("cause", sorted(RETRYING))
def test_retries_for_causes_a_fresh_read_resolves(cause):
    assert retries(cause) is True


@pytest.mark.parametrize("cause", sorted(STOPPING))
def test_does_not_retry_for_causes_needing_the_user_or_a_fix(cause):
    assert retries(cause) is False


def test_retry_rule_covers_every_cause_once():
    assert RETRYING | STOPPING == CAUSES | {UNKNOWN}
    assert not RETRYING & STOPPING


def test_editor_unsaved_message_without_reason_is_unknown_and_retries():
    exc = conflict_error(None, message=KADO_MESSAGES["editor-unsaved"])
    assert KADO_MESSAGES["editor-unsaved"] not in str(exc)
    assert cause_of(exc) == UNKNOWN
    assert retries(cause_of(exc)) is True


def test_reason_wins_over_a_contradicting_message():
    exc = conflict_error("modified-mismatch", message=KADO_MESSAGES["editor-unsaved"])
    assert KADO_MESSAGES["editor-unsaved"] not in str(exc)
    assert cause_of(exc) == "modified-mismatch"


def test_unknown_conflict_retries_end_to_end():
    assert retries(cause_of(conflict_error(None))) is True
