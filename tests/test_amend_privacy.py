#!/usr/bin/env python3
# version: 0.1.3
"""test_amend_privacy.py — No note text in the output of amend-instructions.py (spec 051 T2.3).

CON-5 / F4-AC8: script stdout and stderr carry paths, states and the
allowlisted fields only. One walk runs every subcommand the way the
note-amend skill does and reaches every answered state:
- drafts;
- new, ok and each refusal;
- stage, ok and each finding;
- deliver: delivered, changed, refused unreadable, refused check, failed
  kado_config / instructions_md, exists frozen and not frozen, --restem;
- a replace;
- drop: an abort, after a landed step, unknown, stale.
It runs on a fake vault whose request, headings, note body, far-away note
text and new text each carry their own marker. A list of bad invocations,
each with a marker in its arguments, must echo none.

USER_TEXT_FIELDS names every stdout field that carries user text by design,
with the marker kinds it may carry and why. The walk asserts:
- no marker on stderr, ever;
- no marker in stdout once the named fields are taken out;
- a named field carries only its own kinds;
- every named field really carried its marker (no stale entry);
- findings[].detail and fix have their fixed, text-free shape.

Tomo's files are checked as well:
- after every call, each file under tomo-tmp/ carries only the kinds its name
  allows (FILE_KINDS). The far marker is allowed in a walk-written draft.md
  alone, so no full copy of the note is at rest;
- the inbox files carry no old note text;
- the stage is gone after deliver, drop and abort.

Runs in tmp_path; the script is loaded in-process with KadoClient replaced by
tests/note_fake_vault.NoteFakeVault. Never a live vault.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = TESTS_DIR.parent / "tomo" / "scripts"
SCHEMAS_DIR = TESTS_DIR.parent / "tomo" / "schemas"
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(TESTS_DIR))

import note_fake_vault as nfv  # noqa: E402
from lib import amend_meta, amend_target  # noqa: E402
from lib.kado_client import KadoConnectionError, KadoError  # noqa: E402

# One marker per kind of user text; lowercase and `_`, so valid in paths and headings.
MARKERS = {
    "request": "zzpriv_req_51a",
    "heading": "zzpriv_hdg_51a",
    "note": "zzpriv_note_51a",
    "far": "zzpriv_far_51a",
    "new": "zzpriv_new_51a",
}
KIND_OF = {"req": "request", "hdg": "heading", "note": "note", "far": "far", "new": "new"}
MARKER_RE = re.compile(r"zzpriv_(req|hdg|note|far|new)_51a")
REQ, HDG, NOTE, FAR, NEW = (MARKERS[k] for k in ("request", "heading", "note", "far", "new"))

# (subcommand, field) -> (marker kinds it may carry, why).
# Field syntax: dotted keys, `[]` walks a list.
USER_TEXT_FIELDS = {
    ("drafts", "drafts[].target"):
        ({"request"}, "the skill offers each kept draft by the note it amends (F6-AC2)"),
    ("drafts", "drafts[].anchor"):
        ({"heading"}, "and by the heading it amends, so the user can tell drafts apart"),
    ("new", "target"):
        ({"request"}, "echoes the note the draft amends, for the user to confirm"),
    ("new", "anchor"):
        ({"heading"}, "the heading as Hashi resolves it, the note's own text"),
    ("new", "headings[].text"):
        ({"heading"}, "anchor-missing lists the note's headings so the user can pick one (F2-AC3)"),
    ("new", "occurrences[].text"):
        ({"heading"}, "anchor-duplicate names each occurrence so the user can pick one (F2-AC4)"),
    ("stage", "target"):
        ({"request"}, "the approval prompt names the note the view changes"),
    ("stage", "anchor"):
        ({"heading"}, "and the heading the view changes"),
    ("deliver", "target"):
        ({"request"}, "delivered and refused-check name the note, for the report and the fix"),
    ("deliver", "anchor"):
        ({"heading"}, "delivered and refused-check name the heading, for the report and the fix"),
}

# File name under tomo-tmp/ -> marker kinds it may hold; any other name holds none.
FILE_KINDS = {
    "section.md": {"heading", "note"},                     # the section plus its neighbours
    "draft.md": {"new", "note", "far"},                    # written by the walk (the skill)
    "view.md": {"request", "heading", "note", "new"},      # header line + diff with context
    "payloads.json": {"request", "heading", "new"},        # the two inbox texts: no old text
    "meta.json": {"request", "heading"},                   # target and anchor, never text
}
INBOX_KINDS = {"request", "heading", "new"}

FINDING_CHECKS = ("blank", "already-present", "heading-level", "open-fence", "templater")
DETAIL_RE = re.compile(rf"({'|'.join(FINDING_CHECKS)}) at draft line \d+")
FIXES = {"Write the text to add.", "The text is already in the note.",
         "Use a deeper heading level than the anchor.", "Close the code fence.",
         "Remove the Templater syntax."}
ALL_PROBLEMS = ("in-inbox", "unreadable", "anchor-missing", "anchor-duplicate",
                "anchor-templater", "marked-section", "replace-unavailable")

INBOX = "100 Inbox/"
TARGET = f"Atlas/{REQ}/Ikigai.md"
DUP = f"Atlas/{REQ}/Dup.md"
MARKED = f"Atlas/{REQ}/Marked.md"
ANCHOR = f"Hintergrund {HDG}"
NOTE_TEXT = f"""---
title: Ikigai {NOTE}
---
# Ikigai {HDG}

