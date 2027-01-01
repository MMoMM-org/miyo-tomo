#!/usr/bin/env python3
# version: 0.6.3
"""test-resolve-section-names.py — Unit tests for resolve_section_names + paired delete_source.

Covers:

  1. resolve_section_names tiers (post-2026-04-30 contract: populates
     anchor.value on callout-typed link_to_moc actions instead of the
     removed section_name string field).

       a. Tier-1: live MOC read via Kado succeeds and yields an editable
          callout.
       b. Tier-2: live MOC read fails because the MOC is being created in
          the same instruction set; fall back to reading the create_moc's
          template and scanning that for an editable callout.
       c. Both tiers fail (no template, or template read fails) →
          anchor.value stays null.
       d. Tier-2 cache: a single template body is read at most once.
       e. Pre-set anchor.value preserved without I/O.
       f. Heading/line anchor types are skipped by the resolver (anchor
          values for those types are populated upstream, not here).

  2. _build_delete_source_actions third source (post-2026-04-30 contract):
       a. Default-pair: confirmed item with non-null source_inbox_item AND
          keep_source=False → paired delete_source emitted.
       b. Keep-origin: confirmed item with keep_source=True → no paired
          delete_source emitted for that origin.
       c. Idempotence: skipped[]'s explicit Delete-source flag still works
          (existing behaviour).
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
SCRIPTS_DIR = REPO_ROOT / "tomo" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(SCRIPTS_DIR / "lib"))

_spec = importlib.util.spec_from_file_location(
    "instruction_render", SCRIPTS_DIR / "instruction-render.py"
)
ir = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(ir)

import moc_structure  # noqa: E402 — after sys.path setup

# Use the SAME KadoNotFoundError class instruction-render imports
# (`lib.kado_client`), not `kado_client` — they are distinct module objects
# under the test's sys.path, so a bare `from kado_client import ...` would be a
# different class and the StubClient's `except KadoNotFoundError` wouldn't catch
# what its own read_note raises.
from lib.kado_client import KadoNotFoundError  # noqa: E402


# ──────────────────────────────────────────────────────────────────────────────
# Test fixtures
# ──────────────────────────────────────────────────────────────────────────────

T_MOC_TOMO_BODY = """\
---
UUID: {{uuid}}
title: {{title}}
---

> [!connect] Your way around
> up:: {{up}}
> related:: {{related}}

# [[{{title}}]]

---
> [!anchor] Overview

{{body}}

> [!blocks] Key Concepts

> [!video] Action Items
"""

EXISTING_MOC_BODY = """\
---
title: Japan (MOC)
---

> [!connect] Your way around
> up:: [[2700 - Art & Recreation]]

# [[Japan (MOC)]]

> [!blocks] Key Concepts
> - [[Sapporo — Hauptstadt]]

