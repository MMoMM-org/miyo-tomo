#!/usr/bin/env python3
# version: 0.1.1
"""docs_demo.py — builds the demo documents behind the documentation pictures (spec 048).

Why this file exists: the pictures in the docs must show what Tomo really writes,
and they must be reproducible byte for byte. So the builder writes no document
text of its own. It feeds the checked-in demo inputs (`scripts/docs-shots/demo/`)
to Tomo's own render entry points, loaded from the source tree, and runs them
under a frozen clock so that two builds give the same bytes (SDD ADR-3). Nothing
here talks to Kado, an instance or the network.

An entry point that raises fails the build: there is no fallback text.

Usage (the build and refresh commands arrive with later tasks):
  ./venv/bin/python scripts/lib/docs_demo.py     # render in memory, print the sizes
"""
from __future__ import annotations

import datetime as _datetime
import importlib
import importlib.util
import json
import os
import sys
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Iterator

REPO_ROOT = Path(__file__).resolve().parents[2]
TOMO_SCRIPTS_DIR = REPO_ROOT / "tomo" / "scripts"
DEFAULT_CONTENT_DIR = REPO_ROOT / "scripts" / "docs-shots" / "demo"

RUN_AT = _datetime.datetime(2026, 3, 9, 9, 30, tzinfo=_datetime.timezone.utc)
RUN_AT_ISO = RUN_AT.strftime("%Y-%m-%dT%H:%M:%SZ")
RUN_ID_PREFIX = "docs-demo-"

# The render functions `suggestions-render.py` chains in its main(), in order.
SUGGESTIONS_CHAIN = (
    "render_frontmatter",
    "render_header",
    "render_summary",
    "render_daily_updates",
    "render_tag_handler_updates",
    "render_attachment_conflicts",
    "render_suggestions",
    "render_proposed_mocs",
    "render_needs_attention",
)

_loaded_scripts: dict[str, ModuleType] = {}


# ---------------------------------------------------------------------------
# Loading Tomo's renderers from the source tree
# ---------------------------------------------------------------------------

def _tomo_scripts_on_path() -> None:
    """`lib.*` must resolve to `tomo/scripts/lib` before any renderer is imported."""
    path = str(TOMO_SCRIPTS_DIR)
    if path not in sys.path:
        sys.path.insert(0, path)


def load_tomo_script(name: str) -> ModuleType:
    """The hyphenated script `tomo/scripts/<name>.py` as a module, loaded once.

    One shared object per script: `frozen_clock()` patches names inside these
    modules, so every caller has to go through here to meet the patch.
    """
    if name in _loaded_scripts:
        return _loaded_scripts[name]
    _tomo_scripts_on_path()
    module_name = "docs_demo_tomo_" + name.replace("-", "_")
    spec = importlib.util.spec_from_file_location(module_name, TOMO_SCRIPTS_DIR / f"{name}.py")
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {name}.py from {TOMO_SCRIPTS_DIR}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module   # dataclasses look their module up by name
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(module_name, None)
        raise
    _loaded_scripts[name] = module
    return module


def _tomo_lib(name: str) -> ModuleType:
    _tomo_scripts_on_path()
    return importlib.import_module(f"lib.{name}")


# ---------------------------------------------------------------------------
# The frozen clock
# ---------------------------------------------------------------------------

class _FrozenDatetime(_datetime.datetime):
    """`datetime` whose now() is the run time; everything else is the real class."""

    @classmethod
    def now(cls, tz=None):
        if tz is None:
            return RUN_AT.astimezone().replace(tzinfo=None)
        return RUN_AT.astimezone(tz)


class _FrozenTime:
    """The `time` module, except that "now" as a struct is the run time."""

    def __getattr__(self, name: str):
        return getattr(time, name)

    def localtime(self, secs=None):
        return time.localtime(RUN_AT.timestamp() if secs is None else secs)

    def gmtime(self, secs=None):
        return time.gmtime(RUN_AT.timestamp() if secs is None else secs)


