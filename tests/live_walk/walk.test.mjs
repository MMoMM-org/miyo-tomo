// version: 0.1.10
// walk.test.mjs — pins walk.mjs (spec 049 T3.6, PRD F7, F8-AC3, F12): the
// preconditions that exit 2 before anything starts, the order of a run
// (checks and the secret scan inside the environment, owner state before and
// after), the verdicts and exit codes, the results folders, --runs, list and
// snapshot. Every path is a temp folder and every process a fake, except the
// dry run, which replays the spike traces through the real grade and
// scan-secrets of live_walk.py on temp folders only.
import { test } from "node:test";
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import * as fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { spawnProcess, testDeps } from "../../scripts/live-walk/lib/deps.mjs";
import { playWalk } from "../../scripts/live-walk/lib/dialogue.mjs";
import { LoginAbort } from "../../scripts/live-walk/lib/login.mjs";
import { defaultLayout, parseArgs, UsageError } from "../../scripts/live-walk/lib/args.mjs";
import { run } from "../../scripts/live-walk/walk.mjs";
import { routedProcess } from "./fakes.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, "../..");
const FIXTURES = path.join(HERE, "../fixtures/049-live-walks");
const WALK = "test-walk";
const END = "Next: review and apply the instruction set";
const QUESTION = "There is an open review.\n1 Continue · 2 Start over · 3 Discard · 4 Abort";
const WALK_DEF = {
	name: WALK,
	period: "2026-W36",
	seed: [],
	steps: [{ send: "/review 2026-W36" }, { expect: "open review", answer: { option: "^Discard$" } }],
	end: END,
	limits: { max_turns: 8, max_cost_usd: 6.0, turn_timeout_s: 1500 },
};
const SEED_MTIME_S = 1_766_000_000;
const DEFAULT_OBSIDIAN_BIN = "/Applications/Obsidian.app/Contents/MacOS/Obsidian";
const NOW = Date.UTC(2026, 11, 15, 16, 0, 12);
const IMAGE_LABELS = JSON.stringify({ "tomo.voice_enabled": "false", "tomo.has_socat": "true" });

/** The spike's turn `name` with its result text set to `text`; stdout is the stream as stored. */
function fixtureTurn(name, text) {
	const events = readFileSync(path.join(FIXTURES, name), "utf8").split("\n").filter((l) => l.trim()).map((l) => JSON.parse(l));
	events.findLast((e) => e.type === "result").result = text;
	return { events, timedOut: false, stdout: `${events.map((e) => JSON.stringify(e)).join("\n")}\n`, code: 0 };
}

/** A temp world: repo root (walk file, graders, Tomo version), HOME (golden), owner-state paths. All temp. */
async function makeWorld({ walkDef = WALK_DEF, golden = true } = {}) {
	const top = await fs.mkdtemp(path.join(os.tmpdir(), "walk-test-"));
	const repoRoot = path.join(top, "repo");
	const home = path.join(top, "home");
	const env = { HOME: home, PATH: process.env.PATH ?? "/usr/bin:/bin", TOMO_REGISTRY_FILE: path.join(top, "owner-registry.json") };
	const layout = defaultLayout({ repoRoot, env });
	await fs.mkdir(layout.walksDir, { recursive: true });
	await fs.writeFile(path.join(layout.walksDir, `${walkDef.name}.json`), JSON.stringify(walkDef));
	await fs.mkdir(path.join(layout.walksDir, walkDef.name, "graders"), { recursive: true });
	await fs.mkdir(path.dirname(layout.tomoVersionFile), { recursive: true });
	await fs.writeFile(layout.tomoVersionFile, "# version: 0.99.1\n");
	const testVault = path.join(top, "owner-test-vault");
	if (golden) {
		await fs.mkdir(layout.golden, { recursive: true });
		await fs.writeFile(layout.goldenManifest, JSON.stringify({ source: testVault }));
	}
	return { top, repoRoot, home, env, layout, testVault };
}

/**
 * A fake withRunEnvironment: makes a run root with vault (Kado and Hashi
 * manifests), home (transcripts plus the files that must never be copied) and
 * a key file, calls fn, then marks the teardown in `events`.
 */
function fakeEnvironment(world, { turns, abort = null, events = [], vaultWrite = true, teardownErrors = [], seedFiles = {}, onTurn = null } = {}) {
	const calls = [];
	async function withRunEnvironment(walk, opts, fn) {
		calls.push(opts);
		if (abort) return { result: null, abort, kept: null, teardownErrors };
		const root = path.join(world.top, `run-${opts.runId}`);
		const vault = path.join(root, "vault");
		const home = path.join(root, "home");
		for (const [id, version] of [["miyo-kado", "1.4.0"], ["miyo-tomo-hashi", "0.33.4"]]) {
			await fs.mkdir(path.join(vault, ".obsidian", "plugins", id), { recursive: true });
			await fs.writeFile(path.join(vault, ".obsidian", "plugins", id, "manifest.json"), JSON.stringify({ id, version }));
		}
		await fs.mkdir(path.join(vault, "100 Inbox"), { recursive: true });
		for (const [rel, text] of Object.entries(seedFiles)) {
			await fs.mkdir(path.dirname(path.join(vault, rel)), { recursive: true });
			await fs.writeFile(path.join(vault, rel), text);
			// A whole second, so a rewrite can put back exactly this mtime.
			await fs.utimes(path.join(vault, rel), SEED_MTIME_S, SEED_MTIME_S);
		}
		const projects = path.join(home, ".claude", "projects", "-instance");
		await fs.mkdir(projects, { recursive: true });
		await fs.writeFile(path.join(projects, "session.jsonl"), '{"type":"user"}\n');
		for (const name of [".credentials.json", ".mcp.json", "tomo-install.json", "data.json"]) await fs.writeFile(path.join(projects, name), "{}");
		await fs.writeFile(path.join(home, ".claude.json"), "{}");
		const keyFile = path.join(root, "key");
		await fs.writeFile(keyFile, `kado_${randomUUID()}\n`, { mode: 0o600 });
		const queue = [...turns];
		const container = {
			turn: async () => {
				const next = queue.shift();
				if (vaultWrite) await fs.writeFile(path.join(vault, "100 Inbox", `written-${queue.length}.md`), "x");
				if (onTurn) await onTurn(vault);
				return next;
			},
		};
		const env = { runId: opts.runId, container, kado: { port: 41234, keyFile }, paths: { root, vault, instance: path.join(root, "instance"), home }, login: opts.login.mode, obsidian: { appVersion: "1.9.0" } };
		const result = await fn(env);
		// As withRunEnvironment: the hold runs after fn, before the teardown.
		if (opts.hold) await opts.hold({ vault, result });
		events.push("teardown");
		return { result, abort: null, kept: null, teardownErrors };
	}
	return { withRunEnvironment, calls };
}

const DEFAULT_PY = {
	"hash-state": () => ({ code: 0, stdout: JSON.stringify({ a: "h" }) }),
	grade: () => ({ code: 0, stdout: JSON.stringify({ results: [{ name: "skill-in-turn-1", turn: 1, passed: true, detail: "" }], canary: true }) }),
	"validate-set": () => ({ code: 0, stdout: JSON.stringify({ ok: true, set_json: "x", set_md: "y", schemas: [], errors: [] }) }),
	"scan-secrets": () => ({ code: 0, stdout: JSON.stringify({ clean: true, hits: [] }) }),
};

/** Routes git, docker and live_walk.py calls; `py` overrides answers per subcommand; `events` records the order. */
function hostProcess({ py = {}, gitCode = 0, imageCode = 0, events = [] } = {}) {
	const answers = { ...DEFAULT_PY, ...py };
	return routedProcess(async (call) => {
		if (call.command === "git") return { code: gitCode };
		if (call.command === "docker") return imageCode === 0 ? { code: 0, stdout: IMAGE_LABELS } : { code: imageCode, stderr: "No such image" };
		const sub = call.args[1];
		events.push(sub);
		const answer = answers[sub];
		if (!answer) throw new Error(`unexpected live_walk.py ${sub}`);
		return answer(call);
	});
}

const tokenLogin = () => {
	const login = { mode: "token" };
	Object.defineProperty(login, "env", { value: { CLAUDE_CODE_OAUTH_TOKEN: "fake-token-value-for-tests" }, enumerable: false });
	return login;
};

function harness(world, { proc = hostProcess(), env, login = tokenLogin, extra = {} } = {}) {
	const out = [];
	const err = [];
	let suffix = 0;
	const loginCalls = [];
	const deps = testDeps({
		env: world.env,
		repoRoot: world.repoRoot,
		layout: world.layout,
		now: () => NOW,
		stdout: (line) => out.push(line),
		stderr: (line) => err.push(line),
		runProcess: proc.run,
		fs,
		playWalk,
		unlockLogin: async (args) => {
			loginCalls.push(args);
			return login();
		},
		withRunEnvironment: env.withRunEnvironment,
		newRunSuffix: () => `r${(suffix += 1)}`,
		nodeVersion: "22.11.0",
		exists: (file) => file === DEFAULT_OBSIDIAN_BIN,
		...extra,
	});
	return { deps, out, err, loginCalls };
}

