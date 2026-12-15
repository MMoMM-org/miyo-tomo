"""grader_patterns.py — re-export of scripts/lib/grader_eval.py (spec 049 ADR-3).

The offline grader evaluator moved to scripts/lib so the live-walk runner can use it.
This shim keeps the spec 043 importers (`from grader_patterns import ...`, private
names included) working unchanged: it binds this module name to the moved module.
"""

import sys
from pathlib import Path

_LIB = str(Path(__file__).resolve().parent.parent / "scripts" / "lib")
if _LIB not in sys.path:
    sys.path.insert(0, _LIB)

import grader_eval  # noqa: E402

sys.modules[__name__] = grader_eval
