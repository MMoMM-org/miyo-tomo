#!/usr/bin/env python3
# version: 0.1.0
"""inbox_run_vault.py — the vault of `inbox_run_kit`, as Kado shows it to a whole `/inbox` (052 T5.1).

Every call a script makes goes through `RunVault._call`, which notes it and can refuse it, so that a test can ask what a run makes of
a Kado that says no at one place. Not named `test_*`: pytest does not collect it.
"""
from __future__ import annotations

from note_fake_vault import split_frontmatter
from producer_sweep_kit import _load
from test_052_rebuild_inbox import InboxVault

from lib.attachment_index import _EMBED_RE  # noqa: E402
from lib.kado_client import KadoToolError  # noqa: E402

context = _load("shared-ctx-builder")
KADO_SAYS = "private-answer"


class Refusal(KadoToolError, context.KadoError):
    """Kado does not allow the call, and says so in words of its own. The client leaves those out of its errors, which
    `test_052_kado_words_not_printed.py` asks. Here they are in, so what keeps them back is the script. Of two classes, because
    `shared-ctx-builder.py` loads the client a second time."""

    def __init__(self):
        super().__init__(f'kado returned an error: {{"code": "FORBIDDEN", "message": "{KADO_SAYS}"}}', code="FORBIDDEN")


class RunVault(InboxVault):
    """With the embeds of each note, as Kado takes them from Obsidian. `asked` holds every call as (step, call, path), `refuses` per
    call the endings of the paths Kado does not allow it for. A script that makes its client is the call `start`, with its name."""

    def __init__(self, files: dict):
        super().__init__(files)
        self.step, self.script, self.asked, self.refuses, self.refused = "", "", [], {}, 0

    def __call__(self):
        self._call("start", self.script)
        return self

    def _call(self, method, path):
        self.asked.append((self.step, method, path))
        if path.endswith(self.refuses.get(method, ())):
            self.refused += 1
            raise Refusal()
        super()._call(method, path)

    def list_notes(self, path, **_kw):
        self._call("list_notes", path)
        return [{"path": p, "links": [{"kind": "embed", "target": raw} for bang, raw in _EMBED_RE.findall(self.text(p)) if bang]}
                for p in sorted(self.files) if p.startswith(path) and p.endswith(".md")]

    def write_frontmatter(self, path, *args, **kw):
        """Obsidian changes no properties where text stands in their place."""
        if path in self.files and not isinstance(split_frontmatter(self.text(path))[0], dict):
            raise Refusal()
        return super().write_frontmatter(path, *args, **kw)


def _through_call(name: str, path=lambda args: args[0]):
    """The method as `InboxVault` has it, which answers without `_call`. ``path``: what of its arguments the call is about."""
    answer = getattr(InboxVault, name)

    def method(self, *args, **kw):
        self._call(name, path(args))
        return answer(self, *args, **kw)
    return method


for _name in ("list_dir", "search_by_frontmatter", "note_exists", "search_by_name", "resolve_stem_to_path"):
    setattr(RunVault, _name, _through_call(_name))
RunVault.graph = _through_call("graph", lambda args: args[1])
RunVault._call_tool = _through_call("_call_tool", lambda args: args[1]["query"])
