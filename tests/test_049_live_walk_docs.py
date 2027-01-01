#!/usr/bin/env python3
# version: 0.2.4
"""test_049_live_walk_docs.py — the live-walk README and scripts/CLAUDE.md say what the code does (spec 049 T4.2).

Why this file exists: a new maintainer must be able to set up and run a walk from
`scripts/live-walk/README.md` alone (PRD F2, F3). Each required fact is one line
pattern; `check_readme` returns the facts a text lacks, and the mutation test below
deletes every matching line in turn from the real README to prove that each pattern
can fail. A pattern matches a specific line or sentence, never a bare word.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
README = REPO / "scripts" / "live-walk" / "README.md"
SCRIPTS_CLAUDE = REPO / "scripts" / "CLAUDE.md"
EVALS_README = REPO / "evals" / "README.md"
WALK_MJS = REPO / "scripts" / "live-walk" / "walk.mjs"

# (what the README must say, a pattern for the one line that says it)
README_FACTS = {
    "subcommand snapshot": r"^node scripts/live-walk/walk\.mjs snapshot\b",
    "subcommand run": r"^node scripts/live-walk/walk\.mjs run <walk>",
    "subcommand list": r"^node scripts/live-walk/walk\.mjs list\b",
    "flag --keep": r"^- `--keep` ",
    "flag --runs": r"^- `--runs N` ",
    "flag --hold": r"^- `--hold` ",
    "hold: never your own Obsidian": r"^- `--hold` .*never in your own Obsidian",
    "hold: container and credentials gone first": r"^- `--hold` .*container .*credentials file are gone before",
    "hold: Ctrl-C tears down normally": r"^- `--hold` .*Ctrl-C .*normal teardown",
    "hold: not with --runs": r"^- `--hold` .*not with `--runs`",
    "hold: held line": r"^- `--hold` .*`held: yes`",
    "hold: a real signal skips the report": r"^  A real SIGINT or SIGTERM during a hold .*emergency teardown .*no final report and no `held: yes` line",
    "hold: no timeout": r"^  A hold has no timeout: .*Obsidian, its Kado and the key file .*Enter",
    "hold: type-ahead ignored": r"^  Keys pressed before the hold .*ignored",
    "flag --source": r"^- `--source <folder>` ",
    "exit code 0": r"^\| 0 \| .*PASS",
    "exit code 1": r"^\| 1 \| .*FAIL.*ABORTED",
    "exit code 2": r"^\| 2 \| .*(arguments|host)",
    "token step 1 setup-token": r"^1\. Run `claude setup-token`",
    "token step 2 password manager": r"^2\. Store the token .*1Password",
    "token step 3 ref file": r"^3\. Write .*`op://.*`.*`~/\.tomo/live-walk/claude-token\.ref`",
    "fallback without the file": r"^Without that file the run uses the fallback login",
    "real runs cost model time": r"^A real run costs model time",
    "host terminal, unsandboxed": r"host terminal.*not .*sandbox|sandbox.*host terminal",
    "never touched": r"^## What a run never touches",
    "never touched: live installation": r"^- Your live Tomo installation",
    "close-out quotes": r"^## What to quote in a close-out",
    "close-out: verdict line and path only": r"verdict line.*results path|results path.*verdict line",
    "results folder layout": r"^tomo-tmp/live-walks/<UTC time>-<walk>/",
    "walk file format": r"^## The walk file",
    "grader format": r"^## The graders",
    "graders same format as evals": r"same format as the eval graders",
    "OBSIDIAN_BIN": r"`OBSIDIAN_BIN`",
    "LIVE_WALK_PYTHON": r"`LIVE_WALK_PYTHON`",
    "review setup instance": r"`tomo-instance/`.*`config/vault-config\.yaml`.*`review:`",
    "optional Hashi schema": r"^- Optional: .*`Hashi/`.*schema",
    "host message scope": r"^If the platform, Node version or Obsidian binary is wrong",
    "other exit 2 messages": r"A missing image, golden copy or unignored results area also exits 2",
    "source must be absolute": r"`--source <folder>` .*absolute",
    "close-out relative path": r"relative to the repo root",
    "close-out nothing else": r"Quote nothing else from the run",
    # spec 051 T5.2a
    "field kind": r"^\| `kind` \| `review` .*`amend`",
    "amend walk without period": r"^\| `period` \| .*amend walk may leave it out",
    "note seed": r"^\| `seed` \| .*`\{\"kind\": \"note\", \"path\": .*\"fixture\"",
    "field disallowed_tools": r"^\| `disallowed_tools` \| .*`--disallowedTools`",
    "field shared_graders": r"^\| `shared_graders` \| .*`walks/_graders/<group>/`",
    "seed never overwrites": r"^A note seed writes .*never overwrites",
    "amend walk plain-text approval": r"^An amend walk sets `\"disallowed_tools\": \[\"AskUserQuestion\"\]`",
    "amend walk no canary": r"An amend walk has no canary",
    "grader vault_changed": r"^- `vault_changed` reads the run's list of changed vault files",
    "shared grader groups": r"^- A grader group in `walks/_graders/<group>/`",
    "amend set check": r"For an amend walk, the same check finds the one changed",
    "seeded note compared by content": r"a seeded note is compared by its content \(SHA-256\)",
    "field set_check": r"^\| `set_check` \| `required`, `if-delivered` or `none`",
    # spec 052 T5.2a
    "kinds inbox and garden-audit": r"^\| `kind` \| .*`inbox` or `garden-audit`",
    "inbox seed": r"^\| `seed` \| .*`\{\"kind\": \"inbox\", \"path\": \"100 Inbox/",
    "field setup": r"^\| `setup` \| .*`walks/_setup/`",
    "field link_updates": r"^\| `link_updates` \| .*`ask` or `always`",
    "field sets": r"^\| `sets` \| ",
    "step expect_in_reply": r"^- `\{\"expect_in_reply\": .*any line",
    "steps on a document by its name": r"^- .*`\{\"vault\": \{\"replace_lines\".*regex on the name of a file",
    "edits outside the inbox": r"^- `\{\"vault\": \{\"edit_seed\".*only a note the walk seeded itself",
    "the inbox is emptied": r"^An inbox and a garden-audit walk start with an empty inbox: .*removed from the run's vault copy",
    "a setup folder's files": r"^A setup folder may hold `vault-config\.yaml`.*nothing else",
    "unreadable seeds stop the run": r"the run's Kado key cannot read seeded notes",
    "background agents": r"the agents may run in the background",
    "inbox set check": r"their number must be `sets`",
    "set_check none and if-delivered": r"A walk with `set_check: none` gets no set check",
}

SCRIPTS_CLAUDE_FACTS = {
    "own Kado never on owner ports": r"Its own Kado never listens on 23026, 23027 or 23030",
    "live-walk/ entry": r"^- `live-walk/` ",
    "run usage with --hold": r"`node scripts/live-walk/walk\.mjs run <walk> \[--keep\] \[--hold\] \[--runs N\]`",
    "lib/live_walk.py entry": r"^- `lib/live_walk\.py` ",
    "lib/grader_eval.py entry": r"^- `lib/grader_eval\.py` ",
    "user-edit only in the vault copy": r"`user-edit` changes or adds one `\.md` file in a run's own vault copy",
    "prepare-vault seeds never overwrite": r"seeded notes, never over a file the",
}

EVALS_FACTS = {
    "walk graders use the same format": r"scripts/live-walk/README\.md.*same format|same format.*scripts/live-walk/README\.md",
}


def missing(text: str, facts: dict[str, str]) -> list[str]:
    return [name for name, pattern in facts.items() if not re.search(pattern, text, re.MULTILINE)]


def _without_matching_lines(text: str, pattern: str) -> str:
    kept = [line for line in text.split("\n") if not re.search(pattern, line)]
    return "\n".join(kept)


def test_readme_exists():
    assert README.is_file(), f"{README} is missing"


def test_readme_holds_every_fact():
    assert missing(README.read_text(encoding="utf-8"), README_FACTS) == []


def test_each_readme_fact_can_fail():
    text = README.read_text(encoding="utf-8")
    never_failing = []
    for name, pattern in README_FACTS.items():
        # Facts that are one heading or one line fail when that line goes; a sentence inside a
        # longer line is removed with its line.
        mutated = _without_matching_lines(text, pattern)
        if name not in missing(mutated, README_FACTS):
            never_failing.append(name)
    assert never_failing == [], f"these facts survive deleting their own line: {never_failing}"


def test_readme_names_every_subcommand_walk_mjs_accepts():
    usage = re.findall(r"walk\.mjs (run|snapshot|list)\b", WALK_MJS.read_text(encoding="utf-8"))
    assert set(usage) == {"run", "snapshot", "list"}
    text = README.read_text(encoding="utf-8")
    for command in sorted(set(usage)):
        assert f"node scripts/live-walk/walk.mjs {command}" in text


def test_readme_names_every_exit_code_of_the_code():
    args = (REPO / "scripts" / "live-walk" / "lib" / "args.mjs").read_text(encoding="utf-8")
    codes = set(re.findall(r"export const EXIT_\w+ = (\d+);", args))
    assert codes == {"0", "1", "2"}
    text = README.read_text(encoding="utf-8")
    for code in sorted(codes):
        assert re.search(rf"^\| {code} \|", text, re.MULTILINE), f"exit code {code} not in the README table"


def test_readme_max_runs_matches_the_code():
    args = (REPO / "scripts" / "live-walk" / "lib" / "args.mjs").read_text(encoding="utf-8")
    cap = re.search(r"MAX_RUNS = (\d+);", args).group(1)
    assert f"at most {cap}" in README.read_text(encoding="utf-8")


def test_readme_leaks_no_personal_path():
    text = README.read_text(encoding="utf-8")
    for needle in ("/Volumes/", "/Users/", "Privat-Test", "marcus", "Marcus"):
        assert needle not in text, f"README holds {needle}"


def test_scripts_claude_lists_the_walk_files():
    assert missing(SCRIPTS_CLAUDE.read_text(encoding="utf-8"), SCRIPTS_CLAUDE_FACTS) == []


def test_each_scripts_claude_fact_can_fail():
    text = SCRIPTS_CLAUDE.read_text(encoding="utf-8")
    for name, pattern in SCRIPTS_CLAUDE_FACTS.items():
        # An entry spans several lines: removing only its first line must already fail the fact.
        assert name in missing(_without_matching_lines(text, pattern), SCRIPTS_CLAUDE_FACTS), name


def test_evals_readme_points_at_the_walk_graders():
    assert missing(EVALS_README.read_text(encoding="utf-8"), EVALS_FACTS) == []


def test_each_evals_fact_can_fail():
    text = EVALS_README.read_text(encoding="utf-8")
    for name, pattern in EVALS_FACTS.items():
        assert name in missing(_without_matching_lines(text, pattern), EVALS_FACTS), name


def test_readme_env_names_exist_in_the_code():
    code = "".join(p.read_text(encoding="utf-8") for p in (REPO / "scripts" / "live-walk").rglob("*.mjs"))
    for name in ("OBSIDIAN_BIN", "LIVE_WALK_PYTHON"):
        assert name in code, f"{name} is no longer in the code"
        assert f"`{name}`" in README.read_text(encoding="utf-8")


def test_readme_ref_path_is_the_one_login_reads():
    login = (REPO / "scripts" / "live-walk" / "lib" / "login.mjs").read_text(encoding="utf-8")
    parts = re.search(r'DEFAULT_REF_RELATIVE = path\.join\(([^)]*)\)', login).group(1)
    ref = "~/" + "/".join(re.findall(r'"([^"]+)"', parts))
    assert ref == "~/.tomo/live-walk/claude-token.ref"
    assert f"`{ref}`" in README.read_text(encoding="utf-8")


def test_scripts_claude_does_not_claim_it_never_touches_the_ports():
    assert "never touches ports" not in " ".join(SCRIPTS_CLAUDE.read_text(encoding="utf-8").split())
