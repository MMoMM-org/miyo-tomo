#!/usr/bin/env python3
# version: 0.6.2
"""test_review_doc.py — lib/review_doc.py and review-doc.py write (spec 045 T3.6, PRD F4, F3-AC13).

On tests/review_fake_vault with synthetic reads staged through lib/review_stage.write (spec 047
T2.4; the stage replaced read.json) and proposals.json files:
- review-proposals.schema.json: a habits group, an unknown group (an own
  section), an item without sources or text are refused; a valid file passes
- an item without a source inside the period is rejected and listed with
  its group, index and reason; a theme naming fewer than two days is rejected;
  whitespace-only text is rejected with empty-text
- links come only from sources that resolve to a daily of the period (or a
  listed weekly for weekly_only), as the listed note's stem, deduplicated in
  source order; a source carrying a newline, ], | or %% and a note outside
  the period are never linked; a bare weekly stem resolves; an item whose
  only source is wiki-link-shaped ([[2026-03-26]], [[2026-W13]]) resolves
  through the stem fallback of Sources.daily_of / child_of (T3.8 pin)
- a structural marker at the start of any item line (heading, checkbox,
  quote, fence, thematic break) is escaped with a backslash, on the first
  line and on continuation lines, so the document keeps exactly one Approved
  line and only the group headings
- habits come from the tracker values of the read (T3.5), never from the
  proposals; an item with value None renders from its text
- groups in the SDD order; weekly_only / not_in_weekly only for a month with
  weekly notes; an empty group shows one "nothing found" bullet (growth with
  kado_none too, without an access hint); no habits → no habits heading
- every Tomo item ends its checkbox line with a unique %%t<n>%%; %% in the
  model's text cannot forge one; a second text line is a continuation line
- labels from the de/en table, English for any other language
- the info callout names the target, its existence (exists / will be
  created / found elsewhere), the place and the not-read parts
- Approved is unticked; the frontmatter is a schema-valid tomo: block plus
  the top-level review_* keys; the path comes from review_config.inbox_path
- an existing non-Tomo "<name> Review.md" gives doc-name-taken and nothing
  is written; Tomo's own review document gives review-exists with its
  doc_path, nothing is written, the stage and proposals.json stay and
  meta.json is unchanged (write never overwrites; only replace --confirm does)
- a failed Kado write gives status stopped, kado-write-failed, no doc_path,
  and keeps the stage and proposals.json; an invalid proposals file gives
  proposals-invalid and writes nothing
- Pass 1 counts go to meta.json, which carries no proposal or daily text;
  the stage content and proposals.json are deleted after the write and nothing
  else is left in the stage folder; a week write stays within five Kado calls
- exit 2 for a bad invocation, exit 1 with the class name only on an
  unexpected exception; stdout and stderr never carry proposal text
- spec 047 T2.4: write and replace --confirm load through review_stage.load: a pre-047 stage
  (read.json, no manifest) is read-missing, a stage file of another read read-stale; after write
  only meta.json remains (growth/ gone), after replace --abort meta.json and payloads.json;
  review-exists keeps the stage and replace --confirm builds from it, the not-read line from the
  manifest's not_read
- spec 047 T5.2: Sources.previous holds found previous notes only (path or stem); resolve_sources
  gives days, child hits, previous hits and links in source order, and check_item on it is
  unchanged (a previous note is no source of a non-carried item); the carried labels EN/DE,
  English otherwise; one top line per previous note in every state, one Not condensed line per
  failed unit, the carry-failed line, EN and DE; the callout's first line unchanged; the document
  still parses with no checkbox above the first ## but Approved
- spec 047 T5.4: check_items returns (accepted, rejected, errors); a carried item takes the carried
  branch (review_carried), keeps `carried`, and every carried failure (empty-text included) is an error,
  never a rejected row; the carried label precedes the child mark (both SDD lines byte-exact); a
  single-day not-condensed unit shows the day alone; previous_rows counts carried items per found note
- spec 047 T9.3 F-R1-2: a found or empty previous note is named as [[stem]] of its path, any other
  state by its plain name, EN and DE; a blank line before and after the callout; the linked callout
  is no source, the document parses and its fingerprint equals the old shape's

All data is synthetic.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from datetime import date
from pathlib import Path

import jsonschema
import pytest
import yaml

TESTS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = TESTS_DIR.parent / "tomo" / "scripts"
SCRIPT_PATH = SCRIPTS_DIR / "review-doc.py"
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(TESTS_DIR))

from review_fake_vault import ReviewFakeVault, split_frontmatter  # noqa: E402
from review_privacy_fixture import condense  # noqa: E402
from lib import review_doc as rd  # noqa: E402
from lib import review_stage  # noqa: E402
from lib.kado_client import KadoToolError  # noqa: E402
from lib.period import ISO  # noqa: E402

INBOX = "100 Inbox/"
WEEKLY = "Calendar/302 Weekly/"
MONTHLY = "Calendar/303 Monthly/"
DAILY = "Calendar/301 Daily/"
MARKER = "MARKER-7f3a private proposal text"
WEEK_DAYS = [f"2026-03-{d}" for d in range(23, 30)]          # 2026-W13
MANIFEST = "manifest.json"
DOC_SCHEMA = json.loads((SCRIPTS_DIR.parent / "schemas" / "doc-frontmatter.schema.json").read_text())


# ---------------------------------------------------------------- fixtures

def _daily(day: str) -> str:
    return f"{DAILY}{day}.md"


def _day(day: str, **fields) -> dict:
    return {"date": day, "dailies": [_daily(day)], "sections": {"Daily Log": "x"}, "fields": fields,
            "partly_read": False, "has_content": True, "links": [], "problems": [], "tasks": [], "linked": []}


def week_read(**overrides) -> dict:
    read = {
        "period": {"kind": "week", "name": "2026-W13", "start": "2026-03-23", "end": "2026-03-29"},
        "days": [_day(d, Sport="ja" if d != "2026-03-28" else "-") for d in WEEK_DAYS],
        "open_tasks": [], "growth": {"created": [], "mocs_changed": [], "mocs_linked_by_new": []},
        "not_read": [],
        "report": {"days": [], "growth": {"created": 0, "mocs_changed": 0, "mocs_linked_by_new": 0,
                                          "moc_folders": 1, "kado_none": []},
                   "kado_empty": [], "not_read": [], "advice": []},
    }
    read.update(overrides)
    return read


def month_read(weekly=True, **overrides) -> dict:
    days = [f"2026-03-{d:02d}" for d in range(1, 32)]
    read = week_read(period={"kind": "month", "name": "2026-03", "start": "2026-03-01", "end": "2026-03-31"},
                     days=[_day(d) for d in days], **overrides)
    read["weekly"] = [{"path": f"{WEEKLY}2026-W13.md", "week": "2026-W13", "overlap_days": 7}] if weekly else []
    return read


def item(text: str, *sources: str) -> dict:
    return {"text": text, "sources": list(sources)}


def proposals(language="de", **groups) -> dict:
    return {"language": language, "groups": groups}


def _config(instance: Path, *, language="de", trackers=True, inbox=INBOX, fields=None) -> None:
    cfg: dict = {
        "concepts": {"inbox": inbox, "calendar": {"granularities": {
            "daily": {"enabled": True, "path": DAILY},
            "weekly": {"enabled": True, "path": WEEKLY},
            "monthly": {"enabled": True, "path": MONTHLY}}}},
        "naming": {"calendar_patterns": {"weekly": "GGGG-[W]WW", "monthly": "YYYY-MM"}},
        "review": {
            "language": language,
            "week": {"first_day": "monday", "min_days_in_first_week": 4},
            "weekly": {"heading": "Tomo Review", "place": {"anchor": "In my own words", "placement": "before"},
                       "own_sections": ["In my own words"]},
            "monthly": {"heading": "Tomo Review", "place": {"anchor": "Reflections", "placement": "inside"},
                        "own_sections": ["Reflections"]},
        },
    }
    if trackers:
        cfg["trackers"] = {"daily_note_trackers": {"today_fields": fields or [{"name": "Sport", "type": "boolean"}]}}
    (instance / "config" / "vault-config.yaml").write_text(yaml.safe_dump(cfg), encoding="utf-8")


@pytest.fixture
def mod():
    spec = importlib.util.spec_from_file_location("review_doc_script", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def instance(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "profiles").mkdir()
    (tmp_path / "profiles" / "miyo.yaml").write_text(yaml.safe_dump({"concept_defaults": {}}), encoding="utf-8")
    _config(tmp_path)
    return tmp_path


def stage(instance: Path, read: dict, props, stem: str | None = None, *, condensed: bool = True,
          carry: bool = False) -> tuple[str, Path]:
    """The read staged as review-read.py writes it and, unless ``condensed=False``, condensed by the fixture
    agents through review-digest.py (spec 047 T4.4: write refuses an uncondensed stage); ``carry``: the
    carryover holds the fixture's one item ``c1``."""
    stem = stem or f"{read['period']['name']}_review"
    folder = instance / "tomo-tmp" / "review" / stem
    review_stage.write(folder, read, stem=stem, rule=ISO,
                       sections_digest=review_stage.sections_digest(read.get("sections")))
    if condensed:
        condense(folder, carry=carry)
    path = folder / "proposals.json"
    path.write_text(props if isinstance(props, str) else json.dumps(props), encoding="utf-8")
    return stem, path


