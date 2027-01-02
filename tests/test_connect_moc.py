#!/usr/bin/env python3
# version: 0.1.0
"""tests/test_connect_moc.py — one MOC for one note: may it be the parent, who is listed, where the entry goes (spec 053 T2.2)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tomo" / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from lib import connect_moc as cm  # noqa: E402
from lib import connect_related, hashi_link, set_check  # noqa: E402
from lib.kado_client import (  # noqa: E402
    _ENDPOINT_NOT_FOUND, KadoAuthError, KadoConnectionError, KadoNotFoundError, KadoRateLimitError, KadoToolError,
)
from lib.link_members import NodeEligibility  # noqa: E402
from kado_conflict_payloads import conflict_error  # noqa: E402
from note_fake_vault import NoteFakeVault  # noqa: E402

NOTE = "Recipes/Okonomiyaki.md"
MOC = "Maps/Cooking (MOC).md"
NAME = "Cooking (MOC)"
EDITABLE = ("blocks", "connect", "anchor")
TEXT = """---
title: Cooking
---
> [!connect] Your way around
> up:: [[Home]]

# Cooking

## Japan
- [[Ramen]]
  - with broth
- [[Dashi]]

Some words.

## Italy
- [[Pizza]]

### Pasta
1. [[Lasagne]]

> [!compass] Look here
"""


class Vault(NoteFakeVault):
    """Kado's graph: ``links`` holds the resolved paths per note."""

    def __init__(self, files, links=None):
        super().__init__(files)
        self.links = links or {}

    def graph(self, operation, path, limit=None):
        self._call("graph", path)
        assert operation == "outgoing" and limit is None
        return [{"path": target, "relation": "outgoing"} for target in self.links.get(path, ())]


def known(*others, note=NOTE, count=1, named=(), **inventory) -> cm.Known:
    """``others``: further MOC paths of the list. ``inventory``: none, or ``up`` and ``excluded`` per path."""
    paths = (MOC, *others)
    entries = {path: {"up_target": inventory.get("up", {}).get(path), "excluded": path in inventory.get("excluded", ())}
               for path in (*paths, *inventory.get("up", {}), *inventory.get("excluded", ()))}
    return cm.Known(note=note, count=count, named=named, inventory=entries,
                    mocs=[{"name": path.rsplit("/", 1)[-1].removesuffix(".md"), "path": path} for path in paths])


def look(text=TEXT, *outgoing, of=None, **asked):
    return cm.look(Vault({MOC: text}, {MOC: outgoing}), of or known(), **(asked or {"name": NAME}))


def moc(text=TEXT, *outgoing, of=None) -> cm.Moc:
    found, problem = look(text, *outgoing, of=of)
    assert problem is None
    return found


def entry(pick, text=TEXT, *outgoing, of=None, ids=None) -> cm.Entry:
    return cm.entry(moc(text, *outgoing, of=of), of or known(), pick, editable=EDITABLE,
                    next_id=(ids or iter(["I01"])).__next__)


# ── Which MOC ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("name", [NAME, "cooking (moc)"])
def test_moc_is_found_by_its_name_in_any_case(name):
    found, problem = look(name=name)
    assert (found.path, found.name, problem) == (MOC, NAME, None)


@pytest.mark.parametrize("name", ["Cooking", "Cooking (MOC) 2", ""])
def test_name_that_is_only_similar_is_unknown(name):
    assert look(name=name) == (None, "moc-unknown")


def test_moc_named_by_path_need_not_be_in_the_list():
    vault = Vault({"Else/Soup.md": "## A\n"})
    found, problem = cm.look(vault, known(), path="Else/Soup.md")
    assert (found.path, found.name, problem) == ("Else/Soup.md", "Soup", None)


def test_path_of_a_listed_moc_gives_its_name_and_spelling():
    assert look(path="maps/COOKING (MOC).md")[0].path == MOC
    assert look(path="maps/COOKING (MOC).md")[0].name == NAME


def test_unlisted_moc_with_the_name_of_a_listed_one_is_named_by_its_path():
    path = "Else/Cooking (MOC).md"
    assert cm.look(Vault({path: ""}), known(), path=path)[0].name == path


