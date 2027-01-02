#!/usr/bin/env python3
# version: 0.3.0
"""tests/test_connect_related.py — which notes may be proposed as related, each read through Kado (spec 053 T2.3)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tomo" / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from lib import connect_related as cr  # noqa: E402
from lib.connect_place import Link  # noqa: E402
from lib.kado_client import (  # noqa: E402
    _ENDPOINT_NOT_FOUND, KadoAuthError, KadoConnectionError, KadoNotFoundError, KadoRateLimitError, KadoToolError,
)
from lib.link_members import NodeEligibility  # noqa: E402
from kado_conflict_payloads import conflict_error  # noqa: E402
from note_fake_vault import NoteFakeVault  # noqa: E402

NOTE = "Recipes/Okonomiyaki.md"
MOC = "Maps/Cooking (MOC).md"
PREFIXES = [{"name": "topic", "wildcard": True, "known_values": []}]
CONFIG = {"concepts": {"inbox": "Inbox/", "calendar": {"granularities": {"daily": {"path": "Calendar/Days/"}}}}}
ELIGIBILITY = NodeEligibility({}, {"concept_defaults": {"map_note": {"name_suffix": " (MOC)"}}}, CONFIG)


class Vault(NoteFakeVault):
    """Kado's tag search as in search-adapter.ts: exact spelling; listTags gives the count as ``size``."""

    def __init__(self, notes: dict):
        super().__init__({path: f"Text of {path}\n" for path in notes})
        self.tags = notes

    def list_tags(self, limit=500):
        self._call("list_tags", "")
        counts: dict = {}
        for tags in self.tags.values():
            for tag in tags:
                counts["#" + tag] = counts.get("#" + tag, 0) + 1
        return [{"path": tag, "name": tag, "size": count, "tags": [tag]} for tag, count in counts.items()]

    def search_by_tag(self, tag, limit=500):
        self._call("search_by_tag", tag)
        return [{"path": path} for path, tags in self.tags.items() if tag in ["#" + t for t in tags]]

    def calls(self, method: str) -> list:
        return [path for name, path in self.events if name == method]


def leave_out(**changes) -> cr.LeaveOut:
    values = {"note": NOTE, "links": (), "mocs": (), "inbox": "Inbox/", "eligibility": ELIGIBILITY, **changes}
    return cr.LeaveOut(**values)


def section(text: str, *outgoing: str, heading: str = "Japan") -> cr.Section:
    return cr.Section(MOC, text, heading, outgoing)


def found(vault, sec=None, tags=(), **left) -> list:
    return cr.find(vault, leave_out(**left), section=sec, tags=tags, prefixes=PREFIXES)


def paths(*args, **kwargs) -> list:
    return [candidate.path for candidate in found(*args, **kwargs)]


def linked(text: str, *outgoing: str, heading: str = "Japan") -> list:
    """The paths of the section, in a vault that holds all of them."""
    return paths(Vault(dict.fromkeys(outgoing, ())), section(text, *outgoing, heading=heading))


# ── Order, number and excerpt ────────────────────────────────────────────────


def test_section_comes_first_then_the_rarest_tag():
    vault = Vault({
        "A/Common.md": ["topic/food"], "A/More.md": ["topic/food"], "A/Rare.md": ["topic/japan"],
        "A/Ramen.md": ["topic/food"], "A/Dashi.md": [], NOTE: ["topic/food", "topic/japan"]})
    got = found(vault, section("### Japan\n- [[Ramen]]\n- [[Dashi]]\n", "A/Dashi.md", "A/Ramen.md"),
                ["topic/food", "topic/japan"])
    assert [(c.path, c.origin, c.via) for c in got] == [
        ("A/Ramen.md", "section", "Japan"), ("A/Dashi.md", "section", "Japan"),
        ("A/Rare.md", "tag", "topic/japan"),
        ("A/Common.md", "tag", "topic/food"), ("A/More.md", "tag", "topic/food")]


