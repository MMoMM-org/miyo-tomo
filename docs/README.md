# Documentation

Tomo is an AI-assisted PKM workflow runner for Obsidian. It runs inside a Docker container, talks to your vault through [MiYo Kado](https://github.com/MMoMM-org/miyo-kado)'s MCP server, and proposes every change for you to review before any vault file changes. This site covers installation, configuration, day-to-day usage, and troubleshooting.

## Overview

Tomo is for Obsidian users who want AI assistance with inbox triage, MOC linking, frontmatter, and daily-log entries — without giving an AI direct write access to their vault. The container is the sandbox; Kado is the gatekeeper; you remain the one who applies changes.

The documentation is organised around the user journey:

- **New to Tomo** → read [Concepts](concepts.md) for the two passes, the three components and the terms.
- **First-time install** → start with [Installation](installation.md), then walk through the [Setup Guide](setup.md).
- **Running more than one instance** → each instance is self-contained under `~/MiYo/Tomo/<name>/`; see [Installation → Multiple instances](installation.md#multiple-instances) and [Setup → Create new vs. update an existing instance](setup.md#create-new-vs-update-an-existing-instance).
- **Configuring your vault** → see [Configuration](configuration.md) for the four-layer config model and what each setting controls.
- **Running Tomo day-to-day** → see [Usage](usage.md) for sessions and the launcher reference, and the workflow pages for each job, starting with [Process inbox items](workflows/inbox.md).
- **Quick question** → the [FAQ](faq.md) has short answers with links.
- **Stuck or seeing errors** → [Troubleshooting](troubleshooting.md) covers common failure modes.
- **A note moved early, has two frontmatter blocks, or a write is refused as "unsaved"** → [Vault Compatibility](vault-compatibility.md) covers templates and plugins that act on Tomo's files.

## Documentation map

- [Concepts](concepts.md) — Tomo, Kado and Hashi; the two passes; the documents Tomo writes; terms
- [Installation](installation.md) — prerequisites, install command, verify, update
- [Setup Guide](setup.md) — interactive walkthrough, launcher, updates, backup and restore, cleanup
- [Configuration](configuration.md) — where settings live; per-file reference; layer precedence; safe defaults
- [Usage](usage.md) — starting a session; what Tomo does and doesn't change; launcher flag and slash command reference
- Workflows, one page per job:
  - [Process inbox items](workflows/inbox.md) — the two passes, attachment conflicts, re-runs, forcing a phase
  - [Refresh vault discovery](workflows/explore-vault.md) — `/explore-vault`, what a run asks and writes
  - [How Tomo proposes new MOCs](workflows/moc-propose.md) — `/moc-propose`, cache freshness, exclude tags
  - [Audit your vault](workflows/garden-audit.md) — `/garden-audit`, exclusions
  - [Author a Hashi hook](workflows/hashi-hooks.md) — `/hashi-hook`, risk tiers, putting a hook in place
  - [Write a note from a template](workflows/note.md) — `/note`, process files, discarding a delivered note
  - [Change a note you already filed](workflows/amend.md) — `/amend`, adding or replacing a section, what it refuses, discarding a delivered set
  - [Connect a note you already filed](workflows/connect.md) — `/connect`, the parent, the entry in the MOC, related notes and tags, what it refuses
  - [Review a week, month or quarter](workflows/review.md) — `/review`, setup and section mapping, the marks, open reviews
- [Release notes](release-notes.md) — what is new, the order of an update, rebuilding a refused instruction set
- [FAQ](faq.md) — short answers to common questions
- [Troubleshooting](troubleshooting.md) — common errors and recovery
- [Vault Compatibility](vault-compatibility.md) — templates and plugins (Templater, update-time-on-edit, Linter) that act on the files Tomo writes

## Quick links

- **Install for the first time** → [Installation](installation.md)
- **Stand up a second instance** → re-run `bash scripts/install-tomo.sh` and pick *create new* ([Setup](setup.md#create-new-vs-update-an-existing-instance))
- **Update an instance** → `bash scripts/update-tomo.sh --instance <name>` ([Setup → Updating an Instance](setup.md#updating-an-instance))
- **Look up what a config field does** → [Configuration → Settings reference](configuration.md#settings-reference)
- **Process my inbox** → [Process inbox items](workflows/inbox.md)
- **Apply an instruction set** → by hand in Obsidian or via Tomo Hashi's instruction-set executor ([Process inbox items](workflows/inbox.md))
- **Re-authenticate Claude Code** → run `claude login` inside the container ([Setup → Authentication](setup.md#authentication))
