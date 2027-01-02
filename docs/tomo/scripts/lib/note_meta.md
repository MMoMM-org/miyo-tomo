# WHY: lib/note_meta.py

> Rationale for decisions in `tomo/scripts/lib/note_meta.py`.
> The module owns `tomo-tmp/note/<stem>/meta.json`, the draft state of one `/note`
> draft (spec 044, ADR-7), and the listing of stage directories.

## WHY One Library Owns meta.json

Two scripts touch draft state: `note-instructions.py` (`new`, `stage`, `deliver`,
`drop`) writes it, and `note-session.py start` lists it to offer resume. Hyphenated
scripts cannot import each other, so the field set, the frozen rule and the
kept/unfinished/stale split live here once. A second reader that re-derived "a kept draft is
one with `failed_step` set or `steps_done` non-empty" would drift from the writer the first time either
changed.

## WHY Title and Destination Freeze Once a Step Is Done or In Flight

`steps_done` non-empty means at least the note already landed in the inbox under
`inbox_file`, and the instruction set may already point at `destination_file()`.
Renaming after that would leave a landed file under the old name and a resumed
delivery writing a second file under the new one.

`failed_step` naming a delivery step (one of `STEPS`) freezes them too, even with
`steps_done` empty. `note-instructions.py deliver` sets `failed_step` to a step
before uploading it, so the field means "failed or possibly landed": a run
killed after the first upload, or whose record write failed, leaves `steps_done`
`[]` and `failed_step` `note` with the note already in the vault. Keying the
freeze on `steps_done` alone let `stage --title` rebuild `inbox_file` there, and
the resume wrote a second note while the first one stayed orphaned under the old
name. A failure at the `note` probe (Kado down before any upload) looks the same
on disk and is frozen as well: meta.json cannot tell the two apart, and a
needless freeze costs a Drop and a new draft, while a wrong rename costs a
duplicate note in the vault. `kado_config` does not freeze: it stops before the
guards and before any write, so nothing can have landed.

`apply_stage_update` refuses the
whole update (title, destination and keep_source) when any frozen field would change,
so a refused call leaves meta.json exactly as it was. Restating the current value
is not a change: the skill may pass every field on each `stage` call.

## WHY keep_source Freezes Once instructions_json Is Done or In Flight

The instruction set carries a `delete_source` action exactly when `keep_source`
is false. Once `instructions_json` is in `steps_done`, that set has landed in the
inbox; flipping `keep_source` afterwards would make a resumed delivery rebuild a
different set (`delete_source` added or removed) than the one already written,
and the user would approve one set while another one is on disk. `failed_step`
`instructions_json` freezes it for the same reason the title freezes on an
in-flight step: the upload may have reached the vault before the error or the
kill did, so the set is treated as possibly landed.

It does not freeze earlier, at `note` (done or in flight): until the set is written, keeping or
deleting the source is still the user's free choice in the dialogue (PRD
F4-AC3), and nothing on disk depends on it yet. The same all-or-nothing rule
applies: a refused `keep_source` change leaves title and destination untouched,
and a refused title or destination change leaves `keep_source` untouched.
Restating the current `keep_source` is not a change.

## WHY a Started Delivery Is Kept, an Unfinished Draft Is Offered and Only Unreadable State Is Stale