def test_moc_the_user_named_by_path_is_found_by_name_afterwards():
    found, problem = cm.look(Vault({"Else/Soup.md": ""}), known(named=["Else/Soup.md"]), name="Soup")
    assert (found.path, problem) == ("Else/Soup.md", None)


def test_every_name_look_gives_finds_the_same_moc_again():
    paths = [MOC, "Else/Cooking (MOC).md", "Else/Soup.md", "More/Soup.md", "More/Old.md"]
    of = known(named=paths[1:], excluded=["Maps/Old.md"])
    vault = Vault(dict.fromkeys(paths, ""))
    names = {path: cm.look(vault, of, path=path)[0].name for path in paths}
    assert names == {MOC: NAME, paths[1]: paths[1], "Else/Soup.md": "Soup", "More/Soup.md": "More/Soup.md", "More/Old.md": "Old"}
    assert {path: cm.look(vault, of, name=name)[0].path for path, name in names.items()} == {path: path for path in paths}


@pytest.mark.parametrize("asked", [{}, {"name": NAME, "path": MOC}])
def test_name_or_path_but_not_both(asked):
    with pytest.raises(ValueError):
        cm.look(Vault({}), known(), **asked)


@pytest.mark.parametrize("asked", [{"name": "Okonomiyaki"}, {"path": NOTE}, {"path": "recipes/okonomiyaki.md"}])
def test_note_itself_is_refused_without_a_read(asked):
    vault = Vault({NOTE: ""})
    assert cm.look(vault, known(), **asked) == (None, "moc-is-note")
    assert vault.events == []


@pytest.mark.parametrize("asked", [{"name": "Old"}, {"name": "Maps/Old.md"}, {"path": "Maps/Old.md"}])
def test_excluded_moc_is_refused_without_a_read(asked):
    vault = Vault({"Maps/Old.md": ""})
    assert cm.look(vault, known(excluded=["Maps/Old.md"]), **asked) == (None, "moc-excluded")
    assert vault.events == []


@pytest.mark.parametrize("text", [
    "---\ntags:\n  - MiYo/Tomo/exclude/moc\n---\n", "---\ntags: [a, \"#miyo/tomo/exclude/moc\"]\n---\n",
    "Text #MiYo/Tomo/exclude/moc\n"])
def test_exclude_tag_in_the_text_counts_before_the_inventory_knows_it(text):
    assert look(text) == (None, "moc-excluded")


def test_other_exclude_tag_does_not_refuse_the_moc():
    assert look("---\ntags: [MiYo/Tomo/exclude/moc-page, MiYo/Tomo/exclude/note]\n---\n")[1] is None


@pytest.mark.parametrize("error", [KadoNotFoundError("NOT_FOUND"), KadoToolError("x", code="FORBIDDEN")])
def test_moc_kado_does_not_show_is_unreadable(error):
    vault = Vault({MOC: TEXT})
    vault.fail["read_note", MOC] = error
    assert cm.look(vault, known(), name=NAME) == (None, "moc-unreadable")


@pytest.mark.parametrize("method", ["read_note", "graph"])
@pytest.mark.parametrize("error", [
    KadoConnectionError("x"), KadoAuthError("x"), KadoRateLimitError("x", 429), KadoNotFoundError(_ENDPOINT_NOT_FOUND),
    conflict_error("editor-unsaved")])
def test_kado_that_does_not_answer_is_raised(method, error):
    vault = Vault({MOC: TEXT})
    vault.fail[method, MOC] = error
    with pytest.raises(type(error)):
        cm.look(vault, known(), name=NAME)


# ── `Maße` and `Masse` are two notes ─────────────────────────────────────────

TWO = ("Maße", "Masse")
ORDERS = pytest.mark.parametrize("one, other", [TWO, TWO[::-1]])
FIRST = pytest.mark.parametrize("first", [0, 1])


def two(first, *, note=NOTE, listed=TWO, named=(), up=None, excluded=()) -> cm.Known:
    """Both notes as MOCs; ``first`` tells which one stands first."""
    def ordered(names):
        return list(names)[::-1] if first else list(names)
    return cm.Known(note=note, count=1, named=[f"Maps/{name}.md" for name in ordered(named)],
                    mocs=[{"name": name, "path": f"Maps/{name}.md"} for name in ordered(listed)],
                    inventory={f"Maps/{name}.md": {"up_target": (up or {}).get(name), "excluded": name in excluded}
                               for name in ordered(TWO)})


