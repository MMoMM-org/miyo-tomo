# version: 0.13.1
"""render_helpers.py — pure, cross-module primitives for instruction rendering.

Extracted from instruction-render.py (#42, D-07 Constitution L2 split). Holds the
tiny stem helpers used by every render submodule (render_actions, render_md,
render_resolve) and the orchestrator, plus the backtick-safe code constructs
(`fence_for`, `code_span`) that render_md and note-instructions wrap user text
in. Pure string ops — no Kado, no I/O, no dependency on any other render
module (keeps the module graph a DAG).
"""
from __future__ import annotations

import re

from lib.file_extensions import KNOWN_FILE_EXTENSIONS


def _longest_backtick_run(text: str) -> int:
    return max((len(run) for run in re.findall(r"`+", text)), default=0)


def fence_for(text: str) -> str:
    """The code-fence delimiter that no backtick run in `text` can close early.

    One backtick longer than the longest run in the text, at least four, so a
    fenced block inside the text stays inside the outer fence.
    """
    return "`" * max(4, _longest_backtick_run(text) + 1)


def code_span(text: str) -> str:
    """`text` as one inline code span, whatever backticks it holds.

    The delimiter is one backtick longer than the longest run inside the
    text; a text that starts or ends with a backtick, or that both starts and
    ends with a space, is padded with one space on each side, which CommonMark
    strips again on render. An empty text renders as "` `" — "``" would be two
    literal backticks, not a span; all-space content is never stripped.
    """
    delimiter = "`" * (_longest_backtick_run(text) + 1)
    if not text:
        text = " "
    elif (
        text.startswith("`") or text.endswith("`")
        or (text[0] == " " and text[-1] == " " and text.strip(" "))
    ):
        text = f" {text} "
    return f"{delimiter}{text}{delimiter}"


def _stem(path: str | None) -> str:
    """Extract the bare note stem from a path (no folder, no .md)."""
    if not path:
        return ""
    p = path.rsplit("/", 1)[-1]
    if p.endswith(".md"):
        p = p[:-3]
    return p


def _moc_stem(name: str | None) -> str:
    """Normalise a MOC reference to its bare stem."""
    return _stem(name)


def exact_stem_paths(hits: list[dict], stem: str) -> list[str]:
    """Paths of the `.md` search hits whose file stem is exactly `stem`, in hit order."""
    return [
        h["path"] for h in hits or []
        if (h.get("path") or "").endswith(".md") and _stem(h["path"]) == stem
    ]


def resolve_source_path(
    item_key: str | None, source_path: str | None, inbox_path: str
) -> str:
    """The vault-relative path of an inbox item's source note.

    `item_key` IS that path, verbatim (spec 034 ADR-1), so when it is present
    there is nothing to derive. `source_path` is display text (ADR-2) — a bare
    filename — and reconstructing a path from it can only assume the inbox
    root. That assumption held while discovery was `depth=1`; once discovery
    became recursive it stopped holding, which is why the key exists.

    The reconstruction remains as the fallback so a suggestions document
    produced before spec 034 (every item of which did sit at the inbox root)
    still renders. It is a fallback, never a preference.

    Returns "" when there is nothing to address.
    """
    if item_key:
        return item_key
    if not source_path:
        return ""
    if "/" in source_path:
        return source_path
    return f"{(inbox_path or '').rstrip('/')}/{source_path}"


def names_its_note(item_key: str | None, source_path: str | None) -> bool:
    """Whether `resolve_source_path` returns the note's own path and not one made up from its name.

    A made-up path can be that of a namesake, so nothing may be deleted by it (spec 052).
    """
    return "/" in (item_key or source_path or "") or (item_key or "").endswith(".md")


