# relationship_kit.py — the relationship builders for tests that do not run the whole renderer.
# version: 0.1.0
"""Notes by path for the builders that read a line before they change it (spec 052 T3.2)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tomo" / "scripts"))

from lib.kado_client import KadoNotFoundError  # noqa: E402
from lib.relationship_producers import relationships_of  # noqa: E402
from lib.render_garden_actions import build_garden_audit_actions  # noqa: E402
from lib.render_member_lines import MemberLines  # noqa: E402
from lib.render_up_preservation import emit_up_preservation_actions  # noqa: E402


class Notes:
    """Kado's read_note over ``texts``; ``default`` is the text of every other note, None when there is none."""

    def __init__(self, texts: dict[str, str] | None = None, default: str | None = None) -> None:
        self._texts, self._default = texts or {}, default

    def read_note(self, path: str) -> dict:
        text = self._texts.get(path, self._default)
        if text is None:
            raise KadoNotFoundError(f"Path not found: {path}")
        return {"content": text, "created": 1, "modified": 2, "size": len(text)}


def garden_actions(items: list[dict], *args, texts: dict[str, str] | None = None, **kwargs) -> list[dict]:
    """The garden-audit actions for notes whose parent line is empty unless ``texts`` says otherwise."""
    return build_garden_audit_actions(items, *args, kado_client=Notes(texts, "up::\n"), **kwargs)


def child_actions(child_stem: str, new_moc_stem: str, override_flag: bool, kado_client, counter: list[int],
                  parent_marker: str = "up::", peer_marker: str = "related::") -> list[dict]:
    """What one MOC changes in one child, as the only one that lists it."""
    lines = MemberLines(kado_client, relationships_of(None, parent_marker, peer_marker))
    return lines.settle(
        emit_up_preservation_actions(child_stem, new_moc_stem, override_flag, kado_client, counter, lines), [])
