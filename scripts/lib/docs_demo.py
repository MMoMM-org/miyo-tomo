#!/usr/bin/env python3
# version: 0.2.1
"""docs_demo.py — builds the demo documents behind the documentation pictures (spec 048).

Why this file exists: the pictures in the docs must show what Tomo really writes,
and they must be reproducible byte for byte. So the builder writes no document
text of its own. It feeds the checked-in demo inputs (`scripts/docs-shots/demo/`)
to Tomo's own render entry points, loaded from the source tree, and runs them
under a frozen clock so that two builds give the same bytes (SDD ADR-3). Nothing
here talks to Kado, an instance or the network.

The instruction set is the one document with a pipeline behind it: the demo
approvals are ticked into the suggestions document, Tomo's parser reads that
copy, and Tomo's Pass-2 renderer turns the result into the instruction pair and
the rendered notes. Both run in a scratch folder that is removed afterwards, and
the renderer reads the demo vault through a read-only stand-in for Kado
(`docs_demo_kado.py`, SDD ADR-5).

An entry point that raises fails the build: there is no fallback text. So does
an approved item that Pass 2 did not render (PRD F2-AC5).

Usage (the build and refresh commands arrive with later tasks):
  ./venv/bin/python scripts/lib/docs_demo.py     # render in memory, print the sizes
"""
from __future__ import annotations

import contextlib
import datetime as _datetime
import importlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Iterator, NamedTuple

from docs_demo_kado import DemoKado

REPO_ROOT = Path(__file__).resolve().parents[2]
TOMO_SCRIPTS_DIR = REPO_ROOT / "tomo" / "scripts"
DEFAULT_CONTENT_DIR = REPO_ROOT / "scripts" / "docs-shots" / "demo"

RUN_AT = _datetime.datetime(2026, 3, 9, 9, 30, tzinfo=_datetime.timezone.utc)
RUN_AT_ISO = RUN_AT.strftime("%Y-%m-%dT%H:%M:%SZ")
RUN_ID_PREFIX = "docs-demo-"
FILE_STAMP = RUN_AT.strftime("%Y-%m-%d_%H%M")   # the prefix Tomo gives its inbox documents
INSTRUCTIONS_RUN_ID = RUN_ID_PREFIX + "instructions"

# The one piece of document markdown in the builder: the Approve box of an
# action, split around the character the approval step changes (PRD F2-AC2).
_APPROVE_BOX = re.compile(r"^(- \[) (\] Approve)$", re.MULTILINE)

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


class DemoBuildError(RuntimeError):
    """The demo content and what Tomo rendered from it do not fit together."""


class StagedInstructions(NamedTuple):
    instructions_md: str
    instructions_json: str
    notes: dict[str, str]   # file name -> text of each rendered note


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
# The documents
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


# ---------------------------------------------------------------------------
# The instruction set: approvals, parser, Pass-2 renderer in a scratch folder
# ---------------------------------------------------------------------------

def tick_approvals(text: str, doc: dict, suggestion_ids: list[str]) -> str:
    """`text` with the Approve box of each listed suggestion ticked, nothing else changed.

    A suggestion is found by the markdown the suggestions input holds for it
    (`rendered_md`), so the builder knows nothing about the document's layout.
    """
    if twice := sorted({i for i in suggestion_ids if suggestion_ids.count(i) > 1}):
        raise DemoBuildError("approval " + ", ".join(twice) + ": listed twice in the approvals")
    blocks = {
        action.get("suggestion_id") or section["id"]: action["rendered_md"]
        for section in doc["sections"] for action in section["actions"]
    }
    for suggestion_id in suggestion_ids:
        block = blocks.get(suggestion_id)
        if block is None or text.count(block) != 1:
            raise DemoBuildError(f"approval {suggestion_id}: no such suggestion in the suggestions document")
        ticked, count = _APPROVE_BOX.subn(r"\1x\2", block)
        if count != 1:
            raise DemoBuildError(f"approval {suggestion_id}: {count} open Approve boxes, expected 1")
        text = text.replace(block, ticked)
    return text


def check_instruction_set_complete(approved_ids: list[str], manifest: list[dict], instructions: dict) -> None:
    """PRD F2-AC5: every approved item was rendered, and nothing was dropped or withheld."""
    rendered_ids = {entry["id"] for entry in manifest}
    tomo_block = instructions.get("tomo") or {}
    problems = []
    if missing := sorted(set(approved_ids) - rendered_ids):
        problems.append("approved but not rendered: " + ", ".join(missing))
    if extra := sorted(rendered_ids - set(approved_ids)):
        problems.append("rendered but not approved: " + ", ".join(extra))
    for key, where in (("dropped_sources", "probed_path"), ("withheld_extensions", "target_moc")):
        for record in tomo_block.get(key) or []:
            problems.append(f"{key}: {record.get('id')} ({record.get(where)}: {record.get('reason')})")
    if problems:
        raise DemoBuildError("the instruction set is incomplete: " + "; ".join(problems))


