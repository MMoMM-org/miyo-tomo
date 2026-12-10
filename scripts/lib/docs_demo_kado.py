#!/usr/bin/env python3
# version: 0.1.0
"""docs_demo_kado.py — a read-only stand-in for Kado over the demo vault (spec 048).

Why this file exists: Tomo's Pass-2 renderer reads the source notes, the
templates and the MOCs through a Kado client. The docs pictures are built
without Kado, an instance or the network, so the builder hands the renderer this
object instead: the same five read calls, answered from the checked-in folder
`scripts/docs-shots/demo/vault`. It is tooling of its own, not a borrowed test
double (SDD ADR-5).

It can only read. A call it does not have (a write, a raw tool call) raises
AttributeError and so fails the build, which is the point: the demo must not
depend on an answer nobody decided.
"""
from __future__ import annotations

from pathlib import Path

NOTE_SUFFIX = ".md"


class DemoKado:
    """The read calls of `lib.kado_client.KadoClient` that Pass 2 makes.

    `not_found` is the exception class raised for a missing note or folder; the
    caller passes the renderer's own `KadoNotFoundError`, so the renderer's
    error handling meets the class it expects.
    """

    def __init__(self, vault: Path, not_found: type[Exception]):
        self._vault = Path(vault).resolve()
        self._not_found = not_found

    def _inside(self, path: str) -> Path | None:
        """The file-system path of a vault path, or None when it leaves the vault."""
        target = (self._vault / path.strip("/")).resolve()
        return target if target.is_relative_to(self._vault) else None

    def _relative(self, target: Path) -> str:
        return target.relative_to(self._vault).as_posix()

    def note_exists(self, path: str) -> bool:
        target = self._inside(path)
        return target is not None and target.is_file()

    def read_note(self, path: str) -> dict:
        if not self.note_exists(path):
            raise self._not_found(f"Note not found: {path}")
        return {"content": self._inside(path).read_text(encoding="utf-8"), "modified": 0}

    def search_by_name(self, name: str, limit: int = 500) -> list[dict]:
        """Notes whose stem is exactly `name` (with or without the suffix)."""
        stem = name.removesuffix(NOTE_SUFFIX)
        hits = sorted(
            self._relative(note)
            for note in self._vault.rglob(f"*{NOTE_SUFFIX}")
            if note.is_file() and note.stem == stem
        )
        return [{"path": path} for path in hits[:limit]]

    def resolve_stem_to_path(self, stem: str) -> str | None:
        hits = self.search_by_name(stem)
        return hits[0]["path"] if hits else None

    def list_dir(self, path: str = "/", *, depth: int | None = None, limit: int = 500) -> list[dict]:
        """Files and folders under `path`, down to `depth` levels (None: all)."""
        folder = self._inside(path)
        if folder is None or not folder.is_dir():
            raise self._not_found(f"Path not found: {path}")
        entries = []
        for child in sorted(folder.rglob("*")):
            if depth is not None and len(child.relative_to(folder).parts) > depth:
                continue
            kind = "folder" if child.is_dir() else "file"
            entries.append({"path": self._relative(child), "name": child.name, "type": kind})
        return entries[:limit]
