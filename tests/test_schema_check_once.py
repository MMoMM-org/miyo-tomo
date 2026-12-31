#!/usr/bin/env python3
# version: 0.1.0
"""test_schema_check_once.py — the short cut of `conftest._check_each_schema_once` hides no broken schema.

It exists because every schema test of the suite relies on it: a valid schema is checked once, and that must not let a
broken or later changed one through.
"""
import jsonschema
import pytest

SCHEMA = "https://json-schema.org/draft/2020-12/schema"


def test_a_broken_schema_fails_every_time():
    for _ in range(2):
        with pytest.raises(jsonschema.SchemaError):
            jsonschema.validate({}, {"$schema": SCHEMA, "type": "no such type"})


def test_a_schema_broken_after_it_was_found_valid_fails():
    schema = {"$schema": SCHEMA, "type": "object"}
    jsonschema.validate({}, schema)
    schema["type"] = "no such type"
    with pytest.raises(jsonschema.SchemaError):
        jsonschema.validate({}, schema)


def test_every_instance_is_still_checked():
    schema = {"$schema": SCHEMA, "type": "object"}
    for _ in range(2):
        jsonschema.validate({}, schema)
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate([], schema)


def test_a_valid_schema_is_checked_once(monkeypatch):
    schema = {"$schema": SCHEMA, "title": "only in this test"}
    jsonschema.validate({}, schema)
    monkeypatch.setattr(jsonschema.Draft202012Validator, "META_SCHEMA", {"not": {}})
    jsonschema.validate({}, schema)
    with pytest.raises(jsonschema.SchemaError):
        jsonschema.validate({}, {**schema, "title": "another"})
