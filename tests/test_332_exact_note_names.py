# test_332_exact_note_names.py — a lookup by name never answers with another note.
# version: 0.1.0
"""#332, #328: Kado's name search matches substrings, and three lookups took the first hit.

Every case lists the wrong note first, so taking ``hits[0]`` fails it.
"""
from __future__ import annotations

import sys
import unicodedata
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tomo" / "scripts"))

from lib.kado_client import KadoClient  # noqa: E402
from lib.render_io import read_template  # noqa: E402
from lib.render_resolve import (  # noqa: E402
    MOC_ABSENT,
    MOC_PROBE_FAILED,
    UNRESOLVED_MOC_FIELD,
    filter_unresolvable_moc_links,
    resolve_target_moc_paths,
)
from lib.vault_paths import note_named  # noqa: E402

WRONG = "Maps/Mental Health (MOC).md"
NFD = unicodedata.normalize("NFD", "Café (MOC)")

# name asked for, paths in hit order, the one right answer
CASES = {
    "only a longer name": ("Health (MOC)", [WRONG], None),
    "longer name first": ("Health (MOC)", [WRONG, "Maps/Health (MOC).md"], "Maps/Health (MOC).md"),
    "other case": ("health (moc)", [WRONG, "Maps/Health (MOC).md"], "Maps/Health (MOC).md"),
    "exact before other case": ("walk", ["A/Night walk.md", "A/Walk.md", "B/walk.md"], "B/walk.md"),
    "decomposed letters": ("Café (MOC)", ["Maps/Old Café (MOC).md", f"Maps/{NFD}.md"], f"Maps/{NFD}.md"),
    "ss is not ß": ("Strasse", ["A/Straße.md"], None),
    "folder holds the name": ("Health (MOC)", ["Health (MOC)/Index.md"], None),
    "an attachment of that name": ("Health (MOC)", ["Files/Health (MOC).png"], None),
    "a name with a dot": ("v1.2", ["A/v1.2.1.md", "A/v1.2.md"], "A/v1.2.md"),
    "no hits": ("Health (MOC)", [], None),
}


class Search:
    """Answers the name search with fixed paths; a note's text is its path."""

    def __init__(self, paths):
        self.hits = [{"path": p} for p in paths]

    def search_by_name(self, _name, limit=500):
        return self.hits

    def read_note(self, path):
        return {"content": path}


def _link(target):
    return {"id": "I01", "action": "link_to_moc", "target_moc": target, "target_moc_path": None}


@pytest.mark.parametrize("case", sorted(CASES))
def test_note_named(case):
    name, paths, want = CASES[case]
    assert note_named(paths, name) == want


@pytest.mark.parametrize("case", sorted(CASES))
def test_moc_link_goes_to_that_moc_or_is_left_out(case):
    name, paths, want = CASES[case]
    action = _link(name)
    assert resolve_target_moc_paths([action], Search(paths)) == (1 if want else 0)
    assert action["target_moc_path"] == want
    kept, left_out = filter_unresolvable_moc_links([action])
    assert (len(kept), len(left_out)) == ((1, 0) if want else (0, 1))
    assert action.get(UNRESOLVED_MOC_FIELD) == (None if want else MOC_ABSENT)


def test_a_hit_without_a_path_is_no_proof_of_absence():
    action = _link("Health (MOC)")
    client = Search([WRONG])
    client.hits.append({})
    resolve_target_moc_paths([action], client)
    assert action["target_moc_path"] is None
    assert action[UNRESOLVED_MOC_FIELD] == MOC_PROBE_FAILED


@pytest.mark.parametrize("case", sorted(set(CASES) - {"an attachment of that name"}))
def test_member_lookup(case, monkeypatch):
    name, paths, want = CASES[case]
    client = KadoClient.__new__(KadoClient)
    monkeypatch.setattr(client, "search_by_name", Search(paths).search_by_name, raising=False)
    assert client.resolve_stem_to_path(name) == want


@pytest.mark.parametrize("name, paths, want", [
    ("plan", ["A/floor plan.md", "A/plan.png"], "A/plan.png"),
    ("plan.png", ["A/floor plan.png", "A/Plan.png"], "A/Plan.png"),
    ("plan", ["A/plan.png", "A/Plan.md"], "A/Plan.md"),
    ("plan", ["A/floor plan.png"], None),
])
def test_member_lookup_names_an_attachment_only_by_its_own_name(monkeypatch, name, paths, want):
    """The caller reports a non-note member as such; a note of that name comes first."""
    client = KadoClient.__new__(KadoClient)
    monkeypatch.setattr(client, "search_by_name", Search(paths).search_by_name, raising=False)
    assert client.resolve_stem_to_path(name) == want


@pytest.mark.parametrize("case", sorted(CASES))
def test_template_by_bare_name(case):
    name, paths, want = CASES[case]
    assert read_template(Search(paths), name) == want