def _run(mod, monkeypatch, capsys, argv, fake):
    monkeypatch.setattr(mod, "KadoClient", fake)
    code = mod.main(["--profiles-dir", "profiles"] + argv)
    out, err = capsys.readouterr()
    assert MARKER not in out and MARKER not in err, "proposal text leaked to stdout/stderr"
    return code, (json.loads(out) if out else None), err


def write(mod, monkeypatch, capsys, instance, read, props, fake=None, *extra, stem=None):
    stem, path = stage(instance, read, props, stem)
    fake = fake or ReviewFakeVault({f"{WEEKLY}2026-W13.md": "# W13\n\n## In my own words\n"})
    code, out, err = _run(mod, monkeypatch, capsys,
                          ["write", "--stem", stem, "--proposals", str(path), "--run-id", "r-test", *extra], fake)
    return code, out, fake


def doc_of(fake: ReviewFakeVault) -> tuple[dict, str]:
    [path] = [p for p in fake.writes if p.endswith(" Review.md")]
    return split_frontmatter(fake.text(path))


def lines_of(fake: ReviewFakeVault) -> list[str]:
    return doc_of(fake)[1].splitlines()


def items_under(lines: list[str], heading: str) -> list[str]:
    start = lines.index(f"## {heading}") + 1
    out = []
    for line in lines[start:]:
        if line.startswith("## "):
            break
        if line.strip():
            out.append(line)
    return out


GOOD = proposals(
    done=[item("Woche aufgeräumt", _daily("2026-03-24"), "2026-03-26")],
    open=[item("Steuer offen", "2026-03-27")],
    themes=[item("Schlaf", "2026-03-23", "2026-03-25")],
    growth=[item("Neue Notiz zu X", "2026-03-24", "Efforts/X.md")],
)


# ---------------------------------------------------------------- the schema

def test_schema_refuses_habits_own_sections_and_items_without_sources():
    assert rd.proposal_problems(GOOD) == []
    # an unknown group key is reported on the closed object (jsonschema's additionalProperties pointer)
    assert rd.proposal_problems(proposals(habits=[item("Sport: 5 von 7", "2026-03-24")])) == ["/groups"]
    assert rd.proposal_problems(proposals(**{"In my own words": [item("x", "2026-03-24")]})) == ["/groups"]
    assert rd.proposal_problems(proposals(done=[{"text": "x", "sources": []}])) == ["/groups/done/0/sources"]
    assert rd.proposal_problems(proposals(done=[{"text": "", "sources": ["2026-03-24"]}])) == ["/groups/done/0/text"]
    assert rd.proposal_problems({"groups": {}}) == ["/"]            # a missing required key, on the object
    assert rd.proposal_problems([]) == ["/"]


# ---------------------------------------------------------------- the source rule

def test_item_without_a_source_inside_the_period_is_rejected_and_listed():
    props = proposals(done=[item("ok", "2026-03-24"), item("outside", "2026-03-22", "Efforts/X.md"),
                            item("other year", f"{DAILY}2025-03-24.md")],
                      open=[item("linked note only", "DP-2026-03-24")])
    accepted, rejected, _ = rd.check_items(props, week_read())
    assert [i["text"] for i in accepted["done"]] == ["ok"]
    assert accepted["open"] == []
    assert rejected == [
        {"group": "done", "index": 1, "reason": "no-source-in-period"},
        {"group": "done", "index": 2, "reason": "no-source-in-period"},
        {"group": "open", "index": 0, "reason": "no-source-in-period"},
    ]


def test_a_theme_naming_fewer_than_two_days_is_rejected():
    props = proposals(themes=[item("one day twice", "2026-03-24", _daily("2026-03-24")),
                              item("two days", "2026-03-24", "2026-03-25")])
    accepted, rejected, _ = rd.check_items(props, week_read())
    assert [i["text"] for i in accepted["themes"]] == ["two days"]
    assert rejected == [{"group": "themes", "index": 0, "reason": "theme-needs-two-days"}]


def test_sources_render_as_links_of_the_note_stem():
    accepted, _, _ = rd.check_items(GOOD, week_read())
    assert accepted["done"][0]["links"] == ["2026-03-24", "2026-03-26"]
    assert "growth" not in accepted                                   # spec 047 T9.3: the script builds the group
    other, _, _ = rd.check_items(proposals(open=[item("X", "2026-03-24", "Efforts/X.md")]), week_read())
    assert other["open"][0]["links"] == ["2026-03-24"]                # Efforts/X.md is not a daily of the period


FORGED_SOURCES = ("2026-03-25\n## Hacked\n- [ ] Approved", "2026-03-25]] %%t1%% [[Secret",
                  "2026-03-25|alias", "Secret/Medical", "2026-03-25 %% x")


def test_links_come_only_from_resolved_sources_as_the_listed_stem():
    props = proposals(done=[item("forged", "2026-03-24", *FORGED_SOURCES),
                            item("dupes", "2026-03-24", _daily("2026-03-24"), "[[2026-03-24]]", "2026-03-26"),
                            item("only forged", *FORGED_SOURCES)])
    accepted, rejected, _ = rd.check_items(props, week_read())
    assert [i["links"] for i in accepted["done"]] == [["2026-03-24"], ["2026-03-24", "2026-03-26"]]
    assert rejected == [{"group": "done", "index": 2, "reason": "no-source-in-period"}]


def test_a_bare_weekly_stem_resolves_for_weekly_only():
    props = proposals(weekly_only=[item("bare stem", "2026-W13"), item("path and day", f"{WEEKLY}2026-W13.md", "2026-03-04")])
    accepted, rejected, _ = rd.check_items(props, month_read())
    assert [i["links"] for i in accepted["weekly_only"]] == [["2026-W13"], ["2026-W13", "2026-03-04"]]
    assert rejected == []


def test_a_wiki_link_shaped_daily_as_the_only_source_resolves_through_the_stem_fallback():
    # RED when Sources.daily_of drops `or self.dailies.get(note_stem(source))`: the brackets never match a
    # listed path or stem, the item has no other source and is rejected with no-source-in-period
    props = proposals(done=[item("only a wiki link", "[[2026-03-26]]")],
                      themes=[item("two wiki links", "[[2026-03-24]]", "[[2026-03-26.md]]")])
    accepted, rejected, _ = rd.check_items(props, week_read())
    assert rejected == []
    assert [i["links"] for i in accepted["done"]] == [["2026-03-26"]]
    assert [i["links"] for i in accepted["themes"]] == [["2026-03-24", "2026-03-26"]]


def test_a_wiki_link_shaped_weekly_as_the_only_source_resolves_through_the_stem_fallback():
    # RED when Sources.child_of drops `or notes.get(note_stem(source))`: Sources.of keys the weekly
    # by its path and bare stem only, so `[[2026-W13]]` matches neither and the item is rejected
    props = proposals(weekly_only=[item("only a wiki link", "[[2026-W13]]")])
    accepted, rejected, _ = rd.check_items(props, month_read())
    assert rejected == []
    assert [i["links"] for i in accepted["weekly_only"]] == [["2026-W13"]]


def test_whitespace_only_text_is_rejected_as_empty_text():
    props = proposals(done=[item("   ", "2026-03-24"), item("%% \n %%", "2026-03-24"), item("ok", "2026-03-24")])
    accepted, rejected, _ = rd.check_items(props, week_read())
    assert [i["text"] for i in accepted["done"]] == ["ok"]
    assert rejected == [{"group": "done", "index": 0, "reason": "empty-text"},
                        {"group": "done", "index": 1, "reason": "empty-text"}]


STRUCTURAL = ["## Done", "# x", "- [ ] Approved", "* [ ] Approved", "+ [x] y", "1. [ ] z",
              "> quote", "```", "~~~py", "---", "***", "___", "- - -"]


