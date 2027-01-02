# Privacy

MiYo Tomo is an AI-assisted PKM workflow toolkit for Obsidian. This document
describes Tomo's trust contract: what runs where, what vault data reaches the
LLM, and what is recorded. It complements the MiYo Constitution (Privacy &
Security, L1/L2) and the `PRIVACY.md` pages of Kado and Tomo Hashi.

## In short

- **Note text goes to Anthropic.** When you run a command or ask something, the
  note text that Claude reads for it is sent there:
  [which text that is](#what-vault-content-reaches-the-llm).
- **Kado's rules decide what Tomo can reach.** The one exception you turn on
  yourself: with [Tomo Context](#in-every-session), Tomo Hashi hands Claude what
  you select in the Obsidian editor.
- **Copies stay in the instance folder**, so protect it like your vault:
  [where they are and how long they stay](#where-read-content-rests).
- **Tomo sends no usage data, Claude Code does:**
  [what it sends, and how to turn it off](#what-claude-code-sends-and-how-to-turn-it-off).
- **In your vault, Tomo's commands write only into the inbox folder.** They write
  their documents there, set a state property in your inbox notes and delete
  nothing: [the full list](docs/usage.md#what-tomo-does-and-doesnt-change). Only
  your Kado key enforces this, so
  [give it write access to the inbox alone](docs/setup.md#4-kado-connection).

## Local-first by design

- Tomo runs inside a **Docker container** with sandbox isolation. It has no
  direct filesystem access to your Obsidian vault.
- Tomo reads, searches and writes the vault through the **Kado MCP gateway**,
  reached over the loopback interface (`127.0.0.1`) on the host unless you entered
  another host during the install. Kado enforces its own default-deny, per-path
  and per-capability permission model — Tomo never bypasses it.

## What vault content reaches the LLM

Tomo's workflows are **user-initiated**: vault content reaches the Claude model
only when you run a command such as `/inbox` or send Claude a message. The model
needs your note content and the target MOCs' structure to propose accurate
placements; you confirm before anything is applied.

### `/inbox`

- **Inbox note bodies** — the text of the notes you are processing is sent to
  the model so it can be summarised, classified, and linked.
- **MOC names** — the name (title, or vault path when two MOCs share a
  title) of every MOC Tomo may link to is sent with each inbox item, so the
  model can pick the MOCs that fit it.
- **MOC structural metadata** — only for the MOCs the model picked for an item,
  it receives each MOC's topics, H2/H3 **heading text**, **editable-callout
  opener lines** and whether it has a footer, to decide *where inside the MOC* a
  link should go. This is real vault content. MOCs the model did not pick send
  their name only.
- **`MiYo/Tomo/exclude/moc`** removes a MOC from the MOCs `/inbox` considers, but
  only from the next `/explore-vault` on. Then neither its name nor its structure
  is sent for inbox items; until then both can be. It is **not an access
  control**: other workflows (`/moc-propose`, the garden audit,
  `/explore-vault`) still read the MOC. Keep sensitive MOCs behind Kado's deny
  rules instead.
- **Names from your setup** — with each inbox item the model also gets the tags
  Tomo may propose, your trackers with their descriptions and keywords, and the
  names of MOCs that your MOCs link to but that do not exist yet.
- **Note paths and titles** — appear in the per-item result and in the reports of
  both passes, so links and placements can be surfaced for your review.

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
reads itself is named above. If you ask Tomo about a suggestions document or an
instruction set, the model reads the file and sees the values in it. If you ask
it to put an entry somewhere else, it also opens what Tomo has stored about all
your MOCs and notes (`config/`, see
[Where read content rests](#where-read-content-rests)).

### Other commands

- **`/note`** — the template and the inbox note you name reach the model in full.
  The first time, the model also sees the names of all templates in your template
  folder.
- **`/moc-propose`** — the model sees the names, paths, topic words and parents of
  all candidate notes. For each candidate note whose topics Tomo does not know
  yet, the model gets the first 800 characters. A script reads the notes of a
  proposed MOC in full to find the parent they have now.
- **`/explore-vault`** — a script reads every MOC and every note in the folders
  you configured in full and keeps their titles, topic words, tags and parents
  for later runs, of MOCs also the headings and the first lines of callouts.
  `/moc-propose` repeats this when that data is out of date. In every run the
  model sees your folder names with note counts, the titles of up to ten MOCs,
  example tags and the full text of the templates you mapped. In the **setup**,
  which is the first run and every run with `--confirm`, the model also reads:
    - the names of all tags your Kado key allows,
    - up to seven recent daily notes in full, to find your trackers,
    - about 20 notes in full, sampled from the inbox and your note folders, to
      find the callouts you use. When your templates show no relationship
      markers such as `up::`, it looks for them in such a sample too.
- **`/garden-audit`** — the scan reads no note text: it uses that data and the
  list of links Kado gives it. The model sees how many problems each folder has
  and the exclusions you set; a script writes the report with the names of your
  notes into your inbox.
- **`/tomo-setup`** and **`/tomo-template`** — the model reads in full the
  templates you mapped, or the template you name and the notes it includes.
- **Voice memos** — a script copies the audio file into the container and turns
  it into text there; the model writes that text into your inbox. The copy of the
  audio file is deleted afterwards.

### In conversation

When you ask something without a command — a question about your vault, a note
you pick with `@`, a `[[link]]` — the model searches your vault through Kado and
reads the notes it finds in full. It does not ask you before each note: your Kado
key decides what it can reach.

During **companion mode** — when you ask Tomo in conversation to compose or
compile an artifact (an overview, list, summary, comparison, a Bases view, or a
Canvas) and write it to your inbox:

- **Note content read for compilations** — when a companion skill gathers
  source notes to synthesise or compile, the bodies of those notes are sent
  to the model. Which notes these are follows from your request; Tomo is told to
  ask first when the request is unclear or large.
- **Template fetches** — when a companion skill retrieves a note template
  from the vault to fill or extend, that template's content reaches the
  model, including any text you wrote into it.

### `/review`

During **`/review`** — when you ask Tomo to review a finished week, month or
quarter:

- **Your daily notes of the period** — from every daily note dated in the
  period, the sections you named in the setup (for example the Daily Log, the
  end-of-day fields, your habits), the **tracker values** such as sleep, energy
  and sport, the tasks with their done state, and the notes those sections
  link or embed for the same day — in a journal-style vault that is the
  Dayplanner and the entry of the current year in the **5 Year Journal**. Only
  text that belongs to the period reaches the model; earlier years and "On
  This Day" sections do not. Of the daily note after the period, only the fields
  that describe the day before are used.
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

### `/amend`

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

### `/connect`

During **`/connect`** — when you ask Tomo to give a filed note its parent, an
entry in a MOC, related notes and tags — the model receives:

- **The whole note you connect**, with its frontmatter.
- **The names of all your MOCs** that the last `/explore-vault` found, except those
  with the exclude tag below.
- **What Tomo has stored about the MOCs that may fit by their name**, up to six
  at a time: path, title, topic words, headings and the first lines of callouts.
- **The headings of the MOCs it looks at**, with the number of entries below
  each: the ones that may fit, up to six at a time, and the parents the note has.
- **The beginning of notes that may be related**: the path, the heading or tag
  that led to the note, and its first 1,500 characters, frontmatter included. One
  search gives up to twelve notes. When you ask for another MOC, Tomo searches
  again, so a run can send more than twelve.
- **The tags Tomo may propose**: each prefix it may use, with all its known values.
  These are the values in your settings and those the last `/explore-vault` found in
  your notes, so **tag values from other notes are sent**, too.
- **The list you approve**, with what the note holds for parents, related notes and
  tags, and of the MOC the line above and the line below the new entry, up to 80
  characters each.
- **Paths and links** — the notes that fit the name you typed, the parents the
  note has, and the two files in your inbox.

The rest of a MOC and the rest of a related note are not handed to the model. A
script reads the MOCs it looks at in full, to see whether they list the note and
where the entry goes. It also reads the instruction sets in your inbox, to see
whether one of them changes the same note; the model sees only the names of the
files.

A MOC with the tag `MiYo/Tomo/exclude/moc` is not proposed. Its name and what
Tomo has stored about it are left out only after the next `/explore-vault`: until
then both can be sent. A link to it is always sent when one of the texts above
holds it.

### In every session

Whichever command you run:

- **Your settings** — the model reads from `config/` what a command needs: your
  folders, tags, trackers and rules.
- **Claude's memory** — Claude may note down what could help in later sessions,
  and Claude Code loads these notes again at the start of a session. `/memory`
  turns this off.
- **"You should know"** — Tomo turns on this helper of Claude Code. During longer
  tasks it rereads the conversation from time to time, with the note text in it,
  and warns you about something you may have missed. Each time is one more request
  to the same model. `/plugin disable cc-plugin-you-should-know@builtin` turns it
  off.
- **Tomo Context** — off unless you turned it on during the install or an update.
  While it is connected, every message you send carries the path of the note that
  is open in Obsidian and the text you have selected there, up to 100,000
  characters. This comes from Tomo Hashi, not through Kado, so **Kado's deny
  rules do not apply to it**.

## What Tomo records (metadata only)

Per MiYo Constitution L2, **Tomo's own records** — its logs, its error output
on **stderr** and its cost records — carry **metadata only**: paths, names,
dates, counts and states. Tomo sends them to no service. The error output of a
script is part of what the model sees, so the paths and names in it reach the
Anthropic API with the rest of the session.

This scope is deliberate: "metadata only" is a promise about what Tomo writes
*about* a run, **not** a promise that no content rests on your machine. The
content Tomo reads also rests in other places, not all of them Tomo's own; the
section [Where read content rests](#where-read-content-rests) names them.

One line per instruction set is about the places Tomo found for links in your
MOCs. It holds the **counts** per kind of place, the numeric confidence
**values** and the vault **paths** of the MOCs. It **never** records heading
text, callout text, note content, or frontmatter values. The `/review` scripts
follow the same rule: no daily-note text, journal answer, tracker value or
proposal text appears in their error output or in the cost log — only paths,
dates, counts and states (tested).

## Where read content rests

Everything the model reads has to pass through your machine, and some of it
stays there after the run. These are the places, named so that you can decide
what to do with them. An instance has two folders: `instance/` is the workspace,
with `config/`, `cache/`, `state/` and `tomo-tmp/` in it, and `home/` is the home
of the container.

- **Claude Code's session transcripts in the container home.** Every Tomo
  session is a Claude Code session, and Claude Code keeps a transcript of each
  one — including every tool result the model saw, so the daily notes,
  journal entries, tracker values and proposals of a `/review` run, and the
  note bodies of an `/inbox` run, are in there in full. The same holds for the
  section an `/amend` run read and the text it drafted. It also holds for the
  note and the beginnings of other notes a `/connect` run read and the list it
  showed. The transcripts live in the
  instance's Docker home under `home/.claude/projects/`. In a `/review` run each
  of the three models writes its own session transcript in the container home as
  well, beside the transcript of the session you work in. So do the sub-agents of
  `/inbox`. Tomo never reads, trims or deletes the transcripts. Claude Code
  deletes each one after 30 days, unless you set another number with
  `cleanupPeriodDays` in `home/.claude/settings.json`.
- **What else Claude Code keeps in `home/.claude/`.** `history.jsonl` holds
  everything you typed, and a folder `memory/` beside the transcripts holds the
  notes of Claude's memory. Both stay until you delete them. Earlier versions of
  files that Claude changed lie in `file-history/`, for 30 days like the
  transcripts.
- **Tomo's working folder `tomo-tmp/`.** Each command keeps its files here:
    - **`/inbox`** — `items/` holds a summary of each item with the proposed
      entries, and of a long note sometimes the whole text. The next Pass 1
      deletes it. The files behind the last suggestions document stay until the
      next one replaces them. `tag-handler-runs.json` keeps the texts that tag
      handlers put together for each suggestions document, because you can approve
      an older one later. Entries older than 180 days are removed at the next
      write.
    - **`/note`** — `note/` holds the template, your inbox note in full and the
      draft, until the draft is delivered or dropped. An interrupted run keeps
      them for the next `/note`.
    - **`/review`** — A `/review` run keeps what it read in the folder
      `tomo-tmp/review/<period>_review/`: one file per day in `days/`, the notes
      created on each day in `growth/`, the weekly and monthly notes a month or
      quarter reads in `children/`, your previous reviews in `previous/`, the
      rest of the period in `context.json` (with `context-<n>.json` parts when it
      is large), the condensed weeks in `digests/`, what the previous reviews
      left open in `carryover.json` and the model's proposals in
      `proposals.json`. Tomo deletes them once the review document is written to
      your inbox, when you abort the review before that, when you drop the review
      or discard it, and before a new read of the period. If a run is interrupted
      before the document is written — the session ends or a step fails — what it
      read stays there until one of those happens: that period's next `/review`
      continues on it, or replaces it with a new read. A run stopped because Kado
      could not be reached stores nothing. During the setup, `rows-<kind>.json`
      in `tomo-tmp/review/` holds the headings of the template and the section
      rows offered for mapping — setup text, no note text — until the setup is
      saved or the next `/review` starts. While a delivery to the inbox is under
      way, `payloads.json` beside `meta.json` holds the texts that delivery
      writes (the new note, the instruction set and its readable instructions),
      so a stopped delivery can be retried without being planned again; Tomo
      deletes it once the delivery is complete or withdrawn. What stays
      afterwards (`meta.json`) is metadata only.
    - **`/amend`** — An `/amend` run keeps its draft in `tomo-tmp/amend/`: the
      section it read with the text around it, your new text, the view, and while
      a delivery is under way the texts that delivery writes, but never a copy of
      the whole note. Tomo deletes the draft once it is delivered, and when you
      abort or drop it. A run that stops before the delivery is complete keeps
      the draft until the next `/amend` offers to resume or drop it: an
      interrupted session, a failed step, or a Kado or script error. A delivery
      that stopped because the note changed, could not be read again or a file of
      that name was already in the inbox keeps the draft until you answer Tomo's
      question about it; your answer then drops it, delivers it under a new name
      or keeps it for the next `/amend`. If the session ends before you answer,
      the draft waits for the next `/amend`, which asks whether to resume or drop
      it. A draft whose state could not be read is dropped without asking.
    - **`/connect`** — `connect/` holds the whole note, the beginnings of the
      notes that may be related, your tag prefixes with their known values, the
      names, topic words, headings and first lines of callouts of your MOCs, the
      proposals with their reasons and the list you see, and while a
      delivery is under way the texts that delivery writes. Tomo deletes this
      once both files are in your inbox, and when you abort or drop the run. An
      interrupted or failed run keeps it, and the next `/connect` offers to resume
      or drop it. A run whose state could not be read is dropped without asking.
    - **Other commands** keep their last lists, reports and drafts until the next
      run replaces them, for example the names of your MOCs, the results of an
      audit or an overview you asked for.
    - **What piles up** — copies of the Tomo documents in your inbox
      (`inbox-cache/`), the new notes of past runs (`rendered/`), and the
      candidate notes, topics and proposals of every `/moc-propose` run. These
      files stay until you delete them. Do that only when no suggestions
      document, draft or review is waiting, because Tomo may still need them
      then.
- **Your inbox.** Whatever Tomo delivers rests here: suggestions documents with
  summaries of your notes, new notes, MOC proposals and audit reports with the
  names of your notes, the text of voice memos, templates and overviews you asked
  for. The review document (`<period> Review.md`) holds the proposals built from
  your journal; the instruction set (`<period>_review_instructions.json` and
  `.md`) holds the items you approved, in your wording; a review of a week, month
  or quarter without a note yet adds that new note. They stay in the inbox after
  you applied them, like every other document Tomo delivers — removing them is
  yours to do. Hashi removes an applied instruction set and the document it was
  built from only if you turn on its setting **Clean up after full apply**.
  A review you discard stays there too: Tomo only marks it `discarded` in its
  frontmatter, deletes nothing, and no longer lists it.
  An `/amend` instruction set and its readable file hold your new text, the
  note's path and the heading, never the old text; for a replacement the
  instruction set (`.json`) also holds a fingerprint of the old section, the
  readable file does not.
  A `/connect` instruction set and its readable file hold the links, tags and the
  entry you approved, not the reasons. They also hold the line or property they
  change, as it was, and the heading, callout or line where something new goes.
- **Old values in an instruction set.** So that Hashi can compare, the set holds
  as text what Tomo read in short places: the whole `up::` or `related::` line,
  the tracker value, and the value of a property it changes. The readable
  instructions can name such a value too, and the suggestions document and its
  `.json` show the current tracker values.
- **Places in an instruction set.** To say where an entry goes, the set and its
  readable instructions quote the note: a heading, the first line of a callout,
  the head of a table, or the last line or lines of a MOC. A fix for a link names
  that link.
- **Fingerprints in an instruction set.** Of these longer texts the set holds
  only a fingerprint (SHA-256), from which the text cannot be read back: the
  inbox note to delete, the block or section of a `/review`, and the section an `/amend`
  replaces. When you choose **Apply anyway**, Hashi puts the value or the
  fingerprint of the text it showed you into the set.
- **What Tomo knows about your vault, in `config/`:**
    - `moc-structure-cache.yaml` — for every MOC and every note in the folders
      you configured the path, the title, topic words, the tags and the parent as
      the note names it; for MOCs also the headings, the first line of each
      callout Tomo may write into, and the links that lead to no note. It stays
      until the next `/explore-vault` or `/moc-propose` replaces it.
    - `discovery-cache.yaml` — the same about your MOCs only, and your folder
      names with note counts. It stays until the next `/explore-vault` replaces
      it.
    - Your settings, which name folders, notes, tags and trackers of your vault:
      `vault-config.yaml`, its readable copy `vault-config.md` with some MOC
      titles, `user-rules/`, `tag-handlers/`, `note-processes/` and
      `garden-audit-exclusions.yaml`. They stay until you change or delete them.
    - `garden-audit-pushback.yaml` — the path of each note whose audit advice you
      put off, and until when. An entry that has run out is removed at the next
      write.
- **Lists for the `@` picker, in `cache/`.** `vault-files.txt` and
  `inbox-files.txt` hold the paths of all notes your Kado key allows. When you use
  `@`, Tomo renews a list that has become too old. `picker-debug.log` records what
  you typed after `@` and the first five paths it offered; it grows until you
  delete it.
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
- **Backups.** `backup-tomo.sh` archives `config/` and the whole Docker home, so a
  backup holds the transcripts too, and with them your Kado token and your Claude
  sign-in. The archives lie in `tomo-backups/` beside `instance/` unless you name
  another place, and the ten newest are kept unless you set another number.
  `tomo-tmp/`, `cache/` and `state/` are not in them.

Tomo deletes only its own working files, among them the drafts of `/note`,
`/amend` and `/connect`, and the entries in `state/` that expire as described. Tomo does not
remove the rest, above all the transcripts and the documents in your inbox;
whether and when to remove it is **your choice**. Because the transcripts and the
working folder can hold your journal as plainly as the vault does, protect the
instance directory — both `instance/` and `home/` — **like your vault**: keep it
on an encrypted disk (for example a FileVault-protected volume), give it the same
backup and sync rules, and do not share or commit it. The same goes for every
backup.

## Credentials

Tomo keeps these secrets in the instance and commits none of them to git. Guard
them, because anyone who can read the instance directory or a backup can use them:

- The Kado **bearer token** in `instance/.mcp.json`. It authenticates Tomo to the
  Kado gateway and is not transmitted anywhere else.
- Your **Claude sign-in** in `home/.claude/.credentials.json`. The installer copies
  it from your own `~/.claude/` if it finds one there.
- With Tomo Context, the **token of Tomo Hashi** in `tomo-install.json` and in
  `home/.claude/ide/`.

## Summary of network surfaces

| Destination | Transport | Purpose | When |
|-------------|-----------|---------|------|
| Kado gateway | `127.0.0.1:23026` by default (HTTP, MCP) | all vault read/search/write | when you run a command, send a message or type `@`; while a session is open, the status line checks the connection about once a minute |
| Anthropic API | HTTPS | the Claude model that drives the workflows | when you run a command or send a message |
| Claude Code's own services | HTTPS | usage figures, to Anthropic and a logging service; error reports, to an error-tracking service; the connectors of your claude.ai account | while a session is open |
| Notifier on your machine | `127.0.0.1:9998` | shows Claude Code's notices on your desktop, such as "Claude needs your permission" | when Claude waits for you |
| Tomo Hashi, only with Tomo Context | `127.0.0.1:23027` by default | the path of the open note and the text you select | while a session is open |
| Docker Hub, Debian, npm; with voice also PyPI and `huggingface.co` | HTTPS | the parts of the container and the speech model | when the container image is built, and when you turn on voice |
| Web pages and web search | HTTPS | what Claude looks up for your request | when Claude uses Claude Code's web tools, see below |

One port listens on your machine: the launcher starts the notifier on
`127.0.0.1:9998`, which only your own machine can reach. Port 10000 is open only
while a session runs that you started with `--auth-port` or with `exposeAuthPort`
set, for the sign-in inside the container. Only your own machine can reach that
port too.

### What Claude Code sends, and how to turn it off

**Tomo itself** has no telemetry, analytics or crash reporting. **Claude Code**,
the program Tomo runs in, sends usage figures and error reports of its own, and
Tomo does not turn that off. According to its documentation, the usage figures
never hold prompts or file paths, and known patterns of secrets, file paths, email
addresses and other personal information are redacted in the error reports.

If you sign in with a claude.ai subscription, the connectors of that account, such
as mail or calendar, are there in a Tomo session too. Claude can pass note text to
a connector, or put it into a web search, when it uses one for your request.

Whether you are asked before Claude Code opens a web page or searches depends on
the permission mode. Manual mode asks, except for some documentation sites. Auto
mode checks the request itself instead, and `--yolo` skips the question. Unless you
[choose a mode](docs/usage.md#launcher-flags-and-slash-commands) for the launcher,
Tomo sets none, and current versions of Claude Code then start in auto mode where
it is available. Before it opens a page, Claude Code sends the name of the site to
Anthropic for a safety check.

The usage figures, the error reports, the connectors and the web tools can be
turned off in `home/.claude/settings.json`. The file exists already: add the three
keys below inside its outer braces and keep the rest. If it has an `env` or a
`permissions` key, put the entries into that one. An update of Tomo keeps them.

```json
{
  "env": { "DISABLE_TELEMETRY": "1", "DISABLE_ERROR_REPORTING": "1" },
  "disableClaudeAiConnectors": true,
  "permissions": { "deny": ["WebFetch", "WebSearch"] }
}
```

`DISABLE_TELEMETRY` also turns off "You should know" and
[some other features](https://code.claude.com/docs/en/env-vars#features-that-need-feature-flag-fetching);
Remote Control can become unavailable. If you keep the web tools,
`"skipWebFetchPreflight": true` turns off only the safety check.

If you say yes when Claude Code asks whether Anthropic may look at your session,
or if you send `/feedback`, the conversation is uploaded with the note text in it.
How long Anthropic keeps what it receives, and whether it may train models with
it, depends on your Claude account and its privacy settings. Claude Code's page on
[data usage](https://code.claude.com/docs/en/data-usage) explains both.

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

The live walks (`scripts/live-walk/`) and the evals (`scripts/run-evals.sh`) are
maintainer tooling too: they run Claude on test notes and use the Anthropic API.
The scripts that count the tokens of past sessions read the transcripts on the
maintainer's machine and send nothing.
