# version: 0.1.0
"""Close-out gap tests of spec 050 (Kado conflicts by their reason, T4.2).

Why this file exists: the close-out trace found four PRD criteria that no test
read at all, so deleting what they require left the suite green:

- F3-AC3: the exit codes of ``kado-write-file.py`` and what to do on exit 4, as
  ``kado-write-patterns/SKILL.md`` teaches them to agents;
- F5-AC3: that skill's frontmatter conflict example, which must branch on the
  cause (``cause_of``) and never on the exception's text;
- F5-AC1: the Kado 1.5.0 minimum and its reason in README and installation;
- F5-AC2: the troubleshooting table of the five causes and what the user does.

Each test was proven RED by the mutation named in its docstring, applied in a
``git archive`` copy (close-out §3).
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tomo" / "scripts"))

from lib.kado_conflict import CAUSES, UNKNOWN  # noqa: E402

from kado_conflict_payloads import KADO_MESSAGES  # noqa: E402

SCRIPT = REPO / "tomo" / "scripts" / "kado-write-file.py"
SKILL = REPO / "tomo" / "dot_claude" / "skills" / "kado-write-patterns" / "SKILL.md"
README = REPO / "README.md"
INSTALL = REPO / "docs" / "installation.md"
TROUBLE = REPO / "docs" / "troubleshooting.md"
ANCHOR = "troubleshooting.md#blocked-writes-kado-conflicts"


def _section(text: str, heading: str) -> str:
    start = text.index(f"\n{heading}\n")
    rest = text[start + len(heading) + 2:]
    level = heading.split(" ", 1)[0]
    nxt = re.search(rf"^#{{1,{len(level)}}} ", rest, re.M)
    return rest[: nxt.start()] if nxt else rest


# ── F3-AC3: every exit code of the script, and what to do on exit 4 ──────────

def _script_codes() -> set[str]:
    doc = SCRIPT.read_text().split("Exit codes:", 1)[1].split("\n\n", 1)[0]
    return set(re.findall(r"^  (\d) — ", doc, re.M))


def _skill_codes() -> set[str]:
    section = _section(SKILL.read_text(), "## kado-write-file.py Exit Codes")
    return set(re.findall(r"^- `(\d)` — ", section, re.M))


def test_the_write_skill_lists_every_exit_code_of_the_script():
    """RED when the skill's `4` line is deleted (or the script gains a code the skill does not list)."""
    assert _script_codes() == {"0", "1", "2", "3", "4"}
    assert _skill_codes() == _script_codes()


def test_the_write_skill_says_what_to_do_on_exit_4_for_every_cause():
    """RED when the exit-4 lead is reworded away or a cause has no line of its own."""
    section = _section(SKILL.read_text(), "## kado-write-file.py Exit Codes")
    lead = "On exit 4 → read `<cause>` from the stderr line:"
    assert SKILL.read_text().count(lead) == 1
    branch = section.split(lead, 1)[1].split("\n\n", 1)[0]
    named = set(re.findall(r"`([a-z-]+)`", branch))
    assert named >= CAUSES | {UNKNOWN}, sorted(CAUSES | {UNKNOWN} - named)


# ── F5-AC3: the frontmatter conflict example handles the cause ───────────────

def _write_safe_example() -> ast.Module:
    blocks = re.findall(r"```python\n(.*?)```", SKILL.read_text(), re.S)
    [code] = [b for b in blocks if "# tomo-tmp/write_safe.py" in b]
    return ast.parse(code)


def test_the_conflict_example_uses_the_conflict_class_and_the_cause_reader():
    """RED when the example imports the removed KadoConcurrencyError again."""
    tree = _write_safe_example()
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
    assert {"KadoConflictError", "cause_of", "retries"} <= imported
    assert "KadoConcurrencyError" not in SKILL.read_text()


def test_the_conflict_example_never_reads_the_exception_text():
    """RED when a caught exception is used other than as ``cause_of(exc)`` or ``type(exc)``,
    e.g. ``"unsaved" in str(exc)`` or ``{exc}`` in a printed line."""
    tree = _write_safe_example()
    caught = {h.name for h in ast.walk(tree) if isinstance(h, ast.ExceptHandler) and h.name}
    assert caught, "the example catches no exception by name"
    allowed = set()
    for call in ast.walk(tree):
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id in {"cause_of", "type"}:
            allowed.update(id(a) for a in call.args)
    uses = [n for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id in caught]
    assert uses, "the example never reads the caught exception"
    stray = [n.id for n in uses if id(n) not in allowed]
    assert stray == [], f"exception used outside cause_of()/type(): {stray}"


# ── F5-AC1: the minimum Kado version and why ─────────────────────────────────

@pytest.mark.parametrize("page", [README, INSTALL], ids=["readme", "installation"])
def test_the_requirements_state_kado_1_5_0_and_the_reason(page):
    """RED when the `v1.5.0+` minimum or its reason sentence is removed from the requirement line."""
    lines = [ln for ln in page.read_text().splitlines() if "v1.5.0+" in ln]
    assert len(lines) == 1, f"{page.name}: {len(lines)} lines name v1.5.0+"
    line = lines[0]
    assert "Kado" in line and "says why it refused a write" in line and ANCHOR in line


# ── F5-AC2: each cause with what the user does ───────────────────────────────

CAUSE_ROWS = {"Changed since read", "Heading moved", "Open with unsaved changes", "Name already taken",
              "Required check missing"}


def _blocked_writes() -> str:
    return _section(TROUBLE.read_text(), "### Blocked Writes (Kado Conflicts)")


def _rows() -> dict[str, str]:
    rows = [ln for ln in _blocked_writes().splitlines() if ln.startswith("| ") and not ln.startswith("| Cause")]
    return {ln.split("|")[1].strip(): ln.split("|")[3].strip() for ln in rows}


def test_troubleshooting_has_one_row_per_cause_each_with_an_action():
    """RED when a cause's row is deleted, or its action cell is emptied."""
    rows = _rows()
    assert set(rows) == CAUSE_ROWS
    assert len(CAUSE_ROWS) == len(CAUSES)
    assert all(rows.values()), rows


def test_the_unsaved_row_names_the_two_second_auto_save_wait():
    """RED when the auto-save wait is cut from the open-with-unsaved-changes action."""
    action = _rows()["Open with unsaved changes"]
    assert "Cmd+S" in action and "two seconds" in action and "auto-save" in action


def test_the_blocked_writes_section_quotes_no_kado_message():
    section = _blocked_writes()
    for message in KADO_MESSAGES.values():
        for sentence in filter(None, (s.strip() for s in message.split("."))):
            if len(sentence) > 20:
                assert sentence not in section, sentence


@pytest.mark.parametrize("page", ["vault-compatibility.md", "workflows/review.md"])
def test_the_review_and_compatibility_pages_link_the_section(page):
    text = (REPO / "docs" / page).read_text()
    assert "troubleshooting.md#blocked-writes-kado-conflicts" in text
