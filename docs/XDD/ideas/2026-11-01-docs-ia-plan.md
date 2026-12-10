# User Docs: Information Architecture Plan (#41)

> Status: approved, steps 1 to 6 done. Created 2026-11-01. Addendum 2026-12-09 (steps 8 to 10) approved 2026-12-09; steps 8 to 10 done. Step 7 (screenshots) done 2026-12-10 through spec 048 ([close-out](../specs/048-docs-screenshots/close-out.md)), amended: see § Further migration steps.
> Scope: the reader-facing pages in `docs/`. `docs/tomo/`, `docs/XDD/`, `docs/ai/` and `docs/evolution/` are maintainer material and stay where they are.

## Inventory

| Page | Lines | Last change | Role today |
|---|---:|---|---|
| `README.md` (root) | 225 | current | Pitch, quick start, repo structure, agents, commands |
| `docs/README.md` | 33 | 2026-06-06 | Index and quick links |
| `docs/installation.md` | 72 | 2026-06-01 | Lean install path |
| `docs/setup.md` | 282 | 2026-07-13 | Install walkthrough, launcher, updates, cleanup |
| `docs/configuration.md` | 253 | 2026-06-23 | Config model and settings reference |
| `docs/usage.md` | 378 | 2026-10-24 | Sessions; one 275-line "Common workflows" section; command reference |
| `docs/troubleshooting.md` | 515 | 2026-10-24 | Errors by area; 234 lines are Inbox Processing |
| `docs/template-syntax.md` | 273 | 2026-07-12 | Template reference |
| `docs/instructions-json.md` | 1498 | 2026-10-29 | Hashi consumer contract, not a reader page |

## Gaps found

Measured by searching the five main pages (`usage`, `setup`, `configuration`, `troubleshooting`, `installation`). A hit shows that a word appears, not that the topic is explained, so "covered" below still needs a reader test.

| Topic | State |
|---|---|
| `/garden-audit` | Only the root README names the command. `usage.md` mentions "garden" but not the command |
| Force Atomic Note | Not mentioned on any page |
| Backup and restore | Not mentioned, although `scripts/` ships them |
| Deactivating a tracker (`active: false`) | Not mentioned, shipped in #38 |
| `/moc-propose` | In `usage.md` only; no troubleshooting entry |
| `@` file picker | In the root README and `troubleshooting.md` only; no usage entry |
| Concepts primer | Missing: two passes, the three components, what a MOC proposal or instruction set is |
| FAQ | Missing |
| Screenshots | None, no image convention |

`configuration.md` is the page most likely to be stale: it last changed on 2026-06-23, before the tracker work and spec 042.

## Proposed tree

```text
docs/
├── README.md                 index by reader journey
├── concepts.md               NEW  two passes, Tomo/Kado/Hashi, the documents Tomo writes
├── installation.md           keep
├── setup.md                  keep; backup and restore added
├── configuration.md          keep; refreshed
├── usage.md                  session start, what Tomo changes, launcher and command reference
├── workflows/                NEW  one page per job, split out of usage.md
│   ├── inbox.md              Pass 1, Pass 2, Force Atomic Note, daily log, trackers
│   ├── explore-vault.md
│   ├── moc-propose.md
│   ├── garden-audit.md       NEW content
│   └── hashi-hooks.md
├── troubleshooting.md        keep as is; split later only if a reader test asks for it
├── faq.md                    NEW
├── template-syntax.md        keep
├── instructions-json.md      keep; linked as a contract, not from the journey
└── images/                   NEW  convention: <page>-<subject>.png, written alt text
```

## Migration order

Each step is one PR.

1. `concepts.md` and the `docs/README.md` index. Everything else links here.
2. Split `usage.md` into `workflows/`, moving text only. Check anchors: `docs/README.md` links to `usage.md#process-inbox-items` and `usage.md#common-workflows`, and tests or `/tomo-help` may point at these pages.
3. Fill the gaps: `/garden-audit`, Force Atomic Note, backup and restore, tracker deactivation.
4. Refresh `configuration.md`, using `doc-product extract` where the schemas allow it.
5. `faq.md`, from recurring entries in `troubleshooting.md`.
6. Reader test with `doc-product review`.
7. Screenshots. These need a running instance and Obsidian.

