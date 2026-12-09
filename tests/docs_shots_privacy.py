#!/usr/bin/env python3
# version: 0.1.0
"""docs_shots_privacy.py — the privacy scanner for the docs screenshots content (spec 048, SDD F1-AC4): finds the OS user name and absolute paths under /Users, /home, /private, /var or /Volumes that are not under /Users/you; `~/`, Windows paths, /tmp and /etc are out of scope.

Test helper only: reads the files under a directory, writes nothing.
"""
from __future__ import annotations

import re
from pathlib import Path

ALLOWED_HOME = "/Users/you"
# A path starts where no path character stands before it, so it is found at a
# line start and after a quote, bracket, backtick, `=`, `,`, `:`, `file://` or
# a tag, while `Journal/Users/list` and `https://host/home/page` are not paths.
_ABSOLUTE_PATH = re.compile(
    r"""(?<![\w.~-])(/(?:Users|home|private|var|Volumes)/[^\s"'`,<>)\]]*)"""
)
_MIN_USER_NAME = 3
_SKIPPED_USER_NAMES = {"you"}


def user_name_is_checked(user_name: str) -> bool:
    """False for a name the rule skips: under three characters, or `you`."""
    name = user_name.strip()
    return len(name) >= _MIN_USER_NAME and name.lower() not in _SKIPPED_USER_NAMES


def text_privacy_problems(text: str, user_name: str) -> list[str]:
    """What breaks the privacy rule in `text`: the OS user name as a whole word
    (case-insensitive; names under three characters and `you` are not checked)
    and every absolute home or system path that is not under `/Users/you`."""
    problems: list[str] = []
    name = user_name.strip()
    if user_name_is_checked(name):
        whole_word = re.compile(
            rf"(?<![0-9A-Za-z_]){re.escape(name)}(?![0-9A-Za-z_])", re.IGNORECASE
        )
        if whole_word.search(text):
            problems.append(f"holds the OS user name {name!r}")
    for match in _ABSOLUTE_PATH.finditer(text):
        path = match.group(1)
        if path != ALLOWED_HOME and not path.startswith(ALLOWED_HOME + "/"):
            problems.append(f"holds the absolute path {path!r}")
    return problems


def privacy_problems(root: Path, user_name: str) -> list[str]:
    """`<relative path>: <problem>` for every file under `root`, names included."""
    problems: list[str] = []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        relative = path.relative_to(root).as_posix()
        text = path.read_bytes().decode("utf-8", errors="replace")
        # The relative path is scanned on its own line so a user name in a
        # file or folder name is caught too.
        for problem in text_privacy_problems(f"{relative}\n{text}", user_name):
            problems.append(f"{relative}: {problem}")
    return problems