def _ensure_md_extension(path: str | None) -> str | None:
    """Append `.md` to a wikilink-derived path unless it already names a file.

    Wikilink-derived paths come in three shapes:
      1. bare stem (`FooBar`)            — atomic note  → append `.md`
      2. dotted note name (`Foo.Bar`)    — atomic note  → append `.md`
      3. file with extension (`X.m4a`,
         `Y.html`, `Z.md`)               — leave alone

    The discriminator is the suffix after the basename's last dot: if it is
    ≤4 chars and matches a known Obsidian-resolvable extension, treat as a
    real file (case 3); otherwise it is part of a dotted note name and `.md`
    must be appended (case 1 or 2). Mirrors Obsidian's wikilink semantics —
    `[[FooBar]]` resolves to `FooBar.md`, `[[FooBar.m4a]]` resolves to the
    literal media file.

    Hashi consumes paths verbatim (no resolution), so the JSON `source_path`
    must equal the `.md` peer's wikilink target byte-for-byte. See handoff
    `_inbox/from-hashi/2026-04-29_hashi-to-tomo_audio-peer-path-emission.md`.
    """
    if not path:
        return path
    basename = path.rsplit("/", 1)[-1]
    last_dot = basename.rfind(".")
    if last_dot < 0:
        return path + ".md"
    suffix = basename[last_dot + 1:]
    if len(suffix) <= 4 and suffix.lower() in KNOWN_FILE_EXTENSIONS:
        return path
    return path + ".md"


def resolve_sibling_path(
    item_key: str | None, basename: str | None, inbox_path: str
) -> str:
    """The vault-relative path of a file sitting beside an item's source note.

    Used for the audio peer of a voice transcript. Triage pairs audio to a note
    by containing folder plus stem (`inbox-triage.check_audio`), so the peer is
    a sibling of the note by construction — its folder is the note's folder,
    not the inbox root.

    Falls back to the inbox root only when no key is available, matching
    `resolve_source_path`.
    """
    if not basename:
        return ""
    if "/" in basename:
        return basename
    folder = inbox_path
    if item_key and "/" in item_key:
        folder = item_key.rsplit("/", 1)[0]
    return f"{(folder or '').rstrip('/')}/{basename}"


# ── Withdrawal cause attribution (spec 036 T4.3) ─────────────────────────────
# Grouped here as a cohesion choice, not because the DAG forces it for all
# four functions: render_actions.py imports FROM render_md.py (`bare_stem`,
# one-directional), and render_md.py imports nothing from render_actions.py.
# The one real cycle constraint is narrower — `describe_withdrawal_cause_for_
# user` is the only one of the four render_md.py itself calls (its markdown
# "## Skipped" and "## Source Deletions" sections), so it cannot live in
# render_actions.py: render_md.py would then have to import it back from
# render_actions.py, completing the cycle render_md -> render_actions ->
# render_md. `attribute_withdrawal_causes`, `describe_withdrawal_cause` (its
# stderr/technical sibling — spec 035 T-delete-reaches-user split, ADR-11) and
# `build_delete_withdrawal_reports` are consumed solely by
# instruction-render.py, which already imports from both render_actions.py
# and render_md.py without cycle risk, so any of them could equally live in
# render_actions.py next to `withdraw_unjustified_deletes`. Keeping all four
# together here is a cohesion choice — one module owns the whole
# withdrawal-cause join — not an unavoidable one; see
# docs/tomo/scripts/lib/render_helpers.md for the full rationale.

WITHDRAWAL_GUARDS = (
    "validate_destinations",
    "suppress_moves_for_unfiled_attachments",
    "filter_unresolvable_moc_links",
    "filter_missing_daily_notes",
    "filter_unappliable_relationships",
)