const SPIKE = () => [fixtureTurn("turn-1.jsonl", QUESTION), fixtureTurn("turn-2.jsonl", END)];
const resultDirs = (world) => (existsSync(world.layout.resultsRoot) ? readdirSync(world.layout.resultsRoot).sort() : []);
const readResult = (world, dir, file) => readFileSync(path.join(world.layout.resultsRoot, dir, file), "utf8");

// ---- arguments ---------------------------------------------------------------

test("parseArgs: run, list and snapshot; everything else is a usage error", () => {
	assert.deepEqual(parseArgs(["run", "w", "--keep", "--runs", "3"]), { command: "run", walk: "w", keep: true, hold: false, runs: 3 });
	assert.deepEqual(parseArgs(["list"]), { command: "list" });
	assert.deepEqual(parseArgs(["snapshot"]), { command: "snapshot", source: null });
	assert.deepEqual(parseArgs(["snapshot", "--source", "/v"]), { command: "snapshot", source: "/v" });
	for (const argv of [[], ["walk"], ["run"], ["run", "w", "--runs", "0"], ["run", "w", "--runs", "x"], ["run", "w", "--runs", "21"], ["run", "w", "--bogus"], ["run", "../w"], ["list", "x"], ["snapshot", "--source", "rel"]]) {
		assert.throws(() => parseArgs(argv), UsageError, JSON.stringify(argv));
	}
});

test("parseArgs: --hold holds one run, alone or with --keep; --hold with --runs above 1 is a usage error", () => {
	assert.deepEqual(parseArgs(["run", "w", "--hold"]), { command: "run", walk: "w", keep: false, hold: true, runs: 1 });
	assert.deepEqual(parseArgs(["run", "w", "--keep", "--hold", "--runs", "1"]), { command: "run", walk: "w", keep: true, hold: true, runs: 1 });
	assert.throws(() => parseArgs(["run", "w", "--hold", "--runs", "2"]), (error) => error instanceof UsageError && /--hold holds one run/.test(error.message));
	assert.throws(() => parseArgs(["run", "w", "--runs", "3", "--hold"]), UsageError);
	assert.throws(() => parseArgs([]), (error) => error instanceof UsageError && error.message.includes("run <walk> [--keep] [--hold] [--runs N]"));
});

test("wrong arguments exit 2 and start nothing", async () => {
	const world = await makeWorld();
	const proc = hostProcess();
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: [] }) });
	assert.equal(await run(["run"], h.deps), 2);
	assert.equal(await run(["run", "no-such-walk"], h.deps), 2);
	assert.equal(proc.calls.length, 0);
	assert.deepEqual(resultDirs(world), []);
});

test("an invalid walk file exits 2", async () => {
	const world = await makeWorld({ walkDef: { ...WALK_DEF, steps: [] } });
	const h = harness(world, { env: fakeEnvironment(world, { turns: [] }) });
	assert.equal(await run(["run", WALK], h.deps), 2);
	assert.match(h.err.join("\n"), /invalid/);
});

test("the real deps refuse inside a node test run, exit 2", async () => {
	assert.equal(await run(["list"]), 2);
});

// ---- preconditions -----------------------------------------------------------

test("a failing git check-ignore exits 2 before anything starts", async () => {
	const world = await makeWorld();
	const events = [];
	const proc = hostProcess({ gitCode: 1, events });
	const env = fakeEnvironment(world, { turns: SPIKE() });
	const h = harness(world, { proc, env });
	assert.equal(await run(["run", WALK], h.deps), 2);
	assert.deepEqual(proc.calls.map((c) => c.command), ["git"]);
	assert.deepEqual(proc.calls[0].args, ["-C", world.repoRoot, "check-ignore", "-q", "tomo-tmp/live-walks/x"]);
	assert.equal(env.calls.length, 0);
	assert.equal(h.loginCalls.length, 0);
	assert.deepEqual(resultDirs(world), []);
	assert.match(h.err.join("\n"), /not ignored by git/);
});

test("a missing image exits 2 before anything starts", async () => {
	const world = await makeWorld();
	const env = fakeEnvironment(world, { turns: SPIKE() });
	const h = harness(world, { proc: hostProcess({ imageCode: 1 }), env });
	assert.equal(await run(["run", WALK], h.deps), 2);
	assert.equal(env.calls.length, 0);
	assert.deepEqual(resultDirs(world), []);
});

test("a missing golden folder exits 2 with 'run snapshot first'", async () => {
	const world = await makeWorld({ golden: false });
	const env = fakeEnvironment(world, { turns: SPIKE() });
	const h = harness(world, { env });
	assert.equal(await run(["run", WALK], h.deps), 2);
	assert.match(h.err.join("\n"), /run snapshot first/);
	assert.equal(env.calls.length, 0);
	assert.equal(h.loginCalls.length, 0);
});

test("a host that is not macOS exits 2", async () => {
	const world = await makeWorld();
	const h = harness(world, { env: fakeEnvironment(world, { turns: [] }), extra: { platform: "linux" } });
	assert.equal(await run(["run", WALK], h.deps), 2);
});

/** A run on a host that lacks something: exit 2, the item named, and nothing started (no git, docker, owner-state hash, login, results folder). */
async function assertHostRefused(extra, pattern) {
	const world = await makeWorld();
	const proc = hostProcess();
	const env = fakeEnvironment(world, { turns: SPIKE() });
	const h = harness(world, { proc, env, extra });
	assert.equal(await run(["run", WALK], h.deps), 2);
	assert.match(h.err.join("\n"), pattern);
	assert.deepEqual(proc.calls, [], "the host check comes before every process, the owner-state hash included");
	assert.equal(h.loginCalls.length, 0);
	assert.equal(env.calls.length, 0);
	assert.deepEqual(resultDirs(world), []);
}

test("a host without a Node version exits 2 before anything starts", async () => {
	await assertHostRefused({ nodeVersion: "" }, /Node 22 or newer \(this is unknown\)/);
});

test("a Node older than 22 exits 2 before anything starts", async () => {
	await assertHostRefused({ nodeVersion: "20.18.0" }, /Node 22 or newer \(this is 20\.18\.0\)/);
});