def test_equally_rare_tags_keep_the_order_of_the_note():
    vault = Vault({"A/One.md": ["topic/a"], "A/Two.md": ["topic/b"]})
    assert paths(vault, tags=["topic/b", "topic/a"]) == ["A/Two.md", "A/One.md"]


def test_excerpt_is_the_first_1500_characters_as_they_stand():
    vault = Vault({"A/Long.md": ["topic/a"], "A/Short.md": ["topic/a"]})
    vault.files["A/Long.md"] = "---\r\na: 1\r\n---\r\n" + "ü" * 2000
    got = found(vault, tags=["topic/a"])
    assert got[0].excerpt == vault.files["A/Long.md"][:1500] and len(got[0].excerpt) == 1500
    assert got[1].excerpt == "Text of A/Short.md\n"


def test_excerpt_is_not_part_of_the_repr():
    assert "Text of" not in repr(found(Vault({"A/X.md": ["topic/a"]}), tags=["topic/a"]))


def test_twelve_from_the_section_are_enough_and_no_tag_is_asked():
    names = [f"A/N{i:02}.md" for i in range(15)]
    vault = Vault({**dict.fromkeys(names, ()), "A/Tagged.md": ["topic/a"]})
    text = "### Japan\n" + "".join(f"- [[N{i:02}]]\n" for i in range(15))
    assert paths(vault, section(text, *names), ["topic/a"]) == names[:12]
    assert vault.events == [("read_note", name) for name in names[:12]]


def test_search_stops_at_the_tag_that_fills_the_list():
    vault = Vault({**{f"A/R{i:02}.md": ["topic/rare"] for i in range(12)},
                   **{f"A/C{i:02}.md": ["topic/common"] for i in range(20)}})
    assert len(paths(vault, tags=["topic/common", "topic/rare"])) == 12
    assert vault.calls("search_by_tag") == ["#topic/rare"]
    assert vault.call_count == 1 + 1 + 12


def test_a_note_found_twice_is_read_and_offered_once():
    vault = Vault({"A/Ramen.md": ["topic/a", "topic/b"]})
    got = found(vault, section("# Japan\n[[Ramen]] [[ramen|x]]\n", "A/Ramen.md"), ["topic/a", "topic/b"])
    assert [(c.path, c.origin) for c in got] == [("A/Ramen.md", "section")]
    assert vault.calls("read_note") == ["A/Ramen.md"]


# ── Links of the section ─────────────────────────────────────────────────────

# What is expected here of hidden and visible links is what Obsidian 1.15.0's own parser shows.
ITEMS_ABOVE = {"": [], "  ": ["- a"], "    ": ["- a"], "\t": ["- a"], "\t\t": ["- a", "\t- b"]}


def test_only_links_of_the_section_with_its_sub_sections():
    text = ("## Italy\n- [[Pasta]]\n## Japan\n- [[Ramen]]\n### Soups\n- [[Miso]]\n## France\n- [[Tarte]]\n")
    every = ("A/Pasta.md", "A/Ramen.md", "A/Miso.md", "A/Tarte.md")
    assert linked(text, *every) == ["A/Ramen.md", "A/Miso.md"]


@pytest.mark.parametrize("text, seen", [
    ("- ```\n\tx\n\t```\n- [[Miso]]\n## France\n- [[Tarte]]", ["A/Miso.md"]),
    ("- [[Ramen]]\n%%\n## Old\n- [[Pasta]]\n%%\n- [[Miso]]\n# France\n- [[Tarte]]", ["A/Ramen.md", "A/Miso.md"]),
])
def test_the_section_ends_at_the_next_heading_that_can_be_seen(text, seen):
    assert linked(f"## Japan\n{text}\n", "A/Pasta.md", "A/Ramen.md", "A/Miso.md", "A/Tarte.md") == seen