def both() -> Vault:
    return Vault({f"Maps/{name}.md": "" for name in TWO})


@ORDERS
@FIRST
@pytest.mark.parametrize("held", ["listed", "named"])
def test_similar_moc_is_not_taken_for_the_one_asked_for(one, other, first, held):
    of = two(first) if held == "listed" else two(first, listed=(), named=TWO)
    for asked in ({"name": one}, {"path": f"Maps/{one}.md"}, {"name": one.lower()}):
        found = cm.look(both(), of, **asked)[0]
        assert (found.path, found.name) == (f"Maps/{one}.md", one)


@ORDERS
@FIRST
def test_similar_listed_moc_does_not_take_the_name(one, other, first):
    found = cm.look(both(), two(first, listed=[other], named=[one]), path=f"Maps/{one}.md")[0]
    assert (found.path, found.name) == (f"Maps/{one}.md", one)


@ORDERS
def test_similar_moc_named_before_does_not_hide_a_namesake(one, other):
    of = cm.Known(note=NOTE, count=1, mocs=[], inventory={},
                  named=[f"Maps/{other}.md", f"Else/{one}.md", f"Maps/{one}.md"])
    assert cm.look(both(), of, path=f"Maps/{one}.md")[0].name == f"Maps/{one}.md"


@ORDERS
@FIRST
def test_similar_moc_is_not_the_note_itself(one, other, first):
    of = two(first, note=f"Maps/{other}.md")
    assert cm.look(both(), of, name=one)[1] is None
    assert cm.look(both(), of, name=other)[1] == "moc-is-note"


@ORDERS
@FIRST
def test_similar_moc_is_not_excluded_with_the_other(one, other, first):
    of = two(first, listed=[one], excluded=[other])
    assert cm.look(both(), of, path=f"Maps/{one}.md")[1] is None
    assert cm.look(both(), of, path=f"Maps/{other}.md")[1] == "moc-excluded"


@ORDERS
@FIRST
def test_chain_of_parents_keeps_similar_mocs_apart(one, other, first):
    for parent, problem in ((one, "moc-below-note"), (other, None)):
        text = f"up:: [[{parent}]]\n"
        assert look(text, of=two(first, up={one: "Okonomiyaki", other: "Home"}), path=MOC)[1] == problem
        assert look(text, of=two(first, note=f"Maps/{one}.md"), path=MOC)[1] == problem


@ORDERS
def test_link_to_a_similar_note_does_not_list_this_one(one, other):
    of = known(note=f"Maps/{one}.md")
    assert moc("", f"Maps/{other}.md", of=of).listed is False
    assert moc(f"- [[{other}]]\n", of=of).listed is False
    assert moc(f"- [[{one}]]\n", f"Maps/{other}.md", of=of).listed is True
    whole = known(note=f"Maps/{one}.md", count=2)
    assert moc(f"- [[Maps/{other}]]\n", of=whole).listed is False


@ORDERS
def test_similar_mocs_have_two_bases(one, other):
    found = [cm.look(both(), two(0), name=name)[0] for name in (one, other)]
    assert len({cm.entry(m, two(0), {"auto": True}, editable=EDITABLE, next_id=lambda: "I01").basis for m in found}) == 2


def test_both_unicode_forms_are_one_moc():
    path = "Maps/Ku\u0308che.md"
    of = cm.Known(note=NOTE, count=1, mocs=[{"name": "Ku\u0308che", "path": path}], inventory={})
    vault = Vault({path: ""})
    assert cm.look(vault, of, path="Maps/K\u00fcche.md")[0].path == cm.look(vault, of, name="k\u00fcche")[0].path == path


# ── Below the note ───────────────────────────────────────────────────────────


@pytest.mark.parametrize("text", [
    "up:: [[Okonomiyaki]]\n", "> up:: [[Home]], [[Recipes/Okonomiyaki|O]]\n", "up:: [[Home]]\n\nup:: [[okonomiyaki]]\n",
    "---\nup:\n  - \"[[Home]]\"\n  - [[Okonomiyaki]]\n---\nup:: [[Home]]\n", "---\nUp: \"[[Home]], [[Okonomiyaki]]\"\n---\n",
    "---\r\nup: Okonomiyaki\r\n---\r\n"])
