# approved_groups.py — the tag-handler groups an approved suggestions document showed.
# version: 0.3.0
"""Finds the text and the place of each approved tag-handler group (spec 052).

The document shows a group's text, and so does the wire beside it, but not where in the note the text goes. Both stand in
the files of the analysis, which every Pass 1 run writes again under the same ids: a document approved after a newer run
got the text of that run. So the reducer keeps the groups of each document under its run id, and an approved group is
taken from there or not at all. What is not found is handed on without a text. Then nothing is inserted for it and none
of its sources is deleted, and the user is told.

Design notes: docs/tomo/scripts/lib/approved_groups.md
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from lib import guard_state
from lib.proposed_moc_block import _load_json_doc
from lib.render_source_actions import _load_tag_handler_groups, group_id

# Beside suggestions-doc.json. It holds the composed texts, so it is no file for state/.
_STORE = "tag-handler-runs.json"
_SECTION = "runs"


def of_this_run(files: list[tuple[int, dict]], plan_path: Path | None) -> list[dict]:
    """The groups of this Pass 1, from ``files`` as (time written in ns, content), without those an earlier run left there.

    What was written since the routing plan is of this run. An older file counts only when this run has just its notes for
    just its target and nothing newer is there for it: a model that finds its text there already may leave the file as it is.
    Without a readable plan every file counts.
    """
    try:
        since = Path(plan_path).stat().st_mtime_ns
        handled = json.loads(Path(plan_path).read_text(encoding="utf-8")).get("handled") or []
        notes: dict[tuple, list[str]] = {}
        for item in handled:
            notes.setdefault(_target(item), []).append(item["path"])
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return [group for _, group in files]
    newest: dict[tuple | None, int] = {}
    for written, group in files:
        newest[_target(group)] = max(written, newest.get(_target(group), 0))

    def still_true(written: int, group: dict) -> bool:
        wanted = notes.get(_target(group)) if _target(group) else None
        if wanted is None or written < newest[_target(group)]:
            return False
        sources = group.get("source_paths")
        return isinstance(sources, list) and sorted(map(str, sources)) == sorted(wanted)

    return [group for written, group in files if written >= since or still_true(written, group)]


def remember(folder: Path, run_id: str, groups: list[dict]) -> None:
    """Keep the groups that the document of ``run_id`` shows. Runs that are too old go, whenever something is written."""
    store = Path(folder) / _STORE
    runs = guard_state.load(store, _SECTION)
    if runs is None or not (groups or run_id in runs):
        return
    now = _utc_now()
    runs[run_id] = {"kept_at": guard_state.time_text(now), "groups": groups}
    guard_state.save(store, _SECTION, {
        key: run for key, run in runs.items() if run.get("groups") and guard_state.is_recent(run.get("kept_at"), now)})


def of_document(shown: list[dict], run_ids: Iterable[str], doc_path: str | Path) -> dict:
    """What ``suggestion-parser.py`` hands on for the approved groups: their ids, and each with its text and place.

    ``shown`` holds the group blocks in the form of the wire's ``tag_handler_groups``, ``run_ids`` the run the document
    comes from. A group that is not found keeps only what the document says about it, without ``composed_block``. Both
    lists are empty when the user has declined every group; a document without any adds nothing.
    """
    if not shown:
        return {}
    offered = _of_run(list(run_ids), Path(doc_path))
    places = _places(shown, offered)
    found = [offered[at] for at in sorted({at for one, at in zip(shown, places) if one.get("approved") and at is not None})]
    groups = found + [_as_shown(one) for one, at in zip(shown, places) if one.get("approved") and at is None]
    return {"approved_tag_handler_group_ids": [group_id(group) for group in groups], "tag_handler_groups": groups}


def of_parsed(parsed: dict, groups_dir: str | None) -> list[dict]:
    """The groups Pass 2 works with. The folder counts only for a caller whose parsed file names none of its groups."""
    found = parsed.get("tag_handler_groups")
    return _load_tag_handler_groups(groups_dir) if found is None else found


def _target(group: dict) -> tuple | None:
    """Handler and note: a run has one group for each. None for a damaged file."""
    handler, note = (group.get("handler"), group.get("target_path") or None) if isinstance(group, dict) else (None, None)
    return (handler, note) if isinstance(handler, str) and isinstance(note, (str, type(None))) else None


def _places(shown: list[dict], offered: list[dict]) -> list[int | None]:
    """Where in ``offered`` the group of each block stands; None when that cannot be told.

    Two notes whose names differ in a dash give one id. The note tells such groups apart, and their order when the user
    has renamed it, as long as the document still has all their blocks.
    """
    blocks, seen = Counter(one["group_id"] for one in shown), Counter()
    places: list[int | None] = []
    for one in shown:
        same = [at for at, group in enumerate(offered) if group_id(group) == one["group_id"]]
        of_note = [at for at in same if offered[at].get("target_path") == one.get("target_path")]
        if len(of_note) == 1:
            places += of_note
        else:
            places.append(same[seen[one["group_id"]]] if len(same) == blocks[one["group_id"]] else None)
        seen[one["group_id"]] += 1
    return places


def _of_run(run_ids: list[str], doc_path: Path) -> list[dict]:
    """The groups of the document, in its order; none when nothing is on record for its run."""
    doc = _load_json_doc(str(doc_path))
    if doc.get("run_id") in run_ids:
        groups = doc.get("tag_handler_updates")
    else:
        runs = guard_state.load(doc_path.parent / _STORE, _SECTION) or {}
        groups = next((runs[run_id].get("groups") for run_id in run_ids if run_id in runs), None)
    return [group for group in groups if isinstance(group, dict)] if isinstance(groups, list) else []


def _as_shown(one: dict) -> dict:
    """Sources only where the set would have deleted them: the user is told about each that stays."""
    target = one.get("target_path") or ""
    goes = target and not one.get("keep_source")
    return {"handler": one.get("handler") or "", "target_path": target, "marker": one.get("marker") or "",
            "source_paths": list(one.get("source_paths") or []) if goes else []}


def _utc_now() -> datetime:
    """A function of its own so that tests can set the time."""
    return datetime.now(timezone.utc)