> [!compass] Something to look at perhaps...
"""

EDITABLE_CALLOUTS = ["connect", "blocks", "anchor", "compass", "video"]


def _callout_anchor() -> dict:
    return {"type": "callout", "value": None}


# ──────────────────────────────────────────────────────────────────────────────
# Stub Kado client
# ──────────────────────────────────────────────────────────────────────────────

class StubClient:
    """Minimal Kado-shaped stub. Fails read_note for paths NOT in `notes`,
    fails search_by_name for stems NOT in `names`. Counts read_note calls
    so we can assert template-cache behaviour."""

    def __init__(
        self,
        notes: dict[str, str] | None = None,
        names: dict[str, str] | None = None,
    ) -> None:
        self.notes = notes or {}
        self.names = names or {}
        self.read_calls: list[str] = []
        self.search_calls: list[str] = []

    def read_note(self, path: str) -> dict:
        self.read_calls.append(path)
        if path in self.notes:
            return {"content": self.notes[path]}
        raise KadoNotFoundError(f"stub: not found: {path}")

    def note_exists(self, path: str) -> bool:
        # Mirrors the real client: NOT_FOUND → False, other errors propagate.
        try:
            self.read_note(path)
        except KadoNotFoundError:
            return False
        return True

    def search_by_name(self, stem: str) -> list[dict]:
        self.search_calls.append(stem)
        if stem in self.names:
            return [{"path": self.names[stem]}]
        return []


def _must(cond: bool, msg: str) -> None:
    if not cond:
        print(f"FAIL: {msg}", file=sys.stderr)
        sys.exit(1)


# ──────────────────────────────────────────────────────────────────────────────
# resolve_section_names tests (anchor.value population)
# ──────────────────────────────────────────────────────────────────────────────

def test_tier1_existing_moc_resolves_to_blocks():
    """Live MOC has both [!connect] and [!blocks] — `blocks` wins (score 3).
    The resolver populates anchor.value, not the removed section_name field."""
    client = StubClient(
        notes={"Atlas/200 Maps/Japan (MOC).md": EXISTING_MOC_BODY},
    )
    actions = [
        {
            "id": "I10",
            "action": "link_to_moc",
            "target_moc": "Japan (MOC)",
            "target_moc_path": "Atlas/200 Maps/Japan (MOC).md",
            "anchor": _callout_anchor(),
            "placement": "inside",
            "line_to_add": "- [[Asahikawa]]",
        },
    ]
    n = ir.resolve_section_names(actions, client, EDITABLE_CALLOUTS)
    _must(n == 1, f"expected 1 resolution, got {n}")
    _must(
        actions[0]["anchor"]["value"] == "[!blocks] Key Concepts",
        f"expected blocks callout in anchor.value, got {actions[0]['anchor']['value']!r}",
    )
    print("[PASS] tier-1: existing MOC resolves to [!blocks] Key Concepts")


def test_tier2_in_set_create_moc_falls_back_to_template():
    """Live MOC read fails (in-set create_moc destination, doesn't exist
    yet); fallback reads the template and scans IT for an editable callout."""
    client = StubClient(
        notes={"Atlas/900 Templates/t_moc_tomo.md": T_MOC_TOMO_BODY},
        names={"t_moc_tomo.md": "Atlas/900 Templates/t_moc_tomo.md"},
    )
    actions = [
        {
            "id": "I01",
            "action": "create_moc",
            "title": "Brettspiele (MOC)",
            "destination": "Atlas/200 Maps/Brettspiele (MOC).md",
            "template": "t_moc_tomo.md",
        },
        {
            "id": "I11",
            "action": "link_to_moc",
            "target_moc": "Brettspiele (MOC)",
            "target_moc_path": "Atlas/200 Maps/Brettspiele (MOC).md",
            "anchor": _callout_anchor(),
            "placement": "inside",
            "line_to_add": "- [[Catan Strategy]]",
        },
    ]
    n = ir.resolve_section_names(actions, client, EDITABLE_CALLOUTS)
    _must(n == 1, f"expected 1 resolution, got {n}")
    _must(
        actions[1]["anchor"]["value"] == "[!blocks] Key Concepts",
        f"expected template-derived blocks callout, "
        f"got {actions[1]['anchor']['value']!r}",
    )
    _must(
        "Atlas/200 Maps/Brettspiele (MOC).md" in client.read_calls,
        "expected tier-1 read attempt on MOC destination",
    )
    _must(
        "Atlas/900 Templates/t_moc_tomo.md" in client.read_calls,
        "expected tier-2 read attempt on template",
    )
    print("[PASS] tier-2: in-set create_moc falls back to template's [!blocks]")


def test_tier2_cache_reads_template_once_for_many_links():
    """Many link_to_mocs targeting the same in-set new MOC must read the
    template at most once."""
    client = StubClient(
        notes={"Atlas/900 Templates/t_moc_tomo.md": T_MOC_TOMO_BODY},
        names={"t_moc_tomo.md": "Atlas/900 Templates/t_moc_tomo.md"},
    )
    actions = [
        {
            "id": "I01",
            "action": "create_moc",
            "title": "Brettspiele (MOC)",
            "destination": "Atlas/200 Maps/Brettspiele (MOC).md",
            "template": "t_moc_tomo.md",
        },
    ]
    for i, stem in enumerate(("Catan", "Splendor", "Wingspan"), start=11):
        actions.append({
            "id": f"I{i:02d}",
            "action": "link_to_moc",
            "target_moc": "Brettspiele (MOC)",
            "target_moc_path": "Atlas/200 Maps/Brettspiele (MOC).md",
            "anchor": _callout_anchor(),
            "placement": "inside",
            "line_to_add": f"- [[{stem}]]",
        })
    n = ir.resolve_section_names(actions, client, EDITABLE_CALLOUTS)
    _must(n == 3, f"expected 3 resolutions, got {n}")
    for a in actions[1:]:
        _must(
            a["anchor"]["value"] == "[!blocks] Key Concepts",
            f"all link actions should resolve to blocks, "
            f"got {a['anchor']['value']!r} on {a['id']}",
        )
    template_reads = [p for p in client.read_calls
                      if p == "Atlas/900 Templates/t_moc_tomo.md"]
    _must(
        len(template_reads) == 1,
        f"template should be read once, got {len(template_reads)} reads",
    )
    print("[PASS] tier-2 cache: template read once across 3 sibling links")


def test_no_template_no_fallback_stays_null():
    """In-set create_moc with no `template` field → tier-2 unavailable,
    anchor.value stays null."""
    client = StubClient(notes={})
    actions = [
        {
            "id": "I01",
            "action": "create_moc",
            "title": "Foo (MOC)",
            "destination": "Atlas/200 Maps/Foo (MOC).md",
        },
        {
            "id": "I11",
            "action": "link_to_moc",
            "target_moc": "Foo (MOC)",
            "target_moc_path": "Atlas/200 Maps/Foo (MOC).md",
            "anchor": _callout_anchor(),
            "placement": "inside",
            "line_to_add": "- [[Bar]]",
        },
    ]
    n = ir.resolve_section_names(actions, client, EDITABLE_CALLOUTS)
    _must(n == 0, f"expected 0 resolutions, got {n}")
    _must(
        actions[1]["anchor"]["value"] is None,
        f"expected null anchor.value, got {actions[1]['anchor']['value']!r}",
    )
    print("[PASS] no template → no tier-2 fallback, anchor.value stays null")


def test_no_in_set_create_moc_stays_null():
    """target_moc_path that is NOT a same-set create_moc destination AND
    not readable via Kado → both tiers fail, anchor.value stays null."""
    client = StubClient(notes={})
    actions = [
        {
            "id": "I10",
            "action": "link_to_moc",
            "target_moc": "Stale (MOC)",
            "target_moc_path": "Atlas/200 Maps/Stale (MOC).md",
            "anchor": _callout_anchor(),
            "placement": "inside",
            "line_to_add": "- [[Whatever]]",
        },
    ]
    n = ir.resolve_section_names(actions, client, EDITABLE_CALLOUTS)
    _must(n == 0, f"expected 0 resolutions, got {n}")
    _must(
        actions[0]["anchor"]["value"] is None,
        f"expected null anchor.value, got {actions[0]['anchor']['value']!r}",
    )
    print("[PASS] no in-set create_moc → no tier-2, anchor.value stays null")


def test_pre_set_anchor_value_is_preserved():
    """If anchor.value is already set on a link_to_moc, neither tier runs."""
    client = StubClient(notes={"Atlas/200 Maps/Japan (MOC).md": EXISTING_MOC_BODY})
    actions = [
        {
            "id": "I10",
            "action": "link_to_moc",
            "target_moc": "Japan (MOC)",
            "target_moc_path": "Atlas/200 Maps/Japan (MOC).md",
            "anchor": {"type": "callout", "value": "[!compass] Something to look at perhaps..."},
            "placement": "after",
            "line_to_add": "- [[X]]",
        },
    ]
    n = ir.resolve_section_names(actions, client, EDITABLE_CALLOUTS)
    _must(n == 0, f"already-set anchor.value should not count as resolution, got {n}")
    _must(
        actions[0]["anchor"]["value"] == "[!compass] Something to look at perhaps...",
        "pre-set anchor.value must be preserved verbatim",
    )
    _must(
        client.read_calls == [],
        f"no Kado reads should have happened, got {client.read_calls}",
    )
    print("[PASS] pre-set anchor.value preserved without I/O")


def test_heading_anchor_skipped_line_anchor_resolved():
    """Heading anchors are populated upstream (skipped here); line anchors with
    an empty value ARE resolved by the four-tier resolver (spec 023 tier-4
    extension — the loop processes `anchor.type in ("callout", "line")`)."""
    client = StubClient(notes={"Atlas/200 Maps/Japan (MOC).md": EXISTING_MOC_BODY})
    actions = [
        {
            "id": "I10",
            "action": "link_to_moc",
            "target_moc": "Japan (MOC)",
            "target_moc_path": "Atlas/200 Maps/Japan (MOC).md",
            "anchor": {"type": "heading", "value": None},
            "placement": "after",
            "line_to_add": "- [[X]]",
        },
        {
            "id": "I11",
            "action": "link_to_moc",
            "target_moc": "Japan (MOC)",
            "target_moc_path": "Atlas/200 Maps/Japan (MOC).md",
            "anchor": {"type": "line", "value": None},
            "placement": "after",
            "line_to_add": "- [[Y]]",
        },
    ]
    n = ir.resolve_section_names(actions, client, EDITABLE_CALLOUTS)
    _must(n == 1, f"resolver should resolve the line anchor only, got {n} resolutions")
    # Heading anchor: skipped (populated upstream, never by this resolver).
    _must(
        actions[0]["anchor"]["value"] is None,
        "heading anchor value must remain untouched (skipped)",
    )
    # Line anchor: resolved against EXISTING_MOC_BODY → tier-1 editable callout
    # `blocks` (highest score) → anchor rewritten to type=callout.
    _must(
        actions[1]["anchor"]["value"] == "[!blocks] Key Concepts"
        and actions[1]["anchor"]["type"] == "callout",
        f"line anchor must resolve to the editable callout, got {actions[1]['anchor']!r}",
    )
    print("[PASS] resolver skips heading anchors, resolves line anchors (tier-4)")


# ──────────────────────────────────────────────────────────────────────────────
# _build_delete_source_actions tests (paired delete for move_note origins)
# ──────────────────────────────────────────────────────────────────────────────

def test_paired_delete_default_emits_for_each_origin():
    """Confirmed items with non-null origin and keep_source=False produce
    one paired delete_source per move_note."""
    confirmed = [
        {"id": "S01", "source_path": "Asahikawa.md", "approved": True,
         "keep_source": False},
        {"id": "S02", "source_path": "Furano.md", "approved": True,
         "keep_source": False},
    ]
    move_notes = [
        {"id": "I01", "action": "move_note",
         "source_inbox_item": "100 Inbox/Asahikawa.md"},
        {"id": "I02", "action": "move_note",
         "source_inbox_item": "100 Inbox/Furano.md"},
    ]
    counter = [0]
    out = ir._build_delete_source_actions(
        confirmed=confirmed,
        move_notes=move_notes,
        daily_updates=[],
        skipped=[],
        inbox_path="100 Inbox/",
        counter=counter,
    )
    paired = [a for a in out if a["action"] == "delete_source"]
    _must(len(paired) == 2, f"expected 2 paired deletes, got {len(paired)}")
    paths = sorted(a["source_path"] for a in paired)
    _must(
        paths == ["100 Inbox/Asahikawa.md", "100 Inbox/Furano.md"],
        f"unexpected origin paths: {paths}",
    )
    for a in paired:
        _must(
            "Origin consumed by" in a["reason"],
            f"unexpected reason: {a['reason']!r}",
        )
    print("[PASS] paired delete_source emitted by default for each move_note origin")


def test_keep_source_suppresses_paired_delete():
    """Confirmed items with keep_source=True must NOT produce a paired
    delete_source."""
    confirmed = [
        {"id": "S01", "source_path": "Asahikawa.md", "approved": True,
         "keep_source": False},
        {"id": "S02", "source_path": "Furano.md", "approved": True,
         "keep_source": True},  # ← user opted out
    ]
    move_notes = [
        {"id": "I01", "action": "move_note",
         "source_inbox_item": "100 Inbox/Asahikawa.md"},
        {"id": "I02", "action": "move_note",
         "source_inbox_item": "100 Inbox/Furano.md"},
    ]
    counter = [0]
    out = ir._build_delete_source_actions(
        confirmed=confirmed,
        move_notes=move_notes,
        daily_updates=[],
        skipped=[],
        inbox_path="100 Inbox/",
        counter=counter,
    )
    paths = sorted(a["source_path"] for a in out if a["action"] == "delete_source")
    _must(
        paths == ["100 Inbox/Asahikawa.md"],
        f"only Asahikawa should be paired-deleted, got {paths}",
    )
    print("[PASS] keep_source=True suppresses paired delete_source for that origin")


def test_skipped_delete_source_still_works():
    """Skipped items with disposition=delete_source still emit deletes
    (existing behaviour, not regressed by the new third source)."""
    confirmed = []
    move_notes = []
    skipped = [
        {"id": "S03", "source_path": "Junk.md", "disposition": "delete_source"},
    ]
    counter = [0]
    out = ir._build_delete_source_actions(
        confirmed=confirmed,
        move_notes=move_notes,
        daily_updates=[],
        skipped=skipped,
        inbox_path="100 Inbox/",
        counter=counter,
    )
    deletes = [a for a in out if a["action"] == "delete_source"]
    _must(len(deletes) == 1, f"expected 1 skipped-source delete, got {len(deletes)}")
    _must(
        deletes[0]["source_path"] == "100 Inbox/Junk.md",
        f"unexpected source_path: {deletes[0]['source_path']!r}",
    )
    _must(
        "User marked source for deletion" in deletes[0]["reason"],
        f"unexpected reason: {deletes[0]['reason']!r}",
    )
    print("[PASS] explicit Delete-source on skipped items still emits")


def test_audio_peer_is_not_paired_deleted_via_source():
    """Audio + transcript peer pairs are independent — peer files do not
    appear as source_inbox_item on move_note, so they don't get paired-
    deleted via the third source. This guards the 2026-04-30 peer-files
    contract from regressing."""
    confirmed = [
        {"id": "S01", "source_path": "Memo.m4a.md", "approved": True,
         "keep_source": False},
    ]
    # The transcript's move_note has source_inbox_item pointing back at
    # the transcript markdown — NOT at the audio peer .m4a file.
    move_notes = [
        {"id": "I01", "action": "move_note",
         "source_inbox_item": "100 Inbox/Memo.m4a.md"},
    ]
    counter = [0]
    out = ir._build_delete_source_actions(
        confirmed=confirmed,
        move_notes=move_notes,
        daily_updates=[],
        skipped=[],
        inbox_path="100 Inbox/",
        counter=counter,
    )
    paths = [a["source_path"] for a in out if a["action"] == "delete_source"]
    _must(
        paths == ["100 Inbox/Memo.m4a.md"],
        f"only the transcript should be paired-deleted, got {paths}",
    )
    _must(
        not any(p.endswith(".m4a") for p in paths),
        f"audio peer must not appear in deletes, got {paths}",
    )
    print("[PASS] audio peer (.m4a) not paired-deleted; only the transcript origin")


# ──────────────────────────────────────────────────────────────────────────────
# #29 / #28 — heading fallback + new-section-before-footer
# ──────────────────────────────────────────────────────────────────────────────

# Heading-structured MOC: NO editable callout anywhere, content lives in H2s.
_HEADING_MOC_BODY = """\
---
title: Topics (MOC)
---