def _parse_ticked_suggestions(content_dir: Path, ticked_path: Path, scratch: Path) -> str:
    """The parser's JSON for the ticked document; it runs with `scratch` as its working directory."""
    result = subprocess.run(
        [sys.executable, str(TOMO_SCRIPTS_DIR / "suggestion-parser.py"),
         "--file", str(ticked_path),
         "--suggestions-doc", str(content_dir / "inputs" / "suggestions-doc.json")],
        cwd=scratch, capture_output=True, text=True, encoding="utf-8",
    )
    if result.returncode != 0:
        raise DemoBuildError(f"suggestion-parser.py exited {result.returncode}: {result.stderr.strip()}")
    return result.stdout


def _run_instruction_render(module: ModuleType, argv: list[str], vault: Path) -> tuple[int, str]:
    """`instruction-render.main()` with our arguments and Kado stand-in; (exit code, its stderr).

    main() reads `sys.argv` and constructs `KadoClient` by name; both are put back.
    It parses with argparse, which reports a usage error by writing to stderr and
    raising SystemExit, so that exit is turned into the exit code it stands for.
    """
    kado, log = DemoKado(vault, _tomo_lib("kado_client").KadoNotFoundError), io.StringIO()
    with ExitStack() as stack:
        stack.enter_context(_attribute(sys, "argv", argv))
        stack.enter_context(_attribute(module, "KadoClient", lambda: kado))
        stack.enter_context(contextlib.redirect_stderr(log))
        try:
            code = module.main()
        except SystemExit as exit_:
            code = exit_.code if isinstance(exit_.code, int) else 0 if exit_.code is None else 1
    return code, log.getvalue()


def stage_instruction_set(content_dir: Path, ticked: str, scratch: Path) -> StagedInstructions:
    """Pass 2 for the ticked suggestions document, run inside `scratch/stage`.

    Every path the parser and the renderer would otherwise take from the working
    directory is passed, so an instance folder around the caller changes nothing.
    The renderer's relay files land in `stage/`, its other files in `stage/out/`.
    """
    content_dir, scratch = Path(content_dir).resolve(), Path(scratch).resolve()
    module = load_tomo_script("instruction-render")
    inputs = content_dir / "inputs"
    config = inputs / "vault-config.yaml"
    stage = scratch / "stage"
    out = stage / "out"
    stage.mkdir()
    ticked_path = stage / "suggestions.md"
    parsed_path = stage / "parsed-suggestions.json"   # a fixed name: the set records it
    ticked_path.write_text(ticked, encoding="utf-8")
    with frozen_clock():
        parsed_path.write_text(_parse_ticked_suggestions(content_dir, ticked_path, scratch), encoding="utf-8")
        inbox = module.load_config(str(config))["concepts.inbox"]
        code, log = _run_instruction_render(module, [
            "instruction-render.py",
            "--suggestions", str(parsed_path),
            "--output-dir", str(out),
            "--config", str(config),
            "--shared-ctx", str(scratch / "absent-shared-ctx.json"),
            "--tag-handler-groups-dir", str(scratch / "absent-groups"),
            "--upstream-type", "suggestions",
            "--upstream-path", f"{inbox}{FILE_STAMP}_suggestions.md",
            "--run-id", INSTRUCTIONS_RUN_ID,
        ], content_dir / "vault")
    manifest_path, json_path, md_path = (out / n for n in ("manifest.json", "instructions.json", "instructions.md"))
    if not (code == 0 and manifest_path.is_file() and json_path.is_file() and md_path.is_file()):
        approved = json.loads(parsed_path.read_text(encoding="utf-8")).get("confirmed_items", [])
        raise DemoBuildError(
            f"instruction-render exited {code} for the approved items "
            f"{', '.join(item['id'] for item in approved)}:\n{log.strip()}"
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    instructions_json = json_path.read_text(encoding="utf-8")
    approvals = json.loads((inputs / "approvals.json").read_text(encoding="utf-8"))
    check_instruction_set_complete(approvals["suggestion_ids"], manifest, json.loads(instructions_json))
    notes = {
        entry["rendered_file"]: (out / entry["rendered_file"]).read_text(encoding="utf-8")
        for entry in manifest
    }
    return StagedInstructions(md_path.read_text(encoding="utf-8"), instructions_json, notes)


def render_demo(content_dir: Path) -> tuple[dict[str, str], dict[str, str]]:
    """(document key -> text, rendered-note file name -> text), in memory, under the frozen clock."""
    content_dir = Path(content_dir)
    approvals = json.loads((content_dir / "inputs" / "approvals.json").read_text(encoding="utf-8"))
    with frozen_clock():
        suggestions = tick_approvals(
            _render_suggestions(content_dir),
            _input(content_dir, "suggestions-doc.json", "suggestions"),
            approvals["suggestion_ids"],
        )
        with tempfile.TemporaryDirectory(prefix=RUN_ID_PREFIX) as scratch:
            staged = stage_instruction_set(content_dir, suggestions, Path(scratch))
        documents = {
            "suggestions": suggestions,
            "instructions_md": staged.instructions_md,
            "instructions_json": staged.instructions_json,
            "review_week": _render_review_week(content_dir),
            "garden_audit": _render_garden_audit(content_dir),
            "moc_proposal": _render_moc_proposal(content_dir)[1],
        }
    return documents, staged.notes


def render_documents(content_dir: Path) -> dict[str, str]:
    """Document key -> text, rendered in memory under the frozen clock."""
    return render_demo(content_dir)[0]


def main() -> int:
    for key, text in render_documents(DEFAULT_CONTENT_DIR).items():
        print(f"{key}: {len(text.encode('utf-8'))} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