Intro text {FAR}.

## Zusammenfassung {HDG}
Summary body {NOTE}.

## {ANCHOR}
Background body {NOTE}.

### Diagramm {HDG}
Diagram body {NOTE}.

## Kritik {HDG}
Critique body {NOTE}.

## Quellen {HDG}
Sources body {FAR}.
"""
DUP_TEXT = f"# Dup {HDG}\n\n## Twice {HDG}\nOne {NOTE}.\n\n## Twice {HDG}\nTwo {NOTE}.\n"
MARKED_TEXT = f"# Review {HDG}\n\n## Week {HDG}\n%% tomo:week %%\nDone {NOTE}.\n"
CONFIG = 'profile: "miyo"\nconcepts:\n  inbox: "100 Inbox/"\n'

GOOD_DRAFT = f"Origin of the diagram {NEW}.\n"
PRESENT_DRAFT = f"Background body {NOTE}.\n"
FAR_DRAFT = f"Sources body {FAR}.\n"
STRUCTURE_DRAFT = (f"Text {NEW}.\n## Heading {NEW}\n<% tp.date.now() + \"{NEW}\" %>\n"
                   f"```\nopen fence {NEW}\n")
STALE_STEM = "2026-12-22_080000"
CORRUPT_META = json.dumps({"stem": STALE_STEM, "target": TARGET, "anchor": ANCHOR, "kind": 5})


def _load():
    spec = importlib.util.spec_from_file_location("amend_instructions",
                                                  SCRIPTS_DIR / "amend-instructions.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _kinds(text: str) -> set[str]:
    return {KIND_OF[m] for m in MARKER_RE.findall(text)}


def _take(node, parts: list[str]) -> list:
    """Return the values at a field path and blank them in place."""
    if not parts or not isinstance(node, dict):
        return []
    key, many = parts[0].removesuffix("[]"), parts[0].endswith("[]")
    if key not in node:
        return []
    if len(parts) == 1:
        value = node[key]
        node[key] = [] if many else ""
        return list(value) if many else [value]
    children = node[key] if many else [node[key]]
    return [v for child in children for v in _take(child, parts[1:])]


class Walk:
    """Runs the script in-process; keeps every call's output and the tomo-tmp/ leaks after it."""

    def __init__(self, capsys, mod, root: Path, vault):
        self.capsys, self.mod, self.root, self.vault = capsys, mod, root, vault
        self.calls, self.bad_calls, self.gone, self.section_text = [], [], {}, ""

    def _call(self, argv: list[str]) -> dict:
        try:
            rc = self.mod.main(argv)
        except SystemExit as exc:
            rc = exc.code
        out, err = self.capsys.readouterr()
        return {"sub": argv[0], "argv": argv, "rc": rc, "stdout": out, "stderr": err,
                "tmp_leaks": self._tmp_leaks()}

    def _tmp_leaks(self) -> list:
        leaks = []
        for path in sorted((self.root / "tomo-tmp").rglob("*")):
            if path.is_file():
                extra = _kinds(path.read_text(encoding="utf-8", errors="replace")) \
                    - FILE_KINDS.get(path.name, set())
                if extra:
                    leaks.append((str(path.relative_to(self.root)), sorted(extra)))
        return leaks

    def run(self, *argv: str) -> tuple[int, dict | None]:
        call = self._call(list(argv))
        self.calls.append(call)
        return call["rc"], (json.loads(call["stdout"]) if call["stdout"].strip() else None)

    def run_bad(self, *argv: str) -> int:
        """A bad invocation: no JSON on stdout, so it is kept apart."""
        call = self._call(list(argv))
        self.bad_calls.append(call)
        return call["rc"]

    # helpers of the flow
    def stage_path(self, stem: str) -> Path:
        return amend_meta.stage_dir(self.root, stem)

    def draft(self, stem: str, text: str) -> None:
        (self.stage_path(stem) / "draft.md").write_text(text, encoding="utf-8")

    def inbox_paths(self, stem: str) -> dict:
        return amend_meta.step_targets(amend_meta.read_meta(self.stage_path(stem)))

    def new(self, *extra: str, target: str = TARGET, anchor: str = ANCHOR) -> str:
        rc, out = self.run("new", "--target", target, "--anchor", anchor, *extra)
        assert rc == 0 and out["status"] == "ok", out
        return out["stem"]

    def record_gone(self, label: str, stem: str) -> None:
        view = amend_meta.stage_root(self.root) / "view.md"
        self.gone[label] = (self.stage_path(stem).exists(), view.exists())