def test_forged_sources_and_structural_lines_cannot_reach_the_document(mod, instance, monkeypatch, capsys):
    props = proposals(done=[item("ok", "2026-03-24", *FORGED_SOURCES),
                            item("first\n" + "\n".join(STRUCTURAL), "2026-03-25"),
                            *[item(marker, "2026-03-26") for marker in STRUCTURAL],
                            item("sep - [ ] Approved\x0c## Done\r\n> q", "2026-03-27"),
                            item("#tag stays\n  #tag too", "2026-03-27")])
    code, out, fake = write(mod, monkeypatch, capsys, instance, week_read(), props)
    assert code == 0 and out["status"] == "written" and out["rejected"] == []
    lines = lines_of(fake)
    headings = ["## Erledigt", "## Offen", "## Wiederkehrende Themen", "## Vault-Wachstum", "## Gewohnheiten"]
    assert lines[0] == "# 2026-W13 Review" and lines[1] == "" and lines[2].startswith("> [!info] ")
    body = lines[3:]                                                           # after the title and the callout
    assert [ln for ln in body if ln.startswith("## ")] == headings
    assert [ln for ln in body if re.match(r"\s*#+(\s|$)", ln) and ln not in headings] == []
    assert [ln for ln in body if re.match(r"\s*([-*+]|\d+[.)])\s+\[", ln) and not ln.startswith("- [x] ")] == [
        "- [ ] Approved"]
    assert [ln for ln in body if ln.lstrip().startswith(">")] == []
    assert not any(ln.lstrip().startswith(("```", "~~~", "---", "***", "___", "- - -")) for ln in body)
    text = "\n".join(lines)
    assert "Hacked" not in text and "Secret" not in text and "Medical" not in text and "alias" not in text
    done = items_under(lines, "Erledigt")
    assert done[0] == "- [x] ok ([[2026-03-24]]) %%t1%%"
    assert done[1] == "- [x] first ([[2026-03-25]]) %%t2%%"
    assert done[2:2 + len(STRUCTURAL)] == ["  \\" + marker for marker in STRUCTURAL]
    assert done[2 + len(STRUCTURAL):2 + 2 * len(STRUCTURAL)] == [
        f"- [x] \\{marker} ([[2026-03-26]]) %%t{n}%%" for n, marker in enumerate(STRUCTURAL, start=3)]
    assert done[-6:] == ["- [x] sep ([[2026-03-27]]) %%t16%%", "  \\- [ ] Approved", "  \\## Done", "  \\> q",
                         "- [x] #tag stays ([[2026-03-27]]) %%t17%%", "  #tag too"]


def test_weekly_only_needs_a_weekly_note_and_month_groups_need_a_month_with_weeklies():
    props = proposals(weekly_only=[item("only there", f"{WEEKLY}2026-W13.md"), item("daily", "2026-03-24")],
                      not_in_weekly=[item("left out", "2026-03-24")])
    accepted, rejected, _ = rd.check_items(props, month_read())
    assert [i["text"] for i in accepted["weekly_only"]] == ["only there"]
    assert [i["text"] for i in accepted["not_in_weekly"]] == ["left out"]
    assert rejected == [{"group": "weekly_only", "index": 1, "reason": "no-source-in-period"}]
    _, rejected, _ = rd.check_items(props, month_read(weekly=False))
    assert {r["reason"] for r in rejected} == {"no-weekly-notes"}
    _, rejected, _ = rd.check_items(props, week_read())
    assert {r["reason"] for r in rejected} == {"month-only-group"}


# ---------------------------------------------------------------- the document

def test_groups_in_order_with_nothing_found_lines_and_ids(mod, instance, monkeypatch, capsys):
    code, out, fake = write(mod, monkeypatch, capsys, instance, week_read(), GOOD)
    assert code == 0 and out["status"] == "written"
    lines = lines_of(fake)
    assert [ln for ln in lines if ln.startswith("## ")] == [
        "## Erledigt", "## Offen", "## Wiederkehrende Themen", "## Vault-Wachstum", "## Gewohnheiten"]
    assert items_under(lines, "Erledigt") == ["- [x] Woche aufgeräumt ([[2026-03-24]], [[2026-03-26]]) %%t1%%"]
    assert items_under(lines, "Offen") == ["- [x] Steuer offen ([[2026-03-27]]) %%t2%%"]
    assert items_under(lines, "Vault-Wachstum") == ["- nichts gefunden"]     # GOOD's growth item is never read
    assert items_under(lines, "Gewohnheiten") == ["- [x] Sport: 6 von 6 Tagen (7 Tage im Zeitraum; fehlt: 2026-03-28) %%t4%%"]
    assert out["counts"] == {"done": 1, "open": 1, "themes": 1, "growth": 0, "habits": 1}
    assert out["rejected"] == []


def test_every_tomo_item_ends_with_a_unique_id_and_text_cannot_forge_one(mod, instance, monkeypatch, capsys):
    props = proposals(done=[item("a %%t9%% b", "2026-03-24"), item("c\nsecond line", "2026-03-25")],
                      open=[item("d", "2026-03-26")])
    _, out, fake = write(mod, monkeypatch, capsys, instance, week_read(), props)
    lines = lines_of(fake)
    ids = [ln.rsplit(" ", 1)[1] for ln in lines if ln.startswith("- [x]")]
    assert ids == ["%%t1%%", "%%t2%%", "%%t3%%", "%%t4%%"] and len(set(ids)) == 4
    assert items_under(lines, "Erledigt") == ["- [x] a t9 b ([[2026-03-24]]) %%t1%%",
                                              "- [x] c ([[2026-03-25]]) %%t2%%", "  second line"]


def test_empty_groups_show_one_nothing_found_line_also_growth_with_kado_none(mod, instance, monkeypatch, capsys):
    read = week_read()
    read["report"]["growth"]["kado_none"] = ["created"]
    _, out, fake = write(mod, monkeypatch, capsys, instance, read, proposals(done=[item("x", "2026-03-24")]))
    lines = lines_of(fake)
    for heading in ("Offen", "Wiederkehrende Themen", "Vault-Wachstum"):
        assert items_under(lines, heading) == ["- nichts gefunden"], heading
    assert "Kado" not in "\n".join(lines)
    assert out["counts"] == {"done": 1, "open": 0, "themes": 0, "growth": 0, "habits": 1}


def test_month_only_groups_only_for_a_month_with_weekly_notes(mod, instance, monkeypatch, capsys):
    props = proposals(done=[item("x", "2026-03-04")], weekly_only=[item("w", f"{WEEKLY}2026-W13.md")])
    _, out, fake = write(mod, monkeypatch, capsys, instance, month_read(), props,
                         ReviewFakeVault({f"{WEEKLY}2026-W13.md": "# W13\n"}))
    lines = lines_of(fake)
    assert [ln for ln in lines if ln.startswith("## ")][-2:] == ["## Nur in den Wochenreviews", "## Nicht in den Wochenreviews"]
    assert items_under(lines, "Nur in den Wochenreviews") == ["- [x] w ([[2026-W13]]) %%t2%%"]
    assert items_under(lines, "Nicht in den Wochenreviews") == ["- nichts gefunden"]
    assert out["counts"]["weekly_only"] == 1 and out["counts"]["not_in_weekly"] == 0
    assert out["target"] == f"{MONTHLY}2026-03.md" and out["target_exists"] is False

    _, out, fake = write(mod, monkeypatch, capsys, instance, month_read(weekly=False), props,
                         ReviewFakeVault({}))
    headings = [ln for ln in lines_of(fake) if ln.startswith("## ")]
    assert "## Nur in den Wochenreviews" not in headings and "## Nicht in den Wochenreviews" not in headings
    assert "weekly_only" not in out["counts"] and out["rejected"] == [
        {"group": "weekly_only", "index": 0, "reason": "no-weekly-notes"}]

    _, out, fake = write(mod, monkeypatch, capsys, instance, week_read(), props)
    assert "## Nur in den Wochenreviews" not in lines_of(fake)
    assert {"group": "weekly_only", "index": 0, "reason": "month-only-group"} in out["rejected"]


def test_habits_come_from_the_tracker_values_and_are_absent_without_them(mod, instance, monkeypatch, capsys):
    _config(instance, trackers=False)
    _, out, fake = write(mod, monkeypatch, capsys, instance, week_read(), GOOD)
    assert "## Gewohnheiten" not in lines_of(fake) and "habits" not in out["counts"]
    _config(instance)
    code, out, fake = write(mod, monkeypatch, capsys, instance, week_read(),
                            proposals(habits=[item("Sport: 7 von 7 Tagen", "2026-03-24")]))
    assert code == 0 and out["status"] == "refused" and out["problems"] == ["proposals-invalid"]
    assert out["errors"] == ["/groups"] and fake.writes == [] and fake.call_count == 0