# [[Topics (MOC)]]

## Overview

Some intro.

## Key Concepts

- [[Existing Note]]

## Sources
"""

# MOC with both a [!blocks] callout and an H2 — the callout must still win.
_CALLOUT_AND_HEADING_MOC_BODY = """\
---
title: Mixed (MOC)
---

> [!connect] Your way around
> up:: [[X]]

# [[Mixed (MOC)]]

> [!blocks] Key Concepts
> - [[A]]

## Extra Section

- [[B]]

> [!video] Action Items
"""

# MOC with only a footer callout, no editable content callout and no H2 heading.
_FOOTER_ONLY_MOC_BODY = """\
---
title: Bare (MOC)
---

# [[Bare (MOC)]]

Some intro prose.

> [!video] Action Items
> - [ ] do thing
"""

# ONLY the H1 title. Tier 1 (callout) misses, tier 2 (content heading) misses:
# the lone H1 is no content heading. Until spec 052 T3.5 tier 4 found nothing
# either, because a heading is no `line` anchor. Now the title is named as a
# whole line (`block`), and the entry goes below it.
_NOTHING_MOC_BODY = """\
# [[Empty (MOC)]]
"""

# Tier-4 trigger: plain paragraph body — NO callouts, NO content headings (only
# the H1 title), NO footer callout. The callout/heading/footer tiers all miss, so
# the resolver lands on the LAST non-empty body line as a type=line anchor.
_PLAIN_PARAGRAPH_MOC_BODY = """\
---
title: Prose (MOC)
---