test("a missing Obsidian exits 2 before anything starts, naming the path and OBSIDIAN_BIN", async () => {
	await assertHostRefused({ exists: () => false }, /Obsidian at \/Applications\/Obsidian\.app\/Contents\/MacOS\/Obsidian \(set OBSIDIAN_BIN/);
});

test("OBSIDIAN_BIN is honoured: checked for existence and passed to the environment", async () => {
	const world = await makeWorld();
	const bin = path.join(world.top, "Obsidian Beta");
	const checked = [];
	const env = fakeEnvironment(world, { turns: SPIKE() });
	const h = harness(world, { env, extra: { env: { ...world.env, OBSIDIAN_BIN: bin }, exists: (file) => (checked.push(file), file === bin) } });
	assert.equal(await run(["run", WALK], h.deps), 0);
	assert.deepEqual(checked, [bin]);
	assert.equal(env.calls[0].obsidianBin, bin);
});

test("a relative OBSIDIAN_BIN is made absolute before the host check and reaches the environment absolute", async () => {
	const world = await makeWorld();
	const absolute = path.resolve("Some Folder/Obsidian");
	const checked = [];
	const env = fakeEnvironment(world, { turns: SPIKE() });
	const h = harness(world, { env, extra: { env: { ...world.env, OBSIDIAN_BIN: "Some Folder/Obsidian" }, exists: (file) => (checked.push(file), file === absolute) } });
	assert.equal(await run(["run", WALK], h.deps), 0);
	assert.deepEqual(checked, [absolute]);
	assert.equal(env.calls[0].obsidianBin, absolute);
});

test("without OBSIDIAN_BIN the default Obsidian path goes to the environment", async () => {
	const world = await makeWorld();
	const env = fakeEnvironment(world, { turns: SPIKE() });
	const h = harness(world, { env });
	assert.equal(await run(["run", WALK], h.deps), 0);
	assert.equal(env.calls[0].obsidianBin, DEFAULT_OBSIDIAN_BIN);
});

// ---- a passing run -----------------------------------------------------------

// ---- --hold ------------------------------------------------------------------

const SET_STEM = "2026-12-15_170000";
const writeSet = async (vault) => {
	for (const ext of ["json", "md"]) await fs.writeFile(path.join(vault, "100 Inbox", `${SET_STEM}_instructions.${ext}`), "x");
};

/** A harness whose stdin is a terminal and whose wait records what the results held when it started. */
function holdHarness(world, events, { env, answer = "enter" } = {}) {
	const waits = [];
	const h = harness(world, {
		proc: hostProcess({ events }),
		env,
		extra: {
			stdinIsTTY: true,
			waitForOwner: async () => {
				events.push("wait");
				const dirs = resultDirs(world);
				waits.push({ reportSoFar: dirs.length === 1 && existsSync(path.join(world.layout.resultsRoot, dirs[0], "report.md")) });
				return answer;
			},
		},
	});
	return { ...h, waits };
}

test("--hold with a stdin that is not a terminal exits 2 before anything starts", async () => {
	const world = await makeWorld();
	const env = fakeEnvironment(world, { turns: SPIKE() });
	const h = harness(world, { env, extra: { stdinIsTTY: false } });
	assert.equal(await run(["run", WALK, "--hold"], h.deps), 2);
	assert.equal(env.calls.length, 0);
	assert.equal(h.loginCalls.length, 0);
	assert.deepEqual(resultDirs(world), []);
	assert.match(h.err.join("\n"), /--hold needs a terminal/);
});

test("--hold waits after the grading and the scan, prints the vault and the delivered set, and says so in report.md", async () => {
	const world = await makeWorld();
	const events = [];
	const env = fakeEnvironment(world, { turns: SPIKE(), events, onTurn: writeSet });
	const h = holdHarness(world, events, { env });
	assert.equal(await run(["run", WALK, "--hold"], h.deps), 0);
	assert.deepEqual(events, ["hash-state", "grade", "validate-set", "scan-secrets", "wait", "teardown", "hash-state"]);
	assert.deepEqual(h.waits, [{ reportSoFar: true }]);
	const vault = path.join(world.top, `run-20261215T160012Z-r1`, "vault");
	const at = h.out.findIndex((line) => line.startsWith("[live-walk] holding"));
	assert.deepEqual(h.out.slice(at, at + 6), [
		"[live-walk] holding: verdict so far PASS (before teardown and the owner-state check)",
		`vault: ${vault}`,
		`delivered: 100 Inbox/${SET_STEM}_instructions.json`,
		`delivered: 100 Inbox/${SET_STEM}_instructions.md`,
		"Apply the set in Hashi in this run's Obsidian window, never in your own Obsidian. Press Enter or Ctrl-C to end the hold and tear down.",
		"[live-walk] hold ended (enter); tearing down",
	]);
	const dir = resultDirs(world)[0];
	const report = readResult(world, dir, "report.md");
	assert.equal(report.split("\n")[0], `PASS ${WALK}`);
	assert.ok(report.split("\n").includes("held: yes"), report);
	assert.equal(JSON.parse(readResult(world, dir, "run.json")).held, true);
});

test("--hold says when no instruction set was delivered, and Ctrl-C ends it like Enter", async () => {
	const world = await makeWorld();
	const events = [];
	const env = fakeEnvironment(world, { turns: SPIKE(), events });
	const h = holdHarness(world, events, { env, answer: "ctrl-c" });
	assert.equal(await run(["run", WALK, "--hold"], h.deps), 0);
	assert.ok(h.out.includes("no instruction set was delivered"), h.out.join("\n"));
	assert.ok(h.out.includes("[live-walk] hold ended (ctrl-c); tearing down"));
	assert.ok(readResult(world, resultDirs(world)[0], "report.md").split("\n").includes("held: yes"));
});

test("--hold holds a failed run too; the verdict and exit code are those of the same run without it", async () => {
	for (const hold of [false, true]) {
		const world = await makeWorld();
		const events = [];
		const env = fakeEnvironment(world, { turns: SPIKE(), events });
		const proc = hostProcess({ events, py: { grade: () => ({ code: 0, stdout: JSON.stringify({ results: [{ name: "skill-in-turn-1", turn: 1, passed: false, detail: "no" }], canary: true }) }) } });
		let waited = 0;
		const h = harness(world, { proc, env, extra: { stdinIsTTY: true, waitForOwner: async () => { waited += 1; return "enter"; } } });
		assert.equal(await run(["run", WALK, ...(hold ? ["--hold"] : [])], h.deps), 1, `hold ${hold}`);
		assert.equal(waited, hold ? 1 : 0);
		const report = readResult(world, resultDirs(world)[0], "report.md").split("\n");
		assert.equal(report[0], `FAIL ${WALK}`);
		assert.equal(report.includes("held: yes"), hold);
		if (hold) assert.ok(h.out.includes("[live-walk] holding: verdict so far FAIL (before teardown and the owner-state check)"));
	}
});

test("without --hold nothing waits and report.md has no held line", async () => {
	const world = await makeWorld();
	const events = [];
	const env = fakeEnvironment(world, { turns: SPIKE(), events });
	const h = holdHarness(world, events, { env });
	assert.equal(await run(["run", WALK], h.deps), 0);
	assert.equal(events.includes("wait"), false);
	assert.equal(env.calls[0].hold, undefined);
	assert.equal(readResult(world, resultDirs(world)[0], "report.md").includes("held:"), false);
});

test("a passing run: exit 0, verdict line first, run.json mirrors report.md, checks before teardown", async () => {
	const world = await makeWorld();
	const events = [];
	const proc = hostProcess({ events });
	const env = fakeEnvironment(world, { turns: SPIKE(), events });
	const h = harness(world, { proc, env });
	assert.equal(await run(["run", WALK], h.deps), 0);

	assert.deepEqual(resultDirs(world), [`20261215T160012Z-${WALK}`]);
	const dir = resultDirs(world)[0];
	const report = readResult(world, dir, "report.md");
	const record = JSON.parse(readResult(world, dir, "run.json"));
	assert.equal(report.split("\n")[0], `PASS ${WALK}`);
	assert.equal(record.verdict, "PASS");
	assert.equal(record.walk, WALK);
	for (const check of record.graders) assert.ok(report.includes(`✓ ${check.name}`), check.name);
	assert.deepEqual(record.graders.map((g) => g.name), ["skill-in-turn-1", "subagent-canary", "set-valid"]);
	for (const turn of record.turns) assert.ok(report.includes(`$${turn.cost_usd.toFixed(4)}`));
	assert.ok(report.includes(`PASS ${WALK}  2 turns  $${record.session_cost_usd.toFixed(4)}`));
	assert.deepEqual(record.versions, { tomo: "0.99.1", kado: "1.4.0", hashi: "0.33.4", claude: "2.1.316" });
	assert.ok(report.includes("versions: tomo 0.99.1  kado 1.4.0  hashi 0.33.4  claude 2.1.316"));
	assert.equal(record.owner_state.unchanged, true);

	// Terminal: each turn line once, then the tail ends like the SDD sample.
	for (const n of [1, 2]) assert.equal(h.out.filter((line) => line.startsWith(`turn ${n} `)).length, 1, `turn ${n}`);
	assert.equal(h.out.at(0), `[live-walk] ${WALK} run 20261215T160012Z-r1`);
	assert.deepEqual(h.out.slice(-2), [`PASS ${WALK}  2 turns  $0.3415  0.0 min`, `Results: ${path.join(world.layout.resultsRoot, dir)}`]);

	// SDD steps 2, 7, 8, 9, 10: owner state, grade + set check, scan, teardown, owner state.
	assert.deepEqual(events, ["hash-state", "grade", "validate-set", "scan-secrets", "teardown", "hash-state"]);

	// The run's own turn files, transcripts and changed vault files sit in the results folder.
	assert.ok(existsSync(path.join(world.layout.resultsRoot, dir, "turns", "turn-1.jsonl")));
	assert.ok(existsSync(path.join(world.layout.resultsRoot, dir, "turns", "turn-2.jsonl")));
	assert.deepEqual(record.transcripts, ["-instance/session.jsonl"]);
	assert.deepEqual(readResult(world, dir, "changed-files.txt").trim().split("\n").sort(), ["100 Inbox/written-0.md", "100 Inbox/written-1.md"]);
	const stored = [];
	const walkDir = async (d) => {
		for (const entry of await fs.readdir(d, { withFileTypes: true })) {
			if (entry.isDirectory()) await walkDir(path.join(d, entry.name));
			else stored.push(entry.name);
		}
	};
	await walkDir(path.join(world.layout.resultsRoot, dir));
	for (const name of [".credentials.json", ".claude.json", ".mcp.json", "tomo-install.json", "data.json"]) assert.ok(!stored.includes(name), name);

	// The calls the checks made.
	const grade = proc.calls.find((c) => c.args[1] === "grade");
	assert.deepEqual(grade.args.slice(2), ["--turns", path.join(world.layout.resultsRoot, dir, "turns"), "--graders", path.join(world.layout.walksDir, WALK, "graders"), "--vault", path.join(world.top, `run-${env.calls[0].runId}`, "vault"), "--changed-files", path.join(world.layout.resultsRoot, dir, "changed-files.txt")]);
	const scan = proc.calls.find((c) => c.args[1] === "scan-secrets");
	assert.deepEqual(scan.args.slice(2), ["--dir", path.join(world.layout.resultsRoot, dir), "--key-file", path.join(world.top, `run-${env.calls[0].runId}`, "key"), "--token-env", "CLAUDE_CODE_OAUTH_TOKEN"]);
	assert.equal(scan.env.CLAUDE_CODE_OAUTH_TOKEN, "fake-token-value-for-tests");
	assert.ok(!scan.args.includes("fake-token-value-for-tests"));

	// The token reaches the scan by env only: never stdout, stderr, report.md or run.json.
	for (const [where, text] of [["stdout", h.out.join("\n")], ["stderr", h.err.join("\n")], ["report.md", report], ["run.json", readResult(world, dir, "run.json")]]) {
		assert.ok(!text.includes("fake-token-value-for-tests"), `token in ${where}`);
	}
});

test("fallback login: scan-secrets runs without --token-env and gets no token value", async () => {
	const world = await makeWorld();
	const proc = hostProcess();
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE() }), login: () => ({ mode: "fallback", maxDurationS: 12000 }) });
	assert.equal(await run(["run", WALK], h.deps), 0);
	const scan = proc.calls.find((c) => c.args[1] === "scan-secrets");
	assert.ok(!scan.args.includes("--token-env"), scan.args.join(" "));
	assert.equal(scan.env.CLAUDE_CODE_OAUTH_TOKEN, undefined);
});

