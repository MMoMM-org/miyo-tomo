# Privacy

MiYo Tomo is an AI-assisted PKM workflow toolkit for Obsidian. This document
describes Tomo's trust contract: what runs where, what vault data reaches the
LLM, and what is recorded. It complements the MiYo Constitution (Privacy &
Security, L1/L2) and Kado's own `PRIVACY.md`.

## Local-first by design

- Tomo runs inside a **Docker container** with sandbox isolation. It has no
  direct filesystem access to your Obsidian vault.
- **All** vault access (read, search, write) goes through the **Kado MCP
  gateway**, reached only over the loopback interface (`127.0.0.1`) on the
  host. Kado enforces its own default-deny, per-path and per-capability
  permission model — Tomo never bypasses it.
- No third-party telemetry, analytics, or crash reporting. No background
  network calls. Tomo only talks to (a) Kado on localhost and (b) the
  Anthropic API for the Claude model that drives the workflows — both only
  when you initiate a command.

## What vault content reaches the LLM

Tomo's workflows are **user-initiated**: vault content reaches the Claude model
only when you run a command such as `/inbox`. During `/inbox`:

- **Inbox note bodies** — the text of the notes you are processing is sent to
  the model so it can be summarised, classified, and linked.
- **MOC names** — the name (title, or vault path when two MOCs share a
  title) of every MOC Tomo may link to is sent with each inbox item, so the
  model can pick the MOCs that fit it.
- **MOC structural metadata** (per specs 022/023/040) — only for the MOCs the
  model picked for an item, it receives each MOC's topics, H2/H3 **heading
  text**, **editable-callout opener lines** and a `has_footer` flag, to decide
  *where inside the MOC* a link should go. This is real vault content. MOCs the
  model did not pick send their name only.
- **`MiYo/Tomo/exclude/moc`** removes a MOC from the MOCs `/inbox` considers,
  so neither its name nor its structure is sent for inbox items. It is **not an
  access control**: other workflows (`/moc-propose`, the garden audit,
  `/explore-vault`) still read the MOC. Keep sensitive MOCs behind Kado's deny
  rules instead.
- **Note paths and titles** — appear in the per-item result so links and
  placements can be surfaced for your review.

Scripts read some notes in full, to find the right place for a change and to
protect your own edits:

- **Daily notes** — A script reads the whole daily note of every day a tracker
  value is proposed for, to find the value that stands there now. The
  suggestions document shows that value beside the proposed one. Where it could
  not, the script looks again when it builds the instruction set.
- **Inbox notes** — A script also reads every inbox note in full before the
  analysis and keeps only a fingerprint of its text. It reads the note again
  when it builds the instruction set and writes the new note from it.
- **Notes that get a parent** — When `/inbox` builds the instruction set of an
  approved `/garden-audit` report, a script reads in full each note whose parent
  line a fix adds to or rewrites; the same goes for the notes that a new or an
  extended MOC is to list.
- **MOCs that get an entry** — When it builds an instruction set, a script reads
  the whole MOC to find the place for the entry.
- **Notes your tag handlers write to** — A script reads the whole target note to
  look for the place the handler names. If the handler has an output format, the
  model reads the section at that place too.

The scripts hand none of these texts and values to the model. What the model
reads itself is named above. If you ask Tomo
about a suggestions document or an instruction set, the model reads the file
and sees the values in it.

Other commands read notes too:

- **`/note`** — the template and the inbox note you name reach the model in full.
- **`/moc-propose`** — for each candidate note whose topics Tomo does not know
  yet, the model gets the first 800 characters. A script reads the notes of a
  proposed MOC in full to find the parent they have now.
- **`/explore-vault`** — a script reads every MOC and every note in the folders
  you configured in full and keeps their titles, tags, topics and links for later
  runs. `/moc-propose` repeats this when that data is out of date. During the
  setup the model reads your templates and up to seven recent daily notes.
- **`/garden-audit`** — the scan reads no note text: it uses that data and the
  list of links Kado gives it.
- **Voice memos** — a script copies the audio file into the container and turns
  it into text there; the model writes that text into your inbox.

During **companion mode** — when you ask Tomo in conversation to compose or
compile an artifact (an overview, list, summary, comparison, a Bases view, or a
Canvas) and write it to your inbox:

- **Note content read for compilations** — when a companion skill gathers
  source notes to synthesise or compile, the bodies of those notes are sent
  to the model. Only notes you explicitly reference or that fall within the
  scope you confirm are included.
- **Template fetches** — when a companion skill retrieves a note template
  from the vault to fill or extend, that template's content reaches the
  model. Templates contain structural markup, not personal data.
- **No new network surface** — companion mode uses the same two surfaces as
  every other Tomo command: Kado on loopback and the Anthropic API. No
  additional endpoints are contacted.

During **`/review`** — when you ask Tomo to review a finished week, month or
quarter:

- **Your daily notes of the period** — from every daily note dated in the
  period, the sections you named in the setup (for example the Daily Log, the
  end-of-day fields, your habits), the **tracker values** such as sleep, energy
  and sport, the tasks with their done state, and the notes those sections
  link or embed for the same day — in a journal-style vault that is the
  Dayplanner and the entry of the current year in the **5 Year Journal**. Only
  text that belongs to the period reaches the model; earlier years and "On
  This Day" sections do not.
- **Living task notes** you named in the setup (for example a `Next Todos`
  note), so the review can tell which tasks were done in the period.
- **Weekly notes** of the weeks that overlap the month or quarter, for a
  monthly or quarterly review, and for a quarterly review the **monthly notes**
  of the quarter's three months.
- **Vault growth** — the **number** of notes created in the period and the
  **paths** of the MOCs changed in it, not their content. The list of the
  created notes goes into the review document, which a script writes, and is
  handed to no model.
- **Your previous reviews** — the notes of the periods before, read through
  Kado like every other note: for a weekly review the previous week's note and
  the note of the month before the month the week starts in, for a monthly
  review the previous month's note and the note of the quarter before, for a
  quarterly review the previous quarter's note. The model sees their text —
  your own sections and Tomo's earlier blocks alike — so the review can follow
  up what they left open, intended or kept returning to.
- **The weekly, monthly or quarterly note itself**, so the review section can
  be placed under the right heading, and during the setup its template. During
  the setup the model also sees the names of the templates in your templates
  folder, the headings of the template it offers you to map to review sections,
  and, when no heading for the review's place can be proposed, the headings of
  your two most recent weekly, monthly or quarterly notes — their headings, not
  their text. The descriptions and keywords you confirm for the mapped sections
  are saved in your vault config and reach the model with the period read.
- **The review document you edited** — in Pass 2 a script reads the edited
  document and tells the model only counts and ids: how many items you kept,
  unticked, deleted or added. The model then sees the preview of the review
  section as it will land in your weekly, monthly or quarterly note — the items
  you kept and added, in your wording, the habit averages among them (a line
  such as "Energy: average 3 over 6 days" is part of the section) — with the
  note's path and the heading it goes under; when the place cannot be resolved
  (the heading is missing, too deep, or clashes with one of your own), the
  note's headings too, so you can pick one. When you mapped template sections,
  a script reads the note to find each section's heading and Tomo's own block
  in it, and the preview shows for each mapped section the lines that will
  land between Tomo's markers; if a block Tomo wrote earlier was moved, the
  preview names the heading it now sits under, so you can confirm the move —
  nothing else of the note's text. The instruction set is written to your
  inbox by a script and is not shown to the model.

Besides the model of your session, three Claude sub-agents see this content in
a review: Haiku condenses the period week by week, Sonnet takes up what your
previous reviews left open, intended or kept returning to, and Sonnet also writes
the proposals from the condensed weeks and those carried items.

A review reads your journal, so it reaches the most personal content a vault
holds. Folders you do not want reviewed — a therapy journal, client notes —
keep behind Kado **deny rules**: `/review` reads only what the Kado key
allows, and the run report says when a day could not be read. The setup
chooses which daily sections are read; sections it does not name stay out.

During **`/amend`** — when you ask Tomo to change a section of a note you
already filed:

- **The section you name** — with its subsections, plus the heading just
  before it and the heading just after it with the text under each, read
  through Kado so the model can draft the change in context. It is never the
  frontmatter or the rest of the note. A script reads the whole note to check
  it and to fingerprint the section; the rest of its text is not handed to
  the model.
- **The note's headings** — when the heading you named is missing or appears
  more than once, the note's headings (with their level) reach the model so
  you can pick one.