@pytest.mark.parametrize("begin, end", [("```", "```"), ("~~~", "~~~"), ("<!--", "-->"), ("%%", "%%")])
@pytest.mark.parametrize("first, rest", [
    ("", ""), ("- ", "  "), ("- ", "\t"), ("* ", "    "), ("+ ", "  "), ("1. ", "   "), ("1) ", "    "),
    ("- [ ] ", "  "), ("- [x] ", "\t"), ("> ", "> "), ("> [!note] T\n> ", "> "), ("- > ", "  > "), ("> - ", ">   ")])
@pytest.mark.parametrize("indent", ITEMS_ABOVE)
def test_a_block_hides_its_own_link_and_none_below(indent, first, rest, begin, end):
    block = [*(first + begin).split("\n"), rest + "[[Ramen]]", rest + end, rest + "[[Soba]]"]
    text = "\n".join(["## Japan", *ITEMS_ABOVE[indent], *(indent + line for line in block), "- [[Miso]]"])
    assert linked(text, "A/Ramen.md", "A/Soba.md", "A/Miso.md") == ["A/Soba.md", "A/Miso.md"]


@pytest.mark.parametrize("text", [
    "- ```\n  [[Ramen]]\n- [[Miso]]",
    "- [ ] ```\n      [[Ramen]]\n      ```\n- [[Miso]]",
    "- %% [[Ramen]]\n- [[Miso]]",
    "- %%\n\n  [[Ramen]]\n\n- [[Miso]]",
    "- - ```\n    [[Ramen]]\n  - [[Miso]]",
    "- > ```\n  > [[Ramen]]\n- [[Miso]]",
    "> ```\n> [[Ramen]]\n\n[[Miso]]",
    "> %%\n> [[Ramen]]\n\n[[Miso]]",
])
def test_a_block_that_stays_open_ends_with_its_item_or_quote(text):
    assert linked(f"## Japan\n{text}\n", "A/Ramen.md", "A/Miso.md") == ["A/Miso.md"]


@pytest.mark.parametrize("text", [
    "12. ```\n\t[[Ramen]]\n\t```\n13. [[Miso]]",
    "1.\t```\n\t[[Ramen]]\n\t```\n\t[[Miso]]",
    "1. a\n  1. b\n    1. ```\n       [[Ramen]]\n       ```\n    2. [[Miso]]",
    "1. a\n  1. b\n    1. %%\n      [[Ramen]]\n      %%\n    2. [[Miso]]",
    "- ```\n\t  [[Ramen]]\n\t  ```\n\t  [[Miso]]",
    "- ````\n  ```\n  [[Ramen]]\n  ````\n- [[Miso]]",
    "-   ```\n    [[Ramen]]\n\n  [[Miso]]",
    "-\t```\n\t[[Ramen]]\n\n  [[Miso]]",
    "- ```\n\t- [[Ramen]]\n\t```\n\t[[Miso]]",
])
def test_blocks_in_lists_with_other_indents(text):
    assert linked(f"## Japan\n{text}\n", "A/Ramen.md", "A/Miso.md") == ["A/Miso.md"]


@pytest.mark.parametrize("text", [
    "%%\n[[Ramen]]\n%% [[Miso]]",
    "%%\n[[Ramen]]\n%% a\n    [[Miso]]",
    "- %%\n  x\n  [[Ramen]] %% [[Miso]]",
    "%% [[Ramen]] %% [[Miso]]",
])
def test_text_behind_the_end_of_a_comment_counts(text):
    assert linked(f"## Japan\n{text}\n", "A/Ramen.md", "A/Miso.md") == ["A/Miso.md"]


@pytest.mark.parametrize("text", [
    "100 %% sure\n\n[[Miso]]",
    "100 %% [[Miso]]",
    "- a %% b\n- [[Miso]]",
    "text %% starts\n[[Miso]]\nends %%",
    "%% 50% [[Miso]]\n",
    "%% 50%\n[[Miso]]\n",
    "Ka`aba [[Miso]]",
    "```x``` [[Miso]]",
    "```x``` text\n[[Miso]]",
    "<b>[[Miso]]</b>",
    "text\n<br>\n[[Miso]]",
])
def test_marks_that_obsidian_shows_as_text_hide_nothing(text):
    assert linked(f"## Japan\n{text}\n", "A/Miso.md") == ["A/Miso.md"]


