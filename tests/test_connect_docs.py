#!/usr/bin/env python3
# version: 0.2.0
"""test_connect_docs.py — what the user pages say about /connect (spec 053 T4.3, PRD F11-AC1 to F11-AC3).

The list on the page is the one the script shows, and the numbers in PRIVACY.md are those of the code. A mutation falsifies:

- a sentence of `PINS` cut, doubled or moved to another section: `test_the_page_says_it_once`; that each pin can fail:
  `test_a_page_without_the_sentence_fails`;
- the list edited by hand, or the view of the script changed: `test_the_list_on_the_page_is_the_one_tomo_shows`;
- a refusal the code has and the page does not: `test_every_refusal_of_the_code_is_on_the_page`;
- a limit changed in the code: `test_the_numbers_are_those_of_the_code`;
- a link to a page or heading that is not there: `test_every_link_resolves`;
- an inner name of Tomo, or an announcement for /note: `test_the_user_pages_*`.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import connect_vault_kit as kit  # noqa: E402
from lib import connect_check, connect_moc, connect_picks, connect_related, connect_set, connect_tags, ctx_inventory  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
GUIDE, PRIVACY = REPO / "docs" / "workflows" / "connect.md", REPO / "PRIVACY.md"
README, INDEX = REPO / "README.md", REPO / "docs" / "README.md"
PROPOSE = REPO / "docs" / "workflows" / "moc-propose.md"
USAGE, NOTES = REPO / "docs" / "usage.md", REPO / "docs" / "release-notes.md"

START, NAME, LIST, CHOICES = "Before you start", "Name the note", "The list", "Your choices"
PARENT, ENTRY, LINKS, PLACE = "A parent", "The entry in the MOC", "Related notes and tags", "Where a new line goes"
APPROVAL, BEFORE, SINGLE = "Deliver, change something or abort", "Before the list", "Single items in the list"
ASKED, EXCLUDE = "What you ask for", "Excluding notes or MOCs from proposals"
DELIVERY, PART, BY_HAND = "At delivery", "When only a part is applied", "If you change something by hand before you apply"
DISCARD, RELEASE = "Discard a delivered set", "January 2027: connect a note you already filed"
SENT, RESTS = "`/connect`", "Where read content rests"

PINS = [
    # F11-AC2, and what has to be there
    (GUIDE, START, "**Let Obsidian save the note.** Tomo cannot see text that is not saved yet."),
    (GUIDE, START, "**Update Tomo Hashi to 0.36.0 or later**, before you update Tomo."),
    (GUIDE, START, "**Run `/explore-vault` once.**"),
    (GUIDE, NAME, "One run connects one note."),
    (GUIDE, NAME, "When several notes have that name, Tomo lists them with their paths and waits until you pick one."),
    (GUIDE, NAME, "The note may be a MOC itself."),
    # the list and its choices, F11-AC1
    (GUIDE, LIST, "Every item has a number, which it keeps for the whole run."),
    (GUIDE, CHOICES, "| `take` | The change is made. |"),
    (GUIDE, CHOICES, "| `drop` | The change is not made. The item stays in the list as dropped, and you can take it again. |"),
    (GUIDE, CHOICES, "| `add` | The new parent comes in beside the ones you have. |"),
    (GUIDE, CHOICES, "| `replace` | The new parent comes in, and the one you name goes out. |"),
    (GUIDE, CHOICES, "| `keep` | Your parents stay as they are. |"),
    (GUIDE, PARENT, "When the note has a parent, `add` is preset."),
    (GUIDE, PARENT, "If your settings allow one parent only, there is no `add`, and `keep` is preset."),
    (GUIDE, PARENT, "**The MOC of a replaced parent still lists the note.** Tomo does not take the old entry out; do that yourself if you want it gone."),
    (GUIDE, ENTRY, "With `keep`, the entry goes into the MOC of a parent you have, if that MOC does not list the note yet."),
    (GUIDE, CHOICES, "A note that has a parent already offers `add`, `replace` and `keep` for the parent, and not `take` and `drop`."),
    (GUIDE, ENTRY, "With `keep`, nothing goes into the new MOC."),
    (GUIDE, ENTRY, "If the note has no parent yet, you can drop the parent and still take the entry."),
    (GUIDE, ENTRY, "The entry can be dropped in both cases, and the parent stays as you chose it."),
    (GUIDE, PARENT, "If the note has several parents then, Tomo asks which one goes."),
    (GUIDE, LINKS, "One list holds at most three related notes from Tomo."),
    (GUIDE, LINKS, "A tag that more than 50 notes have does not count."),
    (GUIDE, LINKS, "Tomo removes no related note and no tag."),
    (GUIDE, LINKS, "**Comments in the frontmatter are lost** when Hashi changes a property there."),
    (GUIDE, PLACE, "Tomo uses the place where the note keeps its parents or related notes already, in the text or in the frontmatter."),
    (GUIDE, PLACE, "If it has none, your settings decide: a property in the frontmatter, or the callout for links if the note has one."),
    (GUIDE, PLACE, "When there is none, Tomo asks under which heading the new line should go."),
    (GUIDE, APPROVAL, "- **Deliver** writes two files into your inbox: the instruction set and its readable version. The note and the MOC have not changed yet."),
    (GUIDE, APPROVAL, "- **Change something** takes your corrections in plain words, for example `1 replace, 4 drop`, and shows the whole list again."),
    (GUIDE, APPROVAL, "- **Abort** discards the list."),
    (GUIDE, APPROVAL, "When nothing in the list would change anything, Tomo does not offer Deliver."),
    (GUIDE, APPROVAL, "If a run was interrupted, the next `/connect` shows it first and offers to resume or drop it."),
    (GUIDE, APPROVAL, "When a file of it may be in your inbox already, Tomo offers to finish or drop it; the list can no longer be changed."),
    # refusals that come after the approval
    (GUIDE, DELIVERY, "- **An item no longer fits**, for example because you changed its place in the meantime: nothing is written."),
    (GUIDE, DELIVERY, "The other items keep your choice."),
    (GUIDE, DELIVERY, "- **The note cannot be read any more**: nothing is written."),
    (GUIDE, DELIVERY, "- **A file of that name is in your inbox already**: Tomo overwrites nothing."),
    (GUIDE, DELIVERY, "- **Kado cannot be reached, or a file could not be written**: Tomo keeps the list and says so."),
    (GUIDE, DELIVERY, "- **The instruction set left your inbox before its readable file was written**: Tomo does not write it again."),
    (GUIDE, DELIVERY, "- **The set does not pass Tomo's own check**: nothing is written."),
    # partly applied sets
    (GUIDE, PART, "Each change stands on its own: one that Hashi refuses does not stop the others."),
    (GUIDE, PART, "- **You changed the parents, the related notes or the tags after delivery**: Hashi refuses that one change and leaves your text as it is."),
    (GUIDE, PART, "All new related notes are one change, and so are all new tags."),
    (GUIDE, PART, "- **The heading in the MOC is gone**: Hashi writes it again with the entry below it."),
    (GUIDE, PART, "If the place for that is gone too, or the whole MOC, the entry fails and the changes in your note are made all the same."),
    (GUIDE, PART, "- **You moved or renamed the note**: Hashi does not find it and changes nothing in it."),
    (GUIDE, BY_HAND, "- **You added the parent, a related note or a tag yourself, in the place the list shows**: Hashi sees that it is done, or refuses the change. Nothing stands there twice. In another place, Hashi does not notice it."),
    (GUIDE, BY_HAND, "- **You added the entry to the MOC yourself**: Hashi notices it only when the same line stands in the same section. Otherwise the MOC lists the note twice, and you delete one of the two lines."),
    (GUIDE, DISCARD, "Before you apply it, delete both files from the inbox."),
    # F11-AC3: what reaches the model
    (PRIVACY, SENT, "- **The whole note you connect**, with its frontmatter."),
    (PRIVACY, SENT, "- **The names of your MOCs**, of every one Tomo may propose."),
    (PRIVACY, SENT, "- **What Tomo has stored about the MOCs that may fit by their name**, up to six at a time: path, title, topic words, headings and the first lines of callouts."),
    (PRIVACY, SENT, "- **The headings of the MOCs it looks at**, with the number of entries below each: the ones that may fit, up to six at a time, and the parents the note has."),
    (PRIVACY, SENT, "- **The beginning of notes that may be related**: the path, the heading or tag that led to the note, and its first 1,500 characters, frontmatter included."),
    (PRIVACY, SENT, "One search gives up to twelve notes. When you ask for another MOC, Tomo searches again, so a run can send more than twelve."),
    (PRIVACY, SENT, "- **The list you approve**, with the lines for parents and related notes and the tags as they stand in the note, and of the MOC the line above and the line below the new entry, up to 80 characters each."),
    (PRIVACY, SENT, "- **The tags Tomo may propose**: each prefix from your settings with all its known values. These are the values in your settings and those the last `/explore-vault` found in your notes, so **tag values from other notes are sent**, too."),
    (PRIVACY, SENT, "The rest of a MOC and the rest of a related note are not handed to the model."),
    (PRIVACY, SENT, "the model sees only the names of the files."),
    (PRIVACY, SENT, "A MOC with the tag `MiYo/Tomo/exclude/moc` is not proposed."),
    (PRIVACY, SENT, "Its name and what Tomo has stored about it are left out only after the next `/explore-vault`: until then both can be sent."),
    (PRIVACY, RESTS, "a `/connect` run read and the list it showed."),
    (PRIVACY, RESTS, "- **`/connect`** — `connect/` holds the whole note, the beginnings of the notes that may be related, your tag prefixes with their known values,"),
    (PRIVACY, RESTS, "Tomo deletes this once both files are in your inbox, and when you abort or drop the run."),
    (PRIVACY, RESTS, "An interrupted or failed run keeps it until the next `/connect` resumes or drops it. A run whose state could not be read is dropped without asking."),
    (PRIVACY, RESTS, "A `/connect` instruction set and its readable file hold the links, tags and the entry you approved, not the reasons."),
    (PRIVACY, RESTS, "They also hold the line or property they change, as it was, and the heading, callout or line where something new goes."),
    (PRIVACY, RESTS, "among them the drafts of `/note`, `/amend` and `/connect`,"),
    # the tag that keeps a MOC out
    (PROPOSE, EXCLUDE, "`/connect` does not propose it either, and does not use it when you ask for it."),
    (PROPOSE, EXCLUDE, "After adding or removing an exclude tag, re-run **`/explore-vault`** so the rebuilt cache picks it up."),
    (PROPOSE, EXCLUDE, "> **Frontmatter or text.** Tomo reads these tags from the frontmatter `tags:` list and from the text of the note, not from code blocks."),
    # the way to the page
    (INDEX, "Documentation map", "- [Connect a note you already filed](workflows/connect.md)"),
    (USAGE, "Common workflows", "- [Connect a note you already filed](workflows/connect.md)"),
    (USAGE, "Slash commands inside the session", "| `/connect` | Give a note you already filed its parent, an entry in the MOC, related notes and tags. See [Connect a note you already filed](workflows/connect.md). |"),
    (USAGE, "What Tomo writes itself", "and open drafts of `/note`, `/amend`, `/connect` and `/review`."),
    (README, None, "- **`/connect`** — Connects one note you already filed"),
    (README, None, "See [Connect a note you already filed](docs/workflows/connect.md). |"),
    # the release notes
    (NOTES, RELEASE, "`/connect` needs Tomo Hashi 0.36.0 or later. Update Hashi first, then Tomo."),
    (NOTES, RELEASE, "See [Connect a note you already filed](workflows/connect.md)."),
]

# What the code can refuse, by its identifier, and how the page calls it.
REFUSED = {
    connect_check.IN_INBOX: "- **The note is in your inbox.** Use `/inbox` for it.",
    connect_check.REVIEW_NOTE: "- **The note holds a section of `/review`.** Use `/review` for it.",
    connect_check.UNREADABLE: "- **Tomo cannot read the note.** It may not exist, or your Kado key may lack read access.",
    connect_check.NO_MOC_LIST: "- **Tomo has no list of your MOCs.** Run `/explore-vault` first.",
    connect_check.NOTICE_EXCLUDE_NOTE: "The tag `MiYo/Tomo/exclude/note` stops nothing here:",
    connect_check.NOTICE_SET_UNREADABLE: "When Tomo cannot read a set in your inbox, it names the file and goes on.",
}
NO_MOC_OF_YOURS = {
    connect_moc.MOC_UNKNOWN: "Tomo finds no note of that name. Give its path.",
    connect_moc.MOC_IS_NOTE: "It is the note itself, or it lies below the note.",
    connect_moc.MOC_BELOW_NOTE: "It is the note itself, or it lies below the note.",
    connect_moc.MOC_EXCLUDED: "It carries the tag `MiYo/Tomo/exclude/moc`. When you took the tag off, run `/explore-vault` first.",
    connect_moc.MOC_UNREADABLE: "Tomo cannot read it.",
}
# What the picks can be refused for when the user asked for it; the rest is for the model to correct.
OF_THE_USER = {
    **NO_MOC_OF_YOURS,
    connect_tags.CAUSE_INVALID: "- **A tag Obsidian does not read as one tag**, such as one with a space in it or one of digits only. Tomo asks for another.",
    connect_tags.CAUSE_UNKNOWN: "- **A tag value that is not in the fixed list of its prefix.** Tomo asks once whether to use it anyway.",
    connect_picks.RELATED_NOT_FOUND: "- **A related note that Tomo does not find.** Tomo asks which one you mean.",
    "heading-unknown": "- **A heading the MOC does not have.** Tomo lists the ones it has; you can also name a new section.",
    "place-heading-unknown": "- **A heading the note does not have, or has twice**, for a new line. Tomo asks again.",
    "replaces-unknown": "- **A number or choice the list does not have.** Nothing changes, and Tomo says what was wrong.",
}
OF_THE_MODEL = {
    "picks-missing", "picks-not-json", "picks-too-large", "missing-key", "duplicate", "reason-missing", "parent-fits-with-moc",
    "no-parent-to-fit", "runners-up-too-many", "section-place", "section-missing", "related-too-many", "related-not-candidate",
    "tag-not-proposable"}
SAME_AS = {"replaces-missing": "If the note has several parents then, Tomo asks which one goes.",
           **dict.fromkeys(["choice-malformed", "number-unknown", "number-twice", "choice-unknown"], OF_THE_USER["replaces-unknown"])}
WAITING = "- **An instruction set that changes the same note still waits in your inbox.** Tomo names the file and asks whether to go on or stop."

# Every cause the list can name: how the page calls it, or that it only says that nothing is left to do.
TWICE = "- **The note has two places for it**, two lines or a line and a property."
LINE = "- **The line cannot be used**: it holds text but no link, is written in an unusual way, or stands in code or in a comment."
PROPERTY = "- **The property cannot be used**: it holds something other than links (for tags: other than text), or stands there twice."
NO_PLACE = "- **There is no place for a new line**, or you answered that it should go nowhere."
ONLY_ONE = "- **Your settings allow one only**, and there is one already."
SAME_NAME = "- **The link would not be certain**: the line names another note of the same name, or the name cannot be written as a link."
TAGS = "- **The tags cannot be used**: they stand in the property `tag`, which Obsidian no longer reads, in `tag` and `tags` at once, or several in one text."
MOC = "- **The MOC or its heading is gone or may not be used**, since Tomo looked at it."
GRAPH = ("- **Kado does not know the links** of the note or of the MOC, so Tomo cannot tell which notes your parents are, or whether the MOC "
         "lists the note already.")
CAUSES = {
    TWICE: ["two-places", "two-lines"],
    LINE: ["line-without-link", "line-unclear", "line-outside-body", "marker-unusual"],
    PROPERTY: ["property-not-only-links", "other-value", "two-keys", "property-exists"],
    "- **The frontmatter cannot be read.**": ["frontmatter-unreadable"],
    "- **Obsidian has not saved or read the frontmatter yet.** Try again in a moment.": ["not-indexed"],
    NO_PLACE: ["no-place", "needs-heading", "no-certain-place", "place-not-named"],
    ONLY_ONE: ["single-link-only", "single-value-only", "related-one-only"],
    SAME_NAME: ["same-name", "name-not-linkable"],
    TAGS: ["old-tag-property", "two-tag-properties", "several-tags-in-one"],
    MOC: ["moc-unknown", "moc-is-note", "moc-below-note", "moc-excluded", "moc-unreadable", "heading-unknown"],
    GRAPH: ["listing-unknown", "links-unknown"],
    "- **The related note is gone.**": ["related-not-found"],
    "- **Parents or related notes are not set up** in your settings.": ["relationship-not-configured"],
}
NOTHING_TO_DO = {
    "already-listed", "already-there", "parent-fits", "parent-there", "no-moc", "related-there", "related-is-note",
    "related-is-parent", "related-is-chosen-moc", "related-from-other-moc", "tag-there", "no-change", "no-value",
    "link-not-there", "note-unreadable"}

ALL_PINS = [*PINS, *((GUIDE, BEFORE, text) for text in dict.fromkeys([*REFUSED.values(), WAITING])),
            *((GUIDE, ASKED, text) for text in dict.fromkeys(OF_THE_USER.values())),
            *((GUIDE, SINGLE, text) for text in CAUSES)]

INNER = re.compile(r"[a-z]+_(?!instructions)[a-z_]+|sha256|\bv[345]\b|schema|wire|\.py\b|\.json\b|tomo-tmp|\bstage\b|handler|"
                   r"executor|\bspec \d|ADR-|F\d+-AC")


# ── helpers ──────────────────────────────────────────────────────────────────


def _text(path: Path) -> str:
    assert path.is_file(), f"{path.relative_to(REPO)} is missing"
    return path.read_text(encoding="utf-8")


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _section(text: str, heading: str) -> str:
    """The body of the one heading of this text, up to the next heading of its level or above."""
    found = list(re.finditer(rf"^(#+) {re.escape(heading)}$", text, re.M))
    assert len(found) == 1, f"{len(found)} headings {heading!r}, expected one"
    rest = text[found[0].end():]
    end = re.search(rf"^#{{1,{len(found[0][1])}}} ", rest, re.M)
    return rest[:end.start()] if end else rest


def _problem(text: str, heading: str | None, sentence: str) -> str | None:
    """Why the pin fails on this page text, or None."""
    count = _flat(text).count(sentence)
    if count != 1:
        return f"stands {count} times, expected once"
    return None if heading is None or sentence in _flat(_section(text, heading)) else f"does not stand under {heading!r}"


def _name(value: object) -> str:
    return value.stem if isinstance(value, Path) else str(value)[:50]


def _visible(text: str) -> str:
    """The text without the targets of its links."""
    return re.sub(r"\]\([^)]*\)", "]", text)


# ── What the pages say ───────────────────────────────────────────────────────


@pytest.mark.parametrize("page, heading, sentence", ALL_PINS, ids=_name)
def test_the_page_says_it_once(page, heading, sentence):
    assert _problem(_text(page), heading, sentence) is None, sentence


@pytest.mark.parametrize("page, heading, sentence", ALL_PINS, ids=_name)
def test_a_page_without_the_sentence_fails(page, heading, sentence):
    text = _text(page)
    without, cut = re.subn(r"\s+".join(map(re.escape, sentence.split())), "", text)
    assert cut == 1
    assert _problem(without, heading, sentence) == "stands 0 times, expected once"
    assert _problem(f"{text}\n{sentence}\n", heading, sentence) == "stands 2 times, expected once"


def test_every_refusal_of_the_code_is_on_the_page():
    """A problem or cause that is new in the code has to be sorted here, and so gets its sentence."""
    problems = {value for module, names in (
        (connect_check, ("IN_INBOX", "NO_MOC_LIST", "UNREADABLE", "REVIEW_NOTE", "NOTICE_")), (connect_moc, ("MOC_",)))
        for name, value in vars(module).items() if name.startswith(names) and isinstance(value, str)}
    assert problems == {*REFUSED, *NO_MOC_OF_YOURS}
    assert sorted([*OF_THE_USER, *OF_THE_MODEL, *SAME_AS]) == sorted(connect_picks.DETAILS)
    named = [cause for causes in CAUSES.values() for cause in causes]
    assert sorted([*named, *NOTHING_TO_DO]) == sorted(connect_set.WORDS)


# ── The list ─────────────────────────────────────────────────────────────────


class _Cli:
    """The commands of the script on the fake vault, in this folder."""

    def __init__(self, module, vault, capsys):
        self.command = kit.Command(module, vault, capsys)
        self.ok = self.command.ok


REASONS = {
    "moc": {"name": "Cooking (MOC)", "reason": "It is a recipe; Food (MOC) collects dishes and drinks of every kind."},
    "runners_up": [{"name": "Japan (MOC)", "reason": "The dish comes from Osaka."}],
    "related": [{"path": kit.RAMEN, "reason": "Another dish from Japan.", "by": "tomo"},
                {"path": kit.DASHI, "reason": "The batter is made with it.", "by": "tomo"}],
    "tags": [{"tag": "topic/cooking/japan", "reason": "A Japanese dish.", "by": "tomo"}]}


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    kit.write_instance(tmp_path)
    vault, module = kit.Vault(kit.files()), kit.load_script()
    monkeypatch.setattr(module, "KadoClient", vault)
    return kit.Run(_Cli(module, vault, capsys), tmp_path, **REASONS).shown()


def _quoted(text: str) -> str:
    """The one quote block of a section, without its marks."""
    return "\n".join(line[1:].removeprefix(" ") for line in text.split("\n") if line.startswith(">")) + "\n"


def test_the_list_on_the_page_is_the_one_tomo_shows(run, tmp_path):
    shown = (tmp_path / "tomo-tmp" / "connect" / "view.md").read_text(encoding="utf-8")
    assert _quoted(_section(_text(GUIDE), LIST)) == shown


def test_the_files_in_the_inbox_hold_no_reason_and_not_the_rest_of_the_note(run):
    """What PRIVACY.md says about both files."""
    run.deliver()
    files = [run.cli.command.vault.text(path) for path in run.inbox()]
    reasons = [row["reason"] for value in REASONS.values() for row in (value if isinstance(value, list) else [value])]
    for text in files:
        assert "topic/cooking/japan" in text and "[[Ramen]]" in text
        assert [part for part in [*reasons, "A pancake.", "Fry it."] if part in text] == []


def test_the_numbers_are_those_of_the_code():
    words = {6: "six", 12: "twelve"}
    sent = _flat(_section(_text(PRIVACY), SENT))
    for part in (f"up to {words[kit.load_script().MAX_LOOKED]} at a time",
                 f"up to {words[connect_related.MAX_CANDIDATES]} notes", f"more than {words[connect_related.MAX_CANDIDATES]}.",
                 f"first {connect_related.EXCERPT_CHARS:,} characters",
                 f"up to {connect_set._NEIGHBOUR_LENGTH} characters each"):
        assert part in sent, part


def test_what_the_privacy_page_says_of_stored_data_holds():
    """Values of other notes come with each prefix, and the exclude tag counts as of the last /explore-vault."""
    config = {"tags": {"prefixes": {"topic": {"known_values": ["mine"], "wildcard": True, "proposable": True}}}}
    moc = kit.map_note(kit.FOOD)
    cache = {"map_notes": [moc], "tag_taxonomy": {"prefixes": {"topic": {"known_values": ["found"]}}}}
    context = ctx_inventory.connect_context(cache, config)
    assert context.shared_ctx["tag_prefixes"][0]["known_values"] == ["mine", "found"]
    assert [row["path"] for row in context.shared_ctx["mocs"]] == [kit.FOOD]
    tagged = {**cache, "map_notes": [{**moc, "tags": ["MiYo/Tomo/exclude/moc"]}]}
    assert ctx_inventory.connect_context(tagged, config).shared_ctx["mocs"] == []


def test_a_note_with_a_parent_offers_no_drop_for_it(run):
    """What the guide says of the choices: `keep` moves the entry to the MOC of the old parent."""
    assert run.doc()["items"][0]["choices"] == ["add", "replace:1", "keep"]
    run.choose("1=keep")
    assert run.doc()["items"][1]["moc"] == kit.FOOD


def test_the_limit_for_a_common_tag_is_the_one_of_the_code():
    assert f"more than {connect_related.MAX_NOTES_PER_TAG} notes" in _section(_text(GUIDE), LINKS)


# ── Links and words ──────────────────────────────────────────────────────────


def _slugs(text: str) -> set[str]:
    """The anchors GitHub gives the headings of a page."""
    return {re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
            for heading in re.findall(r"^#+ (.+)$", text, re.M)}


def _links(page: Path, text: str) -> list[str]:
    """The links of this text that lead nowhere."""
    lost = []
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        if target.startswith("https://"):
            continue
        name, _, anchor = target.partition("#")
        to = (page.parent / name).resolve() if name else page
        if not to.is_file() or (anchor and anchor not in _slugs(to.read_text(encoding="utf-8"))):
            lost.append(target)
    return lost


@pytest.mark.parametrize("page, heading", [(GUIDE, None), (NOTES, RELEASE), (PRIVACY, SENT), (PROPOSE, EXCLUDE)], ids=_name)
def test_every_link_resolves(page, heading):
    text = _text(page) if heading is None else _section(_text(page), heading)
    assert _links(page, text) == []
    assert _links(page, "[a](missing.md) [b](#no-such-heading)") == ["missing.md", "#no-such-heading"]


@pytest.mark.parametrize("page, heading", [(GUIDE, None), (NOTES, RELEASE)], ids=_name)
def test_the_user_pages_use_no_inner_name(page, heading):
    text = _visible(_text(page) if heading is None else _section(_text(page), heading))
    assert (hit := INNER.search(text)) is None, hit


@pytest.mark.parametrize("page, heading", [(GUIDE, None), (NOTES, RELEASE), (PRIVACY, SENT)], ids=_name)
def test_the_user_pages_do_not_announce_it_for_new_notes(page, heading):
    """`/note` makes no such proposals yet."""
    text = _text(page) if heading is None else _section(_text(page), heading)
    assert "`/note`" not in text