class _Clock(datetime):
    """Each stage draws its stem a minute after the last, so no stem repeats in a fast walk."""

    _ticks = 0

    @classmethod
    def now(cls, tz=None):
        cls._ticks += 1
        return datetime(2026, 12, 23, 9, 0, 0) + timedelta(minutes=cls._ticks)


@pytest.fixture
def walk(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(amend_meta, "datetime", _Clock)
    monkeypatch.setattr(_Clock, "_ticks", 0)  # a class attribute: restart the stems per test
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "vault-config.yaml").write_text(CONFIG, encoding="utf-8")
    vault = nfv.NoteFakeVault({TARGET: NOTE_TEXT, DUP: DUP_TEXT, MARKED: MARKED_TEXT})
    mod = _load()
    monkeypatch.setattr(mod, "KadoClient", vault)
    w = Walk(capsys, mod, tmp_path, vault)
    assert w.run("drafts")[0] == 0
    _new_refusals(w, monkeypatch, tmp_path)
    stem_a = _stage_findings(w)
    _deliver_every_answer(w, stem_a)
    _exists_then_restem(w)
    _kado_config_failure(w, monkeypatch)
    _replace(w, monkeypatch, tmp_path)
    _drops(w)
    _bad_invocations(w)
    _unusable_config_and_local_io(w, monkeypatch)
    return w


def _v4_schema(monkeypatch, root: Path) -> None:
    """A schema dir whose replace_section lacks expected_section_sha256 (the wire before v5)."""
    schema = json.loads((SCHEMAS_DIR / "instructions.schema.json").read_text(encoding="utf-8"))
    schema["$defs"]["replace_section"]["properties"].pop("expected_section_sha256")
    folder = root / "schemas-v4"
    folder.mkdir(exist_ok=True)
    (folder / "instructions.schema.json").write_text(json.dumps(schema), encoding="utf-8")
    monkeypatch.setattr(amend_target, "_schemas_dir", lambda: folder)


def _v5_schema(monkeypatch, root: Path) -> None:
    schema = json.loads((SCHEMAS_DIR / "instructions.schema.json").read_text(encoding="utf-8"))
    schema["$defs"]["replace_section"]["properties"]["expected_section_sha256"] = {
        "type": "string", "pattern": "^[0-9a-f]{64}$"}
    folder = root / "schemas-v5"
    folder.mkdir(exist_ok=True)
    (folder / "instructions.schema.json").write_text(json.dumps(schema), encoding="utf-8")
    monkeypatch.setattr(amend_target, "_schemas_dir", lambda: folder)