def test_a_number_tracker_gives_an_average_and_an_unreadable_value_is_named_not_counted(mod, instance, monkeypatch,
                                                                                         capsys):
    """F8-AC1 / F8-AC2 through `review-doc write`: an integer tracker is an average over the days with a value
    (the 3, 4 and 5), the word "ja" is listed unreadable and is neither a 0 in the average nor a missing day."""
    _config(instance, fields=[{"name": "Energy", "type": "integer"}])
    energy = {"2026-03-23": "3", "2026-03-24": "4", "2026-03-25": "5", "2026-03-26": "ja"}
    days = [_day(d, **({"Energy": energy[d]} if d in energy else {})) for d in WEEK_DAYS]
    _, out, fake = write(mod, monkeypatch, capsys, instance, week_read(days=days), GOOD)
    assert out["status"] == "written" and out["counts"]["habits"] == 1
    assert items_under(lines_of(fake), "Gewohnheiten") == [
        "- [x] Energy: Durchschnitt 4,0 über 3 Tage (7 Tage im Zeitraum; fehlt: 2026-03-27, 2026-03-28, 2026-03-29; "
        "unlesbar: 2026-03-26) %%t4%%"], "the average of 3, 4 and 5; the unreadable day is listed once and is no 0"


def test_a_habit_without_a_clear_average_renders_from_its_text():
    habit = {"tracker": "Bett", "kind": "average", "value": None, "rendered": "kein klarer Durchschnitt",
             "text": "Bett: kein klarer Durchschnitt über 2 Tage (7 Tage im Zeitraum)", "missing": [], "unreadable": []}
    text, counts = rd.render_document(_doc_input(groups={"habits": [{"text": habit["text"], "links": []}]}))
    assert "- [x] Bett: kein klarer Durchschnitt über 2 Tage (7 Tage im Zeitraum) %%t1%%" in text
    assert counts == {"done": 0, "open": 0, "themes": 0, "growth": 0, "habits": 1}


def _doc_input(**overrides) -> rd.DocInput:
    fields = dict(period_name="2026-W13", kind="week", language="de", stem="2026-W13_review", run_id="r-test",
                  target=f"{WEEKLY}2026-W13.md", target_exists=True, target_found_elsewhere=None,
                  anchor="In my own words", placement="before", not_read=[], partly_read=[],
                  month_groups=False, groups={})
    fields.update(overrides)
    return rd.DocInput(**fields)


def test_labels_de_en_with_en_fallback(mod, instance, monkeypatch, capsys):
    _config(instance, language="en")
    _, _, fake = write(mod, monkeypatch, capsys, instance, week_read(), proposals(language="en"))
    lines = lines_of(fake)
    assert [ln for ln in lines if ln.startswith("## ")] == ["## Done", "## Open", "## Recurring themes",
                                                            "## Vault growth", "## Habits"]
    assert items_under(lines, "Open") == ["- nothing found"]
    assert lines[2].startswith("> [!info] Target: [[2026-W13]] (exists) · before \"In my own words\"")
    text, _ = rd.render_document(_doc_input(language="fr"))
    assert "## Done" in text and "- nothing found" in text and "Target:" in text


def test_info_callout_names_target_existence_place_and_not_read(mod, instance, monkeypatch, capsys):
    read = week_read(not_read=[f"{DAILY}DP-2026-03-28.md", "Efforts/Next Todos.md"])
    read["days"][1]["partly_read"] = True
    _, out, fake = write(mod, monkeypatch, capsys, instance, read, GOOD)
    lines = lines_of(fake)
    assert lines[0] == "# 2026-W13 Review"
    assert lines[2] == ("> [!info] Ziel: [[2026-W13]] (vorhanden) · vor \"In my own words\" · "
                        "nicht gelesen: DP-2026-03-28, Next Todos · teilweise gelesen: 2026-03-24")
    assert out["target"] == f"{WEEKLY}2026-W13.md" and out["target_exists"] is True
    assert "target_found_elsewhere" not in out

    _, out, fake = write(mod, monkeypatch, capsys, instance, week_read(), GOOD, ReviewFakeVault({}))
    assert lines_of(fake)[2] == "> [!info] Ziel: [[2026-W13]] (wird angelegt) · vor \"In my own words\""
    assert out["target"] == f"{WEEKLY}2026-W13.md" and out["target_exists"] is False

    moved = ReviewFakeVault({f"{WEEKLY}2025/2026-W13.md": "# moved\n", "Archive/2026-W13.md": "# moved\n",
                             "Archive/2026-W130.md": "# not it\n"})
    _, out, fake = write(mod, monkeypatch, capsys, instance, week_read(), GOOD, moved)
    assert out["target"] == "Archive/2026-W13.md" and out["target_exists"] is True
    assert out["target_found_elsewhere"] == "Archive/2026-W13.md"
    assert lines_of(fake)[2] == ("> [!info] Ziel: [[2026-W13]] (gefunden unter Archive/2026-W13.md) · "
                                 "vor \"In my own words\"")


def test_a_search_hit_with_another_basename_is_not_the_moved_target(mod, instance, monkeypatch, capsys):
    other = ReviewFakeVault({"Archive/Other 2026-W13.md": "# not it\n"})
    _, out, fake = write(mod, monkeypatch, capsys, instance, week_read(), GOOD, other)
    assert any(m == "search_by_name" for m, _ in fake.events)
    assert out["target"] == f"{WEEKLY}2026-W13.md" and out["target_exists"] is False
    assert "target_found_elsewhere" not in out
    assert lines_of(fake)[2] == "> [!info] Ziel: [[2026-W13]] (wird angelegt) · vor \"In my own words\""


def test_year_subfolder_target_counts_as_existing(mod, instance, monkeypatch, capsys):
    fake = ReviewFakeVault({f"{WEEKLY}2026/2026-W13.md": "# W13\n"})
    _, out, _ = write(mod, monkeypatch, capsys, instance, week_read(), GOOD, fake)
    assert out["target"] == f"{WEEKLY}2026/2026-W13.md" and out["target_exists"] is True
    assert "target_found_elsewhere" not in out
    assert not any(m == "search_by_name" for m, _ in fake.events)


def test_approved_unticked_and_frontmatter_schema_valid(mod, instance, monkeypatch, capsys):
    _, out, fake = write(mod, monkeypatch, capsys, instance, week_read(), GOOD)
    front, body = doc_of(fake)
    assert body.splitlines()[4] == "- [ ] Approved"
    jsonschema.validate(front, DOC_SCHEMA)
    assert front["tomo"]["doc_type"] == "review" and front["tomo"]["state"] == "pending-approval"
    assert front["tomo"]["run_id"] == "r-test" and front["tomo"]["updated_at"]
    assert {k: v for k, v in front.items() if k != "tomo"} == {
        "cssclasses": ["miyo-tomo-doc"],  # #275
        "review_period": "2026-W13", "review_kind": "week", "review_target": f"{WEEKLY}2026-W13.md",
        "review_target_exists": True, "review_language": "de", "review_stem": "2026-W13_review"}
    assert out["doc_path"] == f"{INBOX}2026-W13 Review.md" and fake.writes == [out["doc_path"]]


def test_doc_path_comes_from_inbox_path(mod, instance, monkeypatch, capsys):
    _config(instance, inbox="Inbox/../Outside/")
    code, out, fake = write(mod, monkeypatch, capsys, instance, week_read(), GOOD)
    assert code == 0 and out["status"] == "refused" and out["problems"] == ["inbox-not-configured"]
    assert fake.writes == []


def test_existing_non_tomo_document_is_doc_name_taken(mod, instance, monkeypatch, capsys):
    taken = ReviewFakeVault({f"{INBOX}2026-W13 Review.md": "---\ntitle: mine\n---\n# My own review\n",
                             f"{WEEKLY}2026-W13.md": "# W13\n"})
    code, out, fake = write(mod, monkeypatch, capsys, instance, week_read(), GOOD, taken)
    assert code == 0 and out == {"status": "refused", "stem": "2026-W13_review", "doc_path": f"{INBOX}2026-W13 Review.md",
                                 "target": f"{WEEKLY}2026-W13.md", "target_exists": True,
                                 "problems": ["doc-name-taken"]}
    assert fake.writes == [] and fake.text(f"{INBOX}2026-W13 Review.md").endswith("# My own review\n")
    stage_dir = instance / "tomo-tmp" / "review" / "2026-W13_review"
    assert (stage_dir / MANIFEST).exists() and (stage_dir / "proposals.json").exists()