test("owner state: the registry, tomo-instance, tomo-home and the golden source are hashed before and after", async () => {
	const world = await makeWorld();
	const proc = hostProcess();
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE() }) });
	await run(["run", WALK], h.deps);
	const hashes = proc.calls.filter((c) => c.args[1] === "hash-state");
	assert.equal(hashes.length, 2);
	const expected = ["--paths", world.env.TOMO_REGISTRY_FILE, path.join(world.repoRoot, "tomo-instance"), path.join(world.repoRoot, "tomo-home"), world.testVault];
	for (const call of hashes) assert.deepEqual(call.args.slice(2), expected);
});

test("defaultLayout: owner state is the registry, tomo-instance, tomo-home; results under tomo-tmp/live-walks", () => {
	const layout = defaultLayout({ repoRoot: "/r", env: { HOME: "/h" } });
	assert.deepEqual(layout.ownerState, { registry: "/h/.tomo/instances.json", instance: "/r/tomo-instance", home: "/r/tomo-home" });
	assert.equal(layout.resultsRoot, "/r/tomo-tmp/live-walks");
	assert.equal(layout.golden, "/h/.tomo/live-walk/golden");
	assert.equal(layout.goldenManifest, "/h/.tomo/live-walk/golden.json");
	assert.equal(defaultLayout({ repoRoot: "/r", env: { HOME: "/h", TOMO_REGISTRY_FILE: "/x/reg.json" } }).ownerState.registry, "/x/reg.json");
});

test("an older results folder is never removed", async () => {
	const world = await makeWorld();
	const older = path.join(world.layout.resultsRoot, `20200101T000000Z-${WALK}`);
	await fs.mkdir(older, { recursive: true });
	await fs.writeFile(path.join(older, "report.md"), "PASS old\n");
	const sameStamp = path.join(world.layout.resultsRoot, `20261215T160012Z-${WALK}`);
	await fs.mkdir(sameStamp);
	await fs.writeFile(path.join(sameStamp, "report.md"), "FAIL same second\n");
	const h = harness(world, { env: fakeEnvironment(world, { turns: SPIKE() }) });
	assert.equal(await run(["run", WALK], h.deps), 0);
	assert.equal(readFileSync(path.join(older, "report.md"), "utf8"), "PASS old\n");
	assert.equal(readFileSync(path.join(sameStamp, "report.md"), "utf8"), "FAIL same second\n");
	assert.deepEqual(resultDirs(world), [`20200101T000000Z-${WALK}`, `20261215T160012Z-${WALK}`, `20261215T160012Z-${WALK}-2`]);
});

// ---- failing runs --------------------------------------------------------------

test("a scan-secrets hit turns PASS into FAIL with the file named, exit 1", async () => {
	const world = await makeWorld();
	const proc = hostProcess({ py: { "scan-secrets": () => ({ code: 0, stdout: JSON.stringify({ clean: false, hits: [{ file: "turns/turn-2.jsonl", kind: "minted_key" }] }) }) } });
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE() }) });
	assert.equal(await run(["run", WALK], h.deps), 1);
	const dir = resultDirs(world)[0];
	const report = readResult(world, dir, "report.md");
	assert.equal(report.split("\n")[0], `FAIL ${WALK}`);
	assert.match(report, /secret in results: turns\/turn-2\.jsonl \(minted_key\)/);
	assert.deepEqual(JSON.parse(readResult(world, dir, "run.json")).secrets.hits, [{ file: "turns/turn-2.jsonl", kind: "minted_key" }]);
});

test("a scan-secrets exit 2 (a file it could not read) turns PASS into FAIL", async () => {
	const world = await makeWorld();
	const proc = hostProcess({ py: { "scan-secrets": () => ({ code: 2, stdout: JSON.stringify({ ok: false, error: "cannot read transcripts/x.jsonl" }) }) } });
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE() }) });
	assert.equal(await run(["run", WALK], h.deps), 1);
	const report = readResult(world, resultDirs(world)[0], "report.md");
	assert.equal(report.split("\n")[0], `FAIL ${WALK}`);
	assert.match(report, /secret scan could not see everything: cannot read transcripts\/x\.jsonl/);
});

test("a difference in owner state turns PASS into FAIL with the paths named", async () => {
	const world = await makeWorld();
	let n = 0;
	const proc = hostProcess({
		py: {
			"hash-state": () => {
				n += 1;
				const state = { "/o/registry.json": "h1", "/o/tomo-instance": n === 1 ? "h2" : "h3" };
				return { code: 0, stdout: JSON.stringify(state) };
			},
		},
	});
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE() }) });
	assert.equal(await run(["run", WALK], h.deps), 1);
	const report = readResult(world, resultDirs(world)[0], "report.md");
	assert.equal(report.split("\n")[0], `FAIL ${WALK}`);
	assert.match(report, /owner state changed: \/o\/tomo-instance/);
});

for (const [label, failure] of [
	["a non-zero exit", { code: 1, stdout: "", stderr: "boom" }],
	["bad JSON", { code: 0, stdout: "not json" }],
]) {
	test(`a second owner-state hash that fails (${label}) is FAIL with owner_state.error, exit 1`, async () => {
		const world = await makeWorld();
		let n = 0;
		const proc = hostProcess({
			py: {
				"hash-state": () => {
					n += 1;
					return n === 1 ? { code: 0, stdout: JSON.stringify({ a: "h" }) } : failure;
				},
			},
		});
		const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE() }) });
		assert.equal(await run(["run", WALK], h.deps), 1);
		const dir = resultDirs(world)[0];
		const record = JSON.parse(readResult(world, dir, "run.json"));
		assert.equal(record.verdict, "FAIL");
		assert.equal(typeof record.owner_state.error, "string");
		assert.ok(record.owner_state.error.length > 0);
		const report = readResult(world, dir, "report.md");
		assert.equal(report.split("\n")[0], `FAIL ${WALK}`);
		assert.match(report, /owner state not checked: /);
	});
}

test("a first owner-state hash that fails exits 2 and leaves no results folder", async () => {
	const world = await makeWorld();
	const env = fakeEnvironment(world, { turns: SPIKE() });
	const proc = hostProcess({ py: { "hash-state": () => ({ code: 1, stdout: "" }) } });
	const h = harness(world, { proc, env });
	assert.equal(await run(["run", WALK], h.deps), 2);
	assert.equal(env.calls.length, 0);
	assert.deepEqual(resultDirs(world), []);
	assert.match(h.err.join("\n"), /owner state could not be hashed before the run/);
});

// ---- teardown ----------------------------------------------------------------

/** A passing walk whose environment reports `teardownErrors`; resolves the exit code, run.json, report.md and the terminal. */
async function runWithTeardownErrors(teardownErrors, { abort = null } = {}) {
	const world = await makeWorld();
	const h = harness(world, { env: fakeEnvironment(world, { turns: SPIKE(), teardownErrors, abort }) });
	const code = await run(["run", WALK], h.deps);
	const dir = resultDirs(world)[0];
	return { code, record: JSON.parse(readResult(world, dir, "run.json")), report: readResult(world, dir, "report.md"), out: h.out };
}

test("a failed credentials removal turns PASS into FAIL with the step named, exit 1", async () => {
	const { code, record, report, out } = await runWithTeardownErrors([{ step: "credentials", message: "EPERM: operation not permitted" }]);
	assert.equal(code, 1);
	assert.equal(record.verdict, "FAIL");
	assert.deepEqual(record.failures, ["teardown failed: credentials: EPERM: operation not permitted"]);
	assert.deepEqual(record.teardown_errors, [{ step: "credentials", message: "EPERM: operation not permitted" }]);
	assert.equal(report.split("\n")[0], `FAIL ${WALK}`);
	assert.ok(report.split("\n").includes("✗ teardown: credentials: EPERM: operation not permitted"), report);
	assert.ok(out.includes("✗ teardown: credentials: EPERM: operation not permitted"));
});