def _refused(w: Walk, problem: str, target: str, anchor: str, kind: str = "insert") -> None:
    rc, out = w.run("new", "--target", target, "--anchor", anchor, "--kind", kind)
    assert rc == 0 and out["status"] == "refused" and out["problems"] == [problem], out


def _new_refusals(w: Walk, monkeypatch, root: Path) -> None:
    _refused(w, "in-inbox", f"{INBOX}{REQ}.md", ANCHOR)
    _refused(w, "unreadable", f"Atlas/{REQ}/Gone.md", ANCHOR)
    _refused(w, "anchor-missing", TARGET, f"Typo {REQ}")
    _refused(w, "anchor-duplicate", DUP, f"Twice {HDG}")
    _refused(w, "anchor-templater", TARGET, f"<% {REQ} %>")
    _refused(w, "marked-section", MARKED, f"Week {HDG}")
    shipped = amend_target._schemas_dir
    _v4_schema(monkeypatch, root)
    _refused(w, "replace-unavailable", TARGET, ANCHOR, kind="replace")
    monkeypatch.setattr(amend_target, "_schemas_dir", shipped)
    w.vault.fail[("read_note", TARGET)] = KadoConnectionError(f"unreachable {NOTE}")
    rc, out = w.run("new", "--target", TARGET, "--anchor", ANCHOR, "--kind", "insert")
    assert rc == 1 and out is None
    w.vault.fail.clear()


def _stage_findings(w: Walk) -> str:
    stem = w.new("--kind", "insert")
    w.section_text = (w.stage_path(stem) / "section.md").read_text(encoding="utf-8")
    assert w.run("drafts")[0] == 0
    for draft, checks in ((None, ["blank"]), (PRESENT_DRAFT, ["already-present"]),
                          (STRUCTURE_DRAFT, ["heading-level", "open-fence", "templater"])):
        if draft is not None:
            w.draft(stem, draft)
        rc, out = w.run("stage", "--stem", stem)
        assert rc == 0 and out["status"] == "refused", out
        assert [f["check"] for f in out["check"]["findings"]] == checks
    w.draft(stem, GOOD_DRAFT)
    rc, out = w.run("stage", "--stem", stem, "--placement", "before")
    assert rc == 0 and out["status"] == "ok", out
    return stem


def _deliver_every_answer(w: Walk, stem: str) -> None:
    vault = w.vault
    del vault.files[TARGET]
    assert w.run("deliver", "--stem", stem)[1] == {"status": "refused", "problems": ["unreadable"],
                                                   "frozen": False, "stem": stem}
    vault.files[TARGET] = NOTE_TEXT + f"\nAppended {NOTE}.\n"
    assert w.run("deliver", "--stem", stem)[1] == {"status": "changed", "frozen": False,
                                                   "stem": stem}
    vault.files[TARGET] = NOTE_TEXT
    w.draft(stem, FAR_DRAFT)
    rc, out = w.run("deliver", "--stem", stem)
    assert rc == 0 and out["status"] == "refused" and out["check"]["ok"] is False, out
    vault.fail[("read_note", TARGET)] = KadoConnectionError(f"unreachable {NOTE}")
    assert w.run("deliver", "--stem", stem) == (1, None)
    vault.fail.clear()
    w.draft(stem, GOOD_DRAFT)
    assert w.run("stage", "--stem", stem)[0] == 0
    md_path = w.inbox_paths(stem)["instructions_md"]
    vault.fail[("write_note", md_path)] = KadoConnectionError(f"503 {NOTE}")
    rc, out = w.run("deliver", "--stem", stem)
    assert rc == 1 and out == {"status": "failed", "step": "instructions_md", "stem": stem}
    vault.fail.clear()
    rc, out = w.run("drafts")
    assert rc == 0 and out["drafts"][0]["frozen"] is True
    assert w.run_bad("stage", "--stem", stem) == 2
    assert w.run_bad("deliver", "--stem", stem, "--restem") == 2
    vault.files[md_path] = f"someone else's note {NOTE}\n"
    rc, out = w.run("deliver", "--stem", stem)
    assert rc == 3 and out["status"] == "exists" and out["frozen"] is True, out
    del vault.files[md_path]
    rc, out = w.run("deliver", "--stem", stem)
    assert rc == 0 and out["status"] == "delivered", out
    w.record_gone("delivered", stem)