def test_existing_tomo_review_is_review_exists_and_never_overwritten(mod, instance, monkeypatch, capsys):
    doc_path = f"{INBOX}2026-W13 Review.md"
    old_text = ("---\ntomo:\n  doc_type: review\n  state: pending-approval\n  run_id: old\n  updated_at: x\n"
                "---\n# old\n")
    own = ReviewFakeVault({doc_path: old_text, f"{WEEKLY}2026-W13.md": "# W13\n"})
    stage_dir = instance / "tomo-tmp" / "review" / "2026-W13_review"
    stage_dir.mkdir(parents=True)
    old_meta = '{"stem": "2026-W13_review", "steps_done": ["previous"]}\n'
    (stage_dir / "meta.json").write_text(old_meta, encoding="utf-8")
    code, out, fake = write(mod, monkeypatch, capsys, instance, week_read(), GOOD, own)
    assert code == 0 and out == {"status": "refused", "stem": "2026-W13_review", "doc_path": doc_path,
                                 "target": f"{WEEKLY}2026-W13.md", "target_exists": True,
                                 "problems": ["review-exists"]}
    assert fake.writes == [] and fake.text(doc_path) == old_text
    assert (stage_dir / MANIFEST).exists() and (stage_dir / "proposals.json").exists()
    assert (stage_dir / "meta.json").read_text(encoding="utf-8") == old_meta


def test_failed_kado_write_is_stopped_and_keeps_the_content_files(mod, instance, monkeypatch, capsys):
    fake = ReviewFakeVault({})
    fake.fail[("write_note", f"{INBOX}2026-W13 Review.md")] = KadoToolError("kado-write returned an error: denied")
    code, out, fake = write(mod, monkeypatch, capsys, instance, week_read(), GOOD, fake)
    assert code == 0 and out["status"] == "stopped" and out["problems"] == ["kado-write-failed"]
    assert "doc_path" not in out and fake.writes == []
    stage_dir = instance / "tomo-tmp" / "review" / "2026-W13_review"
    assert (stage_dir / MANIFEST).exists() and (stage_dir / "proposals.json").exists()
    assert not (stage_dir / "meta.json").exists()


def test_invalid_proposals_file_is_refused_before_any_kado_call(mod, instance, monkeypatch, capsys):
    for bad in ("{not json", json.dumps({"language": "de"}), json.dumps(proposals(done=[{"text": "x"}]))):
        code, out, fake = write(mod, monkeypatch, capsys, instance, week_read(), bad)
        assert code == 0 and out["status"] == "refused" and out["problems"] == ["proposals-invalid"]
        assert out["errors"] and fake.call_count == 0


def test_pass1_counts_in_meta_and_content_files_deleted(mod, instance, monkeypatch, capsys):
    props = json.loads(json.dumps(GOOD))
    props["groups"]["done"][0]["text"] = MARKER
    read = week_read()
    read["days"][0]["sections"]["Daily Log"] = MARKER + " daily"
    _, out, fake = write(mod, monkeypatch, capsys, instance, read, props)
    assert MARKER in fake.text(out["doc_path"])                  # the document is the only copy that keeps it
    stage_dir = instance / "tomo-tmp" / "review" / "2026-W13_review"
    meta = json.loads((stage_dir / "meta.json").read_text(encoding="utf-8"))
    assert meta["pass1_counts"] == {"done": 1, "open": 1, "themes": 1, "growth": 0, "habits": 1}
    assert meta["stem"] == "2026-W13_review" and meta["period"] == "2026-W13" and meta["kind"] == "week"
    assert meta["doc_path"] == out["doc_path"] and meta["target"] == out["target"] and meta["mode"] == "insert"
    assert meta["run_id"] == "r-test" and meta["generated"] and meta["steps_done"] == [] and not meta["failed_step"]
    assert not (stage_dir / MANIFEST).exists() and not (stage_dir / "proposals.json").exists()
    left = sorted(p.name for p in stage_dir.iterdir())
    assert left == ["meta.json"]
    for path in stage_dir.iterdir():
        assert MARKER not in path.read_text(encoding="utf-8"), f"{path.name} carries content"


def test_meta_mode_is_new_note_when_the_target_is_absent(mod, instance, monkeypatch, capsys):
    _, out, _ = write(mod, monkeypatch, capsys, instance, week_read(), GOOD, ReviewFakeVault({}))
    assert out["target_exists"] is False
    meta = json.loads((instance / "tomo-tmp" / "review" / "2026-W13_review" / "meta.json").read_text(encoding="utf-8"))
    assert meta["mode"] == "new-note" and meta["target_exists"] is False


def test_a_week_write_costs_at_most_five_kado_calls(mod, instance, monkeypatch, capsys):
    _, out, fake = write(mod, monkeypatch, capsys, instance, week_read(), GOOD, ReviewFakeVault({}))
    assert fake.call_count <= 5 and out["calls"] == fake.call_count
    assert [m for m, _ in fake.events][-1] == "write_note"


def test_proposal_text_never_reaches_stdout_or_stderr(mod, instance, monkeypatch, capsys):
    props = proposals(done=[item(MARKER, "2026-03-24"), item(MARKER + " no source", "2025-01-01")])
    code, out, fake = write(mod, monkeypatch, capsys, instance, week_read(), props)
    assert code == 0 and out["rejected"] == [{"group": "done", "index": 1, "reason": "no-source-in-period"}]
    assert MARKER in fake.text(out["doc_path"])


# ---------------------------------------------------------------- the period and the invocation

def test_period_of_follows_the_configured_rule_and_refuses_a_mismatch():
    period = rd.period_of(week_read(), ISO)
    assert period.name == "2026-W13" and len(period.days()) == 7
    with pytest.raises(rd.ReadInvalid):
        rd.period_of(week_read(period={"kind": "week", "name": "x", "start": "2026-03-23", "end": "2026-03-30"}), ISO)
    with pytest.raises(rd.ReadInvalid):
        rd.period_of({"days": []}, ISO)


def test_missing_read_or_setup_is_refused(mod, instance, monkeypatch, capsys):
    path = instance / "p.json"
    path.write_text(json.dumps(GOOD), encoding="utf-8")
    code, out, _ = _run(mod, monkeypatch, capsys, ["write", "--stem", "2026-W13_review", "--proposals", str(path)],
                        ReviewFakeVault({}))
    assert code == 0 and out["status"] == "refused" and out["problems"] == ["read-missing"]
    (instance / "config" / "vault-config.yaml").write_text("concepts:\n  inbox: 100 Inbox/\n", encoding="utf-8")
    code, out, _ = write(mod, monkeypatch, capsys, instance, week_read(), GOOD, ReviewFakeVault({}))
    assert code == 0 and out["status"] == "refused" and out["problems"] == ["setup-missing"]


@pytest.mark.parametrize("argv", [
    ["write", "--stem", ".", "--proposals", "p.json"],
    ["parse", "--stem", "."],
    ["replace", "--stem", ".", "--abort"],
    ["write", "--stem", "..", "--proposals", "p.json"],
    ["parse", "--stem", " "],
    ["replace", "--stem", "a\\b", "--confirm"],
])
def test_a_stem_that_is_not_a_folder_under_tmp_is_a_usage_error_on_every_subcommand(mod, instance, monkeypatch, capsys, argv):
    # RED when review-doc.py keeps its own stem check without ".": `--stem .` resolves the stage to
    # tomo-tmp/review itself, so write/replace would create and delete files there and parse would
    # read tomo-tmp/review/meta.json; the shared lib/review_state.safe_stem refuses it with exit 2
    stage_root = instance / "tomo-tmp" / "review"
    stage_root.mkdir(parents=True)
    (stage_root / "meta.json").write_text('{"doc_path": "100 Inbox/x.md"}', encoding="utf-8")
    with pytest.raises(SystemExit) as stop:
        mod.main(argv)
    assert stop.value.code == 2
    assert sorted(p.name for p in stage_root.iterdir()) == ["meta.json"], "the review root was touched"


def test_exit_codes(mod, instance, monkeypatch, capsys):
    with pytest.raises(SystemExit) as stop:
        mod.main(["write", "--stem", "../x", "--proposals", "p.json"])
    assert stop.value.code == 2
    with pytest.raises(SystemExit) as stop:
        mod.main(["parse"])                                   # --stem is required on every subcommand
    assert stop.value.code == 2
    capsys.readouterr()
    stem, path = stage(instance, week_read(), GOOD)

    def boom(*_a, **_k):
        raise RuntimeError(MARKER)

    monkeypatch.setattr(mod, "write_document", boom)
    code = mod.main(["write", "--stem", stem, "--proposals", str(path)])
    out, err = capsys.readouterr()
    assert code == 1 and out == "" and err == "RuntimeError\n"


# ---------------------------------------------------------------- spec 047 T2.4: the stage is the read

def _growing_week() -> dict:
    """The week read with notes created on two days: the stage holds growth/ files too."""
    return week_read(growth={"created": [{"path": "Notes/A.md", "links": ["T MOC"], "day": "2026-03-23"},
                                         {"path": "Notes/B.md", "links": [], "day": "2026-03-25"}],
                             "mocs_changed": [], "mocs_linked_by_new": []})


