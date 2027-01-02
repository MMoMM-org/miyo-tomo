# restem_cut_kit.py — ends a call that changes a stage before each of its changes on disk, for /amend and /connect.
# version: 0.1.0
"""``every_cut`` is the test both commands share; ``cut`` ends one call. The call runs in a process of its own that ends
without any cleanup, as a killed one does.

Not named `test_*`, so pytest does not collect it.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "tomo" / "scripts"
CUT = 9
MAX_STEPS = 40

# Ends the process before change number argv[1].
CUTTER = f"""
import os, sys
from pathlib import Path
sys.path.insert(0, {str(SCRIPTS_DIR)!r})
%s
seen, limit = 0, int(sys.argv[1])
def hook(event, args):
    global seen
    writes = event == "open" and isinstance(args[2], int) and args[2] & (os.O_WRONLY | os.O_RDWR)
    if writes or event in ("os.mkdir", "os.rename", "os.remove", "os.rmdir"):
        seen += 1
        if seen == limit:
            os._exit({CUT})
sys.addaudithook(hook)
%s
"""
REFUSED = """
def refuse(*_args):
    raise PermissionError("refused")
os.rename = refuse
"""


def move_code(library: str, *, refused: bool = False) -> str:
    """restem_stage of a library for the stem in argv[2]; ``refused``: the rename fails, so the move is undone.

    The new stem is fixed: one from the clock is taken or free by the second, and the number of changes would vary with it.
    """
    setup = (f"from lib import amend_meta, {library} as lib\namend_meta.draw_stem = lambda _now: '2030-01-01_000000'\n"
             "meta = lib.read_meta(lib.stage_dir(Path.cwd(), sys.argv[2]))\n" + (REFUSED if refused else ""))
    return CUTTER % (setup, "try:\n    lib.restem_stage(Path.cwd(), meta)\nexcept PermissionError:\n    pass")


def call_code(script: str, argv: str) -> str:
    """One call of a script; ``argv`` is Python source."""
    return CUTTER % ("import contextlib, importlib.util, io\n"
                     f"spec = importlib.util.spec_from_file_location('script', {str(SCRIPTS_DIR / script)!r})\n"
                     "script = importlib.util.module_from_spec(spec)\nspec.loader.exec_module(script)",
                     f"with contextlib.redirect_stdout(io.StringIO()):\n    script.main({argv})")


def cut(code: str, root: Path, stem: str, step: int) -> bool:
    """Whether the call was cut before change number ``step``; False when it got through."""
    done = subprocess.run([sys.executable, "-B", "-c", code, str(step), stem], cwd=root, capture_output=True, text=True, timeout=60)
    assert done.returncode in (0, CUT), done.stderr
    return done.returncode == CUT


def every_cut(move: str, drafts: str, start, left) -> tuple[list, int]:
    """Cuts ``move`` at every step, and after each the call ``drafts`` at every step.

    ``start(name)`` makes an instance with one approved run: ``(root, stem, what left has to answer)``. ``left()`` does what
    the user does next. Returns where the answer was another one, and after how many cuts ``drafts`` had a move to finish.
    """
    wrong, lengths = [], []
    for step in range(1, MAX_STEPS):
        for again in range(1, MAX_STEPS):
            root, stem, right = start(f"cut-{step}-{again}")
            was_cut, cut_again = cut(move, root, stem, step), cut(drafts, root, stem, again)
            answer = left()
            if answer != right:
                wrong.append((step, again, answer))
            if not cut_again:
                break
        lengths.append(again)
        if not was_cut:
            break
    assert len(lengths) > 3, "the move was cut"
    return wrong, sum(length > min(lengths) for length in lengths)