def attribute_withdrawal_causes(
    withdrawal: dict, drop_sources: dict[str, list[str]],
    other_causes: dict[str, str] | None = None,
) -> list[dict]:
    """Join one `withdraw_unjustified_deletes` record to the guard(s) that
    dropped its missing id(s) (spec 036 T4.3, PRD F2-AC4 / F6-AC1).

    `drop_sources` maps each of the five action-dropping guards' name (see
    `WITHDRAWAL_GUARDS`) to the ids it removed this run. The five are
    structurally disjoint — each governs its own action kind (SDD ADR-2), so
    an id dropped by one guard is never also dropped by another; this
    function does not need to detect or resolve a collision.

    Returns one "cause" dict per missing id, `{"missing_id": ..., "guard":
    ...}`:

    - a record of `certain_deletions.withhold_uncertain_deletes`, which names
      its own `cause`: nothing it depends on is missing, the source itself is
      uncertain. One cause with that token (a key of `_KEPT_SOURCE_REASONS`).
    - `depends_on_declared is False` -> a single cause `{"missing_id": None,
      "guard": None}`. The delete never named a justification, so there is
      nothing to join on — distinct wording from an unresolved join below,
      which DID name something.
    - a missing id present in exactly one guard's dropped-id list -> `guard`
      names that guard.
    - a missing id in `other_causes` (spec 052: a change that was left out, or
      withdrawn with what it needed) -> its kept-source `cause`, no guard.
    - a missing id present in neither -> `guard: "unattributed"`.
      Structurally unreachable today: `withdraw_unjustified_deletes` runs
      after all five guards (SDD ADR-2), so every id it can name either was
      dropped by one of them or never existed in the set at all. Kept as a
      tripwire against a future sixth drop site that removes an action
      without reporting what it removed — a withdrawal must never go
      silently unexplained.
    """
    if withdrawal.get("cause"):
        return [{"missing_id": None, "guard": None, "cause": withdrawal["cause"]}]
    if not withdrawal.get("depends_on_declared", True):
        return [{"missing_id": None, "guard": None}]
    id_to_guard: dict[str, str] = {}
    for guard, ids in drop_sources.items():
        for dropped_id in ids:
            id_to_guard.setdefault(dropped_id, guard)
    causes: list[dict] = []
    for missing_id in withdrawal.get("missing_dependencies") or []:
        cause = (other_causes or {}).get(missing_id)
        if cause and missing_id not in id_to_guard:
            causes.append({"missing_id": missing_id, "guard": None, "cause": cause})
        else:
            causes.append({
                "missing_id": missing_id,
                "guard": id_to_guard.get(missing_id, "unattributed"),
            })
    return causes


def describe_withdrawal_cause(cause: dict) -> str:
    """Render one `attribute_withdrawal_causes` entry as a metadata-only phrase.

    STDERR / technical surface ONLY (instruction-render.py) — for a
    maintainer debugging a run, so it names the missing action id and the
    guard function that dropped it. Until spec 035 T-delete-reaches-user this
    was ALSO the markdown surface's wording, on the premise that one function
    keeps the two from drifting apart. That premise broke: the rendered
    instructions document is what the user approves (ADR-11, "no executor
    internals in the rendered text"), and a guard's Python function name or an
    internal action id has no business there. `describe_withdrawal_cause_for_
    user`, below, is now render_md.py's sibling — the two surfaces
    legitimately differ on purpose; see docs/tomo/scripts/lib/render_helpers.md
    for the full rationale. Reads only the id and guard name this module
    already carries — never note content (Constitution L2).
    """
    if cause.get("cause"):
        return f"source kept: {cause['cause']}"
    guard = cause.get("guard")
    if guard is None:
        return "no dependency was ever declared (depends_on missing)"
    if guard == "unattributed":
        return (
            f"missing id {cause.get('missing_id')} (cause unattributed — no "
            "guard reported dropping it)"
        )
    return f"missing id {cause.get('missing_id')} (dropped by {guard})"


# Guard -> plain-language reason, for describe_withdrawal_cause_for_user. Never
# the guard's own function name (ADR-11) — one short clause a non-technical
# reader can act on, matching the register of the rest of instructions.md
# (e.g. "target MOC could not be confirmed" in _unresolvable_link_notes).
_USER_FACING_WITHDRAWAL_REASONS: dict[str, str] = {
    "validate_destinations": "the destination note was claimed by another approved item",
    "suppress_moves_for_unfiled_attachments": "an attachment it carries could not be filed",
    "filter_unresolvable_moc_links": "the target MOC could not be confirmed",
    "filter_missing_daily_notes": "its daily note does not exist",
    "filter_unappliable_relationships": "the related note could not be found",
}