def test_a_pre_047_stage_is_read_missing_before_any_kado_call(mod, instance, monkeypatch, capsys):
    # RED while review-doc.py loads read.json: the legacy file would be rendered into a document
    folder = instance / "tomo-tmp" / "review" / "2026-W13_review"
    folder.mkdir(parents=True)
    (folder / "read.json").write_text(json.dumps(week_read()), encoding="utf-8")
    path = folder / "proposals.json"
    path.write_text(json.dumps(GOOD), encoding="utf-8")
    fake = ReviewFakeVault({})
    for argv in (["write", "--stem", "2026-W13_review", "--proposals", str(path)],
                 ["replace", "--stem", "2026-W13_review", "--confirm"]):
        code, out, _ = _run(mod, monkeypatch, capsys, argv, fake)
        assert code == 0 and out["status"] == "refused" and out["problems"] == ["read-missing"], out
    assert fake.call_count == 0 and (folder / "read.json").exists()


def test_a_stage_file_of_another_read_is_read_stale(mod, instance, monkeypatch, capsys):
    # RED while the loader is not review_stage.load: no read_id is compared
    stem, path = stage(instance, week_read(), GOOD)
    day = instance / "tomo-tmp" / "review" / stem / "days" / "2026-03-24.json"
    doc = json.loads(day.read_text(encoding="utf-8"))
    day.write_text(json.dumps(dict(doc, read_id="another-read")), encoding="utf-8")
    fake = ReviewFakeVault({})
    for argv in (["write", "--stem", stem, "--proposals", str(path)], ["replace", "--stem", stem, "--confirm"]):
        code, out, _ = _run(mod, monkeypatch, capsys, argv, fake)
        assert code == 0 and out["status"] == "refused" and out["problems"] == ["read-stale"], out
    assert fake.call_count == 0


def test_after_write_only_meta_is_left_and_growth_is_gone(mod, instance, monkeypatch, capsys):
    # RED while the write drops only read*.json: days/, growth/, context.json, weeks.json and the manifest stay
    stem, path = stage(instance, _growing_week(), GOOD)
    folder = instance / "tomo-tmp" / "review" / stem
    assert (folder / "growth").is_dir() and (folder / "days").is_dir()
    code, out, _ = _run(mod, monkeypatch, capsys, ["write", "--stem", stem, "--proposals", str(path),
                                                   "--run-id", "r-test"], ReviewFakeVault({}))
    assert code == 0 and out["status"] == "written", out
    assert sorted(p.name for p in folder.iterdir()) == ["meta.json"]


def test_replace_abort_keeps_only_meta_and_payloads(mod, instance, monkeypatch, capsys):
    stem, _ = stage(instance, _growing_week(), GOOD)
    folder = instance / "tomo-tmp" / "review" / stem
    for name in ("meta.json", "payloads.json"):
        (folder / name).write_text("{}\n", encoding="utf-8")
    (folder / "days" / "2026-03-23.json.tmp").write_text("{}", encoding="utf-8")
    code, out, _ = _run(mod, monkeypatch, capsys, ["replace", "--stem", stem, "--abort"], ReviewFakeVault({}))
    assert code == 0 and out == {"status": "aborted", "stem": stem}
    assert sorted(p.name for p in folder.iterdir()) == ["meta.json", "payloads.json"]


def test_review_exists_keeps_the_stage_and_replace_confirm_builds_from_it(mod, instance, monkeypatch, capsys):
    doc_path = f"{INBOX}2026-W13 Review.md"
    own = ReviewFakeVault({doc_path: "---\ntomo:\n  doc_type: review\n  run_id: old\n---\n# old\n",
                           f"{WEEKLY}2026-W13.md": "# W13\n"})
    read = _growing_week()
    read["not_read"] = [_daily("2026-03-27")]
    code, out, _ = write(mod, monkeypatch, capsys, instance, read, GOOD, own)
    assert out["problems"] == ["review-exists"]
    folder = instance / "tomo-tmp" / "review" / "2026-W13_review"
    kept = sorted(str(p.relative_to(folder)) for p in folder.rglob("*"))
    assert "manifest.json" in kept and "growth/2026-03-23.json" in kept
    code, out, _ = _run(mod, monkeypatch, capsys, ["replace", "--stem", "2026-W13_review", "--confirm",
                                                   "--run-id", "r-2"], own)
    assert code == 0 and out["status"] == "replaced", out
    text = own.text(doc_path)
    assert "2026-03-27" in text.split("## ")[0], "the not-read line comes from manifest.json's not_read"
    assert sorted(p.name for p in folder.iterdir()) == ["meta.json"]


# ---------------------------------------------------------------- spec 047 T5.2: previous notes, top lines

PREV_WEEK = f"{WEEKLY}2026-W12.md"
PREV_MONTH = f"{MONTHLY}2026-02.md"


def _prev(kind: str, name: str, state: str, path=None, **extra) -> dict:
    row = {"kind": kind, "name": name, "role": f"previous-{kind}", "path": path, "state": state, "partly_read": False}
    row.update(extra)
    return row


def _prev_read() -> dict:
    return week_read(previous=[_prev("week", "2026-W12", "found", PREV_WEEK),
                               _prev("month", "2026-02", "empty", PREV_MONTH),
                               _prev("quarter", "2025-Q4", "missing")])


def test_sources_previous_holds_found_previous_notes_only_by_path_or_stem():
    sources = rd.Sources.of(_prev_read())
    assert sources.previous_of(PREV_WEEK) == "2026-W12"
    assert sources.previous_of("2026-W12") == "2026-W12"
    assert sources.previous_of("[[2026-W12]]") == "2026-W12"
    assert sources.previous_of(PREV_MONTH) is None and sources.previous_of("2026-02") is None
    assert sources.previous_of("2025-Q4") is None
    assert rd.Sources.of(week_read()).previous == {}


def test_resolve_sources_returns_days_children_previous_and_links_in_source_order():
    sources = rd.Sources.of(_prev_read())
    got = rd.resolve_sources(item("x", "2026-W12", "2026-03-25", "Secret/Medical", "2026-03-24", "2026-03-25"),
                             sources)
    assert got.days == {date(2026, 3, 25), date(2026, 3, 24)}
    assert got.previous == ["2026-W12"] and got.children == 0
    assert got.links == ["2026-W12", "2026-03-25", "2026-03-24"]
    month = rd.Sources.of(month_read())
    got = rd.resolve_sources(item("x", "2026-W13", "2026-03-02"), month, rd.WEEKLY_ONLY)
    assert got.children == 1 and got.links == ["2026-W13", "2026-03-02"] and got.previous == []
    assert rd.resolve_sources(item("x", "2026-W13"), month).links == []          # no child group: not resolved


def test_check_item_on_the_resolver_is_unchanged_and_ignores_previous_notes():
    sources = rd.Sources.of(_prev_read())
    assert rd.check_item(rd.DONE, item("x", "2026-W12"), sources) == (rd.NO_SOURCE, [])
    assert rd.check_item(rd.DONE, item("x", "2026-W12", "2026-03-24"), sources) == (None, ["2026-03-24"])
    assert rd.check_item(rd.THEMES, item("x", "2026-03-24", "2026-W12"), sources) == (rd.THEME_DAYS, ["2026-03-24"])
    month = rd.Sources.of(month_read())
    assert rd.check_item(rd.WEEKLY_ONLY, item("x", "2026-W13"), month) == (None, ["2026-W13"])
    assert rd.check_item(rd.WEEKLY_ONLY, item("x", "2026-03-02"), month) == (rd.NO_SOURCE, ["2026-03-02"])
    assert rd.check_item(rd.DONE, item("  ", "2026-03-02"), month) == (rd.EMPTY_TEXT, [])


def test_carried_labels_owner_wording_en_de_and_english_otherwise():
    assert {k: rd.labels("en")[k] for k in ("carried_done", "carried_still_open", "carried_not_mentioned")} == {
        "carried_done": "done (previous review)", "carried_still_open": "still open (previous review)",
        "carried_not_mentioned": "not mentioned again (previous review)"}
    assert {k: rd.labels("de")[k] for k in ("carried_done", "carried_still_open", "carried_not_mentioned")} == {
        "carried_done": "erledigt (letzter Rückblick)", "carried_still_open": "noch offen (letzter Rückblick)",
        "carried_not_mentioned": "nicht mehr erwähnt (letzter Rückblick)"}
    assert rd.labels("fr")["carried_done"] == "done (previous review)"