test("a failed container stop turns PASS into FAIL with the step named", async () => {
	const { code, record, report } = await runWithTeardownErrors([{ step: "container", message: "docker stop failed (exit 1)" }]);
	assert.equal(code, 1);
	assert.equal(record.verdict, "FAIL");
	assert.deepEqual(record.failures, ["teardown failed: container: docker stop failed (exit 1)"]);
	assert.ok(report.split("\n").includes("✗ teardown: container: docker stop failed (exit 1)"), report);
});

test("a failed Obsidian quit or folder removal keeps PASS and is listed under teardown:", async () => {
	const errors = [{ step: "obsidian", message: "Obsidian did not quit" }, { step: "folders", message: "removing /tmp/x: EBUSY" }];
	const { code, record, report } = await runWithTeardownErrors(errors);
	assert.equal(code, 0);
	assert.equal(record.verdict, "PASS");
	assert.deepEqual(record.failures, []);
	const lines = report.split("\n");
	assert.ok(lines.includes("teardown: obsidian: Obsidian did not quit"), report);
	assert.ok(lines.includes("teardown: folders: removing /tmp/x: EBUSY"), report);
});

test("a failed credentials removal is FAIL even when the run aborted", async () => {
	const { code, record } = await runWithTeardownErrors([{ step: "credentials", message: "EPERM" }], { abort: { kind: "harness", stage: "probe", reason: "probe: Kado did not answer" } });
	assert.equal(code, 1);
	assert.equal(record.verdict, "FAIL");
	assert.equal(record.abort_kind, "harness");
	assert.deepEqual(record.failures, ["teardown failed: credentials: EPERM"]);
});

test("a failed grader is FAIL, exit 1", async () => {
	const world = await makeWorld();
	const proc = hostProcess({ py: { grade: () => ({ code: 0, stdout: JSON.stringify({ results: [{ name: "agent-in-turn-1", turn: 1, passed: false, detail: "Agent not used" }], canary: true }) }) } });
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE() }) });
	assert.equal(await run(["run", WALK], h.deps), 1);
	const report = readResult(world, resultDirs(world)[0], "report.md");
	assert.equal(report.split("\n")[0], `FAIL ${WALK}`);
	assert.match(report, /✗ agent-in-turn-1 — Agent not used/);
});

test("an invalid instruction set is FAIL", async () => {
	const world = await makeWorld();
	const proc = hostProcess({ py: { "validate-set": () => ({ code: 0, stdout: JSON.stringify({ ok: false, errors: ["100 Inbox/x.json missing"] }) }) } });
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE() }) });
	assert.equal(await run(["run", WALK], h.deps), 1);
	assert.match(readResult(world, resultDirs(world)[0], "report.md"), /✗ set-valid — 100 Inbox\/x\.json missing/);
});

test("an aborted run whose owner state changed is FAIL, with abort_kind kept in run.json", async () => {
	const world = await makeWorld();
	let n = 0;
	const proc = hostProcess({
		py: {
			"hash-state": () => {
				n += 1;
				return { code: 0, stdout: JSON.stringify({ "/o/tomo-home": n === 1 ? "h1" : "h2" }) };
			},
		},
	});
	const broken = fixtureTurn("turn-1.jsonl", QUESTION);
	broken.events.findLast((e) => e.type === "result").is_error = true;
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: [broken] }) });
	assert.equal(await run(["run", WALK], h.deps), 1);
	const dir = resultDirs(world)[0];
	const record = JSON.parse(readResult(world, dir, "run.json"));
	assert.equal(record.verdict, "FAIL");
	assert.equal(record.abort_kind, "model");
	assert.deepEqual(record.owner_state.changed, ["/o/tomo-home"]);
	assert.equal(readResult(world, dir, "report.md").split("\n")[0], `FAIL ${WALK}`);
});

test("a model error aborts: ABORTED(model), exit 1, no grading, but the scan still runs", async () => {
	const world = await makeWorld();
	const events = [];
	const broken = fixtureTurn("turn-1.jsonl", QUESTION);
	broken.events.findLast((e) => e.type === "result").is_error = true;
	const h = harness(world, { proc: hostProcess({ events }), env: fakeEnvironment(world, { turns: [broken], events }) });
	assert.equal(await run(["run", WALK], h.deps), 1);
	const dir = resultDirs(world)[0];
	assert.equal(readResult(world, dir, "report.md").split("\n")[0], `ABORTED(model) ${WALK}`);
	assert.equal(JSON.parse(readResult(world, dir, "run.json")).abort_kind, "model");
	assert.deepEqual(events, ["hash-state", "scan-secrets", "teardown", "hash-state"]);
});

test("an unexpected question: ABORTED(behaviour), the full question text verbatim in run.json and indented in report.md (F4-AC4)", async () => {
	const world = await makeWorld();
	// A verdict-shaped line inside the question must not read as a verdict in report.md.
	const question = "I found two drafts for this week.\nPASS test-walk\n  - draft A\n  - draft B\nWhich one should I keep?";
	const h = harness(world, { env: fakeEnvironment(world, { turns: [fixtureTurn("turn-1.jsonl", question)] }) });
	assert.equal(await run(["run", WALK], h.deps), 1);
	const dir = resultDirs(world)[0];
	const record = JSON.parse(readResult(world, dir, "run.json"));
	assert.equal(record.verdict, "ABORTED");
	assert.equal(record.abort_kind, "behaviour");
	assert.equal(record.abort_reason, "unexpected question");
	assert.equal(record.abort_text, question);
	const report = readResult(world, dir, "report.md").split("\n");
	const start = report.indexOf("abort text:");
	assert.ok(start > report.indexOf("abort: unexpected question"), "abort text block after the abort line");
	assert.deepEqual(report.slice(start + 1, start + 6), question.split("\n").map((line) => `    ${line}`));
	assert.equal(report.filter((line) => /^(PASS|FAIL|ABORTED)\b/.test(line)).length, 2, "only the verdict line and the summary line");
	// The terminal points at report.md rather than repeating the question.
	assert.ok(h.out.includes("abort text: in report.md"), h.out.join("\n"));
	assert.ok(!h.out.some((line) => line.includes("Which one should I keep?")));
});

test("a run without abort text has abort_text null and no abort text block", async () => {
	const world = await makeWorld();
	const h = harness(world, { env: fakeEnvironment(world, { turns: SPIKE() }) });
	assert.equal(await run(["run", WALK], h.deps), 0);
	const dir = resultDirs(world)[0];
	assert.equal(JSON.parse(readResult(world, dir, "run.json")).abort_text, null);
	assert.ok(!readResult(world, dir, "report.md").includes("abort text:"));
	assert.ok(!h.out.some((line) => line.startsWith("abort text:")));
});

test("a failed setup step: ABORTED(harness), exit 1, owner state still checked", async () => {
	const world = await makeWorld();
	const events = [];
	const env = fakeEnvironment(world, { turns: [], abort: { kind: "harness", stage: "probe", reason: "probe: Kado did not answer" } });
	const h = harness(world, { proc: hostProcess({ events }), env });
	assert.equal(await run(["run", WALK], h.deps), 1);
	const report = readResult(world, resultDirs(world)[0], "report.md");
	assert.equal(report.split("\n")[0], `ABORTED(harness) ${WALK}`);
	assert.match(report, /abort: probe: Kado did not answer/);
	assert.deepEqual(events, ["hash-state", "hash-state"]);
});

test("a host error from the environment exits 2 after the owner state check", async () => {
	const world = await makeWorld();
	const events = [];
	const env = {
		calls: [],
		withRunEnvironment: async () => {
			throw Object.assign(new Error("image vanished"), { exitCode: 2 });
		},
	};
	const h = harness(world, { proc: hostProcess({ events }), env });
	assert.equal(await run(["run", WALK], h.deps), 2);
	assert.deepEqual(events, ["hash-state", "hash-state"]);
	assert.match(h.err.join("\n"), /image vanished/);
});

/** An environment that rejects with `error` after its teardown, the way withRunEnvironment does. */
const rejectingEnvironment = (error) => ({
	calls: [],
	withRunEnvironment: async () => {
		throw error;
	},
});

test("a run error whose teardown failed to remove the credentials is FAIL with the step named, exit 1", async () => {
	const world = await makeWorld();
	const error = Object.assign(new Error("dialogue bug"), { teardownErrors: [{ step: "credentials", message: "EPERM" }] });
	const h = harness(world, { env: rejectingEnvironment(error) });
	assert.equal(await run(["run", WALK], h.deps), 1);
	const dir = resultDirs(world)[0];
	const record = JSON.parse(readResult(world, dir, "run.json"));
	assert.equal(record.verdict, "FAIL");
	assert.equal(record.abort_kind, "harness");
	assert.match(record.abort_reason, /run error: dialogue bug/);
	assert.deepEqual(record.failures, ["teardown failed: credentials: EPERM"]);
	assert.deepEqual(record.teardown_errors, [{ step: "credentials", message: "EPERM" }]);
	assert.ok(readResult(world, dir, "report.md").split("\n").includes("✗ teardown: credentials: EPERM"));
});