@pytest.mark.parametrize("code", [
    "\n    [[Ramen]]",
    "\n\t[[Ramen]]\n\t- [[Ramen]]",
    "text\n\n    - [[Ramen]]",
    "text\n  \n    [[Ramen]]",
    "text\n>     [[Ramen]]",
    "### Soups\n    [[Ramen]]",
    "- a\n### Soups\n    [[Ramen]]",
    "```\nx\n```\n    [[Ramen]]",
    "- a\n\ntext\n\n    [[Ramen]]",
    ">     [[Ramen]]",
    ">\t[[Ramen]]",
    "- >     [[Ramen]]",
    "> text\n>\n>     [[Ramen]]",
    "  > ```\n  > [[Ramen]]\n  > ```",
    "- > ```\n  > [[Ramen]]\n  > ```",
    "- > ```\n  > x\n- > ```\n  > [[Ramen]]\n  > ```",
    "1. a\n   > ```\n   > [[Ramen]]\n   > ```",
    "> > ```\n> > [[Ramen]]\n> > ```",
    "- ```\n  [[Ramen]]\n  ```",
])
@pytest.mark.parametrize("before", ["", "- a list\n"])
def test_code_by_indent_and_in_quotes_and_lists_holds_no_links(code, before):
    text = f"{before}## Japan\n{code}\n\nText\n- [[Miso]]\n"
    assert linked(text, "A/Ramen.md", "A/Miso.md") == ["A/Miso.md"]


@pytest.mark.parametrize("listed", [
    "- a\n    - [[Ramen]]",
    "- a\n\n    - [[Ramen]]",
    "- a\n\t- b\n\t\t- [[Ramen]]",
    "> - a\n>     - [[Ramen]]",
    "text\n    [[Ramen]]",
    "- a\nb\n\n    [[Ramen]]",
    "-\n\n    [[Ramen]]",
    "1. a\n\n       [[Ramen]]",
    "1. a\n  1. b\n    1. c\n\n      [[Ramen]]",
    "  3. a\n\n    **[[Ramen]]**",
    ">    [[Ramen]]",
    "text\n    %%\n    [[Ramen]]\n    %%",
    "- a\n  - b\n- c\n        - ```\n          [[Ramen]]",
    "- > [[Ramen]]",
    "  > [[Ramen]]",
])
def test_indented_list_items_and_quotes_count(listed):
    assert linked(f"## Japan\n{listed}\n", "A/Ramen.md") == ["A/Ramen.md"]


def test_the_line_below_a_code_block_in_a_quote_counts():
    assert linked("## Japan\n> ```\n> x\n> ```\n[[Miso]]\n", "A/Miso.md") == ["A/Miso.md"]


def test_the_line_above_a_code_block_in_a_quote_counts():
    assert linked("## Japan\n[[Miso]]\n> ```\n> x\n> ```\n", "A/Miso.md") == ["A/Miso.md"]


def test_very_deep_quotes_do_not_break_the_reading():
    assert linked("## Japan\n" + "> " * 5000 + "x\n[[Miso]]\n", "A/Miso.md") == ["A/Miso.md"]


def test_inline_code_with_three_marks_in_a_list_opens_no_block():
    assert linked("## Japan\n- ```x``` text\n- [[Miso]]\n", "A/Miso.md") == ["A/Miso.md"]


def test_many_list_marks_in_one_line_are_read_fast():
    assert linked("## Japan\n" + "-  " * 60 + "x\n- [[Miso]]\n", "A/Miso.md") == ["A/Miso.md"]


def test_marks_in_the_properties_open_nothing():
    assert linked("---\nabout: |\n  %%\n---\n## Japan\n- [[Miso]]\n", "A/Miso.md") == ["A/Miso.md"]


