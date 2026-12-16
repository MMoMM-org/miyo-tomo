// version: 0.1.1
// report.test.mjs — pins report.mjs (spec 049 T3.6, PRD F7): the verdict
// rules, the verdict line first, the report's contents, the results folder
// that never replaces an older one, and the transcript copy that never takes
// a credentials, access or settings file.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import * as fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
	buildRunRecord,
	changedOwnerPaths,
	claudeVersion,
	copyTranscripts,
	createResultsDir,
	decideVerdict,
	FORBIDDEN_RESULT_NAMES,
	pluginVersion,
	renderReport,
	renderTerminalTail,
	turnLine,
	utcStamp,
	versionHeader,
	writeTurnFile,
} from "../../scripts/live-walk/lib/report.mjs";

const FIXTURES = path.join(path.dirname(fileURLToPath(import.meta.url)), "../fixtures/049-live-walks");

const tempDir = () => fs.mkdtemp(path.join(os.tmpdir(), "report-test-"));

const RUN = {
	turns: [
		{ n: 1, sent: "/review 2026-W36", cost_usd: 0.12746, duration_s: 6.2, pending_agents: 0, events: [] },
		{ n: 2, sent: "3", cost_usd: 0.21408, duration_s: 44.1, pending_agents: 0, events: [] },
	],
	session_cost_usd: 0.34154,
	vault_actions: [],
	finished: true,
	abort: null,
};

function record(extra = {}) {
	return buildRunRecord({
		walk: "review-weekly-cold",
		runId: "20261215T160012Z-abc123",
		resultsDir: "/r/20261215T160012Z-review-weekly-cold",
		startedMs: 0,
		endedMs: 144_000,
		login: "token",
		abort: null,
		run: RUN,
		checks: [
			{ name: "pass2-read-before-step-6", turn: null, passed: true, detail: null },
			{ name: "agent-calls-typed", turn: 2, passed: true, detail: null },
		],
		secrets: { clean: true, hits: [], error: null },
		ownerState: { before: { a: "1" }, after: { a: "1" }, unchanged: true, changed: [] },
		versions: { tomo: "0.30.0", kado: "1.4.0", hashi: "0.33.4", claude: "2.1.316" },
		...extra,
	});
}

// ---- verdict ---------------------------------------------------------------

test("all checks passing, nothing found: PASS", () => {
	assert.deepEqual(decideVerdict({ abort: null, checks: [{ name: "a", passed: true }], secrets: { hits: [] }, ownerState: { unchanged: true, changed: [] } }), { verdict: "PASS", failures: [] });
});

test("one failed check: FAIL naming it", () => {
	const { verdict, failures } = decideVerdict({ checks: [{ name: "a", passed: true }, { name: "b", passed: false, detail: "count 0" }] });
	assert.equal(verdict, "FAIL");
	assert.deepEqual(failures, ["check failed: b (count 0)"]);
});

test("an abort is ABORTED when nothing else was found", () => {
	assert.equal(decideVerdict({ abort: { kind: "model", reason: "x" }, checks: [] }).verdict, "ABORTED");
});

test("a secret hit turns PASS into FAIL with the file named, and an abort too", () => {
	const secrets = { clean: false, hits: [{ file: "turns/turn-2.jsonl", kind: "minted_key" }], error: null };
	for (const abort of [null, { kind: "behaviour", reason: "x" }]) {
		const { verdict, failures } = decideVerdict({ abort, checks: [], secrets });
		assert.equal(verdict, "FAIL");
		assert.deepEqual(failures, ["secret in results: turns/turn-2.jsonl (minted_key)"]);
	}
});

test("a scan that could not read everything turns PASS into FAIL", () => {
	const { verdict, failures } = decideVerdict({ checks: [], secrets: { clean: false, hits: [], error: "cannot read transcripts/x.jsonl" } });
	assert.equal(verdict, "FAIL");
	assert.match(failures[0], /cannot read transcripts\/x\.jsonl/);
});

test("a changed owner state turns PASS into FAIL with the paths named", () => {
	const before = { "/o/registry.json": "h1", "/o/tomo-instance": "h2", "/o/vault": "h3" };
	const after = { "/o/registry.json": "h1", "/o/tomo-instance": "h9", "/o/vault": "missing" };
	const changed = changedOwnerPaths(before, after);
	assert.deepEqual(changed, ["/o/tomo-instance", "/o/vault"]);
	const { verdict, failures } = decideVerdict({ checks: [], ownerState: { before, after, unchanged: false, changed } });
	assert.equal(verdict, "FAIL");
	assert.deepEqual(failures, ["owner state changed: /o/tomo-instance, /o/vault"]);
});

