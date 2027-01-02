# version: 0.3.0
"""connect_vault_kit.py — an instance and a fake vault for the tests of connect-instructions.py (spec 053 T3.2 to T3.4).

``Vault`` answers what Kado answers: name and tag search, the tag list, and the graph, which follows the links in the
text as Obsidian does. Every call is counted, so a test can hold the budget. All data is synthetic.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "tomo" / "scripts"
sys.path[:0] = [str(SCRIPTS), str(ROOT / "tests")]

from connect_items_kit import COOKING, DASHI, FOOD, JAPAN, MOCS, NOTE, PATH, PICKS, PIZZA, RAMEN, UDON  # noqa: E402,F401
from lib import connect_meta as cm  # noqa: E402
from lib.relationship_lines import links_on  # noqa: E402
from lib.vault_paths import nfc_lower  # noqa: E402
from note_fake_vault import NoteFakeVault, split_frontmatter  # noqa: E402

INBOX = "100 Inbox/"
CONFIG = {
    "profile": "miyo",
    "concepts": {"inbox": INBOX, "map_note": {"paths": ["Maps/"]},
                 "calendar": {"granularities": {"daily": {"path": "Calendar/Days/"}}}},
    "relationships": {role: {"marker": marker, "position": "connect_callout", "multi": True, "separator": ", "}
                      for role, marker in (("parent", "up::"), ("peer", "related::"))},
    "tags": {"prefixes": {"topic": {"description": "", "known_values": [], "wildcard": True, "proposable": True,
                                    "required_for": []}}},
}


def map_note(path: str, up: str | None = None, tags: tuple = ()) -> dict:
    """One MOC as /explore-vault writes it into the cache."""
    return {"path": path, "title": path.rsplit("/", 1)[-1][:-3], "topics": ["food"], "up_target": up,
            "tags": list(tags)}


CACHE = {"map_notes": [map_note(path) for path in (FOOD, COOKING, JAPAN)]}


class Vault(NoteFakeVault):
    """The fake vault with Kado's searches and its link graph."""

    def _notes(self) -> list[str]:
        return [path for path in self.files if path.endswith(".md")]

    def search_by_name(self, query, limit=500):
        self._call("search_by_name", query)
        return [{"path": path} for path in self.files if query.lower() in path.rsplit("/", 1)[-1].lower()]

    def _tags(self, path: str) -> list[str]:
        tags = split_frontmatter(self.text(path))[0].get("tags") or []
        return [f"#{tag}" for tag in (tags if isinstance(tags, list) else [tags])]

    def list_tags(self, limit=500):
        self._call("list_tags", "")
        counts: dict = {}
        for path in self._notes():
            for tag in self._tags(path):
                counts[tag] = counts.get(tag, 0) + 1
        return [{"path": tag, "name": tag, "size": count} for tag, count in counts.items()]

    def search_by_tag(self, tag, limit=500):
        self._call("search_by_tag", tag)
        return [{"path": path} for path in self._notes() if tag in self._tags(path)]

    def graph(self, operation, path, limit=None):
        assert operation == "outgoing"
        self._call("graph", path)
        found: dict = {}
        for line in self.text(path).split("\n"):
            for inner in links_on(line, ""):
                target = nfc_lower(inner.split("|")[0].split("#")[0])
                hits = [p for p in self._notes() if f"/{nfc_lower(p)[:-3]}".endswith(f"/{target}")]
                whole = [p for p in hits if nfc_lower(p)[:-3] == target]
                found.update(dict.fromkeys((whole or hits)[:1]))
        return [{"path": target, "relation": "outgoing"} for target in found]


def files(**changes) -> dict:
    """The Okonomiyaki vault; each related note is there."""
    notes = {path: f"Text of {path}\n" for path in (RAMEN, DASHI, PIZZA, UDON)}
    return {PATH: NOTE, **MOCS, **notes, **changes}


def write_instance(root: Path, config: object = CONFIG, cache: object = CACHE) -> None:
    """``config/`` of an instance; a text is written as it is, None leaves the file out."""
    (root / "config").mkdir(exist_ok=True)
    for name, value in (("vault-config.yaml", config), ("discovery-cache.yaml", cache)):
        if value is not None:
            text = value if isinstance(value, str) else yaml.safe_dump(value, allow_unicode=True)
            (root / "config" / name).write_text(text, encoding="utf-8")