def _exists_then_restem(w: Walk) -> None:
    stem = w.new("--kind", "insert")
    w.draft(stem, GOOD_DRAFT)
    assert w.run("stage", "--stem", stem)[0] == 0
    w.vault.files[w.inbox_paths(stem)["instructions_json"]] = b"{}"
    rc, out = w.run("deliver", "--stem", stem)
    assert rc == 3 and out["status"] == "exists" and out["frozen"] is False, out
    rc, out = w.run("deliver", "--stem", stem, "--restem")
    assert rc == 0 and out["status"] == "delivered", out
    w.record_gone("restemmed", stem)


def _kado_config_failure(w: Walk, monkeypatch) -> None:
    stem = w.new("--kind", "insert")
    w.draft(stem, GOOD_DRAFT)

    def no_kado():
        raise KadoError(f"no URL for {NOTE}")

    monkeypatch.setattr(w.mod, "KadoClient", no_kado)
    rc, out = w.run("deliver", "--stem", stem)
    assert rc == 1 and out == {"status": "failed", "step": "kado_config", "stem": stem}
    monkeypatch.setattr(w.mod, "KadoClient", w.vault)
    assert w.run("drop", "--stem", stem)[1]["removed"] is True


def _replace(w: Walk, monkeypatch, root: Path) -> None:
    _v5_schema(monkeypatch, root)
    stem = w.new("--kind", "replace")
    w.draft(stem, GOOD_DRAFT)
    assert w.run_bad("stage", "--stem", stem, "--placement", "inside") == 2
    rc, out = w.run("stage", "--stem", stem)
    assert rc == 0 and out["status"] == "ok", out
    rc, out = w.run("deliver", "--stem", stem)
    assert rc == 0 and out["status"] == "delivered", out
    w.record_gone("replace-delivered", stem)


def _drops(w: Walk) -> None:
    stem = w.new("--kind", "insert")
    w.draft(stem, GOOD_DRAFT)
    assert w.run("stage", "--stem", stem)[1]["status"] == "ok"
    rc, out = w.run("drop", "--stem", stem)
    assert rc == 0 and out["removed"] is True and out["steps_done"] == out["landed"] == []
    w.record_gone("aborted", stem)
    stem = w.new("--kind", "insert")
    w.draft(stem, GOOD_DRAFT)
    paths = w.inbox_paths(stem)
    w.vault.fail[("write_note", paths["instructions_md"])] = KadoConnectionError(f"503 {NOTE}")
    assert w.run("deliver", "--stem", stem)[0] == 1
    w.vault.fail.clear()
    rc, out = w.run("drop", "--stem", stem)
    assert rc == 0 and out["landed"] == [paths["instructions_json"]], out
    w.record_gone("dropped-after-landing", stem)
    rc, out = w.run("drop", "--stem", "2000-01-01_000000")
    assert rc == 0 and out["removed"] is False
    stale = amend_meta.stage_root(w.root) / STALE_STEM
    stale.mkdir(parents=True)
    (stale / "meta.json").write_text(CORRUPT_META, encoding="utf-8")
    rc, out = w.run("drafts")
    assert rc == 0 and out["stale"] == [STALE_STEM] and out["drafts"] == []
    assert w.run_bad("stage", "--stem", STALE_STEM) == 2
    rc, out = w.run("drop", "--stem", STALE_STEM)
    assert rc == 0 and out["removed"] is True
    w.record_gone("stale-dropped", STALE_STEM)


def _bad_invocations(w: Walk) -> None:
    """Each bad invocation carries a marker in its arguments; exit 2, no JSON."""
    for argv in (
        ("new", "--target", f"Atlas/{REQ}.txt", "--anchor", ANCHOR, "--kind", "insert"),
        ("new", "--target", f"/abs/{REQ}.md", "--anchor", ANCHOR, "--kind", "insert"),
        ("stage", "--stem", "2000-01-01_000000"),
        ("stage", "--stem", f"../{REQ}"),
        ("deliver", "--stem", f"../{REQ}"),
        ("drop", "--stem", f"../{REQ}"),
    ):
        assert w.run_bad(*argv) == 2, argv


