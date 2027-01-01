#!/usr/bin/env python3
# read-config-field.py — Read dotted fields from vault-config.yaml.
# version: 0.3.0
#
# Replaces ad-hoc `python3 -c "..."` and `grep/sed` in agent prompts. Keeps
# agent Bash commands flat — no quoted inline Python or compound pipelines
# that trip Claude Code's Bash validator.
#
# Single field (backwards compatible):
#   python3 scripts/read-config-field.py --field profile
#   python3 scripts/read-config-field.py --field tomo.suggestions.parallel --default 5
#
# Multiple fields (batch — saves tool calls):
#   python3 scripts/read-config-field.py --fields concepts.inbox,profile,lifecycle.tag_prefix
#   python3 scripts/read-config-field.py --fields concepts.inbox,profile --format json
#
# Output:
#   --field (single):  plain text value on stdout
#   --fields (batch):  one key=value per line, or JSON with --format json
#
# Exits 1 if --field is used and the field is missing or blank (no --default), or
# the file is missing or not valid YAML (with or without --default), or
# concepts.inbox is not a folder inside the vault.
# With --fields, missing fields are omitted (no error).

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

from lib.inbox_setting import checked_inbox

INBOX_FIELD = "concepts.inbox"


def get_field(data: dict, dotted: str):
    node = data
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def main() -> int:
    p = argparse.ArgumentParser(
        description="Print dotted field(s) from a YAML config file."
    )
    p.add_argument("--config", default="config/vault-config.yaml")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--field", help="Single dotted path, e.g. concepts.inbox")
    group.add_argument("--fields", help="Comma-separated dotted paths for batch read")
    p.add_argument("--default", default=None, help="Fallback if missing (--field only)")
    p.add_argument("--format", choices=["text", "json"], default="text",
                   help="Output format for --fields (default: text)")
    args = p.parse_args()

    cfg_path = Path(args.config)
    if not cfg_path.exists():
        print(f"ERROR: config not found: {cfg_path}", file=sys.stderr)
        return 1
    try:
        cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    except (OSError, ValueError, yaml.YAMLError) as exc:
        # The class only: the parser's own text quotes the file.
        print(f"ERROR: config unreadable: {cfg_path} ({type(exc).__name__})", file=sys.stderr)
        return 1

    # Single field mode (backwards compatible)
    if args.field:
        value = get_field(cfg, args.field)
        if value is None or (isinstance(value, str) and not value.strip()):
            if args.default is None:
                if value is None:
                    print(f"ERROR: field not found: {args.field}", file=sys.stderr)
                else:
                    print(f"ERROR: field is empty: {args.field}", file=sys.stderr)
                return 1
            value = args.default
        # "/" would hand an agent the whole vault as inbox (#340).
        if args.field == INBOX_FIELD and checked_inbox(value) is None:
            print(f"ERROR: {INBOX_FIELD} is not a folder inside the vault: {cfg_path}", file=sys.stderr)
            return 1
        sys.stdout.write(str(value) + "\n")
        return 0

    # Batch mode
    fields = [f.strip() for f in args.fields.split(",") if f.strip()]
    result = {}
    for field in fields:
        value = get_field(cfg, field)
        if value is not None:
            result[field] = value

    if args.format == "json":
        json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
    else:
        for key, value in result.items():
            sys.stdout.write(f"{key}={value}\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())