A kept draft is a delivery that started and did not finish: `failed_step` is set
(a step failed, F6-AC1, or the Kado configuration was missing: `kado_config`) or `steps_done` is non-empty (SDD "Interrupted
delivery"). The second case has `failed_step` empty because the process was
killed between steps, before any step could record a failure. Part of that
delivery is already in the vault (at least the note in the inbox), so dropping
it silently would orphan a landed file; it is offered for resume or drop like a
failed one. A kill between an upload and its record cannot fall through to
stale: `note-instructions.py deliver` sets `failed_step` to the step before
uploading it, so the in-flight step already keeps the draft.

An unfinished draft has a readable meta.json with neither `failed_step` nor
`steps_done`: a dialogue that ended before approval. Nothing landed, but it holds
the user's material and possibly a draft the user has already read. It was once
listed as stale and dropped at the next start; the spec 044 live walk (session
c573b7b7) showed a printed draft, waiting for approval, dropped that way when the
user ran `/note` again. So `start` lists it in `unfinished_drafts` and the skill
asks Continue / Discard. The entry carries `stem`, `title`, `template` and
`created` to name the draft, `source_path` for the header's source line, and
`staged`, which picks where Continue resumes.

`staged` is true when the stage holds `note.md` and meta.json records a non-empty
title. These are the real signals of a draft the user has seen: `new` records an
empty title and writes no `note.md`; `stage` records the title and writes `note.md`
from `draft.md`, removing it when `draft.md` is missing. A `note.md` without a
title, or a title without `note.md`, is not a printed draft, so Continue goes back
to the questions. `NOTE_FILE` lives here and `note-instructions.py` imports it, so
the writer and the listing name the same file.

A stale stage is a directory whose meta.json is missing or unreadable. `new`
writes meta.json right after creating the directory, so its absence means the run
died in between, and an unreadable file cannot name the draft for a question.
`start` reports it as stale and the skill drops it with one line.

## WHY a Kept Draft Entry Carries steps_done and frozen

Each `kept_drafts` entry names the draft (`stem`, `title`, `template`,
`created`), why it stopped (`failed_step`), what already landed (`steps_done`,
the fixed step tokens in delivery order) and whether the name can still change
(`frozen`, the boolean `is_frozen` returns). `steps_done` serves the Drop: it
names the files the user must delete in Obsidian. `frozen` serves the rename
decision, and it is the script's verdict rather than something the skill derives
from `steps_done`: an empty `steps_done` with an in-flight `failed_step` is
frozen, so "empty list means rename is open" would be wrong exactly in the case
that orphans a note. Without both in the listing the skill would open
`meta.json` itself, a second reader of a file this library owns, and one more
place the frozen rule could be re-derived wrongly. The tokens are fixed
vocabulary and `frozen` a boolean, never user text, so the entry stays inside
the privacy contract.

## WHY FAILED_STEPS Is Separate From STEPS

`kado_config` is where a delivery stops when no Kado URL or token can be
resolved (the client constructor opens no connection, so an outage fails at
`note` instead): a stop point, not a vault target. It may be recorded as `failed_step` (so the draft is
kept rather than listed as stale) but is never in `steps_done`, because nothing
was written. `FAILED_STEPS` (`KADO_CONFIG` plus `STEPS`) is what
`mark_step_failed` and `read_meta` accept for `failed_step`; `STEPS` stays the
list of vault targets that `mark_step_done` and the `steps_done` check accept.
Adding `kado_config` to `STEPS` instead would shift the `INBOX_STEPS` and
`SOURCE_MARK` slices in `note-instructions.py` (`STEPS[:3]`, `STEPS[3]`), let a
corrupt `steps_done` holding `kado_config` pass validation and freeze title and
destination with nothing landed. The separate tuple keeps the slicing, the
freeze rules and the `steps_done` validation unchanged.

## WHY mark_step_done and mark_step_failed Take the Caller's Step Set (spec 045, ADR-11)

`lib/staged_delivery.py` runs the deliver loop for `/note` and `/review`, and
`/review` has its own steps. The two marking functions take the step set as a
keyword argument, `steps=`, defaulting to `/note`'s `STEPS`, so the loop can
mark a `/review` step without this module knowing `/review`'s names and
`/note`'s callers change nothing. `mark_step_failed` accepts `KADO_CONFIG`
with any step set: the missing-configuration stop is the same for every
caller. `read_meta` keeps the default: it reads `NoteDraftMeta`, which is
`/note`'s file. The reasons for the extraction are in
`docs/tomo/scripts/lib/staged_delivery.md`.

## WHY kado_config Never Replaces a Step Whose Upload May Have Landed (spec 051, T4.6)

`failed_step` carries two meanings at once: "the run stopped here" and "this
step's upload may have landed". A draft frozen only by an upload in flight
(`failed_step = instructions_json`, `steps_done` empty) is frozen through that
second meaning alone. When a later `deliver` then stopped at `kado_config` and
`mark_step_failed` overwrote the field, the draft became unfrozen: a rename,
a `--restem` or a new `stage` were allowed again, and the drop report said
"nothing landed" though an instruction file could be in the inbox. So
`mark_step_failed` keeps a recorded step of the caller's step set when the new
stop is `kado_config`; the run still answers `kado_config` (the stop travels
in `DeliveryStop`, not in meta.json). The alternative, a separate "may have
landed" field, would add a second source for the frozen rule; keeping the step
needs no new field and no reader change.

## WHY the Staged Draft's Hash Lives Here (spec 051, T4.6)

The user approves the view `stage` writes, but `deliver` builds the inbox files
from `draft.md` again. A `draft.md` changed between the two (a model that edits
the draft and skips `stage`, or a hand edit) passed every check at delivery and
was delivered without being shown. `stage` therefore records `staged_sha256`,
the SHA-256 of the raw `draft.md` it checked, and `deliver` compares it before
anything is written. `staged_sha256` and `staged_matches` live here because
`/note` and `/amend` both need them and `amend_meta` already builds on this
module; one helper keeps the hash rule the same for both workflows.

The hash is of the raw `draft.md`, not of `note.md` or the view: `draft.md` is
the only file changed outside `stage`, and `keep_source` (the one input that
changes the resolved text) changes only through `stage`. An empty
`staged_sha256` (a draft never staged, or staged before this field existed)
matches nothing: the refusal sends the model back to `stage`, which records it,
so an old draft heals with one stage and never delivers unseen text. A frozen
`/amend` draft skips the comparison (it delivers its stored payloads); a frozen
`/note` draft is compared whenever a hash was recorded, because `/note`
rebuilds from `draft.md` on every resume; only its empty-hash case resumes
uncompared (see the two scripts' WHY pages). `read_meta`
accepts only `""` or a SHA-256 hex digest; the field holds a hash, never draft
text (PRIVACY.md).

## WHY the Source's Hash Is Taken at new and Kept Here (spec 052 T3.4)

The draft can wait for days, and a delivery can be resumed later still. What the note was made from is the text `new`
read, so its hash has to survive with the draft. `source.md` is no substitute: it is the same text, but nothing
protects it from a later write in the session. An absent field reads as "", like every defaulted field, so older drafts stay usable; `source_stays`
tells the script that the source is kept although the user did not ask for it.

## WHY read_meta Checks Every Field's Type

meta.json sits on disk where a crash, a hand edit or a future writer bug can
leave a valid JSON object with wrong types. The freeze checks test membership
(`"instructions_json" in meta.steps_done`); on a string `steps_done` that is a
substring match, so a corrupt file could freeze or unfreeze `keep_source` by
accident. `read_meta` therefore accepts only: every string field a `str`
(`source_path` a `str` or null), `keep_source` a `bool`, `steps_done` a list of
known steps (`STEPS`) without duplicates, `failed_step` empty or one of
`FAILED_STEPS`, and `stem`
equal to the directory name (a copied meta.json must not deliver under another
draft's names). Anything else raises MetaError, and the listing counts the
directory as stale, the same as unreadable JSON.

`source_path`, `profile`, `keep_source` and `steps_done` are checked outside the plain
string-field list because each has its own shape (string or null, string or
null, boolean, list of steps).

## WHY the Profile Is Part of the Draft State

The instruction set carries the vault-config `profile`. `new` reads it once and
stores it in `profile`; every `deliver` builds the set from meta.json alone. If
`deliver` re-read the config, a profile edited between a failed delivery and its
resume would rebuild a different `<stem>_instructions.json`, and the resume
would see a name collision instead of an identical file (F6-AC3). The field is
defaulted to null so a meta.json written before it existed still reads; such a
draft delivers with `profile: null`, which the Hashi schema allows.

## WHY a Missing Defaulted Field Reads as Its Default

`keep_source`, `steps_done`, `failed_step` and `profile` have dataclass defaults
(`false`, `[]`, `""`, null). `read_meta` validates each of them only when its key is present; an
absent key takes the default. An older or partial meta.json must not be dropped
as stale: a file without `failed_step` whose `steps_done` is `["note"]` is a
started delivery with a note already in the inbox, and rejecting it for the
missing key would silently drop that draft, the data loss the kept/stale split
exists to prevent. A key that is present with the wrong type is still rejected.

## WHY Error Messages Never Carry the Offending Value

Script output reaches the model. A stem, template stem or step name supplied by
a caller, or text read from meta.json, may carry vault folder names or note
titles the user considers private, and an attacker-shaped argument should not be
echoed back into the model's context. ValueError and MetaError therefore use
fixed text naming the problem class (malformed stem, unknown step, field of the
wrong type), never the value.

## WHY new_meta Takes stem as a Keyword-Only Parameter

`stem` is needed before the dataclass is built (it names the inbox file). Taking
it from `**fields` turned a forgotten stem into a bare `KeyError: 'stem'`; an
explicit keyword-only parameter fails with a TypeError that names the missing
argument.

## WHY the Stem Is Validated Before Any Path Is Built

`drop` deletes a directory named from a CLI argument. Accepting only
`YYYY-MM-DD_HHMMSS` means a stem can never climb out of `tomo-tmp/note/`, and the
listing can skip foreign entries such as `process-outline.json` without guessing.
The stem carries seconds because Pass 2 sets use `YYYY-MM-DD_HHMM`; both end in
`_instructions.json`, and seconds keep two `/note` drafts in one minute apart.

## WHY the Destination Is Normalised to a Trailing Slash

`destination_file()` is `destination + sanitize_stem(title) + ".md"`. A process
file or a user answer may name the folder without the slash; normalising on every
write keeps the concatenation correct without each caller remembering it.

## WHY sanitize_stem From lib/obsidian_filename

Kado rejects Obsidian-forbidden characters on create. The inbox file and the
destination file must use the same sanitised title, and the transcription
pipeline already relies on `sanitize_stem` as the single conversion.

## WHY write_meta Replaces the File Atomically

A resume reads meta.json to decide what is done. A crash mid-write would leave a
truncated file that lists as stale and loses a failed delivery. Writing a sibling
temp file and `os.replace` keeps either the old or the new state on disk. The
write is `lib/note_io.atomic_write_text`, the one atomic write of the /note
scripts (see `docs/tomo/scripts/lib/note_io.md`).

## WHY VIEW_FILE Is Defined Here

`VIEW_FILE` (`view.md`) is the name of the approval view under all three stage
roots, `tomo-tmp/note/`, `tomo-tmp/amend/` and `tomo-tmp/connect/`.
`note-instructions.py` and `lib/amend_meta.py` import it from here
(`lib/connect_meta.py` takes it from `amend_meta`), and
`lib/amend_meta.remove_view` removes all three views with it, so they never
coexist (spec 051, #299; spec 053; see `docs/tomo/scripts/lib/amend_meta.md`).
This module is the one the others already build on: `amend_meta` imports
`note_meta`, never the reverse, so the constant adds no cycle.

## `source_stays_reason` (spec 052 T5.5)

Set together with an empty hash, at `new` or by `keep_uncovered`. It is "" for a draft from before the field and for a source
that could not be read: the usual sentence is true there. An empty one is
not written, so the drafts of every other run stay as they were.