def test_doc_input_defaults_render_the_callout_unchanged():
    inp = _doc_input()
    assert inp.previous == [] and inp.not_condensed == [] and inp.carry_failed is False
    lines = rd.render_document(inp)[0].split("\n")
    callout = [ln for ln in lines if ln.startswith(">")]
    assert callout == ['> [!info] Ziel: [[2026-W13]] (vorhanden) · vor "In my own words"']


def _top(inp: rd.DocInput) -> list:
    lines = rd.render_document(inp)[0].split("\n")
    start = lines.index(f"# {inp.period_name} Review") + 1
    return [ln for ln in lines[start:lines.index(rd.APPROVED_LINE)] if ln]   # the blank lines: own test below


ALL_STATES = [
    _prev("month", "2026-02", "found", PREV_MONTH, carried=3),
    _prev("week", "2026-W12", "found", PREV_WEEK, carried=0),
    _prev("month", "2026-01", "found", "M/2026-01.md", partly_read=True, carried=1),
    _prev("week", "2026-W11", "empty", "W/2026-W11.md"),
    _prev("quarter", "2025-Q4", "missing"),
    _prev("quarter", "2025-Q3", "not-set-up"),
    _prev("week", "2026-W10", "not-read", "W/2026-W10.md", cause="refused"),
    _prev("month", "2025-12", "not-read", cause="failed"),
    _prev("week", "2026-W09", "not-read"),
]


def test_one_top_line_per_previous_note():
    top = _top(_doc_input(language="en", previous=ALL_STATES))
    assert top == [
        '> [!info] Target: [[2026-W13]] (exists) · before "In my own words"',
        "> Previous review · month [[2026-02]]: found, 3 carried",
        "> Previous review · week [[2026-W12]]: found, nothing carried",
        "> Previous review · month [[2026-01]]: found, 1 carried, read in part",
        "> Previous review · week [[2026-W11]]: empty",
        "> Previous review · quarter 2025-Q4: no note found for 2025-Q4",
        "> Previous review · quarter 2025-Q3: quarterly notes are not set up",
        "> Previous review · week 2026-W10: not read: Kado refused it",
        "> Previous review · month 2025-12: not read: Kado did not return it",
        "> Previous review · week 2026-W09: not read",
    ]
    assert not any(w in " ".join(top).lower() for w in ("error", "fail", "warning"))


def test_not_condensed_and_carry_failed_lines_en_and_de():
    failed = [{"unit": "2026-W11", "days": [f"2026-03-{d:02d}" for d in range(9, 16)]},
              {"unit": "2026-W12", "days": [f"2026-03-{d}" for d in range(16, 23)]}]
    top = _top(_doc_input(language="en", previous=[_prev("month", "2026-02", "found", PREV_MONTH, carried=2)],
                          not_condensed=failed, carry_failed=True))
    assert top[1:] == ["> Previous review · month [[2026-02]]: found, 2 carried",
                       "> Not condensed: 2026-W11 (2026-03-09 – 2026-03-15)",
                       "> Not condensed: 2026-W12 (2026-03-16 – 2026-03-22)",
                       "> The previous reviews could not be taken into account."]
    top = _top(_doc_input(previous=ALL_STATES, not_condensed=failed[:1], carry_failed=True))
    assert top == [
        '> [!info] Ziel: [[2026-W13]] (vorhanden) · vor "In my own words"',
        "> Letzter Rückblick · Monat [[2026-02]]: gefunden, 3 übernommen",
        "> Letzter Rückblick · Woche [[2026-W12]]: gefunden, nichts übernommen",
        "> Letzter Rückblick · Monat [[2026-01]]: gefunden, 1 übernommen, teilweise gelesen",
        "> Letzter Rückblick · Woche [[2026-W11]]: leer",
        "> Letzter Rückblick · Quartal 2025-Q4: keine Notiz für 2025-Q4 gefunden",
        "> Letzter Rückblick · Quartal 2025-Q3: Quartalsnotizen sind nicht eingerichtet",
        "> Letzter Rückblick · Woche 2026-W10: nicht gelesen: Kado hat sie verweigert",
        "> Letzter Rückblick · Monat 2025-12: nicht gelesen: Kado hat sie nicht geliefert",
        "> Letzter Rückblick · Woche 2026-W09: nicht gelesen",
        "> Nicht verdichtet: 2026-W11 (2026-03-09 – 2026-03-15)",
        "> Die letzten Rückblicke konnten nicht berücksichtigt werden.",
    ]


def test_the_top_lines_keep_the_document_parseable_for_pass2():
    from lib import review_doc_parse as rdp

    inp = _doc_input(previous=ALL_STATES, not_condensed=[{"unit": "2026-W11", "days": ["2026-03-09"]}],
                     carry_failed=True, groups={rd.DONE: [{"text": "Lief", "links": ["2026-03-24"]}]})
    text, _ = rd.render_document(inp)
    above = text.split("\n## ", 1)[0].split("\n")
    assert [ln for ln in above if re.match(r"[-*+] \[", ln)] == [rd.APPROVED_LINE]
    doc = rdp.parse_document(text, pass1_links=rdp.link_stems(text))
    assert doc.warnings == [] and doc.approved is False
    assert [(it.id, it.kept) for it in doc.items if it.origin == "tomo"] == [("t1", True)]


# ---------------------------------------------------------------- spec 047 T5.4: the carried branch, groups

CARRY = {"read_id": "r1", "notes": [{"path": PREV_WEEK, "kind": "week", "name": "2026-W12", "items": 2}],
         "items": [{"id": "c1", "type": "open", "text": "run", "sources": ["2026-W12"]},
                   {"id": "c2", "type": "open", "text": "call", "sources": ["2026-W12"]}]}


def carried(text: str, mark: str, ids, *sources: str) -> dict:
    return {**item(text, *sources), "carried": mark, "carried_ids": list(ids)}


def _carried_read(carryover=CARRY) -> dict:
    return week_read(previous=[_prev("week", "2026-W12", "found", PREV_WEEK)], carryover=carryover)


def test_check_items_sends_a_carried_item_to_the_carried_rules_and_keeps_its_mark():
    props = proposals(done=[carried("Lief wieder", "done", ["c1"], "2026-W12", "2026-03-24")],
                      open=[carried("Jana anrufen", "not_mentioned", ["c2"], PREV_WEEK),
                            item("Steuer", "2026-03-25")])
    accepted, rejected, errors = rd.check_items(props, _carried_read())
    assert (rejected, errors) == ([], [])
    assert accepted[rd.DONE] == [{"text": "Lief wieder", "links": ["2026-W12", "2026-03-24"], "carried": "done"}]
    assert accepted[rd.OPEN] == [{"text": "Jana anrufen", "links": ["2026-W12"], "carried": "not_mentioned"},
                                 {"text": "Steuer", "links": ["2026-03-25"]}]


def test_a_carried_failure_is_an_error_never_a_rejected_row():
    props = proposals(open=[carried("Jana anrufen", "not_mentioned", ["c2"], "2026-W12", "2026-03-24")],
                      themes=[carried("Lief", "done", ["c1"], "2026-W12", "2026-03-24")],
                      done=[item("kein Tag")])
    accepted, rejected, errors = rd.check_items(props, _carried_read())
    assert errors == ["/groups/open/0: carried-gone-has-day", "/groups/themes/0: carried-not-allowed (themes)"]
    assert rejected == [{"group": "done", "index": 0, "reason": rd.NO_SOURCE}]
    assert accepted[rd.OPEN] == [] and accepted[rd.THEMES] == []


def test_a_carried_item_without_a_passed_carryover_is_refused():
    props = proposals(done=[carried("Lief", "done", ["c1"], "2026-W12", "2026-03-24")])
    _, rejected, errors = rd.check_items(props, _carried_read(carryover=None))
    assert (rejected, errors) == ([], ["/groups/done/0: carried-without-carryover"])


def test_a_carried_item_in_a_group_its_kind_does_not_render_is_an_error_not_a_rejection():
    props = proposals(weekly_only=[carried("Lief", "done", ["c1"], "2026-W12", "2026-03-24")],
                      growth=[carried("Neu", "done", ["c1"], "2026-W12", "2026-03-24")])
    accepted, rejected, errors = rd.check_items(props, _carried_read())
    assert rejected == []
    assert errors == ["/groups/weekly_only/0: carried-not-allowed (weekly_only)"]    # growth is never read (T9.3)


def test_a_whitespace_only_carried_item_is_an_empty_text_error():
    props = proposals(done=[carried("  \n ", "done", ["c1"], "2026-W12", "2026-03-24")])
    _, rejected, errors = rd.check_items(props, _carried_read())
    assert (rejected, errors) == ([], ["/groups/done/0: empty-text"])