def load_script(name: str = "connect-instructions"):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Command:
    """Runs subcommands in the current folder, which is the instance root."""

    def __init__(self, module, vault: Vault, capsys):
        self.module, self.vault, self.capsys = module, vault, capsys

    def run(self, *argv: str) -> tuple[int, str, str]:
        try:
            code = self.module.main(list(argv))
        except SystemExit as stop:
            code = stop.code
        out, err = self.capsys.readouterr()
        return code, out, err

    def ok(self, *argv: str) -> dict:
        """The one JSON object of a call that answers."""
        code, out, err = self.run(*argv)
        assert (code, err) == (0, ""), (code, err)
        assert out.count("\n") == 1
        return json.loads(out)

    def calls(self, *argv: str) -> tuple[dict, int]:
        """The answer and how many Kado calls it took."""
        before = self.vault.call_count
        answer = self.ok(*argv)
        return answer, self.vault.call_count - before


class Run:
    """One run up to the picks, with the commands of the skill. ``cli``: a Command or a Process."""

    def __init__(self, cli, root, **changes):
        self.cli, self.root = cli, root
        self.stem = cli.ok("new", "--target", PATH)["stem"]
        self.stage = cm.stage_dir(root, self.stem)
        cli.ok("look", "--stem", self.stem, "--moc", "Cooking (MOC)")
        cli.ok("candidates", "--stem", self.stem, "--moc", "Cooking (MOC)", "--section", "Japan")
        self.pick(**changes)

    def pick(self, **changes):
        self.write(json.dumps({**copy.deepcopy(PICKS), **changes}, ensure_ascii=False))

    def write(self, text):
        (self.stage / "picks.json").write_text(text, encoding="utf-8")

    def propose(self):
        return self.cli.ok("propose", "--stem", self.stem)

    def choose(self, *words):
        return self.cli.ok("choose", "--stem", self.stem, *words)

    def deliver(self, *flags):
        return self.cli.ok("deliver", "--stem", self.stem, *flags)

    def drop(self):
        return self.cli.ok("drop", "--stem", self.stem)

    def inbox(self, stem=None):
        """The paths of both files for the inbox."""
        return tuple(f"{INBOX}{stem or self.stem}_instructions.{end}" for end in ("json", "md"))

    def shown(self):
        assert self.propose()["status"] == "ok"
        return self

    def doc(self):
        return cm.read_items(self.stage)

    def choices(self):
        return {item["number"]: item["choice"] for item in self.doc()["items"]}

    def files(self):
        return {path.name: path.read_bytes() for path in self.stage.iterdir()}


# Runs the script as its own process, with the fake vault of a file in place of Kado.
SHIM = """
import json, runpy, sys
state_path, script, tests = sys.argv[1:4]
sys.path.insert(0, tests)
import connect_vault_kit as kit
from lib import kado_client
with open(state_path, encoding="utf-8") as file:
    vault = kit.Vault(json.load(file))
kado_client.KadoClient = vault
sys.argv = [script, *sys.argv[4:]]
try:
    runpy.run_path(script, run_name="__main__")
finally:
    with open(state_path, "w", encoding="utf-8") as file:
        json.dump(vault.files, file, default=bytes.decode)
"""


class Process:
    """Each call is a process of its own. Only the files of the vault live on between them."""

    def __init__(self, root: Path, files: dict):
        self.root, self.shim, self.state = root, root / "kado_shim.py", root / "vault.json"
        self.shim.write_text(SHIM, encoding="utf-8")
        self.state.write_text(json.dumps(files), encoding="utf-8")

    def ok(self, *argv: str) -> dict:
        done = subprocess.run(
            [sys.executable, str(self.shim), str(self.state), str(SCRIPTS / "connect-instructions.py"), str(ROOT / "tests"),
             *argv], cwd=self.root, capture_output=True, text=True, timeout=60)
        assert (done.returncode, done.stderr) == (0, ""), done.stderr
        return json.loads(done.stdout)

    def files(self) -> dict:
        return json.loads(self.state.read_text(encoding="utf-8"))