def test_any_parent_in_the_text_can_be_the_note(text):
    assert look(text) == (None, "moc-below-note")


def test_moc_below_the_note_over_several_steps():
    up = {"Maps/Asia.md": "Food", "Maps/Food.md": "Okonomiyaki"}
    assert look("up:: [[Asia]]\n", of=known(up=up)) == (None, "moc-below-note")
    assert look("up:: [[Asia]]\n", of=known(up={**up, "Maps/Food.md": "Home"}))[1] is None


def test_note_that_is_a_moc_is_found_by_its_path():
    of = known(note="Maps/Food.md", up={"Maps/Asia.md": "Food", "Maps/Food.md": None})
    assert look("up:: [[Maps/Asia]]\n", of=of) == (None, "moc-below-note")


@pytest.mark.parametrize("date", ["created: 2024-02-30", "due: 2026-13-01"])
def test_impossible_date_in_the_properties_keeps_the_parent(date):
    assert look(f"---\n{date}\nup: \"[[Okonomiyaki]]\"\n---\n") == (None, "moc-below-note")


def test_chain_goes_through_an_excluded_moc():
    of = known(up={"Maps/Asia.md": "Okonomiyaki"}, excluded=["Maps/Asia.md"])
    assert look("up:: [[Asia]]\n", of=of) == (None, "moc-below-note")


def test_circle_above_the_moc_ends():
    of = known(up={"Maps/A.md": "B", "Maps/B.md": "A"})
    assert look("up:: [[A]]\n", of=of)[1] is None


def test_one_of_several_mocs_with_the_parent_name_is_enough():
    of = known(up={"X/Asia.md": "Home", "Y/Asia.md": "Okonomiyaki", "Z/Asia.md": None})
    assert look("up:: [[Asia]]\n", of=of) == (None, "moc-below-note")
    assert look("up:: [[X/Asia]]\n", of=of)[1] is None


def test_parent_name_of_a_moc_is_not_a_plain_note_of_that_name():
    of = known(note="Recipes/Food.md", up={"Maps/Food.md": None})
    assert look("up:: [[Food]]\n", of=of)[1] is None


def test_text_wins_over_an_older_parent_in_the_inventory():
    assert look("up:: [[Home]]\n", of=known(up={MOC: "Okonomiyaki"}))[1] is None


def test_other_parent_marker():
    of = cm.Known(**{**vars(known()), "parent_marker": "parent::"})
    assert look("parent:: [[Okonomiyaki]]\n", of=of) == (None, "moc-below-note")
    assert look("up:: [[Okonomiyaki]]\n", of=of)[1] is None


@pytest.mark.parametrize("text, problem", [
    ("update the sauce in [[Okonomiyaki]]\n- upcoming: [[Okonomiyaki]]\n", None),
    ("up:: [[Okonomiyaki]]\n", "moc-below-note"), ("---\nup: \"[[Okonomiyaki]]\"\n---\n", "moc-below-note")])
def test_marker_without_a_colon(text, problem):
    of = cm.Known(**{**vars(known()), "parent_marker": "up"})
    assert look(text, of=of)[1] == problem


# ── Already listed ───────────────────────────────────────────────────────────


@pytest.mark.parametrize("link", ["[[Okonomiyaki|pancake]]", "[[Recipes/Okonomiyaki]]", "[[okonomiyaki]]", "[p](x.md)"])
def test_graph_tells_that_the_note_is_listed(link):
    assert moc(f"- {link}\n", "recipes/Okonomiyaki.md").listed is True


@pytest.mark.parametrize("text", [
    "- [[Okonomiyaki|pancake]]\n", "see [[recipes/okonomiyaki.md#Dough]]\n", "> [!blocks]\n> - [[Okonomiyaki]]\n",
    "| [[Okonomiyaki\\|o]] |\n", "---\nrelated: \"[[Okonomiyaki]]\"\n---\n",
    "- a\n    - [[Okonomiyaki]]\n", "- a\n\n    - [[Okonomiyaki]]\n", "---\nrelated:\n\n    - \"[[Okonomiyaki]]\"\n---\n"])
