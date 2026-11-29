# WHY: lib/review_read_text.py

> Rationale for decisions in `tomo/scripts/lib/review_read_text.py`.
> The module renders the `report` of a `review-read.py` `ok` output as the
> lines the script prints in `report_text` and step 4 of the periodic-review
> skill shows verbatim (spec 047 Phase 9 live walk, F-R5-1).

## WHY the Script Renders the Report (Spec 047 Walk F-R5-1)

WHY: step 4 listed the report fields for the model to print, field by field.
In four live runs (R3c, R4, R5, R5b) the read result was not shown: the
session went from it straight to `review-digest.py plan`. In R5b, after a
`STRICT` block was added, the continue line was shown but the report of a new
read again was not. The owner chose that the script prints
the line (walk decision 2026-11-29, see
docs/tomo/dot_claude/skills/periodic-review.md, "Why Step 4's STRICT Block").
The skill now has one thing to do, show `report_text`, and the content of the
lines is testable without a model.

## WHY These Lines and No Others

WHY: the lines cover exactly what the old "`ok` otherwise" bullet named, so
the user sees what they saw when the model followed the bullet: per day the
dailies with their `state`, the `linked` notes `missing` or `failed`,
`day_after`, `task_notes`, the weekly and monthly status and notes when the
report holds them (a week has none, a month the weekly ones, a quarter both),
`growth`, `kado_empty` with the access hint, the pacing line, the two advice
sentences, the not-read sentence and one line per previous note. The
continued bullet's line comes first on `continued: true`, so both bullets are
one list. A `read` linked note is not named: the bullet named only the
missing and failed ones, and a month's read links would bury them.

## WHY One Line per Day

WHY: a month has about 30 days and a quarter about 90. One line per day keeps
every daily, its state and its linked problems together and still lets the
user scan the dates; nothing the bullet named is dropped.

## WHY `kado_empty` and `check-key-access` Are One Line

WHY: `lib/review_period.py` sets `check-key-access` exactly when
`kado_empty` is non-empty, so two lines would say the same sources twice. The
merged line names the sources and the key hint. `kado_empty` without the
advice (not produced today) still gets the access hint of the skill's rule
that an empty answer may mean the key cannot read the folder; the advice
without sources says "some sources".

## WHY No Line When `not_read` Is Empty

WHY: the bullet forbade saying that everything was read. An empty `not_read`
only means no read was left over after the end pass; the pacing line already
says `not read 0`, and no line adds a completeness claim.

## WHY an Unknown Advice Token Is Named

WHY: the advice set is the `ADVICE_*` constants of `lib/review_pacer.py` and
`lib/review_period.py`, imported here so the tokens have one source. A token
added there without a sentence here is printed as `Advice: <token>` rather
than dropped; a test asserts every constant has its sentence.

## WHY English, Paths, States and Counts Only

WHY: the lines are English: the fix brief for F-R5-1 asked for English lines,
and the skill shows them verbatim. The `report` holds no note text (CON-3, PRIVACY.md), and the lines
are built from it alone: paths, names, dates, states and counts. The module
is pure (no Kado, no file I/O, no clock), so it is tested on plain dicts.