test("an owner state that could not be hashed after the run is a FAIL", () => {
	assert.equal(decideVerdict({ checks: [], ownerState: { unchanged: false, changed: [], error: "hash-state refused" } }).verdict, "FAIL");
});

// ---- report ----------------------------------------------------------------

test("the first line is the verdict, then the walk name", () => {
	assert.equal(renderReport(record()).split("\n")[0], "PASS review-weekly-cold");
	const failed = record({ checks: [{ name: "x", passed: false }] });
	assert.equal(renderReport(failed).split("\n")[0], "FAIL review-weekly-cold");
	for (const kind of ["harness", "model", "behaviour"]) {
		const aborted = record({ abort: { kind, reason: "why" }, checks: [] });
		assert.equal(renderReport(aborted).split("\n")[0], `ABORTED(${kind}) review-weekly-cold`);
	}
});

test("the report has one line per check, the costs, the duration and the four versions", () => {
	const text = renderReport(record({ checks: [{ name: "pass2-read-before-step-6", passed: true }, { name: "set-valid", passed: false, detail: "schema: x" }] }));
	const lines = text.split("\n");
	assert.ok(lines.includes("✓ pass2-read-before-step-6"));
	assert.ok(lines.includes("✗ set-valid — schema: x"));
	assert.ok(lines.includes("turn 1  /review 2026-W36  6.2 s  $0.1275"));
	assert.ok(lines.includes("turn 2  3  44.1 s  $0.2141"));
	assert.ok(lines.includes("FAIL review-weekly-cold  2 turns  $0.3415  2.4 min"));
	assert.ok(lines.includes("versions: tomo 0.30.0  kado 1.4.0  hashi 0.33.4  claude 2.1.316"));
	assert.ok(lines.includes("owner state unchanged"));
	assert.ok(lines.includes("no secret in results"));
});

test("the run record carries the SDD fields with the same values as the report", () => {
	const r = record();
	for (const key of ["walk", "run_id", "verdict", "abort_kind", "abort_reason", "turns", "session_cost_usd", "graders", "versions", "owner_state"]) assert.ok(key in r, key);
	assert.deepEqual(r.turns.map((t) => t.cost_usd), [0.1275, 0.2141]);
	assert.equal(r.session_cost_usd, 0.3415);
	assert.deepEqual(r.graders.map((g) => g.name), ["pass2-read-before-step-6", "agent-calls-typed"]);
	assert.equal(r.duration_s, 144);
});

// ---- results folder --------------------------------------------------------

test("utcStamp is the compact UTC time", () => {
	assert.equal(utcStamp(Date.UTC(2026, 11, 15, 16, 0, 12, 345)), "20261215T160012Z");
});

test("each run gets a new folder; an existing one is never reused or emptied", async () => {
	const root = path.join(await tempDir(), "live-walks");
	const first = await createResultsDir(root, "20261215T160012Z", "w", { fs });
	await fs.writeFile(path.join(first, "report.md"), "older run\n");
	const second = await createResultsDir(root, "20261215T160012Z", "w", { fs });
	const third = await createResultsDir(root, "20261215T160013Z", "w", { fs });
	assert.equal(path.basename(first), "20261215T160012Z-w");
	assert.equal(path.basename(second), "20261215T160012Z-w-2");
	assert.equal(path.basename(third), "20261215T160013Z-w");
	assert.equal(readFileSync(path.join(first, "report.md"), "utf8"), "older run\n");
});

test("a turn file holds the raw stream when there is one, else the events as JSON lines", async () => {
	const dir = await tempDir();
	await writeTurnFile(dir, 1, { events: [{ a: 1 }], stdout: "raw\n" }, { fs });
	await writeTurnFile(dir, 2, { events: [{ a: 1 }, { b: 2 }] }, { fs });
	assert.equal(readFileSync(path.join(dir, "turns", "turn-1.jsonl"), "utf8"), "raw\n");
	assert.equal(readFileSync(path.join(dir, "turns", "turn-2.jsonl"), "utf8"), '{"a":1}\n{"b":2}\n');
});

// ---- transcripts -----------------------------------------------------------