def test_link_the_graph_does_not_know_yet_counts(text):
    assert moc(text, "Recipes/Ramen.md").listed is True


@pytest.mark.parametrize("text", [
    "- [[Okonomiyaki sauce]]\n", "- [[Else/Okonomiyaki]]\n", "```\n[[Okonomiyaki]]\n```\n", "%%\n[[Okonomiyaki]]\n%%\n",
    "Text\n\n    [[Okonomiyaki]]\n",
    "Okonomiyaki\n"])
def test_other_text_lists_nothing(text):
    assert moc(text).listed is False


def test_link_the_graph_gives_to_a_namesake_is_not_this_note():
    assert moc("- [[Okonomiyaki]]\n", "Archive/Okonomiyaki.md").listed is False
    assert moc("- [[Archive/Okonomiyaki]]\n- [[Recipes/Okonomiyaki]]\n", "Archive/Okonomiyaki.md").listed is True


@pytest.mark.parametrize("count", [2, None])
def test_with_a_namesake_only_the_whole_path_counts(count):
    assert moc("- [[Okonomiyaki]]\n", of=known(count=count)).listed is False
    assert moc("- [[Recipes/Okonomiyaki]]\n", of=known(count=count)).listed is True
    deep = known(note="Food/Recipes/Okonomiyaki.md", count=count)
    assert moc("- [[Recipes/Okonomiyaki]]\n", of=deep).listed is False


def test_whole_path_in_a_table_counts_with_a_namesake():
    assert moc("| [[Recipes/Okonomiyaki\\|o]] |\n", of=known(count=2)).listed is True


@pytest.mark.parametrize("error", [KadoNotFoundError("NOT_FOUND"), KadoToolError("x", code="INTERNAL_ERROR")])
def test_no_answer_from_the_graph_blocks_the_entry(error):
    vault = Vault({MOC: "## Japan\n- [[Okonomiyaki]]\n"})
    vault.fail["graph", MOC] = error
    found, problem = cm.look(vault, known(), name=NAME)
    assert (problem, found.listed, found.outgoing) == (None, None, None)
    got = cm.entry(found, known(), {"heading": "Japan"}, editable=EDITABLE, next_id=iter(()).__next__)
    assert (got.action, got.cause) == (None, "listing-unknown")


def test_moc_without_links_is_not_a_graph_without_an_answer():
    assert (moc("text\n").outgoing, moc("text\n").listed) == ((), False)


def test_listed_note_gets_no_entry():
    got = entry({"heading": "Japan"}, TEXT, NOTE)
    assert (got.action, got.cause, got.section) == (None, "already-listed", "")


# ── Sections ─────────────────────────────────────────────────────────────────


def test_sections_with_the_items_above_the_place_of_a_new_entry():
    assert [(s.text, s.entries) for s in moc().sections] == [("Cooking", 0), ("Japan", 3), ("Italy", 1), ("Pasta", 1)]


def test_repeated_heading_stands_once_with_the_first_ones_entries():
    text = "## Japan\n- a\n- b\n## Italy\n## japan ##\n- c\n"
    assert [(s.text, s.entries) for s in moc(text).sections] == [("Japan", 2), ("Italy", 0)]


def test_items_in_callouts_code_and_comments_are_no_entries():
    text = "## Japan\n- a\n```\n- b\n```\n%%\n- c\n%%\n- d\n\n> [!blocks]\n> - e\n"
    assert [(s.text, s.entries) for s in moc(text).sections] == [("Japan", 2)]


def test_hidden_and_empty_headings_are_not_offered():
    assert [s.text for s in moc("%%\n## Draft\n%%\n## %%todo%%\n## \n## Japan\n").sections] == ["Japan"]


def test_section_hashi_cannot_write_into_is_not_offered():
    text = "## Japan\n- a %%\n- b\n%%\n\n## Italy\n- c\n"
    offered = [s.text for s in moc(text).sections]
    kinds = {h: hashi_link.apply(text, {"line_to_add": "- x", "new_section": h}).kind for h in ("Japan", "Italy")}
    assert kinds == {"Japan": "failed", "Italy": "applied"} and offered == ["Italy"]
    assert entry({"heading": "Japan"}, text).cause == "no-place"


