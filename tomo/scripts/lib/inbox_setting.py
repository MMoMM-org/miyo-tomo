# inbox_setting.py — the one reader of concepts.inbox that never guesses a folder.
# version: 0.1.0
"""The inbox folder from vault-config.yaml, or an error the user can act on.

A script that lists, moves or deletes inbox notes must not run on a guessed
folder: "/" is the whole vault, a default may be somebody's ordinary folder.

``read_inbox_path`` returns the folder with one trailing "/", or raises
InboxSettingError. Its text names the file and the remedy, and never quotes the
file's content. ``checked_inbox`` applies the same folder rule to one value.

Design notes: docs/tomo/scripts/lib/inbox_setting.md
"""
from __future__ import annotations

from pathlib import Path

from lib.note_io import ConfigNotMapping, ConfigUnreadable, load_vault_config
from lib.note_paths import vault_folder

CONFIG_PATH = "config/vault-config.yaml"


class InboxSettingError(Exception):
    """No usable inbox folder; the text is ready to show to the user."""


def checked_inbox(value: object) -> str | None:
    """Return value as a folder inside the vault with one trailing "/", else None (also for the root)."""
    return vault_folder(value)


def _unreadable(path: str | Path, exc: ConfigUnreadable) -> str:
    if not Path(path).exists():
        return (f"{path} is missing, so Tomo does not know your inbox folder. Restore the file with "
                "scripts/restore-tomo.sh, or run scripts/install-tomo.sh again. Both run on your "
                "computer, in the Tomo folder.")
    mark = getattr(exc.__cause__, "problem_mark", None)
    where = f" near line {mark.line + 1}" if mark is not None else ""
    return (f"{path} cannot be read{where} ({exc.cause}), so Tomo does not know your inbox folder. "
            "Correct the YAML in that file, then start again.")


def read_inbox_path(path: str | Path = CONFIG_PATH) -> str:
    """Return the configured inbox folder; InboxSettingError when there is no usable one."""
    try:
        config = load_vault_config(path)
    except ConfigUnreadable as exc:
        raise InboxSettingError(_unreadable(path, exc)) from exc
    except ConfigNotMapping:
        config = {}
    concepts = config.get("concepts")
    inbox = checked_inbox(concepts.get("inbox") if isinstance(concepts, dict) else None)
    if inbox is None:
        raise InboxSettingError(
            f"{path} names no usable inbox folder. Set concepts.inbox there to a folder inside your "
            'vault, for example "100 Inbox/", then start again. The whole vault cannot be the inbox.')
    return inbox