- **Your new text and the view** — the text you ask for, and the view of the
  section as it will read after the change.

This is the intended design: you trigger the run, and the model needs your note
content and the target MOCs' structure to propose accurate placements. Tomo
proposes; you confirm before anything is applied.

## What Tomo records (metadata only)

Per MiYo Constitution L2, **Tomo's own records** — its logs, its error output
on **stderr** and its cost records — carry **metadata only**: paths, dates,
counts and states. They go nowhere but your machine, never to any external
service.

This scope is deliberate: "metadata only" is a promise about what Tomo writes
*about* a run, **not** a promise that no content rests on your machine. The
content Tomo reads also rests in places Tomo does not own; the section
[Where read content rests](#where-read-content-rests) names them.

The MOC-insertion resolution telemetry (`instruction-render.py`) emits a single
metadata-only line per run containing:

- per-tier resolution **counts** (heading / new_section / callout / line /
  unresolved / tier1_confident, plus the MOC count),
- numeric `fit_confidence` **values**, and
- MOC vault **paths**.

It **never** records heading text, callout text, note content, or frontmatter
values. The `/review` scripts follow the same rule: no daily-note text, journal
answer, tracker value or proposal text appears in their error output or in
the cost log — only paths, dates, counts and states (tested).

## Where read content rests

Everything the model reads has to pass through your machine, and some of it
stays there after the run. These are the places, named so that you can decide
what to do with them:

- **Claude Code's session transcripts in the container home.** Every Tomo
  session is a Claude Code session, and Claude Code keeps a transcript of each
  one — including every tool result the model saw, so the daily notes,
  journal entries, tracker values and proposals of a `/review` run, and the
  note bodies of an `/inbox` run, are in there in full. They live in the
  instance's Docker home under `home/.claude/projects/`. Tomo never reads,
  trims or deletes them. In a `/review` run each of the three models writes
  its own session transcript in the container home as well, beside the
  transcript of the session you work in. A backup made with `backup-tomo.sh`
  archives the Docker home, so it archives the transcripts too. The same holds
  for the section an `/amend` run read and the text it drafted.
- **Tomo's working folder `tomo-tmp/`** in the instance workspace. A
  `/review` run keeps what it read in the folder `tomo-tmp/review/<period>_review/`:
  one file per day in `days/`, the notes created on each day in `growth/`,
  the weekly and monthly notes a month or quarter reads in `children/`, your
  previous reviews in `previous/`, the rest of the period in `context.json`
  (with `context-<n>.json` parts when it is large), the condensed weeks in
  `digests/`, what the previous reviews left open in `carryover.json` and the
  model's proposals in `proposals.json`. Tomo deletes them once the review
  document is written to your inbox, when you abort the review before that,
  when you drop the review or discard it, and before a new read of the period. If a run is
  interrupted before the document is written — the session ends or a step
  fails — what it read stays there until one of those happens: that
  period's next `/review` continues on it, or replaces it with a new read. A
  run stopped because Kado could not be reached stores nothing. During the
  setup, `rows-<kind>.json` in `tomo-tmp/review/` holds the headings of the
  template and the section rows offered for mapping — setup text, no note text
  — until the setup is saved or the next `/review` starts. While a delivery to
  the inbox is under way, `payloads.json` beside `meta.json` holds the texts
  that delivery writes (the new note, the instruction set and its readable
  instructions), so a stopped delivery can be retried without being planned
  again; Tomo deletes it once the delivery is complete or withdrawn. What
  stays afterwards (`meta.json`) is metadata only. Other commands keep their
  working files there too, for example the per-item results of `/inbox` and
  the draft of `/note`. An
  `/amend` run keeps its draft in `tomo-tmp/amend/`: the section it read with
  the text around it, your new text, the view, and while a delivery is under
  way the texts that delivery writes, but never a copy of the whole note. Tomo
  deletes the draft once it is delivered, and when you abort or drop it. A run
  that stops before the delivery is complete keeps the draft until the next
  `/amend` offers to resume or drop it: an interrupted session, a failed step,
  or a Kado or script error. A delivery that stopped because the note changed,
  could not be read again or a file of that name was already in the inbox
  keeps the draft until you answer Tomo's question about it; your answer then
  drops it, delivers it under a new name or keeps it for the next `/amend`. If
  the session ends before you answer, the draft waits for the next `/amend`,
  which asks whether to resume or drop it. A draft whose state could not be
  read is dropped without asking.
- **Your inbox.** The review document (`<period> Review.md`) holds the
  proposals built from your journal; the instruction set
  (`<period>_review_instructions.json` and `.md`) holds the items you
  approved, in your wording; a review of a week, month or quarter without a
  note yet adds that new note. They stay in the inbox after you applied them,
  like every other document Tomo delivers — removing them is yours to do.
  Hashi removes an applied instruction set and the document it was built from
  only if you turn on its setting **Clean up after full apply**.
  A review you discard stays there too: Tomo only marks it `discarded` in its
  frontmatter, deletes nothing, and no longer lists it.
  An `/amend` instruction set and its readable file hold your new text, the
  note's path and the heading, never the old text; for a replacement the
  instruction set (`.json`) also holds a fingerprint of the old section, the
  readable file does not.
- **Old values in an instruction set.** So that Hashi can compare, the set holds
  as text what Tomo read in short places: the whole `up::` or `related::` line,
  the tracker value, and the value of a property it changes. The readable
  instructions can name such a value too, and the suggestions document and its
  `.json` show the current tracker values.
- **Places in an instruction set.** To say where an entry goes, the set and its
  readable instructions quote the note: a heading, the first line of a callout,
  or the last line or lines of a MOC. A fix for a link names that link.
- **Fingerprints in an instruction set.** Of these longer texts the set holds
  only a fingerprint (SHA-256), from which the text cannot be read back: the
  inbox note to delete, the block or section of a `/review`, and the section an `/amend`
  replaces. When you choose **Apply anyway**, Hashi puts the value or the
  fingerprint of the text it showed you into the set.
- **The folder `state/`** in the instance workspace. It holds no note text:
    - `source-baselines.json` — the path of each inbox note Tomo analysed, with
      the run, the time and the fingerprint. Entries older than 180 days are
      removed at the next write.
    - `review-blocks.json` — the path of each periodic note, Tomo's section
      markers in it and up to five fingerprints per block.
    - `moc-squelch.json` — the topic words of MOC proposals you declined, so
      that they do not come back at once. A topic is removed after a few more
      runs of `/moc-propose`.
    - `inbox-cost-history.jsonl` — run ids, times and counts of `/inbox` runs.

Tomo deletes only its own working files, among them the drafts of `/note` and
`/amend`, and the entries in `state/` that expire as described. Tomo does not
remove the rest, above all the transcripts and the documents in your inbox;
whether and when to remove it is **your choice**. Because the transcripts and the working folder can hold your journal
as plainly as the vault does, protect the instance directory — both `instance/`
and `home/` — **like your vault**: keep it on an encrypted disk (for example a
FileVault-protected volume), give it the same backup and sync rules, and do not
share or commit it.

## Credentials

The Kado **bearer token** lives only in the instance's local `.mcp.json` and is
never committed to git. It authenticates Tomo to the local Kado gateway; it is
not transmitted anywhere else.

## Summary of network surfaces

| Destination | Transport | Purpose | When |
|-------------|-----------|---------|------|
| Kado gateway | `127.0.0.1` (loopback, MCP) | all vault read/search/write | on user-initiated commands |
| Anthropic API | HTTPS | Claude model that drives workflows | on user-initiated commands |

No other inbound or outbound network surfaces exist. Tomo accepts no inbound
traffic and opens no listening ports.

### Maintainer tooling (not shipped)

The table above covers Tomo as you install and run it. The repository also holds
a docs-screenshot tool (`scripts/docs-shots/`) that retakes the pictures in the
documentation. It is maintainer tooling and is not shipped to users. It is not
copied into a Tomo instance, and it runs only when a maintainer starts it by
hand. It works on an invented demo vault and never reads your vault. It has two
network surfaces of its own:

- It downloads the latest Tomo Hashi release from GitHub (`github.com` and its
  release-asset download host) over HTTPS, and only when the maintainer retakes
  the picture of Hashi's preview.
- It drives a separate Obsidian through a Chrome DevTools Protocol (CDP) port on
  loopback (`127.0.0.1`), open only for the length of a run. Obsidian's app updates are off for that
  run.