# A config whose YAML breaks on a line that carries a marker; yaml's error quotes that line.
BROKEN_CONFIG = f'profile: "miyo"\nconcepts:\n  inbox: "100 Inbox/"\n  x: [{REQ} {NOTE}\n'


def _unusable_config_and_local_io(w: Walk, monkeypatch) -> None:
    """The ConfigError and OSError handlers: exit 2, no JSON, and the cause's text stays off stderr."""
    config = w.root / "config" / "vault-config.yaml"
    config.write_text(BROKEN_CONFIG, encoding="utf-8")
    assert w.run_bad("new", "--target", TARGET, "--anchor", ANCHOR, "--kind", "insert") == 2
    config.write_text(CONFIG, encoding="utf-8")

    def disk_full(path, text):
        raise OSError(28, f"No space left writing {NOTE}", f"tomo-tmp/amend/{REQ}")

    monkeypatch.setattr(amend_meta, "atomic_write_text", disk_full)
    assert w.run_bad("new", "--target", TARGET, "--anchor", ANCHOR, "--kind", "insert") == 2


def _handler(stderr: str) -> str:
    """Which exit-2 handler of main() wrote a stderr line."""
    for prefix, name in (("config unusable", "config"), ("local I/O failed", "local-io"),
                         ("stage unusable", "stage")):
        if stderr.startswith(f"amend-instructions: {prefix}"):
            return name
    return "usage"


# ── output audit ─────────────────────────────────────────────────────────


def _label(call: dict) -> str:
    return f"{call['sub']} (exit {call['rc']})"


def _named(call: dict) -> dict:
    return {f: kinds for (sub, f), (kinds, _) in USER_TEXT_FIELDS.items() if sub == call["sub"]}


def _payload(call: dict) -> dict:
    return json.loads(call["stdout"]) if call["stdout"].strip() else {}


def _audit(call: dict) -> tuple[dict, str]:
    """Return {field: kinds seen} and stdout with every named field taken out."""
    rest, seen = copy.deepcopy(_payload(call)), {}
    for field in _named(call):
        values = _take(rest, field.split("."))
        seen[field] = set().union(*(_kinds(str(v)) for v in values)) if values else set()
    return seen, json.dumps(rest, ensure_ascii=False)


def _answer(call: dict) -> tuple:
    """The answered state of a call: subcommand, status and what tells the states apart."""
    out = _payload(call)
    status = out.get("status")
    if call["sub"] == "new" and status == "refused":
        return ("new", status, out["problems"][0])
    if call["sub"] == "deliver" and status == "refused":
        return ("deliver", status, "check" if "check" in out else out["problems"][0])
    if status == "failed":
        return ("deliver", status, out["step"])
    if status == "exists":
        return ("deliver", status, out["frozen"])
    if call["sub"] == "drop":
        return ("drop", status, out["removed"])
    return (call["sub"], status)


# ── assertions ───────────────────────────────────────────────────────────


def test_the_walk_reaches_every_subcommand_and_answered_state(walk):
    answers = {_answer(c) for c in walk.calls if c["stdout"].strip()}
    assert answers == {
        ("drafts", "ok"), ("new", "ok"), *{("new", "refused", p) for p in ALL_PROBLEMS},
        ("stage", "ok"), ("stage", "refused"),
        ("deliver", "delivered"), ("deliver", "changed"), ("deliver", "refused", "unreadable"),
        ("deliver", "refused", "check"), ("deliver", "failed", "kado_config"),
        ("deliver", "failed", "instructions_md"), ("deliver", "exists", True),
        ("deliver", "exists", False), ("drop", "ok", True), ("drop", "ok", False),
    }
    checks = {f["check"] for c in walk.calls for f in _payload(c).get("check", {}).get("findings", [])}
    assert checks == set(FINDING_CHECKS)


def test_no_marker_on_stderr_of_any_call(walk):
    calls = walk.calls + walk.bad_calls
    leaks = [(_label(c), sorted(_kinds(c["stderr"]))) for c in calls if _kinds(c["stderr"])]
    assert leaks == []


