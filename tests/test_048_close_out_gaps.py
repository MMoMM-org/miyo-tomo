#!/usr/bin/env python3
# version: 0.1.0
"""test_048_close_out_gaps.py — criterion parts of spec 048 that no test could fail before the close-out
(spec 048 T4.4).

Why this file exists: the close-out trace (docs/XDD/specs/048-docs-screenshots/close-out.md §3) changed the
harness, the builder and the docs in a `git archive` copy and looked for a test that then fails. Three
criterion parts had none:

- F2-AC3 "no Kado server, no Tomo instance and no network is needed": the socket guards of
  `tests/test_docs_shots.py` replace `socket.socket` in the pytest process. The builder runs Tomo's
  `suggestion-parser.py` as a child process, and a guard set by monkeypatch does not reach a child. A parser
  that opened a socket passed every test. Pinned here: the whole `docs_demo.py build` runs as a child with a
  `sitecustomize` on its path that refuses and records every socket in that process and in every process it
  starts; the record must stay empty, and the parser must be among the processes that started under the guard.

- F6-AC1 "each appears on its page (`workflows/inbox.md` for suggestions, instruction set and Hashi preview,
  `workflows/review.md`, `workflows/garden-audit.md`, `workflows/moc-propose.md`)": every check read the page of
  a picture from the registry. With the registry, the maintainer page and the two embeds changed together, the
  garden-audit picture and the MOC proposal picture could swap pages and every test passed. Pinned here: the
  page of each picture is written out from the PRD and compared with the registry and with the page itself.

- F3-AC1 "writes every registered picture to `docs/images/<page>-<subject>.png`": the registry check asked
  for a PNG directly under `docs/images/`, under any name. Pinned here: the file is `docs/images/<name>.png`
  and the name starts with the name of its page.

No Obsidian, no Kado, no network. The demo content is the invented content of `scripts/docs-shots/demo/`.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
BUILDER = REPO_ROOT / "scripts" / "lib" / "docs_demo.py"
SHOTS_FILE = REPO_ROOT / "scripts" / "docs-shots" / "shots.json"

# ---------------------------------------------------------------------------
# F2-AC3 — no socket in the builder or in any process it starts
# ---------------------------------------------------------------------------

# Loaded by every Python that starts with this folder on PYTHONPATH: it writes one line per process, then
# replaces `socket.socket` with a class that refuses and writes one line per use. A class, not a function:
# the standard library subclasses `socket.socket` (`ssl.SSLSocket`), and `socket.create_connection` builds one.
GUARD = '''
import os, socket, sys

_log = os.environ["DOCS_DEMO_SOCKET_GUARD_LOG"]


def _note(kind):
    argv = getattr(sys, "argv", None) or getattr(sys, "orig_argv", [])
    with open(_log, "a", encoding="utf-8") as handle:
        handle.write(kind + "\\t" + " ".join(argv) + "\\n")


class _Refused(socket.socket):
    def __init__(self, *args, **kwargs):
        _note("socket")
        raise OSError("a socket was opened under the docs-demo socket guard")


_note("start")
socket.socket = _Refused
'''


@pytest.fixture
def guarded(tmp_path):
    """(environment, log file): child processes started with it refuse and record every socket."""
    guard_dir = tmp_path / "guard"
    guard_dir.mkdir()
    (guard_dir / "sitecustomize.py").write_text(GUARD, encoding="utf-8")
    log = tmp_path / "guard.log"
    env = dict(os.environ, DOCS_DEMO_SOCKET_GUARD_LOG=str(log), PYTHONDONTWRITEBYTECODE="1")
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(guard_dir), os.environ.get("PYTHONPATH")]))
    return env, log


def _records(log: Path) -> list[tuple[str, str]]:
    if not log.is_file():
        return []
    return [tuple(line.split("\t", 1)) for line in log.read_text(encoding="utf-8").splitlines()]


def test_the_socket_guard_reaches_a_child_of_a_child(guarded, tmp_path):
    """The guard itself: a socket opened two processes down is refused and recorded."""
    env, log = guarded
    grandchild = "import socket\ntry:\n    socket.socket()\nexcept OSError:\n    raise SystemExit(7)\n"
    child = f"import subprocess, sys\nraise SystemExit(subprocess.run([sys.executable, '-c', {grandchild!r}]).returncode)\n"
    done = subprocess.run([sys.executable, "-c", child], env=env, cwd=tmp_path, capture_output=True, text=True)
    assert done.returncode == 7, done.stderr
    kinds = [kind for kind, _ in _records(log)]
    assert kinds == ["start", "start", "socket"]


def test_the_demo_build_and_the_parser_it_starts_open_no_socket(guarded, tmp_path):
    """F2-AC3: `docs_demo.py build` under the guard builds the vault, and neither it nor the
    suggestion parser it runs as a child process asks for a socket."""
    env, log = guarded
    root = Path(tempfile.mkdtemp(prefix="docs-demo-gap-test-"))
    try:
        out = root / "Tomo-Demo"
        done = subprocess.run(
            [sys.executable, str(BUILDER), "build", "--out", str(out)],
            env=env, cwd=tmp_path, capture_output=True, text=True,
        )
        assert (done.returncode, done.stderr) == (0, "")
        assert (out / ".docs-demo.json").is_file()
    finally:
        shutil.rmtree(root, ignore_errors=True)
    records = _records(log)
    started = [argv for kind, argv in records if kind == "start"]
    # the builder and the parser both started under the guard: the empty record below is about both
    assert any(str(BUILDER) in argv for argv in started), started
    assert any("suggestion-parser.py" in argv for argv in started), started
    assert [record for record in records if record[0] == "socket"] == []


# ---------------------------------------------------------------------------
# F6-AC1 and F3-AC1 — which picture is on which page, and what its file is called
# ---------------------------------------------------------------------------

# PRD F6-AC1, written out: (document key, view) -> the docs page its picture is on.
PAGE_OF = {
    ("suggestions", "note"): "docs/workflows/inbox.md",
    ("instructions_md", "note"): "docs/workflows/inbox.md",
    ("instructions_md", "hashi-preview"): "docs/workflows/inbox.md",
    ("review_week", "note"): "docs/workflows/review.md",
    ("garden_audit", "note"): "docs/workflows/garden-audit.md",
    ("moc_proposal", "note"): "docs/workflows/moc-propose.md",
}
AN_IMAGE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)[^)]*\)")


def page_problems(shots: list[dict], root: Path) -> list[str]:
    """Every picture that the registry puts on another page than PRD F6-AC1 does, or that the PRD's page
    does not embed; and every (document, view) of the PRD that has no picture."""
    problems = []
    for shot in shots:
        subject = (shot["document"], shot["view"])
        page = PAGE_OF.get(subject)
        if page is None:
            problems.append(f"{shot['name']}: the PRD names no page for {subject}")
            continue
        if shot["page"] != page:
            problems.append(f"{shot['name']}: registered on {shot['page']}, the PRD puts it on {page}")
        text = (root / page).read_text(encoding="utf-8")
        embedded = [os.path.normpath(os.path.join(os.path.dirname(page), target)) for target in AN_IMAGE.findall(text)]
        if shot["file"] not in embedded:
            problems.append(f"{shot['name']}: {page} does not embed {shot['file']}")
    seen = {(shot["document"], shot["view"]) for shot in shots}
    problems.extend(f"no picture of {subject}" for subject in PAGE_OF if subject not in seen)
    return problems


def file_name_problems(shots: list[dict]) -> list[str]:
    """Every picture whose file is not `docs/images/<name>.png` with a name that starts with its page's name
    (PRD F3-AC1: `docs/images/<page>-<subject>.png`)."""
    problems = []
    for shot in shots:
        page = PAGE_OF.get((shot["document"], shot["view"]), shot["page"])
        prefix = Path(page).stem + "-"
        if shot["file"] != f"docs/images/{shot['name']}.png":
            problems.append(f"{shot['name']}: file {shot['file']} is not docs/images/{shot['name']}.png")
        if not (shot["name"].startswith(prefix) and len(shot["name"]) > len(prefix)):
            problems.append(f"{shot['name']}: the name does not start with {prefix}")
    return problems


def _shots() -> list[dict]:
    return json.loads(SHOTS_FILE.read_text(encoding="utf-8"))["shots"]


def test_every_picture_is_on_the_page_the_prd_names():
    """F6-AC1: the page of each picture, from the PRD and not from the registry."""
    assert page_problems(_shots(), REPO_ROOT) == []


def test_a_picture_registered_on_another_page_is_named():
    shots = _shots()
    by_name = {shot["name"]: shot for shot in shots}
    garden, moc = by_name["garden-audit-report"], by_name["moc-propose-proposal"]
    garden["page"], moc["page"] = moc["page"], garden["page"]
    assert page_problems(shots, REPO_ROOT) == [
        "garden-audit-report: registered on docs/workflows/moc-propose.md, the PRD puts it on docs/workflows/garden-audit.md",
        "moc-propose-proposal: registered on docs/workflows/garden-audit.md, the PRD puts it on docs/workflows/moc-propose.md",
    ]
    assert page_problems([shot for shot in _shots() if shot["name"] != "review-document"], REPO_ROOT) == [
        "no picture of ('review_week', 'note')"
    ]


def test_every_picture_file_is_named_after_its_page_and_its_picture():
    """F3-AC1: `docs/images/<page>-<subject>.png`."""
    assert file_name_problems(_shots()) == []


def test_a_picture_file_under_another_name_is_named():
    shots = _shots()
    shots[0]["file"] = "docs/images/first-picture.png"
    shots[3]["name"] = "weekly-document"
    shots[3]["file"] = "docs/images/weekly-document.png"
    assert file_name_problems(shots) == [
        "inbox-suggestions: file docs/images/first-picture.png is not docs/images/inbox-suggestions.png",
        "weekly-document: the name does not start with review-",
    ]
