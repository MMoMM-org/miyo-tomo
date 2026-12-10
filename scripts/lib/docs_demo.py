#!/usr/bin/env python3
# version: 0.5.0
"""docs_demo.py — builds the demo vault and documents behind the documentation pictures (spec 048).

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

`build` puts the result into a throwaway vault: a copy of the demo vault, the
documents and the rendered notes in its inbox, Tomo's CSS snippet switched on,
and a manifest that tells the capture harness where each document lies. It
writes only into a folder under the system temp directory, never into the
repository or a real vault (PRD F1-AC2).

`refresh` rewrites the expected documents the drift test compares against
(`tests/fixtures/048-docs-shots/expected/`, one file per document key: `<key>.md`,
the JSON half of the instruction pair as `instructions_json.json`). It is the
only writer of that folder (SDD ADR-3).

Usage:
  ./venv/bin/python scripts/lib/docs_demo.py build --out <temp>/Tomo-Demo
  exit 0 and <out>/.docs-demo.json, or exit 1 with the error on stderr
  ./venv/bin/python scripts/lib/docs_demo.py refresh
  exit 0 and the key of each rewritten document on stdout, or exit 1 with the error on stderr
"""
from __future__ import annotations

import argparse
import contextlib
import importlib
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import NamedTuple

from docs_demo_clock import RUN_AT, patched_attribute
from docs_demo_clock import frozen_clock as _frozen_clock
from docs_demo_kado import DemoKado

REPO_ROOT = Path(__file__).resolve().parents[2]
TOMO_SCRIPTS_DIR = REPO_ROOT / "tomo" / "scripts"
DEFAULT_CONTENT_DIR = REPO_ROOT / "scripts" / "docs-shots" / "demo"
SNIPPET = REPO_ROOT / "tomo" / "config" / "snippets" / "miyo-tomo-doc.css"
EXPECTED_DIR = REPO_ROOT / "tests" / "fixtures" / "048-docs-shots" / "expected"
MANIFEST_NAME = ".docs-demo.json"
MANIFEST_VERSION = 1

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


class RenderedDemo(NamedTuple):
    documents: dict[str, str]   # document key -> text
    notes: dict[str, str]       # file name -> text of each rendered note
    names: dict[str, str]       # document key -> file name in the inbox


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
# The frozen clock (the patches themselves live in docs_demo_clock.py)
# ---------------------------------------------------------------------------

def frozen_clock():
    """Every clock the renderers read gives RUN_AT, in UTC; all restored on exit.

    Hands the clock module the objects of this loader's cache, so the patch
    lands on the modules the renderers below run from.
    """
    return _frozen_clock(
        _tomo_lib("doc_frontmatter"),
        load_tomo_script("suggestions-reducer"),
        load_tomo_script("instruction-render"),
    )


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
        stack.enter_context(patched_attribute(sys, "argv", argv))
        stack.enter_context(patched_attribute(module, "KadoClient", lambda: kado))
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


def _render_all(content_dir: Path) -> RenderedDemo:
    """Every document, the rendered notes and the file names, under the frozen clock."""
    content_dir = Path(content_dir)
    approvals = json.loads((content_dir / "inputs" / "approvals.json").read_text(encoding="utf-8"))
    review = _input(content_dir, "review-week.json", "review_week")
    with frozen_clock():
        suggestions = tick_approvals(
            _render_suggestions(content_dir),
            _input(content_dir, "suggestions-doc.json", "suggestions"),
            approvals["suggestion_ids"],
        )
        with tempfile.TemporaryDirectory(prefix=RUN_ID_PREFIX) as scratch:
            staged = stage_instruction_set(content_dir, suggestions, Path(scratch))
        moc_name, moc_proposal = _render_moc_proposal(content_dir)
        documents = {
            "suggestions": suggestions,
            "instructions_md": staged.instructions_md,
            "instructions_json": staged.instructions_json,
            "review_week": _render_review_week(content_dir),
            "garden_audit": _render_garden_audit(content_dir),
            "moc_proposal": moc_proposal,
        }
    pair = json.loads(staged.instructions_json)["md_peer"]   # the renderer's name for the pair
    return RenderedDemo(documents, staged.notes, {
        "suggestions": f"{FILE_STAMP}_suggestions.md",
        "instructions_md": f"{pair}.md",
        "instructions_json": f"{pair}.json",
        "review_week": _tomo_lib("review_doc").doc_name(review["period_name"]),
        "garden_audit": f"{FILE_STAMP}_garden-audit.md",
        "moc_proposal": moc_name,
    })


def render_demo(content_dir: Path) -> tuple[dict[str, str], dict[str, str]]:
    """(document key -> text, rendered-note file name -> text), in memory, under the frozen clock."""
    rendered = _render_all(content_dir)
    return rendered.documents, rendered.notes