def test_byte_order_mark_does_not_hide_the_properties():
    text = "\ufeff---\ntitle: a\n---\n## Japan\n"
    assert moc(text).text == text[1:]


def test_moc_gives_what_the_candidates_need():
    found = moc("## Japan\n- [[Ramen]]\n", "Recipes/Ramen.md")
    section = connect_related.Section(found.path, found.text, found.sections[0].text, found.outgoing)
    left = connect_related.LeaveOut(NOTE, (), (), "Inbox/", NodeEligibility({}, {}, {}))
    candidates = connect_related.find(Vault({"Recipes/Ramen.md": "soup"}), left, section=section)
    assert [candidate.path for candidate in candidates] == ["Recipes/Ramen.md"]
    assert found.outgoing == ("Recipes/Ramen.md",)


def test_no_note_text_in_the_repr():
    assert "broth" not in repr(moc()) and "Dashi" not in repr(entry({"heading": "Japan"}))


# ── The entry ────────────────────────────────────────────────────────────────


def applied(text, got):
    """``(lines, index of the entry)`` of the MOC after Hashi applied the action."""
    done = hashi_link.apply(text, got.action)
    assert done.kind == "applied"
    lines = done.text.replace("\r\n", "\n").split("\n")
    return lines, lines.index(got.action["line_to_add"])


def test_existing_section():
    got = entry({"heading": "Japan"})
    assert (got.section, got.is_new, got.above, got.below) == ("Japan", False, "- [[Dashi]]", "Some words.")
    assert got.line == "- [[Okonomiyaki]]"
    lines, at = applied(TEXT, got)
    assert (lines[at - 1], lines[at + 1:at + 3]) == ("- [[Dashi]]", ["", "Some words."])


def test_repeated_heading_takes_the_first():
    text = "## Italy\n- a\n\n## Japan\n- b\n\n## Japan\n- c\n"
    got = entry({"heading": "Japan"}, text)
    assert (got.section, got.above, got.below) == ("Japan", "- b", "## Japan")
    lines, at = applied(text, got)
    assert lines[at - 1] == "- b"


def test_existing_section_keeps_an_anchor_for_the_case_that_the_heading_is_gone():
    got = entry({"heading": "Japan"})
    assert got.action["anchor"]["value"]
    done = hashi_link.apply(TEXT.replace("## Japan", "## Nippon"), got.action)
    assert "## Japan\n\n- [[Okonomiyaki]]\n" in done.text


def test_new_section_is_marked_and_placed():
    got = entry({"new_section": "## Korea"})
    assert (got.section, got.is_new, got.cause) == ("Korea", True, None)
    lines, at = applied(TEXT, got)
    assert lines[at - 2:at + 2] == ["## Korea", "", "- [[Okonomiyaki]]", ""]
    assert (got.above, got.below) == ("1. [[Lasagne]]", "> [!compass] Look here")
    assert lines[at - 3] in ("", got.above) and lines[at + 2] == got.below


def test_new_section_that_exists_is_shown_as_the_section_it_is():
    got = entry({"new_section": "japan"})
    assert (got.section, got.is_new, got.above) == ("Japan", False, "- [[Dashi]]")


def test_auto_goes_below_the_callout_with_the_list():
    text = "# Cooking\n\n## Food\n> [!blocks] Key Concepts\n> - [[Ramen]]\n\n## Related\n"
    got = entry({"auto": True}, text)
    assert (got.section, got.is_new, got.above, got.below) == ("Food", False, "> - [[Ramen]]", "## Related")
    assert "new_section" not in got.action
    lines, at = applied(text, got)
    assert lines[at - 1] == "> - [[Ramen]]"


def test_auto_above_every_heading_has_no_section():
    assert entry({"auto": True}, "> [!blocks] List\n> - a\n\n## Japan\n").section == ""


def test_hidden_heading_is_not_the_section():
    text = "## Japan\n%%\n## Draft\n%%\n> [!blocks] List\n> - a\n"
    assert entry({"auto": True}, text).section == "Japan"


def test_windows_line_ends():
    got = entry({"heading": "Japan"}, TEXT.replace("\n", "\r\n"))
    assert (got.above, got.below) == ("- [[Dashi]]", "Some words.")


