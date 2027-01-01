# Refresh vault discovery

`/explore-vault` learns how your vault is organised: its folders, tags, relationship markers such as `up::`, callouts, trackers, templates and MOCs. Tomo stores what it finds in its own config files and uses it in every other workflow, for example to find the MOCs an inbox item belongs to. It changes no note.

```
/explore-vault            # rebuild the discovery cache, using your earlier confirmations
/explore-vault --confirm  # walk through every detection step again
```

`/tomo-setup` runs discovery for you after install. Run `/explore-vault` again when you have reorganised folders, added MOCs or changed your tag conventions. A stale cache makes MOC proposals miss new MOCs; see [How Tomo proposes new MOCs](moc-propose.md).

## What a run does

The first run, and every run with `--confirm`, goes through detection. Each step shows its findings first, then asks you to confirm before it writes anything:

1. **Structure:** your folders mapped to concepts, with note counts. Folders Tomo could not map are listed, and you choose which to add and to which concept.
2. **Templates:** the templates mapped in your config are read to seed the next steps. This step asks nothing.
3. **Tags, relationships, callouts, trackers:** what your notes and templates use, one section at a time. The model reads up to seven recent daily notes for the trackers and about 20 notes from the inbox and your note folders for the callouts, and in such a sample it also looks for relationship markers when your templates show none. [PRIVACY.md](../../PRIVACY.md#other-commands) lists what else it sees.
4. **Template check:** a mapped template that is missing gets three choices: Tomo writes a starter template to your inbox for you to review and move into place, Tomo uses a minimal built-in fallback, or you name a different template file.
5. **MOCs and cache:** every MOC is indexed and the discovery cache is rebuilt.

A run without `--confirm` on a vault that is already set up skips the detection steps. It checks the connection, the structure and the templates, then rebuilds the cache.

`--confirm` on a set-up vault overwrites the sections you confirm again, so Tomo warns you before it starts.

At the end Tomo prints a summary: notes per concept, MOC count and depth, tags, relationship markers, callouts, trackers and templates.

## What it writes

| File in the instance | Written when |
|---|---|
| `config/vault-config.yaml` | Only for sections you confirmed during detection |
| `config/moc-structure-cache.yaml` | Every run: titles, topic words, tags and parents of your notes, headings and callouts of your MOCs |
| `config/discovery-cache.yaml` | Every run: the same about your MOCs, and your folders with note counts |
| `config/vault-config.md` | Every run: a readable summary of your config |

In your vault nothing changes, except a starter template in your inbox if you asked for one. How the cache fits with your own settings is in [Configuration → Override mechanism](../configuration.md#override-mechanism).

## Folders Tomo cannot read

Discovery sees only what your Kado key allows. A folder Kado refuses is skipped and named in the summary; the run goes on. If a folder you expected is missing from the results, check its access in Kado first.
