// version: 0.1.0
// run-paths.test.mjs — cross-checks the run paths the Node runner expects
// (environment.mjs `runPaths`) against what the real Python helpers answer
// with (spec 049 T4.3). The first live runs aborted because Node expected the
// instance at <root>/instance-root/<name> while install answers
// <root>/instance-root/<name>/instance, and the fakes carried Node's guess.
// The real Python runs here: live_walk_install.Paths through run_paths.py, and
// prepare-vault against a synthetic golden in a temp base this test owns.
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, realpathSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { after, describe, it } from "node:test";
import { fileURLToPath } from "node:url";

import { spawnProcess } from "../../scripts/live-walk/lib/deps.mjs";
import { runPaths } from "../../scripts/live-walk/lib/environment.mjs";

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const PYTHON = path.join(REPO, "venv/bin/python");
const made = [];
after(() => {
	for (const dir of made) rmSync(dir, { recursive: true, force: true });
});

async function python(args, env = {}) {
	const result = await spawnProcess({ command: PYTHON, args, env: { PATH: process.env.PATH ?? "/usr/bin:/bin", ...env }, timeoutMs: 30_000 });
	assert.equal(result.code, 0, `${result.stdout}\n${result.stderr}`);
	return JSON.parse(result.stdout);
}

describe("runPaths agrees with the real Python helpers", () => {
	const ROOT = "/private/var/folders/xx/T/tomo-live-walk-r1";
	const NAME = "live-walk-r1";

	it("instance, home and vault equal live_walk_install.Paths", async () => {
		const py = await python([path.join(REPO, "tests/live_walk/run_paths.py"), ROOT, NAME]);
		const node = runPaths(ROOT, NAME);
		assert.equal(node.instance, py.instance);
		assert.equal(node.home, py.home);
		assert.equal(node.vault, py.vault);
	});

	it("keyFile equals the key_ref prepare-vault answers with", async () => {
		const base = realpathSync(mkdtempSync(path.join(tmpdir(), "lw-runpaths-")));
		made.push(base);
		const golden = path.join(base, "golden");
		mkdirSync(path.join(golden, ".obsidian/plugins/miyo-kado"), { recursive: true });
		writeFileSync(path.join(golden, ".obsidian/plugins/miyo-kado/data.json"), JSON.stringify({ apiKeys: [{ id: "kado_synthetic" }], server: {} }));
		const root = path.join(base, "tomo-live-walk-r1");
		mkdirSync(root);
		const node = runPaths(root, NAME);
		const py = await python(
			[path.join(REPO, "scripts/lib/live_walk.py"), "prepare-vault", "--golden", golden, "--dest", node.vault, "--port", "41234", "--seeds", "[]"],
			{ TMPDIR: base },
		);
		assert.equal(py.ok, true);
		assert.equal(py.vault, node.vault);
		assert.equal(py.key_ref, node.keyFile);
	});
});