def render_documents(content_dir: Path) -> dict[str, str]:
    """Document key -> text, rendered in memory under the frozen clock."""
    return _render_all(content_dir).documents


# ---------------------------------------------------------------------------
# The throwaway vault
# ---------------------------------------------------------------------------

def _checked_out_dir(out_dir: Path) -> Path:
    """`out_dir` resolved (links and `..` included), or DemoBuildError: it must lie under the
    system temp directory, outside the repository, and be absent or empty (PRD F1-AC2)."""
    out = Path(out_dir).resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    if temp not in out.parents:
        raise DemoBuildError(f"{out} is not under the system temp directory {temp}: nothing built")
    if out == REPO_ROOT or REPO_ROOT in out.parents:
        raise DemoBuildError(f"{out} lies inside the repository {REPO_ROOT}: nothing built")
    if out.exists() and not out.is_dir():
        raise DemoBuildError(f"{out} exists and is not a folder: nothing built")
    if out.is_dir() and any(out.iterdir()):
        raise DemoBuildError(f"{out} exists and is not empty: nothing built")
    return out


def _write_rendered_notes(inbox: Path, notes: dict[str, str]) -> None:
    """The notes Pass 2 rendered, where the instruction set expects them."""
    for name, text in notes.items():
        (inbox / name).write_bytes(text.encode("utf-8"))


def _enable_snippet(vault: Path) -> None:
    """Tomo's CSS snippet in the vault, switched on (PRD F1-AC3)."""
    snippets = vault / ".obsidian" / "snippets"
    snippets.mkdir(parents=True)
    shutil.copyfile(SNIPPET, snippets / SNIPPET.name)
    appearance = {"enabledCssSnippets": [SNIPPET.stem]}
    (vault / ".obsidian" / "appearance.json").write_text(json.dumps(appearance, indent=2) + "\n", encoding="utf-8")


def build(out_dir: Path) -> dict:
    """Build the demo vault in `out_dir`; returns the manifest written to `.docs-demo.json`.
    Everything is rendered before the first file is written, so a render error leaves `out_dir` as it was.
    Rendering takes its time, so `out_dir` is checked again right before the copy.
    The manifest is written last; without it the folder is incomplete."""
    out = _checked_out_dir(out_dir)
    content_dir = DEFAULT_CONTENT_DIR
    rendered = _render_all(content_dir)
    config = load_tomo_script("instruction-render").load_config(str(content_dir / "inputs" / "vault-config.yaml"))
    inbox = config["concepts.inbox"]
    manifest = {
        "version": MANIFEST_VERSION,
        "documents": {key: f"{inbox}{name}" for key, name in rendered.names.items()},
    }
    out = _checked_out_dir(out)
    shutil.copytree(content_dir / "vault", out, dirs_exist_ok=True)
    _enable_snippet(out)
    (out / inbox).mkdir(parents=True, exist_ok=True)
    for key, path in manifest["documents"].items():
        (out / path).write_bytes(rendered.documents[key].encode("utf-8"))
    _write_rendered_notes(out / inbox, rendered.notes)
    (out / MANIFEST_NAME).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


# ---------------------------------------------------------------------------
# The expected documents of the drift test
# ---------------------------------------------------------------------------

def expected_name(key: str) -> str:
    """The file of a document key in `expected/`."""
    return f"{key}.json" if key.endswith("_json") else f"{key}.md"


def refresh() -> list[str]:
    """Rewrite `EXPECTED_DIR` from the current renderers; returns the keys that changed.

    Everything is rendered before the first file is written, and a document that
    is already there byte for byte is left untouched.
    """
    documents = render_documents(DEFAULT_CONTENT_DIR)
    EXPECTED_DIR.mkdir(parents=True, exist_ok=True)
    changed = []
    for key, text in documents.items():
        path, data = EXPECTED_DIR / expected_name(key), text.encode("utf-8")
        if not path.is_file() or path.read_bytes() != data:
            path.write_bytes(data)
            changed.append(key)
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the demo vault behind the documentation pictures.")
    commands = parser.add_subparsers(dest="command", required=True)
    build_command = commands.add_parser("build", help="build the demo vault in an empty folder under the temp directory")
    build_command.add_argument("--out", required=True, type=Path, help="the folder to build the vault in")
    commands.add_parser("refresh", help="rewrite the expected documents of the drift test")
    args = parser.parse_args(argv)
    try:
        if args.command == "refresh":
            print("\n".join(refresh()) or "no document changed")
        else:
            build(args.out)
    except Exception as error:   # any render, schema or completeness error ends the command
        print(f"docs_demo {args.command}: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