## Owner decisions (2026-11-01)

1. `workflows/` is a subfolder.
2. `troubleshooting.md` stays one page for now.
3. English only.

## Addendum 2026-12-09: drift since the plan

Specs 044 to 047 shipped `/note` and `/review` after steps 1 to 6. Their reader text went into `usage.md` and the root `README.md`, not into `workflows/`, so the plan's rule "one page per job" no longer holds. The three owner decisions above stand.

### Inventory today

| Page | Lines | Change since 2026-11-01 |
|---|---:|---|
| `README.md` (root) | 232 | `/review` row is one 600-word bullet; it is the only `/review` walkthrough |
| `docs/usage.md` | 200 | Holds the `/note` walkthrough (§ Write a note from a template, ~44 lines) and § What the marks of a review mean |
| `docs/setup.md` | 326 | +44 (launcher tab title, backup and restore) |
| `docs/troubleshooting.md` | 526 | +11; stays one page (decision 2) |
| `docs/instructions-json.md` | 1556 | Hashi contract; stays where it is (Hashi `src/actions/*.ts` and Tomo `tomo/scripts/lib/render_*.py` cite the path) |
| `docs/vault-compatibility.md` | 82 | NEW, not in the proposed tree; add it |
| `docs/workflows/explore-vault.md` | 10 | Stub |
| `docs/workflows/hashi-hooks.md` | 12 | Stub |
| `docs/specs/README.md` | 7 | Retired pointer to `docs/XDD/`, not a reader page |
| `docs/images/` | — | Not created yet (step 7 open) |

### Commands against pages

| Command | Reader page |
|---|---|
| `/inbox`, `/moc-propose`, `/garden-audit` | `workflows/` page |
| `/explore-vault`, `/hashi-hook` | `workflows/` page, stub |
| `/note` | `usage.md` section, no workflow page |
| `/review` | Root README bullet + `usage.md` marks section, no walkthrough |
| `/tomo-setup`, `/tomo-help` | `usage.md` sections; session tools, not jobs, so they stay there |

### Proposed additions to the tree

```text
docs/
├── workflows/
│   ├── note.md               NEW  moved out of usage.md § Write a note from a template
│   └── review.md             NEW  week/month/quarter, setup and section mapping, marks, discard
├── vault-compatibility.md    add to the tree (exists)
└── specs/                    remove (retired pointer)
```

### Further migration steps

Step 7 (screenshots) stays open and moves to the end, because the pages it illustrates change in steps 8 to 10.

8. `workflows/note.md`: move the `/note` text out of `usage.md`, moving text only. Repoint the one inbound anchor (`README.md:176` → `usage.md#write-a-note-from-a-template`) and leave a one-line pointer in `usage.md` § Common workflows.
9. `workflows/review.md`: the walkthrough the root README bullet carries today, plus `usage.md` § What the marks of a review mean. Shorten the README bullet to one sentence and a link. Source of truth for behaviour: specs 045 to 047 close-outs and `tomo/dot_claude/commands/review.md`.
10. Fill the two stubs (`explore-vault.md`, `hashi-hooks.md`) to the `garden-audit.md` shape (what it does, work through the result, exclusions or limits), remove `docs/specs/`, and add both new pages to `docs/README.md`.
7. ✅ Screenshots (done 2026-12-10, spec 048): `docs/images/<page>-<subject>.png`, written alt text. Amended while it was built: the pictures do not come from a running instance. One command, `node scripts/docs-shots/shoot.mjs`, builds a demo vault of invented content through Tomo's own renderers and takes every registered picture in a separate Obsidian (maintainer page: [`scripts/docs-shots/README.md`](../../../scripts/docs-shots/README.md)). This batch holds six pictures: the suggestions document, the instruction set and Tomo Hashi's preview (`workflows/inbox.md`), the weekly review document (`workflows/review.md`), the garden-audit report (`workflows/garden-audit.md`) and the MOC proposal (`workflows/moc-propose.md`). The `/note` draft side pane is not in this batch: it is a terminal picture, and session output goes into the docs as text.

Each step stays one PR. Steps 8 and 9 move or reshape existing text; neither adds behaviour claims that the specs do not back.
