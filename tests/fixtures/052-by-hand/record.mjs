// version: 0.1.0
// Records what Tomo Hashi makes of every set of tests/test_052_sets_by_hand.py (spec 052 T4.5) into sets.json beside it.
//
//   TOMO_052_SETS=/tmp/sets.jsonl ./venv/bin/python -m pytest -q tests/test_052_sets_by_hand.py -k followed_by_hand_leaves
//   node tests/fixtures/052-by-hand/record.mjs /tmp/sets.jsonl <Hashi checkout> [commit]
//
// The first line adds the sets as Tomo builds them now to a new file, the second runs each through Hashi's own
// InstructionExecutor at that commit, default bd029b2 (0.36.0): schema gate, order, dependencies, handlers, expectation
// ledger, ticks. The vault is Hashi's in-memory one, with the properties read from the text. Needs the checkout's
// node_modules (esbuild).
//
// NOT run by the suite. Record again when a producer builds a set otherwise on purpose, or for a new Hashi release;
// the diff of sets.json is the review.
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const [rows, checkout, commit = "bd029b2"] = process.argv.slice(2);
if (!checkout) throw new Error("usage: record.mjs <sets.jsonl> <Hashi checkout> [commit]");
const hashi = resolve(checkout), work = mkdtempSync(join(tmpdir(), "hashi-"));
const SET = "100 Inbox/x_instructions.json", PEER = "100 Inbox/x_instructions.md";
const PROPERTIES = /^---\n([^]*?)---(?:\n|$)/;

async function executor() {
	const source = execFileSync("git", ["-C", hashi, "archive", commit, "src", "tsconfig.json"], { maxBuffer: 1 << 28 });
	execFileSync("tar", ["-x", "-C", work], { input: source });
	// The one thing the executor takes from Obsidian.
	writeFileSync(join(work, "obsidian.js"), "export const normalizePath = (p) => p.replace(/[\\\\/]+/g, '/').replace(/^\\/+|\\/+$/g, '').normalize('NFC') || '/';\n");
	writeFileSync(join(work, "entry.ts"), ["executor/InstructionExecutor", "schema/validator", "vault/FakeVaultFS", "types/index", "util/store"]
		.map((m) => `export * from "./src/${m}.js";\n`).join("") + 'export * as yaml from "js-yaml";\n');
	const { build } = await import(pathToFileURL(join(hashi, "node_modules/esbuild/lib/main.js")));
	await build({ entryPoints: [join(work, "entry.ts")], outfile: join(work, "hashi.mjs"), bundle: true, format: "esm", platform: "node",
		nodePaths: [join(hashi, "node_modules")], alias: { obsidian: join(work, "obsidian.js") }, logLevel: "error" });
	return import(pathToFileURL(join(work, "hashi.mjs")));
}

function vaultOf(h) {
	const parsed = (text) => { const found = PROPERTIES.exec(text); return found ? h.yaml.load(found[1]) ?? {} : undefined; };
	return new (class extends h.FakeVaultFS {
		async readFrontMatter(path) { return parsed(await this.read(path)); }
		async processFrontMatter(path, change) {
			await this.process(path, (text) => {
				const properties = parsed(text) ?? {};
				change(properties);
				return `---\n${Object.keys(properties).length ? h.yaml.dump(properties, { lineWidth: -1 }) : ""}---\n${text.replace(PROPERTIES, "")}`;
			});
		}
	})();
}

async function apply(h, { name, files, actions }) {
	const vault = vaultOf(h);
	for (const [path, text] of Object.entries(files)) await vault.create(path, text);
	await vault.create(SET, JSON.stringify({ schema_version: "5", type: "tomo-instructions", generated: "2026-12-30T00:00:00Z", profile: null, actions }));
	await vault.create(PEER, actions.map((a) => `### ${a.id} — x\n- [ ] Applied\n`).join("\n"));
	let ticks = 0;
	const run = new h.InstructionExecutor({
		vault, validator: { validate: h.validate }, hookRunner: { run: async () => ({ kind: "ok" }), preApprove: async () => {} },
		settings: { ...h.DEFAULT_SETTINGS, tomoInboxFolder: "100 Inbox", executionMode: "silent" },
		clock: { now: () => new Date(Date.UTC(2026, 11, 30, 10, 0, ticks++)) }, store: new h.Store({ kind: "idle" }), notify: () => {},
	});
	run.state.subscribe((state) => { if (state.kind === "validation-failed") throw new Error(`${name}: ${[...state.perFileFailures.values()]}`); });
	await run.execute({ kind: "single-file", sourcePath: SET });
	const after = {};
	for (const path of new Set([...Object.keys(files), ...actions.map((a) => a.destination).filter(Boolean)]))
		if (await vault.exists(path)) after[path] = await vault.read(path);
	const applied = [...(await vault.read(PEER)).matchAll(/^### (I\d+) — x\n- \[x\]/gm)].map((found) => found[1]);
	return { name, files, actions, after, applied };
}

console.warn = () => {};                               // Hashi names every action that failed
try {
	const h = await executor(), cases = [];
	for (const line of readFileSync(rows, "utf8").split("\n")) if (line) cases.push(await apply(h, JSON.parse(line)));
	if (new Set(cases.map((c) => c.name)).size !== cases.length) throw new Error(`a set twice in ${rows}: begin with a new file`);
	const about = "Whole instruction sets as Tomo's producers build them, the notes they meet, and what Hashi's InstructionExecutor "
		+ `(${commit}) leaves: \`after\` holds every note, \`applied\` the actions that were applied or already done. The time of the run reads NOW.`;
	const text = JSON.stringify({ about, cases }, null, 1).replace(/[\u007f-\uffff]/g, (c) => `\\u${c.charCodeAt(0).toString(16).padStart(4, "0")}`);
	writeFileSync(fileURLToPath(new URL("./sets.json", import.meta.url)), `${text}\n`);
	console.log(`${cases.length} sets recorded`);
} finally {
	rmSync(work, { recursive: true, force: true });
}