def test_rules_in_a_quote_hide_nothing():
    assert linked("## Japan\n> ---\n> [[Ramen]]\n> ---\n", "A/Ramen.md") == ["A/Ramen.md"]


def test_links_in_a_callout_count():
    text = "## Japan\n> [!blocks]- Key Concepts\n> - [[Ramen]]\n> > [[Miso]]\n"
    assert linked(text, "A/Ramen.md", "A/Miso.md") == ["A/Ramen.md", "A/Miso.md"]


@pytest.mark.parametrize("hidden", [
    "```\n[[Ramen]]\n```",
    "`[[Ramen]]`",
    "%% [[Ramen]] %%",
    "%%\n[[Ramen]]\n%%",
    "<!--\n[[Ramen]]\n-->",
    "> ```\n> [[Ramen]]\n> ```",
    "> %%\n> [[Ramen]]\n> %%",
    "````\n```\n[[Ramen]]\n```\n````",
    "```\n[[Ramen]]\n`````",
    "```\n    ```\n[[Ramen]]\n```  ",
    "<!-- [[Ramen]] -->",
    "- step\n    ```\n    [[Ramen]]\n    ```",
    "![[Ramen]]",
])
def test_hidden_text_and_embeds_hold_no_links(hidden):
    assert linked(f"## Japan\n{hidden}\n\n- [[Miso]]\n", "A/Ramen.md", "A/Miso.md") == ["A/Miso.md"]


@pytest.mark.parametrize("link", [
    "Ramen", "ramen", "Ramen.md", "Ramen|noodles", "Ramen#Broth", "Ramen#^b1", "A/Ramen", "Food/A/Ramen|x",
    "food/a/RAMEN.md", "Ramen\\|noodles",
])
def test_every_spelling_of_a_link_finds_its_note(link):
    assert linked(f"## Japan\n| [[{link}]] |\n", "Food/A/Ramen.md", "A/Other.md") == ["Food/A/Ramen.md"]


def test_unicode_form_of_a_name_does_not_matter():
    assert linked("## Japan\n- [[Su\u0308ppchen]]\n", "A/S\u00fcppchen.md") == ["A/S\u00fcppchen.md"]


def test_a_link_the_graph_does_not_know_is_no_candidate():
    vault = Vault({"A/Ramen.md": (), "B/Miso.md": ()})
    assert paths(vault, section("## Japan\n[[Ramen]] [[Old/Miso]]\n", "B/Miso.md")) == []
    assert vault.events == []


def test_namesakes_need_a_path_or_the_note_at_the_top():
    assert linked("## Japan\n- [[Ramen]]\n", "A/Ramen.md", "B/Ramen.md") == []
    assert linked("## Japan\n- [[B/Ramen]]\n", "A/Ramen.md", "B/Ramen.md") == ["B/Ramen.md"]
    assert linked("## Japan\n- [[Ramen]]\n", "A/Ramen.md", "Ramen.md") == ["Ramen.md"]
    assert linked("## Japan\n- [[A/Ramen|x]]\n", "Z/A/Ramen.md", "A/Ramen.md") == ["A/Ramen.md"]


def test_sharp_s_and_double_s_are_two_notes():
    both = ("A/Ma\u00dfe.md", "A/Masse.md")
    assert linked("## Japan\n- [[Ma\u00dfe]]\n", *both) == ["A/Ma\u00dfe.md"]
    assert linked("## Japan\n- [[masse]]\n", *both) == ["A/Masse.md"]
    assert linked("## Japan\n- [[Masse]]\n- [[Ma\u00dfe]]\n", *both) == ["A/Masse.md", "A/Ma\u00dfe.md"]


def test_only_notes_are_candidates():
    assert linked("## Japan\n[[plan.pdf]] [[Board.canvas]] [[Miso]]\n", "A/plan.pdf", "A/Board.canvas", "A/Miso.md") == [
        "A/Miso.md"]