# Why Tomo keeps a source although nothing its deletion waits for is missing
# (spec 052): certain_deletions' and source_baselines' cause tokens.
# A source can stay although nothing was to be filed from it (a ticked "Delete
# source"), so the advice does not speak of filed content.
_CHECK_IT = "Check it, then delete it yourself"
_KEPT_SOURCE_REASONS: dict[str, str] = {
    "no-path": (
        "Tomo cannot tell which note of this name the suggestion was made from. "
        f"{_CHECK_IT}"
    ),
    "not-recorded": (
        "Tomo has no record of the text it analysed, so it cannot tell whether "
        f"you changed the note since. {_CHECK_IT}"
    ),
    "unread-before": (
        f"Tomo could not reliably read it before the analysis. {_CHECK_IT}"
    ),
    "changed-between": (
        f"it was analysed more than once and changed in between. {_CHECK_IT}"
    ),
    "unread-now": (
        "Tomo could not read it while writing the instructions, so the new note "
        f"may lack its text. {_CHECK_IT}"
    ),
    "unseen-now": (
        "Tomo could not read it while writing the instructions, so it cannot tell "
        f"whether you added text to it. {_CHECK_IT}"
    ),
    "text-at-top": (
        "the text between the two --- lines at its top counts as properties, "
        f"which are not filed, so it would be lost. {_CHECK_IT}"
    ),
    "not-filed": "a note you approved from it could not be created",
    "note-asked": (
        "you ticked \"Force Atomic Note\" for it as well, and that note is not in "
        "these instructions"
    ),
    "text-behind": (
        "there is text behind the link in its Delete box, so Tomo cannot tell "
        f"whether you want the note deleted. {_CHECK_IT}"
    ),
    "keep-ticked": "you ticked \"Keep source files\" for it",
    "content-left-out": (
        "a change that was to carry its content over is not in these instructions"
    ),
    "transcript-kept": "it stays together with its transcript, which is not deleted",
}


def describe_withdrawal_cause_for_user(cause: dict) -> str:
    """Render one `attribute_withdrawal_causes` entry in plain language, for
    the rendered instructions document (spec 035 T-delete-reaches-user; ADR-11
    "no executor internals in the rendered text").

    `describe_withdrawal_cause`'s markdown sibling — same input shape, never
    a guard function name or an internal action id in the output, so a
    non-technical reader (the actual audience for instructions.md, per
    CON-2) can tell what happened without knowing what a "guard" is. Reads
    only the guard name this module already carries — never note content
    (Constitution L2).
    """
    if cause.get("cause"):
        return _KEPT_SOURCE_REASONS.get(
            cause["cause"], "Tomo is not certain that its content is safe"
        )
    guard = cause.get("guard")
    if guard is None:
        return "no reason was ever recorded for this delete"
    if guard == "unattributed":
        return "the reason could not be determined"
    return _USER_FACING_WITHDRAWAL_REASONS.get(
        guard, "it depended on an action that was withdrawn"
    )


def build_delete_withdrawal_reports(
    withdrawn_deletes: list[dict], drop_sources: dict[str, list[str]],
    other_causes: dict[str, str] | None = None,
) -> list[dict]:
    """Shape the records of `withdraw_unjustified_deletes` and
    `certain_deletions.withhold_uncertain_deletes` for the three report
    surfaces — stderr, the `tomo` block, markdown (spec 036 T4.3).

    One record per withdrawal: id, action kind, source_path, the builder's
    own reason template (never re-derived or re-worded — Constitution L2 /
    PRD F6-AC1), and `causes` from `attribute_withdrawal_causes`.
    """
    return [
        {
            "id": w.get("id"),
            "action": "delete_source",
            "source_path": w.get("source_path"),
            "reason": w.get("reason"),
            "causes": attribute_withdrawal_causes(w, drop_sources, other_causes),
        }
        for w in withdrawn_deletes
    ]