def test_heading_that_is_not_there_is_a_cause():
    got = entry({"heading": "Nippon"})
    assert (got.action, got.cause) == (None, "heading-unknown")


@pytest.mark.parametrize("pick", [
    {}, {"moc": NAME}, {"heading": ""}, {"new_section": "# "}, {"auto": False}, {"heading": None},
    {"heading": "Japan", "auto": True}])
def test_pick_that_names_no_single_place_is_a_cause(pick):
    assert entry(pick).cause == "place-not-named"


def test_moc_without_a_certain_place():
    text = "```\n- a\n"
    got = entry({"new_section": "Korea"}, text)
    assert (got.action, got.cause) == (None, "no-place")


def test_line_that_stands_there_already_is_no_change():
    text = "## Japan\n- [[Okonomiyaki]]\n"
    got = entry({"heading": "Japan"}, text, "Archive/Okonomiyaki.md")
    assert (got.action, got.cause) == (None, "no-change")


def test_link_names_the_right_one_of_several_notes():
    assert entry({"heading": "Japan"}, of=known(count=2)).line == "- [[Recipes/Okonomiyaki|Okonomiyaki]]"


def test_name_that_reads_as_another_link_is_a_cause():
    of = known(note="Recipes/C# notes.md")
    assert entry({"heading": "Japan"}, of=of).cause == "name-not-linkable"


def test_action_is_a_whole_link_to_moc_that_depends_on_nothing():
    got = entry({"heading": "Japan"})
    assert got.action == {
        "id": "I01", "action": "link_to_moc", "target_moc": NAME, "target_moc_path": MOC,
        "anchor": got.action["anchor"], "placement": got.action["placement"], "line_to_add": "- [[Okonomiyaki]]",
        "source_note_title": "Okonomiyaki", "new_section": "Japan"}
    assert set_check.REQUIRED_FIELDS_BY_KIND["link_to_moc"] <= set(got.action)


def test_id_is_taken_only_for_an_action():
    ids = iter(["I01"])
    entry({"heading": "Nippon"}, ids=ids)
    assert next(ids) == "I01"


def test_lost_place_overwrites_nothing():
    got = entry({"heading": "Japan"})
    other = "Everything is new.\n"
    done = hashi_link.apply(other, got.action)
    assert (done.kind, done.text) == ("failed", other)


# ── The basis ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("pick", [{"heading": "Japan"}, {"new_section": "Korea"}, {"auto": True}])
def test_edits_elsewhere_leave_the_basis_equal(pick):
    text = TEXT.replace("> [!compass] Look here\n", "")
    later = text.replace("- [[Dashi]]", "- [[Dashi]]\n- [[Udon]]").replace("## Italy", "## Europe") + "- [[Ravioli]]\n"
    one, two = entry(pick, text), entry(pick, later, "Recipes/Udon.md")
    assert one.basis == two.basis


def test_anchor_may_change_while_the_basis_stays():
    text = TEXT.replace("> [!compass] Look here\n", "")
    one, two = entry({"heading": "Japan"}, text), entry({"heading": "Japan"}, text + "- [[Ravioli]]\n")
    assert one.action["anchor"] != two.action["anchor"]
    assert one.basis == two.basis


@pytest.mark.parametrize("pick, text, outgoing", [
    ({"heading": "Japan"}, TEXT.replace("## Japan", "## Nippon"), ()),
    ({"new_section": "Korea"}, TEXT + "\n## Korea\n", ()),
    ({"heading": "Japan"}, TEXT, (NOTE,)),
    ({"auto": True}, TEXT, (NOTE,)),
    ({"new_section": "Korea"}, "```\n- a\n", ())])
def test_change_at_the_place_changes_the_basis(pick, text, outgoing):
    assert entry(pick).basis != entry(pick, text, *outgoing).basis


def test_other_pick_or_moc_has_another_basis():
    picks = [{"heading": "Japan"}, {"heading": "Italy"}, {"new_section": "Korea"}, {"auto": True}]
    assert len({entry(pick).basis for pick in picks}) == 4
    other = cm.look(Vault({"Maps/Food.md": TEXT}), known("Maps/Food.md"), name="Food")[0]
    got = cm.entry(other, known(), picks[0], editable=EDITABLE, next_id=lambda: "I01")
    assert got.basis != entry(picks[0]).basis