def test_the_first_visible_heading_is_taken_as_hashi_does():
    text = "%%\n## Japan\n- [[Old]]\n%%\n## JAPAN ##\n- [[Ramen]]\n## Japan\n- [[Later]]\n"
    assert linked(text, "A/Old.md", "A/Ramen.md", "A/Later.md") == ["A/Ramen.md"]


def test_a_heading_that_is_not_there_raises_without_its_text():
    with pytest.raises(ValueError) as error:
        linked("## Italy\n- [[Ramen]]\n", "A/Ramen.md", heading="Secret")
    assert "Secret" not in str(error.value)


def test_windows_line_ends_and_odd_separators_keep_the_lines():
    text = "## Italy\r\n- [[Pasta]]\x0b\x85\u2028\r\n## Japan\r\n- [[Ramen]]\r\n"
    assert linked(text, "A/Pasta.md", "A/Ramen.md") == ["A/Ramen.md"]


# ── Tags ─────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("count, offered", [(50, 12), (51, 0)])
def test_a_tag_on_more_than_fifty_notes_is_skipped_without_a_search(count, offered):
    vault = Vault({f"A/N{i:02}.md": ["topic/a"] for i in range(count)})
    assert len(paths(vault, tags=["topic/a"])) == offered
    assert len(vault.calls("search_by_tag")) == (1 if offered else 0)


def test_spellings_are_one_tag_and_all_are_searched():
    vault = Vault({"A/One.md": ["Topic/Küche"], "A/Two.md": ["topic/küche"], "A/Three.md": ["topic/ku\u0308che"]})
    got = found(vault, tags=["#topic/KÜCHE"])
    assert {c.path for c in got} == {"A/One.md", "A/Two.md", "A/Three.md"}
    assert {c.via for c in got} == {"topic/KÜCHE"}


def test_a_note_with_two_spellings_counts_once():
    vault = Vault({f"A/N{i:02}.md": ["topic/a", "Topic/A"] for i in range(26)})
    assert len(paths(vault, tags=["topic/a"])) == 12
    assert vault.calls("search_by_tag") == ["#topic/a", "#Topic/A"]


def test_rarity_counts_notes_and_not_spellings():
    vault = Vault({**{f"A/B{i}.md": ["topic/b"] for i in range(4)},
                   **{f"A/A{i}.md": ["topic/a", "Topic/A"] for i in range(3)}})
    assert [c.via for c in found(vault, tags=["topic/b", "topic/a"])] == ["topic/a"] * 3 + ["topic/b"] * 4
    assert vault.calls("search_by_tag") == ["#topic/a", "#Topic/A", "#topic/b"]


def test_one_spelling_on_too_many_notes_is_enough_to_skip_without_a_search():
    vault = Vault({**{f"A/N{i:02}.md": ["topic/a"] for i in range(51)}, "A/One.md": ["Topic/A"]})
    assert paths(vault, tags=["topic/a"]) == []
    assert vault.calls("search_by_tag") == []


@pytest.mark.parametrize("tag", ["topic/*", "topic/a?"])
def test_a_tag_kado_would_read_as_a_pattern_is_not_searched(tag):
    vault = Vault({"A/One.md": [tag]})
    assert paths(vault, tags=[tag]) == []
    assert vault.events == []


def test_spellings_count_together():
    vault = Vault({**{f"A/L{i:02}.md": ["topic/a"] for i in range(30)}, **{f"A/U{i:02}.md": ["Topic/A"] for i in range(30)}})
    assert paths(vault, tags=["topic/a"]) == []


@pytest.mark.parametrize("tag", ["status/done", "topic", "topic/", "topical/a", "loose"])
def test_only_tags_with_a_proposable_prefix_are_looked_up(tag):
    vault = Vault({"A/One.md": [tag]})
    assert paths(vault, tags=[tag]) == []
    assert vault.events == []


def test_a_nested_tag_is_another_tag():
    vault = Vault({"A/Deep.md": ["topic/a/b"], "A/Same.md": ["topic/a"]})
    assert paths(vault, tags=["topic/a"]) == ["A/Same.md"]