test("a primitive thrown inside the run, with a failed credentials removal, is FAIL with the step named (real environment wrapping)", async () => {
	const world = await makeWorld();
	const error = Object.assign(new Error("boom"), { cause: "boom", teardownErrors: [{ step: "credentials", message: "credentials removal: EPERM" }] });
	const h = harness(world, { env: rejectingEnvironment(error) });
	assert.equal(await run(["run", WALK], h.deps), 1);
	const record = JSON.parse(readResult(world, resultDirs(world)[0], "run.json"));
	assert.equal(record.verdict, "FAIL");
	assert.match(record.abort_reason, /run error: boom/);
	assert.deepEqual(record.failures, ["teardown failed: credentials: credentials removal: EPERM"]);
});

test("a run error whose teardown failed to stop the container is FAIL", async () => {
	const world = await makeWorld();
	const error = Object.assign(new Error("dialogue bug"), { teardownErrors: [{ step: "container", message: "container stop: docker stop failed (exit 1)" }] });
	const h = harness(world, { env: rejectingEnvironment(error) });
	assert.equal(await run(["run", WALK], h.deps), 1);
	assert.equal(JSON.parse(readResult(world, resultDirs(world)[0], "run.json")).verdict, "FAIL");
});

test("a run error with only an Obsidian quit failure stays ABORTED(harness), the error listed", async () => {
	const world = await makeWorld();
	const error = Object.assign(new Error("dialogue bug"), { teardownErrors: [{ step: "obsidian", message: "Obsidian did not quit" }] });
	const h = harness(world, { env: rejectingEnvironment(error) });
	assert.equal(await run(["run", WALK], h.deps), 1);
	const report = readResult(world, resultDirs(world)[0], "report.md");
	assert.equal(report.split("\n")[0], `ABORTED(harness) ${WALK}`);
	assert.ok(report.split("\n").includes("teardown: obsidian: Obsidian did not quit"));
});

/**
 * A run that throws inside the environment after its first turn file is in
 * the results: the dialogue plays one turn, then throws. The secret scan must
 * still run over what is already there, before teardown removes the key file.
 */
async function runThrowingAfterFirstTurn(scanAnswer) {
	const world = await makeWorld();
	const events = [];
	const py = scanAnswer ? { "scan-secrets": scanAnswer } : {};
	const proc = hostProcess({ py, events });
	const env = fakeEnvironment(world, { turns: SPIKE(), events });
	const throwingWalk = async (walk, { container }) => {
		await container.turn("/review 2026-W36", {});
		throw new Error("dialogue bug after turn 1");
	};
	const h = harness(world, { proc, env, extra: { playWalk: throwingWalk } });
	const code = await run(["run", WALK], h.deps);
	const dir = resultDirs(world)[0];
	return { world, dir, code, events, proc, h, record: JSON.parse(readResult(world, dir, "run.json")), report: readResult(world, dir, "report.md") };
}

test("a throw after the first turn file: the scan still runs, clean, ABORTED(harness) with the error kept", async () => {
	const { world, dir, code, events, proc, record, report, h } = await runThrowingAfterFirstTurn(null);
	assert.equal(code, 1);
	assert.ok(existsSync(path.join(world.layout.resultsRoot, dir, "turns", "turn-1.jsonl")));
	assert.deepEqual(events, ["hash-state", "scan-secrets", "hash-state"]);
	const scan = proc.calls.find((c) => c.args[1] === "scan-secrets");
	assert.equal(scan.args[scan.args.indexOf("--key-file") + 1], path.join(world.top, "run-20261215T160012Z-r1", "key"));
	assert.equal(record.verdict, "ABORTED");
	assert.equal(record.abort_kind, "harness");
	assert.match(record.abort_reason, /run error: dialogue bug after turn 1/);
	assert.deepEqual(record.secrets, { clean: true, hits: [], error: null });
	assert.equal(report.split("\n")[0], `ABORTED(harness) ${WALK}`);
	assert.match(report, /run error: dialogue bug after turn 1/);
	assert.ok(report.split("\n").includes("no secret in results"));
	assert.ok(!report.includes("secret scan: not run"));
	for (const text of [report, readResult(world, dir, "run.json"), h.out.join("\n"), h.err.join("\n")]) assert.ok(!text.includes("fake-token-value-for-tests"));
});

test("a throw after the first turn file with a scan hit is FAIL with the file named, the error kept", async () => {
	const hit = () => ({ code: 0, stdout: JSON.stringify({ clean: false, hits: [{ file: "turns/turn-1.jsonl", kind: "minted_key" }] }) });
	const { code, record, report } = await runThrowingAfterFirstTurn(hit);
	assert.equal(code, 1);
	assert.equal(record.verdict, "FAIL");
	assert.deepEqual(record.secrets.hits, [{ file: "turns/turn-1.jsonl", kind: "minted_key" }]);
	assert.equal(report.split("\n")[0], `FAIL ${WALK}`);
	assert.match(report, /secret in results: turns\/turn-1\.jsonl \(minted_key\)/);
	assert.match(report, /run error: dialogue bug after turn 1/);
});

test("a throw after the first turn file with a refused scan (exit 2) is FAIL, the error kept", async () => {
	const refused = () => ({ code: 2, stdout: JSON.stringify({ ok: false, error: "cannot read turns/turn-1.jsonl" }) });
	const { code, record, report } = await runThrowingAfterFirstTurn(refused);
	assert.equal(code, 1);
	assert.equal(record.verdict, "FAIL");
	assert.equal(record.secrets.error, "cannot read turns/turn-1.jsonl");
	assert.match(report, /secret scan could not see everything: cannot read turns\/turn-1\.jsonl/);
	assert.match(report, /run error: dialogue bug after turn 1/);
});

test("a host error whose teardown failed to remove the credentials stays exit 2; stderr and report.md name the step", async () => {
	const world = await makeWorld();
	const error = Object.assign(new Error("image vanished"), { exitCode: 2, teardownErrors: [{ step: "credentials", message: "EPERM" }] });
	const h = harness(world, { env: rejectingEnvironment(error) });
	assert.equal(await run(["run", WALK], h.deps), 2);
	const err = h.err.join("\n");
	assert.match(err, /image vanished/);
	assert.match(err, /teardown failed: credentials: EPERM/);
	const dir = resultDirs(world)[0];
	assert.ok(readResult(world, dir, "report.md").split("\n").includes("✗ teardown: credentials: EPERM"));
	assert.deepEqual(JSON.parse(readResult(world, dir, "run.json")).teardown_errors, [{ step: "credentials", message: "EPERM" }]);
});

test("a login that cannot be had: ABORTED(harness) report, exit 1, no environment", async () => {
	const world = await makeWorld();
	const env = fakeEnvironment(world, { turns: SPIKE() });
	const h = harness(world, {
		env,
		login: () => {
			throw new LoginAbort("op_cancelled", "login: the 1Password unlock was cancelled or denied");
		},
	});
	assert.equal(await run(["run", WALK], h.deps), 1);
	assert.equal(env.calls.length, 0);
	const report = readResult(world, resultDirs(world)[0], "report.md");
	assert.equal(report.split("\n")[0], `ABORTED(harness) ${WALK}`);
	assert.match(report, /1Password unlock was cancelled/);
});

// ---- repeat runs ---------------------------------------------------------------

test("--runs 3: three fresh environments, one login, one folder each, a summary line", async () => {
	const world = await makeWorld();
	let n = 0;
	const proc = hostProcess({
		py: {
			"scan-secrets": () => {
				n += 1;
				const hits = n === 2 ? [{ file: "report.md", kind: "claude_token" }] : [];
				return { code: 0, stdout: JSON.stringify({ clean: hits.length === 0, hits }) };
			},
		},
	});
	const turns = [...SPIKE(), ...SPIKE(), ...SPIKE()];
	const env = fakeEnvironment(world, { turns });
	const h = harness(world, { proc, env });
	assert.equal(await run(["run", WALK, "--runs", "3"], h.deps), 1);
	assert.equal(env.calls.length, 3);
	assert.equal(new Set(env.calls.map((c) => c.runId)).size, 3);
	assert.equal(h.loginCalls.length, 1);
	assert.equal(resultDirs(world).length, 3);
	assert.equal(h.out.at(-1), "3 runs: 2 PASS, 1 FAIL, 0 ABORTED");
});

test("--runs 2 all passing exits 0", async () => {
	const world = await makeWorld();
	const h = harness(world, { env: fakeEnvironment(world, { turns: [...SPIKE(), ...SPIKE()] }) });
	assert.equal(await run(["run", WALK, "--runs", "2"], h.deps), 0);
	assert.equal(h.out.at(-1), "2 runs: 2 PASS, 0 FAIL, 0 ABORTED");
});

// ---- list and snapshot ---------------------------------------------------------

test("list prints the walks with their period", async () => {
	const world = await makeWorld();
	const proc = hostProcess();
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: [] }) });
	assert.equal(await run(["list"], h.deps), 0);
	assert.deepEqual(h.out, [`${WALK}  2026-W36  2 steps`]);
	assert.equal(proc.calls.length, 0);
});