@contextmanager
def _env(name: str, value: str | None) -> Iterator[None]:
    """Set (or, for None, unset) one environment variable; put it back on exit."""
    before = os.environ.get(name)
    if value is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = value
    try:
        yield
    finally:
        if before is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = before


@contextmanager
def _attribute(owner: object, name: str, value: object) -> Iterator[None]:
    before = getattr(owner, name)
    setattr(owner, name, value)
    try:
        yield
    finally:
        setattr(owner, name, before)


@contextmanager
def frozen_clock() -> Iterator[None]:
    """Every clock the renderers read gives RUN_AT, in UTC; all restored on exit.

    Covers `lib.doc_frontmatter._utc_now`, the `time` name of suggestions-reducer,
    the `datetime` name of instruction-render (whose file-name prefix follows the
    host time zone, hence TZ) and the TOMO_VERSION stamp.
    """
    doc_frontmatter = _tomo_lib("doc_frontmatter")
    reducer = load_tomo_script("suggestions-reducer")
    instruction = load_tomo_script("instruction-render")
    with ExitStack() as stack:
        stack.callback(time.tzset)   # registered first, so it runs after TZ is back
        stack.enter_context(_env("TZ", "UTC"))
        time.tzset()
        stack.enter_context(_env("TOMO_VERSION", None))
        stack.enter_context(_attribute(doc_frontmatter, "_utc_now", lambda: RUN_AT_ISO))
        stack.enter_context(_attribute(reducer, "time", _FrozenTime()))
        stack.enter_context(_attribute(instruction, "datetime", _FrozenDatetime))
        yield


# ---------------------------------------------------------------------------
# The four documents
# ---------------------------------------------------------------------------

def _input(content_dir: Path, name: str, key: str) -> dict:
    """One demo input, stamped with the fixed run id of the document it feeds."""
    data = json.loads((Path(content_dir) / "inputs" / name).read_text(encoding="utf-8"))
    data["run_id"] = RUN_ID_PREFIX + key
    return data


def _render_suggestions(content_dir: Path) -> str:
    module = load_tomo_script("suggestions-render")
    doc = _input(content_dir, "suggestions-doc.json", "suggestions")
    parts: list[str] = []
    for name in SUGGESTIONS_CHAIN:
        parts.extend(getattr(module, name)(doc))
    return "\n".join(parts)


def _render_review_week(content_dir: Path) -> str:
    review_doc = _tomo_lib("review_doc")
    doc_input = review_doc.DocInput(**_input(content_dir, "review-week.json", "review_week"))
    text, _counts = review_doc.render_document(doc_input)
    return text


def _render_garden_audit(content_dir: Path) -> str:
    module = load_tomo_script("garden-audit-render")
    doc = _input(content_dir, "garden-audit-doc.json", "garden_audit")
    return "\n".join(module.render_frontmatter(doc)) + "\n" + module.render_report(doc)


def _render_moc_proposal(content_dir: Path) -> tuple[str, str]:
    """The proposal as (file name, text); the caller must hold frozen_clock()."""
    module = load_tomo_script("suggestions-reducer")
    report = _input(content_dir, "moc-report.json", "moc_proposal")
    # an empty config: the renderer's own default for max_results applies
    return module.render_moc_proposal_doc(report, SimpleNamespace())


def render_moc_proposal(content_dir: Path) -> tuple[str, str]:
    """`(filename, body)` of the MOC proposal; the file name carries the run time."""
    with frozen_clock():
        return _render_moc_proposal(content_dir)


def render_documents(content_dir: Path) -> dict[str, str]:
    """Document key -> text, rendered in memory under the frozen clock."""
    with frozen_clock():
        return {
            "suggestions": _render_suggestions(content_dir),
            "review_week": _render_review_week(content_dir),
            "garden_audit": _render_garden_audit(content_dir),
            "moc_proposal": _render_moc_proposal(content_dir)[1],
        }


def main() -> int:
    for key, text in render_documents(DEFAULT_CONTENT_DIR).items():
        print(f"{key}: {len(text.encode('utf-8'))} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