def test_bad_invocations_echo_no_marker(walk):
    assert {_handler(c["stderr"]) for c in walk.bad_calls} == {"usage", "config", "local-io", "stage"}
    assert {c["rc"] for c in walk.bad_calls} == {2}
    leaks = [(_label(c), c["argv"], sorted(_kinds(c["stdout"] + c["stderr"])))
             for c in walk.bad_calls if _kinds(c["stdout"] + c["stderr"])]
    assert leaks == []
    assert [c["argv"] for c in walk.bad_calls if c["stdout"].strip()] == []


def test_no_marker_in_stdout_outside_the_named_fields(walk):
    leaks = []
    for call in walk.calls:
        leftover = _audit(call)[1]
        if _kinds(leftover):
            leaks.append((_label(call), sorted(_kinds(leftover)), leftover))
    assert leaks == []


def test_named_fields_carry_only_their_own_kinds(walk):
    wrong = []
    for call in walk.calls:
        allowed = _named(call)
        for field, seen in _audit(call)[0].items():
            if seen - allowed[field]:
                wrong.append((_label(call), field, sorted(seen - allowed[field])))
    assert wrong == []


def test_every_named_field_carried_its_marker(walk):
    """A named field the walk never fills is either stale or untested: both fail."""
    used = {(call["sub"], field) for call in walk.calls
            for field, seen in _audit(call)[0].items() if seen}
    assert sorted(set(USER_TEXT_FIELDS) - used) == []


def test_user_text_fields_give_kinds_and_a_reason_each():
    assert all(kinds and reason.strip() for kinds, reason in USER_TEXT_FIELDS.values())


def test_findings_detail_and_fix_have_their_fixed_text_free_shape(walk):
    """detail names the class and a draft line number; fix is one of five sentences."""
    findings = [f for c in walk.calls for f in _payload(c).get("check", {}).get("findings", [])]
    assert findings
    assert [f["detail"] for f in findings if not DETAIL_RE.fullmatch(f["detail"])] == []
    assert [f["detail"] for f in findings if not f["detail"].startswith(f["check"] + " ")] == []
    assert {f["fix"] for f in findings} - FIXES == set()


def test_no_marker_in_tomos_files_beyond_their_kinds_after_any_call(walk):
    """meta.json holds only target and anchor; no file but a walk-written draft.md holds far note text."""
    leaks = [(_label(c), c["tmp_leaks"]) for c in walk.calls + walk.bad_calls if c["tmp_leaks"]]
    assert leaks == []


def test_inbox_files_carry_no_old_note_text(walk):
    written = [p for p in walk.vault.writes if p.startswith(INBOX)]
    assert len(written) == 7, written  # A, restemmed B and replace D in full; F's json only
    wrong = [(p, sorted(_kinds(walk.vault.text(p)) - INBOX_KINDS)) for p in written
             if _kinds(walk.vault.text(p)) - INBOX_KINDS]
    assert wrong == []
    assert all(NEW in walk.vault.text(p) for p in written if p.endswith(".md"))


def test_the_stage_is_gone_after_deliver_drop_and_abort(walk):
    gone = (False, False)
    assert walk.gone == {"delivered": gone, "restemmed": gone, "replace-delivered": gone,
                         "aborted": gone, "dropped-after-landing": gone, "stale-dropped": gone}
    root = amend_meta.stage_root(walk.root)
    assert sorted(p.name for p in root.iterdir()) == []


def test_every_marker_reached_the_script(walk):
    """The fixture is live: each kind was read or written by the script, not just placed."""
    named = [v for c in walk.calls for field in _named(c)
             for v in _take(copy.deepcopy(_payload(c)), field.split("."))]
    assert {"request", "heading"} <= set().union(*(_kinds(str(v)) for v in named))
    assert NOTE in walk.section_text and FAR not in walk.section_text, "section.md is the section only"
    assert ("read_note", TARGET) in walk.vault.events and FAR in walk.vault.text(TARGET), \
        "the far marker was in the note the fake served"
    inbox_md = [walk.vault.text(p) for p in walk.vault.writes if p.endswith("_instructions.md")]
    assert any(NEW in text for text in inbox_md)
    refused = [c for c in walk.calls if _answer(c) == ("deliver", "refused", "check")]
    assert [f["check"] for f in _payload(refused[0])["check"]["findings"]] == ["already-present"]