test("snapshot calls live_walk.py snapshot with the source and the golden folder", async () => {
	const world = await makeWorld({ golden: false });
	const answer = { ok: true, dest: world.layout.golden, manifest: world.layout.goldenManifest, files: 12, bytes: 3456, excluded: [".smart-env"], plugins: ["miyo-kado"] };
	const proc = hostProcess({ py: { snapshot: () => ({ code: 0, stdout: JSON.stringify(answer) }) } });
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: [] }) });
	assert.equal(await run(["snapshot", "--source", "/fake/vault"], h.deps), 0);
	assert.deepEqual(proc.calls[0].args.slice(1), ["snapshot", "--source", "/fake/vault", "--dest", world.layout.golden]);
	assert.match(h.out.join("\n"), /12 files/);
	assert.equal(await run(["snapshot"], h.deps), 0);
	assert.deepEqual(proc.calls[1].args.slice(2), ["--source", path.resolve(world.repoRoot, "..", "temp", "Privat-Test"), "--dest", world.layout.golden]);
});

test("a refused snapshot exits 2", async () => {
	const world = await makeWorld({ golden: false });
	const proc = hostProcess({ py: { snapshot: () => ({ code: 2, stdout: JSON.stringify({ ok: false, error: "destination is not empty" }) }) } });
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: [] }) });
	assert.equal(await run(["snapshot", "--source", "/fake/vault"], h.deps), 2);
	assert.match(h.err.join("\n"), /destination is not empty/);
});

// ---- dry run: the spike traces end to end --------------------------------------

test("dry run: the spike traces through the real grade and scan-secrets give PASS, the costs, no secret hit", async () => {
	const world = await makeWorld();
	await fs.copyFile(path.join(FIXTURES, "checks", "graders", "skill-in-turn-1.md"), path.join(world.layout.walksDir, WALK, "graders", "skill-in-turn-1.md"));
	const python = path.join(REPO, "venv/bin/python");
	const script = path.join(REPO, "scripts/lib/live_walk.py");
	const real = new Set(["grade", "scan-secrets"]);
	const proc = hostProcess({
		py: Object.fromEntries([...real].map((sub) => [sub, (call) => spawnProcess({ command: python, args: [script, ...call.args.slice(1)], env: call.env, timeoutMs: 60_000 })])),
	});
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE(), vaultWrite: false }) });
	assert.equal(await run(["run", WALK], h.deps), 0, h.out.join("\n"));
	const dir = resultDirs(world)[0];
	const report = readResult(world, dir, "report.md");
	const record = JSON.parse(readResult(world, dir, "run.json"));
	assert.equal(report.split("\n")[0], `PASS ${WALK}`);
	assert.deepEqual(record.turns.map((t) => t.cost_usd.toFixed(4)), ["0.1275", "0.2141"]);
	assert.equal(record.session_cost_usd.toFixed(4), "0.3415");
	assert.deepEqual(record.secrets, { clean: true, hits: [], error: null });
	assert.deepEqual(record.graders.map((g) => [g.name, g.passed]), [["skill-in-turn-1", true], ["subagent-canary", true], ["set-valid", true]]);
	assert.ok(report.includes("no secret in results"));
});

// ---- spec 051 T5.2a: an amend walk ---------------------------------------------

const AMEND_DEF = { ...WALK_DEF, name: "test-amend", kind: "amend", period: undefined, set_check: "required" };

test("a review walk checks the set by its period", async () => {
	const world = await makeWorld();
	const proc = hostProcess();
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE() }) });
	assert.equal(await run(["run", WALK], h.deps), 0);
	const set = proc.calls.find((call) => call.args[1] === "validate-set");
	assert.deepEqual(set.args.slice(2), ["--vault", set.args[3], "--period", "2026-W36"]);
});

test("an amend walk has no subagent canary and checks the set from the changed files", async () => {
	const world = await makeWorld({ walkDef: AMEND_DEF });
	const proc = hostProcess({ py: { grade: () => ({ code: 0, stdout: JSON.stringify({ results: [{ name: "g", turn: null, passed: true, detail: "" }], canary: false }) }) } });
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE() }) });
	assert.equal(await run(["run", "test-amend"], h.deps), 0, h.out.join("\n"));
	const dir = resultDirs(world)[0];
	const record = JSON.parse(readResult(world, dir, "run.json"));
	assert.deepEqual(record.graders.map((g) => g.name), ["g", "set-valid"]);
	const set = proc.calls.find((call) => call.args[1] === "validate-set");
	assert.deepEqual(set.args.slice(2), ["--vault", set.args[3], "--kind", "amend", "--changed-files", path.join(world.layout.resultsRoot, dir, "changed-files.txt")]);
});

test("list prints - for a walk without a period", async () => {
	const world = await makeWorld({ walkDef: AMEND_DEF });
	const h = harness(world, { env: fakeEnvironment(world, { turns: [] }) });
	assert.equal(await run(["list"], h.deps), 0);
	assert.deepEqual(h.out, ["test-amend  -  2 steps"]);
});

test("grade gets the changed files, written before it runs", async () => {
	const world = await makeWorld();
	let atGrade = null;
	const proc = hostProcess({
		py: {
			grade: (call) => {
				const at = call.args.indexOf("--changed-files");
				atGrade = at === -1 ? null : { file: call.args[at + 1], text: existsSync(call.args[at + 1]) ? readFileSync(call.args[at + 1], "utf8") : null };
				return DEFAULT_PY.grade(call);
			},
		},
	});
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE() }) });
	assert.equal(await run(["run", WALK], h.deps), 0);
	const dir = resultDirs(world)[0];
	assert.ok(atGrade, "grade had no --changed-files");
	assert.equal(atGrade.file, path.join(world.layout.resultsRoot, dir, "changed-files.txt"));
	assert.deepEqual(atGrade.text?.trim().split("\n").sort(), ["100 Inbox/written-0.md", "100 Inbox/written-1.md"]);
});

test("grade gets the walk's own graders, then each shared group in order", async () => {
	const world = await makeWorld({ walkDef: { ...WALK_DEF, shared_graders: ["group-a", "group-b"] } });
	for (const group of ["group-a", "group-b"]) await fs.mkdir(path.join(world.layout.walksDir, "_graders", group), { recursive: true });
	const proc = hostProcess();
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE() }) });
	assert.equal(await run(["run", WALK], h.deps), 0, h.out.join("\n"));
	const grade = proc.calls.find((call) => call.args[1] === "grade");
	const folders = grade.args.flatMap((arg, i) => (grade.args[i - 1] === "--graders" ? [arg] : []));
	assert.deepEqual(folders, [path.join(world.layout.walksDir, WALK, "graders"), path.join(world.layout.walksDir, "_graders", "group-a"), path.join(world.layout.walksDir, "_graders", "group-b")]);
});

test("run refuses a walk whose shared group folder is missing, before anything starts", async () => {
	const world = await makeWorld({ walkDef: { ...WALK_DEF, shared_graders: ["group-gone"] } });
	const proc = hostProcess();
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE() }) });
	assert.equal(await run(["run", WALK], h.deps), 2);
	assert.match(h.err.join("\n"), /group-gone/);
	assert.ok(!proc.calls.some((call) => call.args[1] === "hash-state"));
});

for (const [setCheck, expected] of [["required", []], ["if-delivered", ["--optional"]]]) {
	test(`an amend walk with set_check ${setCheck} asks validate-set ${expected.length ? "with --optional" : "for a required set"}`, async () => {
		const world = await makeWorld({ walkDef: { ...AMEND_DEF, set_check: setCheck } });
		const proc = hostProcess();
		const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE() }) });
		assert.equal(await run(["run", "test-amend"], h.deps), 0, h.out.join("\n"));
		const set = proc.calls.find((call) => call.args[1] === "validate-set");
		assert.deepEqual(set.args.slice(4), ["--kind", "amend", "--changed-files", set.args[7], ...expected]);
	});
}

test("an amend walk with set_check none never calls validate-set and has no set-valid check", async () => {
	const world = await makeWorld({ walkDef: { ...AMEND_DEF, set_check: "none" } });
	const proc = hostProcess({ py: { grade: () => ({ code: 0, stdout: JSON.stringify({ results: [{ name: "g", turn: null, passed: true, detail: "" }], canary: false }) }) } });
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE() }) });
	assert.equal(await run(["run", "test-amend"], h.deps), 0, h.out.join("\n"));
	assert.ok(!proc.calls.some((call) => call.args[1] === "validate-set"));
	const record = JSON.parse(readResult(world, resultDirs(world)[0], "run.json"));
	assert.deepEqual(record.graders.map((g) => g.name), ["g"]);
});

