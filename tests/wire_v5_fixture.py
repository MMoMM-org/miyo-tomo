#!/usr/bin/env python3
# version: 0.1.0
"""wire_v5_fixture.py — the one test-side definition of the v5 section fingerprint and of the
pre-v5 wire (spec 051 T3.4).

Lives in tests/, not tomo/scripts/lib/: it is never a production code path.
Not named `test_*`, so pytest does not collect it.

`FINGERPRINT` is any 64-char lowercase hex value, schema-valid for `expected_section_sha256`.
`redirect_to_pre_v5_wire` writes a copy of the shipped instructions.schema.json whose
replace_section lacks the fingerprint (the wire before v5) and points amend_target's schema dir
at it, so `/amend` answers `replace-unavailable`. The pop is strict: should the shipped copy ever
lose the field, the helper raises KeyError instead of silently testing the shipped wire.

`lib.amend_target` is imported on the helper's call, so a caller that only needs the constants
needs no tomo/scripts on sys.path.
"""
from __future__ import annotations

import json
from pathlib import Path

FIELD = "expected_section_sha256"
FINGERPRINT = "ab" * 32
SHIPPED_SCHEMAS = Path(__file__).resolve().parent.parent / "tomo" / "schemas"
WIRE_SCHEMA = "instructions.schema.json"


def redirect_to_pre_v5_wire(monkeypatch, root: Path) -> Path:
    """Point amend_target at a schema copy without the replace fingerprint; return its folder."""
    from lib import amend_target

    schema = json.loads((SHIPPED_SCHEMAS / WIRE_SCHEMA).read_text(encoding="utf-8"))
    schema["$defs"]["replace_section"]["properties"].pop(FIELD)
    folder = root / "schemas-pre-v5"
    folder.mkdir(exist_ok=True)
    (folder / WIRE_SCHEMA).write_text(json.dumps(schema), encoding="utf-8")
    monkeypatch.setattr(amend_target, "_schemas_dir", lambda: folder)
    return folder