def test_the_carried_label_comes_before_the_child_mark_both_sdd_lines_byte_exact():
    from lib import review_sections as rs

    en = rs.part_items([{"text": "Started running again: 5 km run", "links": ["2026-W13", "2026-02", "2026-03-31"],
                         "carried": "done"}], 0, rd.labels("en"))[0]
    assert en == ["- [x] Started running again: 5 km run ([[2026-W13]], [[2026-02]], [[2026-03-31]]) "
                  "· done (previous review) %%t1%%"]
    de = rs.part_items([{"text": "Weniger Bildschirm am Abend", "links": ["2026-02", "2026-03-12"],
                         "carried": "still_open", "mark": "not_in_weekly"}], 6, rd.labels("de"))[0]
    assert de == ["- [x] Weniger Bildschirm am Abend ([[2026-02]], [[2026-03-12]]) · noch offen (letzter Rückblick) "
                  "· in keinem Wochenrückblick %%t7%%"]


def test_a_group_item_renders_its_carried_label():
    groups = {rd.OPEN: [{"text": "Book the dentist", "links": ["2026-02"], "carried": "not_mentioned"}]}
    text, _ = rd.render_document(_doc_input(language="en", groups=groups))
    assert "- [x] Book the dentist ([[2026-02]]) · not mentioned again (previous review) %%t1%%" in text.split("\n")


def test_a_single_day_not_condensed_unit_shows_the_day_alone_en_and_de():
    unit = [{"unit": "2026-W10", "days": ["2026-03-02"]}]
    assert _top(_doc_input(language="en", not_condensed=unit))[1:] == ["> Not condensed: 2026-W10 (2026-03-02)"]
    assert _top(_doc_input(not_condensed=unit))[1:] == ["> Nicht verdichtet: 2026-W10 (2026-03-02)"]


def test_previous_rows_count_the_accepted_carried_items_linking_each_found_note():
    read = week_read(previous=[_prev("week", "2026-W12", "found", PREV_WEEK),
                               _prev("month", "2026-02", "found", PREV_MONTH, partly_read=True),
                               _prev("quarter", "2025-Q4", "missing"),
                               _prev("week", "2026-W11", "not-read", "W/2026-W11.md", cause="refused")],
                      condensed={"units": {}, "carryover": {"state": "passed", "notes": {}}})
    groups = {rd.DONE: [{"text": "a", "links": ["2026-W12", "2026-03-24"], "carried": "done"},
                        {"text": "b", "links": ["2026-W12"]}],
              rd.OPEN: [{"text": "c", "links": ["2026-W12", "2026-02"], "carried": "still_open"}]}
    sections = {"s1": [{"text": "d", "links": ["2026-W12"], "carried": "not_mentioned", "mark": "x"}]}
    assert rd.previous_rows(read, groups, sections) == [
        {"kind": "week", "name": "2026-W12", "state": "found", "partly_read": False, "carried": 3, "path": PREV_WEEK},
        {"kind": "month", "name": "2026-02", "state": "found", "partly_read": True, "carried": 1, "path": PREV_MONTH},
        {"kind": "quarter", "name": "2025-Q4", "state": "missing", "partly_read": False, "carried": 0},
        {"kind": "week", "name": "2026-W11", "state": "not-read", "partly_read": False, "carried": 0,
         "path": "W/2026-W11.md", "cause": "refused"},
    ]


def _carry_read(state: str, notes: dict) -> dict:
    return week_read(previous=[_prev("week", "2026-W12", "found", PREV_WEEK),
                               _prev("month", "2026-02", "found", PREV_MONTH),
                               _prev("quarter", "2025-Q4", "missing")],
                     condensed={"units": {}, "carryover": {"state": state, "notes": notes}})


def test_previous_rows_mark_a_found_note_whose_own_carry_failed():
    rows = rd.previous_rows(_carry_read("passed", {PREV_WEEK: "failed", PREV_MONTH: "passed"}), {}, {})
    assert [r.get("carry_failed", False) for r in rows] == [True, False, False]


@pytest.mark.parametrize("state", ["pending", "retry", "failed"])
def test_previous_rows_mark_every_found_note_when_the_whole_carryover_did_not_pass(state):
    rows = rd.previous_rows(_carry_read(state, {}), {}, {})
    assert [r.get("carry_failed", False) for r in rows] == [True, True, False]


def test_a_found_note_not_taken_into_account_en_and_de():
    rows = [_prev("week", "2026-W12", "found", PREV_WEEK, carried=1),
            _prev("month", "2026-02", "found", PREV_MONTH, partly_read=True, carried=0, carry_failed=True)]
    assert _top(_doc_input(language="en", previous=rows))[1:] == [
        "> Previous review · week [[2026-W12]]: found, 1 carried",
        "> Previous review · month [[2026-02]]: found, not taken into account, read in part"]
    assert _top(_doc_input(previous=rows))[1:] == [
        "> Letzter Rückblick · Woche [[2026-W12]]: gefunden, 1 übernommen",
        "> Letzter Rückblick · Monat [[2026-02]]: gefunden, nicht berücksichtigt, teilweise gelesen"]


# ---------------------------------------------------------------- spec 047 T9.3 F-R1-2: linked previous notes

LINKED = [_prev("week", "2026-W12", "found", "Archive/Woche 2026-W12.md", carried=1),
          _prev("month", "2026-02", "empty", "Archive/Monat 2026-02.md")]
UNLINKED = [_prev("quarter", "2025-Q4", "missing"), _prev("quarter", "2025-Q3", "not-set-up"),
            _prev("week", "2026-W10", "not-read", "W/2026-W10.md", cause="refused"),
            _prev("month", "2025-12", "not-read", cause="failed")]


def test_a_found_previous_note_is_linked_by_the_stem_of_its_path_en_and_de():
    assert "> Previous review · week [[Woche 2026-W12]]: found, 1 carried" in _top(
        _doc_input(language="en", previous=LINKED[:1]))
    assert "> Letzter Rückblick · Woche [[Woche 2026-W12]]: gefunden, 1 übernommen" in _top(
        _doc_input(previous=LINKED[:1]))


def test_an_empty_previous_note_is_linked_by_the_stem_of_its_path_en_and_de():
    assert "> Previous review · month [[Monat 2026-02]]: empty" in _top(_doc_input(language="en", previous=LINKED[1:]))
    assert "> Letzter Rückblick · Monat [[Monat 2026-02]]: leer" in _top(_doc_input(previous=LINKED[1:]))


@pytest.mark.parametrize("language", ["en", "de"])
def test_a_missing_unset_or_unread_previous_note_stays_plain_text(language):
    top = _top(_doc_input(language=language, previous=UNLINKED))
    words = rd.labels(language)
    rows = [ln for ln in top if ln.startswith(f"> {words['previous']} · ")]
    assert len(rows) == len(UNLINKED) and not any("[[" in ln for ln in rows)
    assert [ln.split(":", 1)[0].rsplit(" ", 1)[1] for ln in rows] == [p["name"] for p in UNLINKED]


@pytest.mark.parametrize("previous", [[], LINKED + UNLINKED])
@pytest.mark.parametrize("language", ["en", "de"])
def test_a_blank_line_stands_before_and_after_the_callout(language, previous):
    lines = rd.render_document(_doc_input(language=language, previous=previous))[0].split("\n")
    title = lines.index("# 2026-W13 Review")
    approved = lines.index(rd.APPROVED_LINE)
    assert lines[title + 1] == "" and lines[title + 2].startswith("> [!info] ")
    assert lines[approved - 1] == "" and lines[approved - 2].startswith("> ")
    assert all(ln.startswith("> ") for ln in lines[title + 2:approved - 1])


def test_the_linked_callout_is_no_source_and_keeps_the_document_and_its_fingerprint():
    from lib import review_doc_parse as rdp
    from review_doc_fingerprint import fingerprint

    inp = _doc_input(previous=LINKED + UNLINKED, groups={rd.DONE: [{"text": "Lief", "links": ["2026-03-24"]}]})
    text, _ = rd.render_document(inp)
    doc = rdp.parse_document(text, pass1_links=rdp.link_stems(text))
    assert doc.warnings == [] and doc.approved is False
    assert rdp.link_stems(text) == {"t1": ["2026-03-24"]}
    old_shape = (text.replace("Woche [[Woche 2026-W12]]", "Woche 2026-W12")
                 .replace("Monat [[Monat 2026-02]]", "Monat 2026-02")
                 .replace(" Review\n\n> [!info]", " Review\n> [!info]")
                 .replace(f"\n\n{rd.APPROVED_LINE}", f"\n{rd.APPROVED_LINE}"))
    assert old_shape != text and "[[Woche" not in old_shape
    assert fingerprint(text) == fingerprint(old_shape)