test("only the session transcripts are copied; credentials, access and settings files never", async () => {
	const home = await tempDir();
	const dest = await tempDir();
	const projects = path.join(home, ".claude", "projects", "-instance");
	await fs.mkdir(path.join(projects, "sub"), { recursive: true });
	await fs.writeFile(path.join(projects, "s1.jsonl"), "{}\n");
	await fs.writeFile(path.join(projects, "sub", "s2.jsonl"), "{}\n");
	await fs.writeFile(path.join(projects, "notes.txt"), "x");
	for (const name of FORBIDDEN_RESULT_NAMES) {
		await fs.writeFile(path.join(projects, name), "{}");
		await fs.writeFile(path.join(home, ".claude", name), "{}");
	}
	await fs.writeFile(path.join(home, ".claude.json"), "{}");
	await fs.symlink(path.join(home, ".claude.json"), path.join(projects, "link.jsonl"));
	const copied = await copyTranscripts(home, dest, { fs });
	assert.deepEqual(copied, ["-instance/s1.jsonl", "-instance/sub/s2.jsonl"]);
	const all = [];
	const walk = async (dir) => {
		for (const entry of await fs.readdir(dir, { withFileTypes: true })) {
			if (entry.isDirectory()) await walk(path.join(dir, entry.name));
			else all.push(entry.name);
		}
	};
	await walk(dest);
	assert.deepEqual(all.sort(), ["s1.jsonl", "s2.jsonl"]);
	assert.deepEqual([...FORBIDDEN_RESULT_NAMES].sort(), [".claude.json", ".credentials.json", ".mcp.json", "data.json", "tomo-install.json"]);
});

test("a home without a projects folder copies nothing", async () => {
	assert.deepEqual(await copyTranscripts(await tempDir(), await tempDir(), { fs }), []);
});

// ---- versions --------------------------------------------------------------

test("versions: Tomo header, plugin manifests, claude from the init event", async () => {
	assert.equal(versionHeader("<!-- x -->\n# version: 0.31.2\nrest"), "0.31.2");
	assert.equal(versionHeader("no header"), "unknown");
	const vault = path.join(FIXTURES, "vault");
	const kado = JSON.parse(readFileSync(path.join(vault, ".obsidian/plugins/miyo-kado/manifest.json"), "utf8")).version;
	assert.equal(await pluginVersion(vault, "miyo-kado", { fs }), kado);
	assert.equal(await pluginVersion(vault, "no-such-plugin", { fs }), "unknown");
	const events = readFileSync(path.join(FIXTURES, "turn-1.jsonl"), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
	assert.equal(claudeVersion([{ events }]), "2.1.316");
	assert.equal(claudeVersion([]), "unknown");
});

// ---- terminal tail -----------------------------------------------------------

test("turnLine is the one format for a turn, live and in report.md", () => {
	assert.equal(turnLine({ n: 1, sent: "/review 2026-W36", duration_s: 6.2, cost_usd: 0.12746 }), "turn 1  /review 2026-W36  6.2 s  $0.1275");
	assert.ok(renderReport(record()).split("\n").includes(turnLine(record().turns[0])));
});

test("the terminal tail ends with the summary line and Results, and repeats no turn line", () => {
	const lines = renderTerminalTail(record());
	assert.deepEqual(lines.slice(-2), ["PASS review-weekly-cold  2 turns  $0.3415  2.4 min", "Results: /r/20261215T160012Z-review-weekly-cold"]);
	assert.ok(!lines.some((line) => line.startsWith("turn ")), lines.join("\n"));
	assert.ok(lines.includes("✓ pass2-read-before-step-6"));
	assert.ok(lines.includes("owner state unchanged"));
});

test("the summary line names the abort kind and a single turn", () => {
	const aborted = record({ abort: { kind: "model", reason: "overloaded" }, checks: [], run: { ...RUN, turns: RUN.turns.slice(0, 1), session_cost_usd: 0.12746 } });
	assert.equal(renderTerminalTail(aborted).at(-2), "ABORTED(model) review-weekly-cold  1 turn  $0.1275  2.4 min");
});

test("an aborted run whose owner state changed is FAIL, and keeps its abort kind", () => {
	const r = record({ abort: { kind: "behaviour", reason: "unexpected question" }, checks: [], ownerState: { before: { "/o/vault": "h1" }, after: { "/o/vault": "h2" }, unchanged: false, changed: ["/o/vault"] } });
	assert.equal(r.verdict, "FAIL");
	assert.equal(r.abort_kind, "behaviour");
	assert.equal(r.abort_reason, "unexpected question");
	assert.equal(renderReport(r).split("\n")[0], "FAIL review-weekly-cold");
});