def test_a_tag_kado_does_not_list_is_not_searched():
    vault = Vault({"A/One.md": ["topic/other"]})
    assert paths(vault, tags=["topic/a"]) == []
    assert vault.events == [("list_tags", "")]


# ── Left out ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("path, left", [
    (NOTE, {}),
    ("recipes/okonomiyaki.MD", {"note": NOTE}),
    ("Maps/Food.md", {"mocs": ["maps/food.md"]}),
    ("New/Baking (MOC).md", {}),
    ("A/Parent.md", {"links": [Link("Parent", "a/parent.md")]}),
    ("A/Parent.md", {"links": [Link("parent|shown", None)]}),
    ("A/Parent.md", {"links": [Link("A/Parent#Part", None)]}),
    ("inbox/Sub/New.md", {}),
    ("Calendar/Days/2026-12-31.md", {}),
])
@pytest.mark.parametrize("source", ["section", "tag"])
def test_left_out_and_never_read(path, left, source):
    vault = Vault({path: ["topic/a"], "A/Good.md": ["topic/a"]})
    name = path.rsplit("/", 1)[-1][:-3]
    if source == "section":
        got = paths(vault, section(f"## Japan\n[[{name}]] [[Good]]\n", path, "A/Good.md"), **left)
    else:
        got = paths(vault, tags=["topic/a"], **left)
    assert got == ["A/Good.md"]
    assert vault.calls("read_note") == ["A/Good.md"]


def test_the_moc_itself_is_left_out_also_when_no_list_holds_it():
    moc = "Lists/Food.md"
    vault = Vault({moc: ["topic/a"], "A/Good.md": ["topic/a"]})
    sec = cr.Section(moc, "## Japan\n[[Food]]\n", "Japan", [moc])
    assert paths(vault, sec, ["topic/a"]) == ["A/Good.md"]


def test_a_namesake_with_double_s_is_not_the_note_itself():
    vault = Vault({"A/Ma\u00dfe.md": ["topic/a"], "A/Masse.md": ["topic/a"], "A/MA\u00dfE.md": ["topic/a"]})
    assert paths(vault, tags=["topic/a"], note="A/Ma\u00dfe.md") == ["A/Masse.md"]
    assert paths(vault, tags=["topic/a"], links=[Link("Ma\u00dfe", None)]) == ["A/Masse.md"]


def test_a_note_named_like_a_known_parent_elsewhere_stays():
    vault = Vault({"B/Parent.md": ["topic/a"]})
    assert paths(vault, tags=["topic/a"], links=[Link("Parent", "A/Parent.md")]) == ["B/Parent.md"]


@pytest.mark.parametrize("error", [
    KadoNotFoundError("NOT_FOUND"), KadoToolError("x", code="FORBIDDEN"), conflict_error("editor-unsaved")])
def test_an_unreadable_note_is_left_out_and_the_next_one_takes_its_place(error):
    vault = Vault({f"A/N{i:02}.md": ["topic/a"] for i in range(13)})
    vault.fail[("read_note", "A/N03.md")] = error
    got = paths(vault, tags=["topic/a"])
    assert len(got) == 12 and "A/N03.md" not in got and "A/N12.md" in got
    assert len(vault.calls("read_note")) == 13


@pytest.mark.parametrize("error", [
    KadoConnectionError("down"), KadoAuthError("no"), KadoRateLimitError("slow", 429),
    KadoNotFoundError(_ENDPOINT_NOT_FOUND)])
@pytest.mark.parametrize("call", [("list_tags", ""), ("search_by_tag", "#topic/a"), ("read_note", "A/One.md")])
def test_a_failing_kado_is_raised(call, error):
    vault = Vault({"A/One.md": ["topic/a"]})
    vault.fail[call] = error
    with pytest.raises(type(error)):
        found(vault, tags=["topic/a"])


def test_nothing_to_look_at_costs_no_call():
    vault = Vault({"A/One.md": ["topic/a"]})
    assert found(vault) == [] and vault.call_count == 0