test("an if-delivered set check that found no set adds no set-valid check", async () => {
	const world = await makeWorld({ walkDef: { ...AMEND_DEF, set_check: "if-delivered" } });
	const proc = hostProcess({
		py: {
			grade: () => ({ code: 0, stdout: JSON.stringify({ results: [{ name: "g", turn: null, passed: true, detail: "" }], canary: false }) }),
			"validate-set": () => ({ code: 0, stdout: JSON.stringify({ ok: true, delivered: false, set_json: null, set_md: null, schemas: [], errors: [] }) }),
		},
	});
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: SPIKE() }) });
	assert.equal(await run(["run", "test-amend"], h.deps), 0, h.out.join("\n"));
	const record = JSON.parse(readResult(world, resultDirs(world)[0], "run.json"));
	assert.deepEqual(record.graders.map((g) => g.name), ["g"]);
});

/** A validate-set answer on exit 0: `fields` over an answer that names no set file. */
const setAnswer = (fields) => ({ code: 0, stdout: JSON.stringify({ set_json: null, set_md: null, schemas: [], ...fields }) });
const DELIVERED_SET = { set_json: "100 Inbox/Atlas Note_instructions.json", set_md: "100 Inbox/Atlas Note_instructions.md" };
const INVALID_SET_ERRORS = ["100 Inbox/Atlas Note_instructions.md: missing", "instructions.schema.json: $.actions: [] should be non-empty"];
/** validate-set's own error when a required amend set is not among the changed files. */
const NO_SET_ERROR = "no changed 100 Inbox/<stem>_instructions.json (want exactly one)";
const VAULT_REFUSAL = "--vault /tmp/tomo-live-walk-x/vault is not a folder";

/** An amend walk with `setCheck` whose validate-set gives `answer`; resolves the exit code, run.json and report.md. */
async function runAmendSetCheck(setCheck, answer) {
	const world = await makeWorld({ walkDef: { ...AMEND_DEF, set_check: setCheck } });
	const h = harness(world, { proc: hostProcess({ py: { "validate-set": () => answer } }), env: fakeEnvironment(world, { turns: SPIKE() }) });
	const code = await run(["run", "test-amend"], h.deps);
	const dir = resultDirs(world)[0];
	return { code, record: JSON.parse(readResult(world, dir, "run.json")), report: readResult(world, dir, "report.md") };
}

/** set-valid with `detail` is the run's one failed check: exit 1, FAIL in run.json and on report.md's first line. */
function assertSetCheckFailed({ code, record, report }, detail) {
	assert.equal(code, 1);
	assert.equal(record.verdict, "FAIL");
	assert.deepEqual(record.graders.filter((check) => check.name === "set-valid"), [{ name: "set-valid", turn: null, passed: false, detail }]);
	assert.deepEqual(record.failures, [`check failed: set-valid (${detail})`]);
	const lines = report.split("\n");
	assert.equal(lines[0], "FAIL test-amend");
	assert.ok(lines.includes(`✗ set-valid — ${detail}`), report);
}

// Only an explicit `delivered: false` on an if-delivered walk skips the set check; any other answer that is not ok, and a refusal, fail it.
for (const [label, setCheck, answer, detail] of [
	["an if-delivered set check that found a delivered but invalid set", "if-delivered", setAnswer({ ok: false, delivered: true, ...DELIVERED_SET, errors: INVALID_SET_ERRORS }), INVALID_SET_ERRORS.join("; ")],
	["a required set check that found no delivered set", "required", setAnswer({ ok: false, delivered: false, errors: [NO_SET_ERROR] }), NO_SET_ERROR],
	["an if-delivered answer that is not ok and does not say delivered: false", "if-delivered", setAnswer({ ok: false, ...DELIVERED_SET, errors: INVALID_SET_ERRORS }), INVALID_SET_ERRORS.join("; ")],
	["a set answer that does not say ok: true", "required", setAnswer({ delivered: true, ...DELIVERED_SET, errors: [] }), "not ok"],
	["a refused validate-set on an if-delivered walk", "if-delivered", { code: 2, stdout: JSON.stringify({ ok: false, error: VAULT_REFUSAL }) }, `live_walk.py validate-set refused: ${VAULT_REFUSAL}`],
]) {
	test(`${label} is a failed set-valid check: FAIL, exit 1`, async () => {
		assertSetCheckFailed(await runAmendSetCheck(setCheck, answer), detail);
	});
}

test("an if-delivered set check that found a delivered valid set is a passing set-valid check: PASS, exit 0", async () => {
	const { code, record } = await runAmendSetCheck("if-delivered", setAnswer({ ok: true, delivered: true, ...DELIVERED_SET, errors: [] }));
	assert.equal(code, 0);
	assert.equal(record.verdict, "PASS");
	assert.deepEqual(record.graders.map((check) => check.name), ["skill-in-turn-1", "set-valid"]);
	assert.deepEqual(record.graders.at(-1), { name: "set-valid", turn: null, passed: true, detail: null });
});

test("a seeded note rewritten with the same size and mtime is still a changed file (content hash)", async () => {
	const note = "Atlas/Seeded.md";
	const world = await makeWorld({ walkDef: { ...AMEND_DEF, set_check: "none", seed: [{ kind: "note", path: note, fixture: "seeded.md" }] } });
	await fs.mkdir(path.join(world.layout.walksDir, "_seed"), { recursive: true });
	await fs.writeFile(path.join(world.layout.walksDir, "_seed", "seeded.md"), "# Seeded\nabc\n");
	const sneak = async (vault) => {
		const file = path.join(vault, note);
		await fs.writeFile(file, "# Seeded\nxyz\n");
		await fs.utimes(file, SEED_MTIME_S, SEED_MTIME_S);
	};
	const h = harness(world, { env: fakeEnvironment(world, { turns: SPIKE(), vaultWrite: false, seedFiles: { [note]: "# Seeded\nabc\n" }, onTurn: sneak }) });
	assert.equal(await run(["run", "test-amend"], h.deps), 0, h.out.join("\n"));
	assert.deepEqual(readResult(world, resultDirs(world)[0], "changed-files.txt").trim().split("\n"), [note]);
});

test("a seeded note left alone is not a changed file", async () => {
	const note = "Atlas/Seeded.md";
	const world = await makeWorld({ walkDef: { ...AMEND_DEF, set_check: "none", seed: [{ kind: "note", path: note, fixture: "seeded.md" }] } });
	await fs.mkdir(path.join(world.layout.walksDir, "_seed"), { recursive: true });
	await fs.writeFile(path.join(world.layout.walksDir, "_seed", "seeded.md"), "# Seeded\n");
	const h = harness(world, { env: fakeEnvironment(world, { turns: SPIKE(), vaultWrite: false, seedFiles: { [note]: "# Seeded\n" } }) });
	assert.equal(await run(["run", "test-amend"], h.deps), 0, h.out.join("\n"));
	assert.equal(readResult(world, resultDirs(world)[0], "changed-files.txt"), "");
});

// ---- a walk that runs /inbox (spec 052 T5.2a) ----------------------------------

test("an inbox walk: the edits after the delivery reach the run's own vault copy, and its background agents are no abort", async () => {
	const note = "Atlas/202 Notes/Walk/a.md";
	const world = await makeWorld({ walkDef: {
		name: WALK, kind: "inbox", setup: "inbox", set_check: "required", seed: [{ kind: "note", path: note, fixture: "a.md" }],
		steps: [{ send: "/inbox" }, { expect_in_reply: "Pass 2 complete" }, { vault: { edit_seed: { path: note, find: "a", with: "b" } } }],
		end: "Pass 2 complete", limits: WALK_DEF.limits,
	} });
	await fs.mkdir(path.join(world.layout.walksDir, "_seed"));
	await fs.writeFile(path.join(world.layout.walksDir, "_seed", "a.md"), "a\n");
	await fs.mkdir(path.join(world.layout.walksDir, "_setup", "inbox"), { recursive: true });
	const result = (text, cost) => ({ type: "result", result: text, total_cost_usd: 0.75, model_usage_since_last_result: { m: { costUSD: cost } }, subagent_stats: { started_in_background: 1 } });
	const events = [
		{ type: "system", subtype: "task_started", task_type: "local_agent", task_id: "a" }, result("Waiting.", 0.5),
		{ type: "system", subtype: "task_notification", task_id: "a" }, result("Pass 2 complete", 0.25),
	];
	const turn = { events, timedOut: false, stdout: events.map((e) => JSON.stringify(e)).join("\n"), code: 0 };
	const proc = hostProcess({ py: { "user-edit": () => ({ code: 0, stdout: JSON.stringify({ ok: true, path: note }) }) } });
	const h = harness(world, { proc, env: fakeEnvironment(world, { turns: [turn], seedFiles: { [note]: "a\n" } }) });
	assert.equal(await run(["run", WALK], h.deps), 0, h.out.join("\n"));
	const edit = proc.calls.find((call) => call.args[1] === "user-edit").args;
	const vault = edit[edit.indexOf("--vault") + 1];
	assert.match(vault, /\/run-[^/]+\/vault$/);
	assert.ok(vault.startsWith(world.top));
	// The live line counts every result of the turn, as the record does.
	assert.ok(h.out.some((line) => line.startsWith("turn 1  /inbox") && line.endsWith("$0.7500")), h.out.join("\n"));
});
