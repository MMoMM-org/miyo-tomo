# WHY: lib/inbox_setting.py

> Rationale for decisions in `tomo/scripts/lib/inbox_setting.py`.
> Only non-obvious decisions are recorded here.

## WHY No Default (#340)

`inbox-triage.py` used to run `read-config-field.py` as a subprocess and build
the path from its output without looking at the exit code. With a missing or
broken `vault-config.yaml` the output was empty and the path became `/`: the
whole vault as inbox. Pass 2 (`instruction-render.py`) fell back to
`100 Inbox/` in the same situation. That is no better: in another vault this is
a folder that does not exist, or an ordinary one. Scripts that list, move and
delete inbox notes must not run on a guess, so there is no default and every
caller stops.

## WHY the Vault Root Is Refused

`/`, `./` and `../` are refused even when they are written in the config or
passed with `--inbox-path`. The check is `note_paths.vault_folder`, the rule
`/note` and `/amend` already use, so a folder is valid for all of them or none.

## WHY the Profile's `concept_defaults.inbox` Does Not Stand In

The profile layer normally fills what the config leaves out. The installer
always writes `concepts.inbox`, so an absent field means a damaged file, not a
choice. `/review` keeps its own profile fallback (`review_config.inbox_folder`):
it writes into the inbox, but never lists or deletes its notes.

## WHY the Text Says Where the Commands Run

`restore-tomo.sh` and `install-tomo.sh` exist only on the user's computer, not
in the container where the message appears. For invalid YAML the text carries
the line number and the error class, never the parser's own message, because
that quotes the file.

## Who Uses What

| Script | On an unusable setting |
|---|---|
| `inbox-triage.py` | exit 1 before Kado is contacted |
| `instruction-render.py` | exit 2, no instruction set |
| `note-instructions.py`, `amend-instructions.py` | own check on the same folder rule |
| `read-config-field.py --field concepts.inbox` | exit 1 for a missing or blank value and for a value that breaks the folder rule, so every agent that asks is covered |
| `file-suggestion.sh` (the `@` picker) | keeps `100 Inbox/`: it only lists names for the picker, and lists the vault anyway |