# [[Prose (MOC)]]

This is some introductory prose about the topic.

The final paragraph is the last anchorable body line.
"""

# Footer markers (video/calendar) are deliberately excluded here so they are
# NOT treated as editable content callouts — otherwise tier-1 would land
# content inside [!video] instead of triggering the heading / new-section paths.
_CONTENT_CALLOUTS = ["connect", "blocks", "anchor"]


def _link_action(moc: str, path: str) -> dict:
    return {
        "id": "I10",
        "action": "link_to_moc",
        "target_moc": moc,
        "target_moc_path": path,
        "anchor": _callout_anchor(),
        "placement": "inside",
        "line_to_add": "- [[New Note]]",
    }


def test_heading_fallback_when_no_editable_callout():
    """#29: a MOC with no editable callout falls back to a content heading;
    the preferred 'Key Concepts' beats the earlier 'Overview', and the anchor
    is rewritten to type=heading / placement=after (Hashi has no callout-inside
    for headings)."""
    path = "Atlas/200 Maps/Topics (MOC).md"
    client = StubClient(notes={path: _HEADING_MOC_BODY})
    actions = [_link_action("Topics (MOC)", path)]
    n = ir.resolve_section_names(actions, client, _CONTENT_CALLOUTS)
    a = actions[0]
    _must(n == 1, f"expected 1 resolution, got {n}")
    _must(a["anchor"]["type"] == "heading",
          f"expected heading anchor, got {a['anchor']['type']!r}")
    _must(a["anchor"]["value"] == "Key Concepts",
          f"expected preferred 'Key Concepts', got {a['anchor']['value']!r}")
    _must(a["placement"] == "after",
          f"expected placement=after for heading, got {a['placement']!r}")
    print("[PASS] #29: heading fallback resolves to preferred H2 with placement=after")


def test_editable_callout_wins_over_heading():
    """#29: precedence preserved — when both an editable callout and an H2
    exist, the callout still wins (tier 1)."""
    path = "Atlas/200 Maps/Mixed (MOC).md"
    client = StubClient(notes={path: _CALLOUT_AND_HEADING_MOC_BODY})
    actions = [_link_action("Mixed (MOC)", path)]
    n = ir.resolve_section_names(actions, client, _CONTENT_CALLOUTS)
    a = actions[0]
    _must(n == 1, f"expected 1 resolution, got {n}")
    _must(a["anchor"]["type"] == "callout",
          f"expected callout anchor to win, got {a['anchor']['type']!r}")
    _must(a["anchor"]["value"] == "[!blocks] Key Concepts",
          f"expected [!blocks], got {a['anchor']['value']!r}")
    print("[PASS] #29: editable callout still wins over an H2 heading")


def test_new_section_before_footer_when_nothing_else_fits():
    """#28: no editable callout and no content heading → anchor on the footer
    callout with placement=before. The resolver sets up the footer anchor but
    no longer injects a hardcoded new-section name (ADR-6, spec 022 T5.2).
    line_to_add stays as the bare bullet — section heading only comes from a
    Pass-1 anchor carrying new_section.
    """
    # ADR-6: DEFAULT_NEW_SECTION_TITLE ("Key Concepts") retired as name source.
    # The heuristic footer tier no longer injects new_section; only Pass-1 LLM
    # anchors carry a topic-derived new_section value.
    path = "Atlas/200 Maps/Bare (MOC).md"
    client = StubClient(notes={path: _FOOTER_ONLY_MOC_BODY})
    actions = [_link_action("Bare (MOC)", path)]
    n = ir.resolve_section_names(actions, client, _CONTENT_CALLOUTS)
    a = actions[0]
    _must(n == 1, f"expected 1 resolution, got {n}")
    _must(a["anchor"]["type"] == "callout",
          f"expected callout (footer) anchor, got {a['anchor']['type']!r}")
    _must(a["anchor"]["value"] == "[!video] Action Items",
          f"expected footer callout anchor, got {a['anchor']['value']!r}")
    _must(a["placement"] == "before",
          f"expected placement=before, got {a['placement']!r}")
    # ADR-6: no hardcoded "Key Concepts" heading — bare bullet remains.
    _must(a["line_to_add"] == "- [[New Note]]",
          f"expected bare bullet (no hardcoded section name), got {a['line_to_add']!r}")
    print("[PASS] #28: footer anchor set, bare bullet (no hardcoded section name per ADR-6)")


def test_nothing_anchorable_stays_null():
    """Graceful-degradation residual: a MOC without a line has nothing Hashi could
    find, so every tier misses and the anchor stays null."""
    path = "Atlas/200 Maps/Empty (MOC).md"
    client = StubClient(notes={path: "\n"})
    actions = [_link_action("Empty (MOC)", path)]
    n = ir.resolve_section_names(actions, client, _CONTENT_CALLOUTS)
    a = actions[0]
    _must(n == 0, f"expected 0 resolutions, got {n}")
    _must(a["anchor"]["value"] is None,
          f"expected null anchor for an empty MOC, got {a['anchor']['value']!r}")
    print("[PASS] residual: empty MOC (nothing usable) leaves the anchor null")


def test_title_only_moc_takes_the_entry_below_the_title():
    """Spec 052 T3.5: a MOC whose only line is the H1 title. No `line` anchor can
    name a heading (it matches a part of any line), but a `block` anchor compares
    whole lines, so the entry goes right below the title. Until then this MOC had
    no place, and Hashi reported the entry.
    Contrast with test_tier4_last_body_line_when_only_prose, where a plain
    paragraph body leaves a last line that one `line` anchor names."""
    path = "Atlas/200 Maps/Empty (MOC).md"
    client = StubClient(notes={path: _NOTHING_MOC_BODY})
    actions = [_link_action("Empty (MOC)", path)]
    n = ir.resolve_section_names(actions, client, _CONTENT_CALLOUTS)
    a = actions[0]
    _must(n == 1, f"expected 1 resolution, got {n}")
    _must((a["anchor"], a["placement"]) == ({"type": "block", "value": "# [[Empty (MOC)]]"}, "after"),
          f"expected the title as block anchor, got {a['anchor']!r} / {a['placement']!r}")
    print("[PASS] H1-only MOC: the entry goes below the title (block anchor)")


def test_tier4_last_body_line_when_only_prose():
    """Tier 4 (spec 023 AC-9): a MOC with plain paragraph content — no callouts,
    no content headings (only the H1 title), no footer callout — resolves to a
    type=line anchor whose value is the LAST non-empty body line, placement=after.
    Body shape: H1 + prose paragraphs (no headings/callouts/footer). Contrast with
    test_nothing_anchorable_stays_null, whose body has no prose line for tier 4."""
    path = "Atlas/200 Maps/Prose (MOC).md"
    client = StubClient(notes={path: _PLAIN_PARAGRAPH_MOC_BODY})
    actions = [_link_action("Prose (MOC)", path)]
    n = ir.resolve_section_names(actions, client, _CONTENT_CALLOUTS)
    a = actions[0]
    _must(n == 1, f"expected 1 resolution, got {n}")
    _must(a["anchor"]["type"] == "line",
          f"expected type=line anchor for tier 4, got {a['anchor']['type']!r}")
    _must(a["anchor"]["value"] == "The final paragraph is the last anchorable body line.",
          f"expected last body line as anchor value, got {a['anchor']['value']!r}")
    _must(a["placement"] == "after",
          f"expected placement=after for tier-4 line anchor, got {a['placement']!r}")
    print("[PASS] tier-4: plain-prose MOC resolves to last body line (type=line, after)")


def test_before_multiline_validates_against_schema():
    """The generalized primitive (placement=before + multi-line line_to_add)
    validates against instructions.schema.json."""
    import json

    import jsonschema

    schema = json.loads(
        (REPO_ROOT / "tomo" / "schemas" / "instructions.schema.json").read_text()
    )
    doc = {
        "schema_version": "5",
        "type": "tomo-instructions",
        "generated": "2026-06-13T00:00:00Z",
        "profile": "miyo",
        "actions": [{
            "id": "I01",
            "action": "link_to_moc",
            "target_moc": "Bare (MOC)",
            "target_moc_path": "Atlas/200 Maps/Bare (MOC).md",
            "anchor": {"type": "callout", "value": "[!video] Action Items"},
            "placement": "before",
            "line_to_add": "## Key Concepts\n\n- [[New Note]]",
        }],
    }
    jsonschema.validate(doc, schema)
    print("[PASS] schema: placement=before + multi-line line_to_add validates")


# ──────────────────────────────────────────────────────────────────────────────
# filter_missing_daily_notes (#37 / I38) — skip daily actions for absent notes
# ──────────────────────────────────────────────────────────────────────────────

_DAILY = "Calendar/301 Daily/2026-06-13.md"
_MISSING = "Calendar/301 Daily/2026-04-29.md"


def _log_action(path):
    return {"id": "I50", "action": "update_log_entry", "daily_note_path": path,
            "date": "2026-04-29", "content": "Morgen-Routine durchgezogen"}


def test_daily_action_kept_when_note_exists():
    """Daily note exists → update_log_entry is kept."""
    client = StubClient(notes={_DAILY: "# 2026-06-13\n\n## Daily Log\n"})
    acts = [_log_action(_DAILY)]
    kept, skipped = ir.filter_missing_daily_notes(acts, client)
    _must(len(kept) == 1 and not skipped, f"expected kept, got kept={kept} skipped={skipped}")
    print("[PASS] I38: daily action kept when the daily note exists")


def test_daily_action_skipped_when_note_missing():
    """Daily note absent (KadoNotFoundError) → action skipped, not emitted."""
    client = StubClient(notes={})  # _MISSING not registered → NOT_FOUND
    acts = [_log_action(_MISSING)]
    kept, skipped = ir.filter_missing_daily_notes(acts, client)
    _must(not kept and len(skipped) == 1,
          f"expected skipped, got kept={kept} skipped={skipped}")
    _must(skipped[0]["id"] == "I50", "wrong action skipped")
    print("[PASS] I38: daily action skipped when the daily note is missing")


def test_non_daily_actions_never_filtered():
    """link_to_moc / create_moc are kept regardless of daily-note existence."""
    client = StubClient(notes={})
    acts = [
        {"id": "I01", "action": "create_moc", "destination": "X/Y (MOC).md"},
        {"id": "I02", "action": "link_to_moc", "target_moc": "Z (MOC)"},
    ]
    kept, skipped = ir.filter_missing_daily_notes(acts, client)
    _must(len(kept) == 2 and not skipped, f"non-daily must be kept, got skipped={skipped}")
    print("[PASS] I38: non-daily actions are never filtered")


def test_filter_fail_open_without_client():
    """client=None (offline/test) → keep everything, skip nothing."""
    acts = [_log_action(_MISSING)]
    kept, skipped = ir.filter_missing_daily_notes(acts, None)
    _must(len(kept) == 1 and not skipped, "must fail open when client is None")
    print("[PASS] I38: fail-open when client is None")


# ──────────────────────────────────────────────────────────────────────────────
# T5.2 schema regression — honored anchor decomposition
#
# Guards the contract that _emit decomposes the Pass-1 anchor dict so that the
# action written to instructions.json has:
#   - anchor = {type, value} ONLY  (no placement, no new_section inside anchor)
#   - placement at TOP LEVEL on the action
#   - new_section at TOP LEVEL on the action
#
# The instructions.schema.json anchor def has additionalProperties:false with
# only {type, value} — any extra fields cause schema validation failure.
# ──────────────────────────────────────────────────────────────────────────────


def _instructions_schema() -> dict:
    import json
    return json.loads(
        (REPO_ROOT / "tomo" / "schemas" / "instructions.schema.json").read_text()
    )


def _make_confirmed_with_pass1_anchor(
    parent_moc_stem: str,
    parent_moc_path: str,
    anchor: dict,
) -> list[dict]:
    """Minimal confirmed item that drives _build_link_to_moc_actions with a Pass-1 anchor."""
    return [
        {
            "id": "S01",
            "approved": True,
            "action": "create_atomic_note",
            "title": "First Principles Thinking",
            "source_path": "100 Inbox/first-principles.md",
            "parent_mocs": [parent_moc_stem],
            "candidate_mocs": [
                {
                    "path": parent_moc_path,
                    "score": 0.75,
                    "pre_check": True,
                    "anchor": anchor,
                }
            ],
        }
    ]


def test_honored_anchor_schema_compliance():
    """T5.2 schema regression: a Pass-1 anchor with placement+new_section inside
    it must NOT appear verbatim in the emitted action's anchor field.

    Contract (instructions.schema.json):
      - anchor allows ONLY {type, value} (additionalProperties:false)
      - placement is a TOP-LEVEL field on the link_to_moc action
      - new_section is a TOP-LEVEL field on the link_to_moc action

    This test exercises the full emission path (_build_link_to_moc_actions +
    _strip_internal_link_fields) and validates the wire-ready action against the
    real instructions schema. It will FAIL if the raw Pass-1 anchor dict (with
    extra fields) is stamped into the action, or if the internal fit_confidence
    is not stripped before the wire.
    """
    import jsonschema

    schema = _instructions_schema()

    pass1_anchor = {
        "type": "callout",
        "value": "[!video] Action Items",
        "placement": "before",
        "new_section": "Reasoning",
    }
    moc_path = "Atlas/200 Maps/Philosophy (MOC).md"
    moc_stem = "Philosophy (MOC)"
    confirmed = _make_confirmed_with_pass1_anchor(moc_stem, moc_path, pass1_anchor)

    counter = [0]
    actions = ir._build_link_to_moc_actions(confirmed, counter)
    # Wire-hygiene (#68): fit_confidence is Tomo-internal; the real pipeline
    # strips it before emission. The schema forbids it
    # (additionalProperties:false), so the wire-valid action is the stripped one.
    ir._strip_internal_link_fields(actions)

    link_actions = [a for a in actions if a.get("action") == "link_to_moc"]
    _must(len(link_actions) == 1, f"expected 1 link_to_moc action, got {len(link_actions)}")

    a = link_actions[0]

    # Anchor must be type+value only — no extra fields.
    anchor = a["anchor"]
    _must(
        set(anchor.keys()) == {"type", "value"},
        f"anchor must have ONLY type+value, got keys: {set(anchor.keys())}",
    )
    _must(anchor["type"] == "callout", f"anchor type wrong: {anchor['type']!r}")
    _must(
        anchor["value"] == "[!video] Action Items",
        f"anchor value wrong: {anchor['value']!r}",
    )

    # placement and new_section are top-level wire fields; Hashi writes the
    # heading (spec 052 ADR-4). fit_confidence is stripped before the wire.
    _must(a.get("placement") == "before", f"top-level placement wrong: {a.get('placement')!r}")
    _must(a.get("new_section") == "Reasoning", f"new_section wrong: {a.get('new_section')!r}")
    _must(
        "fit_confidence" not in a,
        f"fit_confidence must be stripped before the wire, still present: {a.get('fit_confidence')!r}",
    )

    _must(
        a.get("line_to_add") == "- [[First Principles Thinking]]",
        f"line_to_add wrong: {a.get('line_to_add')!r}",
    )

    # The full instruction document must pass jsonschema validation.
    doc = {
        "schema_version": "5",
        "type": "tomo-instructions",
        "generated": "2026-06-15T00:00:00Z",
        "profile": "miyo",
        "actions": [a],
    }
    try:
        jsonschema.validate(instance=doc, schema=schema)
    except jsonschema.ValidationError as exc:
        _must(False, f"instructions.schema.json rejected the emitted action: {exc.message[:300]}")

    print("[PASS] honored anchor decomposed: anchor={type,value}, placement and new_section top-level, schema valid")


# ──────────────────────────────────────────────────────────────────────────────
# T5.3 — build-vs-render parity (ADR-4) + EC-2 template heading-fit
# ──────────────────────────────────────────────────────────────────────────────

# A template body with headings and a footer callout but NO editable callout.
# This fixture drives both parity and EC-2 tests.
_HEADING_TEMPLATE_BODY = """\
# Decision Making (MOC)

