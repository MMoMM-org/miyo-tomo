# WHY: lib/amend_meta.py

> Rationale for decisions in `tomo/scripts/lib/amend_meta.py`.
> The module owns `tomo-tmp/amend/<stem>/meta.json`, the stage state of one
> `/amend` draft (spec 051, #299), and the listing of amend stages.

## WHY a Separate Stage Root From /note

`/amend` stages live under `tomo-tmp/amend/`, `/note` stages under
`tomo-tmp/note/`. The two listings answer different questions: `/note` offers
kept and unfinished new notes by title, `/amend` offers kept drafts by target
note, heading and time (PRD F6-AC2). One shared root would make each listing
parse the other's `meta.json` and report it as stale. Separate roots keep both
listings exact and let either command drop its own stages without touching the
other's.

## WHY It Reuses note_meta Helpers but Not NoteDraftMeta

`draw_stem`, the stem pattern, `KADO_CONFIG` and `mark_step_done/failed` are the
same rules for both commands, and `StagedDelivery` calls the mark functions with
the caller's step tuple. Reusing them keeps "a step is done once, in order" and
"a failed step is recorded before its upload" in one place. The field set is
different (target, anchor, fingerprints instead of title and destination), so
the dataclass is new.

The stem regex, the root constants (`META_FILE`, the stage root) and the
`stage_dir`, `write_meta`, `list_stages` and `remove_stage` helpers duplicate
their `note_meta` counterparts deliberately: spec 051 leaves `/note` untouched,
so `note_meta` is not refactored to take a stage root or a meta class. For the
same reason `AmendMeta.frozen()` mirrors `note_meta.is_frozen` rather than
calling it (`is_frozen` checks `/note`'s step tuple). Merging the two modules
into one parameterised stage library is later cleanup.

## WHY frozen() Mirrors note_meta.is_frozen

`deliver` records a step as `failed_step` before uploading it, so the field
means "failed or possibly landed". A draft with any step done, or with a failed
step that is one of the amend steps (`instructions_json`, `instructions_md`),
may already have a file in the inbox; changing it then would leave a landed set
that no longer matches the stage. `kado_config` does not freeze: it stops before
any upload, so nothing can have landed.
A `kado_config` stop after such a failure leaves the recorded step in place
(`note_meta.mark_step_failed`), so the draft stays frozen (T4.6).

## WHY read_meta Checks the Kind/Placement Pairing

A `replace` has no placement; an `insert` is `inside` or `before`. A hand-edited
or corrupt `meta.json` with an `insert` and no placement, or a `replace` with
one, would build an instruction Hashi rejects or, worse, one it applies in the
wrong place. A corrupt stage must never drive a delivery, so `read_meta` refuses
it and the listing reports it as stale.

## WHY meta.json Holds No Note Text

The stage keeps only what resume needs: the target path, the heading, and the
SHA-256 of the full note and of the section at `new`. `deliver` re-reads the
note and compares the hash, so the full text never needs to sit in
`tomo-tmp/`. Vault content stays in the vault (MiYo constitution, privacy). Error
messages name the problem class only, never a value read from `meta.json`.

## WHY AmendMeta Carries staged_sha256

`stage` records the SHA-256 of the `draft.md` it checked; an unfrozen
`deliver` refuses when `draft.md` no longer matches, so the approved view is
what is delivered. The hash rule and its reasons live in `note_meta`
(`docs/tomo/scripts/lib/note_meta.md`, "WHY the Staged Draft's Hash Lives
Here"); `read_meta` checks the field like the other fingerprints: `""` or a
SHA-256 hex digest.

## WHY write_meta Serialises Before Writing

`json.dumps` runs before the disk is touched, so a value that cannot be
serialised raises without creating a file. The write itself goes through
`note_io.atomic_write_text` (temp sibling, then `os.replace`; the temp is
removed on failure), so a failed write leaves the previous `meta.json` or none,
never a partial one a later listing would read as stale or, worse, as a
different draft.

## WHY create_stage Lives Here

`amend-instructions.py new` needs a fresh stage directory under a stem drawn
from the clock. Two runs within the same second must not share one. So
`create_stage` tries the stem of `now`, then of each following second, and
creates the directory with `exist_ok=False`. The first directory it manages to
create is the draft's. The loop sits next to `stage_dir`, not in the script, so
the stem rule and the stage root have one owner. It stops after a minute of
taken stems and raises `FileExistsError`, which is local I/O and exits 2.

## WHY restem_stage Renames the Stage

`deliver --restem` moves an unfrozen draft to a new stem when its inbox name is taken. Up to 0.2.5 it wrote the new
`meta.json`, copied the files and then removed the old stage. A process killed in between left two drafts that `drafts`
listed, and both could be delivered: two sets for one change, and a set is delivered once.

Now there is one folder all the time. `restem_stage` reserves the new stem with `create_stage`, writes the new stem into
the draft's own `meta.json` and renames the folder onto the reserved, empty one. The first write ends the old draft (its
`meta.json` names another stem, so `read_meta` refuses it), the rename starts the new one.

Two names cannot change in one move, so a process can be killed between the write and the rename. Then the move is
decided but not finished, and `finish_restems` finishes it. `drafts` calls it before it lists: the folder would be listed
as `stale` else, and the skill drops what is stale, with the approved draft in it. It is a single rename, so a cut there
leaves the same state for the next `drafts`. A rename that fails stops `drafts` with exit 2, at which the skill drops
nothing.

`finish_restems` renames a folder only when everything fits what `restem_stage` leaves: a usable `meta.json` that is not
frozen and names another valid stem, and an empty folder of that stem. The empty folder is the mark of a move. Without it
the folder is a copy made by hand, perhaps of a draft that was delivered since, and as a draft it could be delivered again.

When the write or the rename fails or is interrupted, the old stem goes back into `meta.json`, then the reserved stage
goes, and the error propagates (exit 2). In this order the empty folder is still there when the old stem could not go
back, and the next `drafts` finishes the move. `payloads.json` is removed first: an unfrozen draft rebuilds it.

The steps are `move_stage` and `finish_moves`, because `/connect` moves its runs in the same way; each command passes in its
folder and how it reads `meta.json`.

Guard: `tests/test_restem_cut.py` ends the process before each change on disk, in the move, in its undoing and in `drafts` after it.

## WHY step_targets Lives Here

`deliver` writes to the names and `drop` reports them as `landed`. Both take
them from `step_targets`: `<inbox><stem>_instructions.json` and `.md`, at the
top level of the inbox recorded at `new`. One owner keeps the two from naming
different files.

## WHY payloads.json Is Read and Written Here

The script decides when `payloads.json` is built and when it is trusted (see
`docs/tomo/scripts/amend-instructions.md`, WHY payloads.json). Its file name
and shape are stage state like `meta.json`, so they have the same owner. A
missing or unusable file raises `MetaError`, which the script turns into
exit 2: a frozen draft must never be rebuilt from a `draft.md` that may differ
from the half already in the inbox.

## WHY the Small Stage Helpers Live Here

`fill_stage`, `read_draft`, `remove_view`, `utc_now` and the stage file names
(`section.md`, `draft.md`) moved here from `amend-instructions.py`; `view.md`
comes from `note_meta` (see the next section).
They are stage state like `meta.json` and `payloads.json`, and the script
must stay within its limit of about 400 lines (SDD ADR-1) while it keeps
argparse, dispatch and the output contract. `note-instructions.py` keeps its
own copies of the others for now; merging the two is a backlog item, not part
of this module. Its `remove_view` is the exception: it calls this one.

## WHY remove_view Removes All Three Views and VIEW_FILE Comes From note_meta

`remove_view` unlinks `view.md` under `tomo-tmp/amend/`, `tomo-tmp/note/` and
`tomo-tmp/connect/`, and every script calls it wherever it removes a view, so
two approval views never coexist (spec 051, #299; spec 053). An `/amend` interrupted at its approval question
(PRD Secondary User Journey 4, Interrupted delivery) leaves its view behind;
the mod shows the amend view first, so without this the next `/note` approval
would open no pane in another language, or show the old diff under "Amend draft"
in English. Each workflow writes its own view again before its approval
question, so removing the others costs no resume.

The function lives here because this module already imports `note_meta` and
`note-instructions.py` can import this module without a cycle; the script itself
has a hyphen in its name and cannot be imported. `VIEW_FILE` is defined once, in
`note_meta`, and re-exported here, so all three stage roots use one file name and
`remove_view` cannot miss a view whose name drifted.

It also removes the temp file a killed write of a view leaves beside it: that
file holds note text, lies outside every stage, and nothing else would clean it.

`CONNECT_ROOT` is defined here and `lib/connect_meta.py` takes it from here:
that module imports this one, so the other direction would be a cycle.

## WHY the `_under` Functions Exist

`lib/connect_meta.py` needs the same stem check, free-stem search, listing of
stems and removal for its own root (spec 053 T2.5). `stage_under`,
`create_under`, `stems_under` and `remove_under` take the root; the functions of
this module call them with `tomo-tmp/amend/`. `state_problem` checks the
fields both kinds of meta.json share.
