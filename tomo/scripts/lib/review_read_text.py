# review_read_text.py — the lines review-read.py prints as report_text: its report, ready to show to the user.
# version: 0.1.0
"""The read result of /review step 4 as text the session shows verbatim (spec 047 walk F-R5-1).

The session is to show the user what the read found before the condensing starts. Rendering the report field by
field was the model's job and was skipped in live runs, so the script renders it here and prints it as
``report_text``; the skill shows the lines one per entry.

``report_text(report, continued=, read_at=)`` returns a list of English lines, in this order:
- on ``continued`` true, first the line that the review continues on the read made at ``read_at``
- one line per day: every daily with its ``state`` (``duplicate`` marked), the ``linked`` notes ``missing`` or
  ``failed`` by name (``read`` ones are not named); a day without a daily says so
- ``day_after``; ``task_notes``; ``weekly_status`` / ``weekly_notes`` and ``monthly_status`` / ``monthly_notes``
  only when the report holds them; ``growth`` with its ``kado_none``
- ``kado_empty`` with the access hint (one line, merged with the ``check-key-access`` advice)
- the pacing line: ``calls``, ``retried``, ``waited_s``, the count of ``not_read``
- the ``raise-kado-limit`` sentence; an advice token without a sentence is named as ``Advice: <token>``
- on a non-empty ``not_read`` the paths and that they are missing from the review and named at the document's
  top; an empty ``not_read`` gives no line (never a claim that everything was read)
- one line per ``previous`` entry: ``kind``, ``name``, ``state``, ``cause`` when set, read in part, the path

Paths, names, states and counts only: the report holds no note text and neither do the lines. Pure: no Kado, no
file I/O, no clock.

Design notes: docs/tomo/scripts/lib/review_read_text.md
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from lib.review_pacer import ADVICE_RAISE_LIMIT
from lib.review_period import ADVICE_CHECK_ACCESS

CHILD_LEVELS = (("weekly", "week", "Weekly notes"), ("monthly", "month", "Monthly notes"))
LINKED_NAMED = ("missing", "failed")

RAISE_LIMIT_LINE = "Kado turned calls away for its rate limit; consider raising Kado's rate limit."
KEY_ACCESS_HINT = "the Kado key may not reach those folders; check its access."
EMPTY_ANSWER_HINT = "an empty answer may mean the Kado key cannot read the folder."
NOT_READ_TAIL = "these days or notes are missing from the review, and the document names them at its top."


def _join(items) -> str:
    return ", ".join(str(i) for i in items)


def _notes(rows: List[dict]) -> str:
    return _join(f"{row.get('path')} {row.get('state')}" for row in rows)


def _day(day: Dict[str, Any]) -> str:
    dailies = day.get("dailies") or []
    line = f"{day.get('date')}: " + (_notes(dailies) if dailies else "no daily found")
    if day.get("duplicate"):
        line += " (duplicate)"
    for state in LINKED_NAMED:
        names = [item.get("name") for item in day.get("linked") or [] if item.get("state") == state]
        if names:
            line += f"; linked {state}: {_join(names)}"
    return line


def _child(report: Dict[str, Any], label: str, key: str, title: str) -> Optional[str]:
    status = report.get(f"{label}_status")
    rows = report.get(f"{label}_notes")
    if status is None and rows is None:
        return None
    line = f"{title}: {status}"
    named = [" ".join(str(part) for part in (row.get(key), row.get("path"), row.get("state")) if part)
             for row in rows or []]
    return f"{line}; {_join(named)}" if named else line


def _growth(growth: Dict[str, Any]) -> str:
    line = (f"Growth: created {growth.get('created', 0)}, MOCs changed {growth.get('mocs_changed', 0)}, "
            f"MOCs linked by new notes {growth.get('mocs_linked_by_new', 0)}, "
            f"MOC folders {growth.get('moc_folders', 0)}")
    if growth.get("kado_none"):
        line += f"; Kado answered with nothing for: {_join(growth['kado_none'])}"
    return line


def _access(kado_empty: List[str], advice: List[str]) -> Optional[str]:
    if ADVICE_CHECK_ACCESS in advice:
        sources = _join(kado_empty) if kado_empty else "some sources"
        return f"Kado answered with nothing for: {sources}; {KEY_ACCESS_HINT}"
    if kado_empty:
        return f"Kado answered with nothing for: {_join(kado_empty)}; {EMPTY_ANSWER_HINT}"
    return None


def _previous(row: Dict[str, Any]) -> str:
    parts = [str(row.get("state"))]
    if row.get("cause"):
        parts.append(str(row["cause"]))
    if row.get("partly_read"):
        parts.append("read in part")
    line = f"Previous {row.get('kind')} {row.get('name')}: {', '.join(parts)}"
    return f"{line} ({row['path']})" if row.get("path") else line


def report_text(report: Dict[str, Any], *, continued: bool, read_at: Optional[str]) -> List[str]:
    """The lines step 4 shows for an ``ok`` read: the continue line first on ``continued``, then the report."""
    lines: List[str] = []
    if continued:
        lines.append(f"The review continues on the read made at {read_at}; nothing is read anew.")
    lines += [_day(day) for day in report.get("days") or []]
    after = report.get("day_after") or {}
    after_dailies = after.get("dailies") or []
    lines.append(f"Day after {after.get('date')}: " + (_notes(after_dailies) if after_dailies else "no daily found"))
    tasks = report.get("task_notes") or []
    lines.append("Task notes: " + (_notes(tasks) if tasks else "none"))
    lines += [line for line in (_child(report, *level) for level in CHILD_LEVELS) if line]
    lines.append(_growth(report.get("growth") or {}))
    advice = list(report.get("advice") or [])
    access = _access(list(report.get("kado_empty") or []), advice)
    if access:
        lines.append(access)
    not_read = list(report.get("not_read") or [])
    lines.append(f"Kado calls {report.get('calls', 0)}, retried {report.get('retried', 0)}, "
                 f"waited {report.get('waited_s', 0)} s, not read {len(not_read)}")
    if ADVICE_RAISE_LIMIT in advice:
        lines.append(RAISE_LIMIT_LINE)
    lines += [f"Advice: {token}" for token in advice if token not in (ADVICE_RAISE_LIMIT, ADVICE_CHECK_ACCESS)]
    if not_read:
        lines.append(f"Not read: {_join(not_read)}; {NOT_READ_TAIL}")
    lines += [_previous(row) for row in report.get("previous") or []]
    return lines