## Overview
Some intro.

## Key Concepts
- existing bullet

> [!video] Action Items
> - watch this
"""

# Editable callout set that does NOT include "video" (a footer marker),
# so the template has no editable callout → heading fallback is triggered.
_HEADING_TEMPLATE_CALLOUTS = ["connect", "blocks", "anchor"]


def test_moc_structure_parse_headings_agrees_with_render_fallback():
    """T5.3 / ADR-4: moc_structure.parse_headings on the template body returns
    the same two headings that the render-time fallback sees, AND the render
    path selects 'Key Concepts' (preferred set beats earlier 'Overview').

    This pins build-vs-render parity: if the two parsers ever diverge, this
    test fails at the moc_structure assertion before the render assertion.
    """
    # Build-time parse via the shared lib.
    headings = moc_structure.parse_headings(_HEADING_TEMPLATE_BODY, ir.FOOTER_CALLOUTS)
    texts = [h["text"] for h in headings]
    _must(
        texts == ["Overview", "Key Concepts"],
        f"moc_structure.parse_headings should yield exactly ['Overview', 'Key Concepts'], "
        f"got {texts!r}",
    )

    # Render-time: a MOC with this body goes through resolve_section_names.
    path = "Atlas/200 Maps/Decision Making (MOC).md"
    client = StubClient(notes={path: _HEADING_TEMPLATE_BODY})
    actions = [_link_action("Decision Making (MOC)", path)]
    n = ir.resolve_section_names(actions, client, _HEADING_TEMPLATE_CALLOUTS)
    a = actions[0]
    _must(n == 1, f"expected 1 resolution, got {n}")
    _must(
        a["anchor"]["type"] == "heading",
        f"expected heading anchor, got {a['anchor']['type']!r}",
    )
    _must(
        a["anchor"]["value"] == "Key Concepts",
        f"expected 'Key Concepts' (preferred beats 'Overview'), got {a['anchor']['value']!r}",
    )
    print("[PASS] T5.3/ADR-4: moc_structure parse agrees with render fallback; 'Key Concepts' selected")


def test_ec2_template_heading_fit_resolves_via_shared_parser():
    """T5.3 / EC-2: an in-set create_moc whose target MOC doesn't exist yet
    resolves heading-fit via the template body through _resolve_from_template.

    The template has headings but NO editable callout — so the callout tier
    misses and the heading fallback fires, selecting 'Key Concepts'.
    """
    template_path = "Atlas/900 Templates/t_decision_moc.md"
    moc_path = "Atlas/200 Maps/Decision Making (MOC).md"
    client = StubClient(
        notes={template_path: _HEADING_TEMPLATE_BODY},
        names={"t_decision_moc.md": template_path},
    )
    actions = [
        {
            "id": "I01",
            "action": "create_moc",
            "title": "Decision Making (MOC)",
            "destination": moc_path,
            "template": "t_decision_moc.md",
        },
        {
            "id": "I10",
            "action": "link_to_moc",
            "target_moc": "Decision Making (MOC)",
            "target_moc_path": moc_path,
            "anchor": _callout_anchor(),
            "placement": "inside",
            "line_to_add": "- [[Eisenhower Matrix]]",
        },
    ]
    n = ir.resolve_section_names(actions, client, _HEADING_TEMPLATE_CALLOUTS)
    a = actions[1]
    _must(n == 1, f"expected 1 resolution, got {n}")
    _must(
        a["anchor"]["type"] == "heading",
        f"expected heading anchor from template, got {a['anchor']['type']!r}",
    )
    _must(
        a["anchor"]["value"] == "Key Concepts",
        f"expected 'Key Concepts' from template heading fallback, got {a['anchor']['value']!r}",
    )
    _must(
        a["placement"] == "after",
        f"expected placement=after for heading anchor, got {a['placement']!r}",
    )
    print("[PASS] T5.3/EC-2: in-set create_moc template heading-fit resolves to 'Key Concepts'")


# ──────────────────────────────────────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────────────────────────────────────

def main() -> None:
    test_tier1_existing_moc_resolves_to_blocks()
    test_tier2_in_set_create_moc_falls_back_to_template()
    test_tier2_cache_reads_template_once_for_many_links()
    test_no_template_no_fallback_stays_null()
    test_no_in_set_create_moc_stays_null()
    test_pre_set_anchor_value_is_preserved()
    test_heading_anchor_skipped_line_anchor_resolved()
    test_heading_fallback_when_no_editable_callout()
    test_editable_callout_wins_over_heading()
    test_new_section_before_footer_when_nothing_else_fits()
    test_nothing_anchorable_stays_null()
    test_title_only_moc_takes_the_entry_below_the_title()
    test_tier4_last_body_line_when_only_prose()
    test_before_multiline_validates_against_schema()
    test_honored_anchor_schema_compliance()
    test_daily_action_kept_when_note_exists()
    test_daily_action_skipped_when_note_missing()
    test_non_daily_actions_never_filtered()
    test_filter_fail_open_without_client()
    test_paired_delete_default_emits_for_each_origin()
    test_keep_source_suppresses_paired_delete()
    test_skipped_delete_source_still_works()
    test_audio_peer_is_not_paired_deleted_via_source()
    test_moc_structure_parse_headings_agrees_with_render_fallback()
    test_ec2_template_heading_fit_resolves_via_shared_parser()
    print("\nAll tests passed.")


if __name__ == "__main__":
    main()
