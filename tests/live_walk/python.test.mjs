// version: 0.2.0
// python.test.mjs — pins the one boundary between the Node runner and
// live_walk.py (spec 049 T3.1): which interpreter and script run, that exactly
// one JSON object is read from stdout with stderr kept apart, that exit 2 is a
// typed refusal and anything else unusable a harness error, the per-subcommand
// timeouts, and that the real deps refuse inside a test run or CI (F8-AC2).
// Every helper call here goes to a fake process; the only real Python run is
// the tmp_base cross-check, which needs Python's own answer to compare.
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, realpathSync, rmSync, symlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { after, describe, it } from "node:test";
import { fileURLToPath } from "node:url";

import { realTmpBase } from "../../scripts/docs-shots/lib/session.mjs";
import { realDeps, spawnProcess, testDeps, TEST_RUN_MARKERS } from "../../scripts/live-walk/lib/deps.mjs";
import { callHelper, HarnessError, HELPER_TIMEOUTS_MS, HelperRefusal } from "../../scripts/live-walk/lib/python.mjs";
import { fakeProcess } from "./fakes.mjs";

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const made = [];
after(() => {
	for (const dir of made) rmSync(dir, { recursive: true, force: true });
});

const depsWith = (runProcess, env = {}) => testDeps({ runProcess, env, repoRoot: "/fake/repo" });

describe("callHelper: the process it starts", () => {
	it("runs scripts/lib/live_walk.py with the repo's venv python, subcommand first", async () => {
		const proc = fakeProcess([{ code: 0, stdout: '{"ok": true}' }]);
		await callHelper("hash-state", ["--paths", "/a"], { deps: depsWith(proc.run) });
		const [call] = proc.calls;
		assert.equal(call.command, "/fake/repo/venv/bin/python");
		assert.deepEqual(call.args, ["/fake/repo/scripts/lib/live_walk.py", "hash-state", "--paths", "/a"]);
	});

	it("uses LIVE_WALK_PYTHON instead when it is set", async () => {
		const proc = fakeProcess([{ code: 0, stdout: "{}" }]);
		await callHelper("grade", [], { deps: depsWith(proc.run, { LIVE_WALK_PYTHON: "/opt/py/bin/python3" }) });
		assert.equal(proc.calls[0].command, "/opt/py/bin/python3");
	});

	it("passes the deps env plus the call's env to the child", async () => {
		const proc = fakeProcess([{ code: 0, stdout: '{"clean": true, "hits": []}' }]);
		await callHelper("scan-secrets", ["--token-env", "RUN_TOKEN"], {
			deps: depsWith(proc.run, { PATH: "/bin" }),
			env: { RUN_TOKEN: "fake-token-value" },
		});
		assert.deepEqual(proc.calls[0].env, { PATH: "/bin", RUN_TOKEN: "fake-token-value" });
	});

	// A child that echoes the env value it was handed into stderr and into
	// whatever the failure carries, so a leak would show in the error.
	const SECRET = "fake-token-value-0123";
	const echoing = (answer) => async ({ env }) => ({
		code: null, signal: null, stdout: "", timedOut: false, spawnError: null,
		...answer(env.RUN_TOKEN),
		stderr: `child saw ${env.RUN_TOKEN} in its env`,
	});
	for (const [label, kind, answer] of [
		["a spawn failure", HarnessError, (v) => ({ spawnError: `ENOENT ${v}` })],
		["a timeout", HarnessError, () => ({ timedOut: true, signal: "SIGTERM" })],
		["an exit 2 refusal", HelperRefusal, (v) => ({ code: 2, stdout: JSON.stringify({ ok: false, error: `bad token ${v}` }) })],
		["the stderr field of an unexpected exit", HarnessError, () => ({ code: 1 })],
	]) {
		it(`redacts the call's env value from ${label}`, async () => {
			const deps = depsWith(echoing(answer));
			const error = await callHelper("scan-secrets", [], { deps, env: { RUN_TOKEN: SECRET } }).catch((e) => e);
			assert.ok(error instanceof kind);
			const seen = JSON.stringify({ message: error.message, stack: error.stack, ...error });
			assert.ok(!seen.includes(SECRET), seen);
			assert.ok(seen.includes("[redacted:RUN_TOKEN]"), seen);
		});
	}
});

describe("callHelper: the output contract", () => {
	it("returns the one JSON object of an exit 0, including an ok:false verdict", async () => {
		const proc = fakeProcess([{ code: 0, stdout: '{"ok": false, "ready": false}\n', stderr: "a warning" }]);
		const result = await callHelper("probe", [], { deps: depsWith(proc.run) });
		assert.deepEqual(result, { ok: false, ready: false });
	});

	it("keeps stderr out of the parse: a stderr line does not break an exit 0", async () => {
		const proc = fakeProcess([{ code: 0, stdout: '{"ok": true}', stderr: "Traceback (most recent call last):\n  not JSON" }]);
		assert.deepEqual(await callHelper("grade", [], { deps: depsWith(proc.run) }), { ok: true });
	});

	it("turns exit 2 into a HelperRefusal carrying the reason", async () => {
		const proc = fakeProcess([{ code: 2, stdout: '{"ok": false, "error": "path is outside the run root"}' }]);
		const error = await callHelper("install", [], { deps: depsWith(proc.run) }).catch((e) => e);
		assert.ok(error instanceof HelperRefusal);
		assert.equal(error.reason, "path is outside the run root");
		assert.equal(error.subcommand, "install");
	});

	for (const [label, stdout] of [
		["text", "Traceback: oops"],
		["empty output", ""],
		["two objects", '{"ok": true}\n{"ok": true}'],
		["an array", "[1, 2]"],
		["null", "null"],
		["a string", '"ok"'],
	]) {
		it(`turns a non-object stdout (${label}) at exit 0 into a HarnessError`, async () => {
			const proc = fakeProcess([{ code: 0, stdout }]);
			await assert.rejects(callHelper("grade", [], { deps: depsWith(proc.run) }), HarnessError);
		});
	}

	it("turns a non-JSON stdout at exit 2 into a HarnessError, not a refusal", async () => {
		const proc = fakeProcess([{ code: 2, stdout: "usage: ..." }]);
		await assert.rejects(callHelper("grade", [], { deps: depsWith(proc.run) }), HarnessError);
	});

	it("turns an exit 2 object without an error string into a HarnessError", async () => {
		const proc = fakeProcess([{ code: 2, stdout: '{"ok": false}' }]);
		await assert.rejects(callHelper("grade", [], { deps: depsWith(proc.run) }), HarnessError);
	});

	for (const [label, answer] of [
		["exit 1", { code: 1, stdout: '{"ok": true}' }],
		["a signal", { code: null, signal: "SIGKILL", stdout: "" }],
		["a timeout", { code: null, signal: "SIGTERM", timedOut: true, stdout: "" }],
		["a spawn failure", { code: null, spawnError: "ENOENT", stdout: "" }],
	]) {
		it(`turns ${label} into a HarnessError that keeps stderr apart`, async () => {
			const proc = fakeProcess([{ stderr: "the child's stderr", ...answer }]);
			const error = await callHelper("grade", [], { deps: depsWith(proc.run) }).catch((e) => e);
			assert.ok(error instanceof HarnessError);
			assert.equal(error.subcommand, "grade");
			assert.equal(error.stderr, "the child's stderr");
			assert.ok(!error.message.includes("the child's stderr"));
		});
	}

	it("names the timeout in the error", async () => {
		const proc = fakeProcess([{ code: null, signal: "SIGTERM", timedOut: true, stdout: "" }]);
		await assert.rejects(callHelper("probe", [], { deps: depsWith(proc.run) }), /timed out after 180 s/);
	});
});

describe("callHelper: timeouts", () => {
	it("has a timeout for exactly the subcommands live_walk.py --help lists", async () => {
		const result = await spawnProcess({
			command: path.join(REPO, "venv/bin/python"),
			args: [path.join(REPO, "scripts/lib/live_walk.py"), "--help"],
			env: { PATH: process.env.PATH ?? "/usr/bin:/bin" },
			timeoutMs: 30_000,
		});
		assert.equal(result.code, 0, result.stderr);
		const block = result.stdout.split("\n  <subcommand>\n")[1]?.split("\n\n")[0] ?? "";
		const listed = [...block.matchAll(/^ {4}([a-z][a-z-]*)\s/gm)].map((m) => m[1]).sort();
		assert.ok(listed.length > 0, "no subcommand list found in --help");
		assert.deepEqual(Object.keys(HELPER_TIMEOUTS_MS).sort(), listed);
	});

	it("has a timeout for every subcommand of live_walk.py", () => {
		assert.deepEqual(Object.keys(HELPER_TIMEOUTS_MS).sort(), [
			"grade", "hash-state", "install", "prepare-vault", "probe", "scan-secrets", "snapshot", "user-edit", "validate-set", "vault-action",
		]);
		for (const ms of Object.values(HELPER_TIMEOUTS_MS)) assert.ok(Number.isInteger(ms) && ms > 0);
	});

	it("gives probe about 180 s, above its documented worst case of about 135 s", async () => {
		assert.ok(HELPER_TIMEOUTS_MS.probe >= 150_000 && HELPER_TIMEOUTS_MS.probe <= 210_000);
		const proc = fakeProcess([{ code: 0, stdout: "{}" }]);
		await callHelper("probe", [], { deps: depsWith(proc.run) });
		assert.equal(proc.calls[0].timeoutMs, HELPER_TIMEOUTS_MS.probe);
	});

	it("gives install more than the installer's own 300 s", () => {
		assert.ok(HELPER_TIMEOUTS_MS.install > 300_000);
	});

	it("passes every call a timeout, and a caller's timeoutMs wins", async () => {
		const proc = fakeProcess([{ code: 0, stdout: "{}" }, { code: 0, stdout: "{}" }]);
		await callHelper("grade", [], { deps: depsWith(proc.run) });
		await callHelper("grade", [], { deps: depsWith(proc.run), timeoutMs: 1234 });
		assert.equal(proc.calls[0].timeoutMs, HELPER_TIMEOUTS_MS.grade);
		assert.equal(proc.calls[1].timeoutMs, 1234);
	});

	it("refuses a subcommand it has no timeout for", async () => {
		const proc = fakeProcess([]);
		await assert.rejects(callHelper("rm-rf", [], { deps: depsWith(proc.run) }), /unknown live_walk\.py subcommand/);
		assert.equal(proc.calls.length, 0);
	});
});

describe("spawnProcess: the real spawner", () => {
	const node = process.execPath;

	it("collects stdout and stderr apart with the exit code", async () => {
		const result = await spawnProcess({
			command: node,
			args: ["-e", "process.stdout.write('out'); process.stderr.write('err'); process.exitCode = 3"],
			env: {},
			timeoutMs: 10_000,
		});
		assert.deepEqual({ code: result.code, stdout: result.stdout, stderr: result.stderr, timedOut: result.timedOut }, {
			code: 3, stdout: "out", stderr: "err", timedOut: false,
		});
	});

	it("kills a child that outlives its timeout and says so", async () => {
		const started = Date.now();
		const result = await spawnProcess({ command: node, args: ["-e", "setTimeout(() => {}, 60000)"], env: {}, timeoutMs: 200 });
		assert.equal(result.timedOut, true);
		assert.equal(result.code, null);
		assert.ok(Date.now() - started < 10_000);
	});

	it("escalates to SIGKILL when the child ignores SIGTERM past the grace", { timeout: 15_000 }, async () => {
		// The child ignores SIGTERM and exits on its own after 20 s: without the SIGKILL it would end with code 0, not the signal.
		const started = Date.now();
		const result = await spawnProcess({
			command: node,
			args: ["-e", "process.on('SIGTERM', () => {}); process.stdout.write('ready'); setTimeout(() => process.exit(0), 20000)"],
			env: {},
			timeoutMs: 500,
			killGraceMs: 100,
		});
		assert.equal(result.timedOut, true);
		assert.equal(result.signal, "SIGKILL");
		assert.ok(Date.now() - started < 10_000);
	});

	for (const [label, timeoutMs] of [["missing", undefined], ["zero", 0], ["negative", -5], ["not finite", Number.POSITIVE_INFINITY], ["NaN", Number.NaN]]) {
		it(`throws a TypeError before starting anything when timeoutMs is ${label}`, () => {
			assert.throws(() => spawnProcess({ command: "/nonexistent/live-walk-python", args: [], env: {}, timeoutMs }), TypeError);
		});
	}

	it("throws a TypeError for a zero killGraceMs", () => {
		assert.throws(() => spawnProcess({ command: "/nonexistent/live-walk-python", env: {}, timeoutMs: 1000, killGraceMs: 0 }), TypeError);
	});

	it("reports a command that cannot start instead of throwing", async () => {
		const result = await spawnProcess({ command: "/nonexistent/live-walk-python", args: [], env: {}, timeoutMs: 10_000 });
		assert.equal(result.code, null);
		assert.equal(result.spawnError, "ENOENT");
	});

	it("gives the child only the env it is handed", async () => {
		const result = await spawnProcess({
			command: node,
			args: ["-e", "process.stdout.write(JSON.stringify(Object.keys(process.env).filter((k) => k.startsWith('LW_'))))"],
			env: { LW_ONLY: "1" },
			timeoutMs: 10_000,
		});
		assert.deepEqual(JSON.parse(result.stdout), ["LW_ONLY"]);
	});
});

describe("realDeps: no real run from a test or CI (F8-AC2)", () => {
	it("names exactly the three markers", () => {
		assert.deepEqual([...TEST_RUN_MARKERS].sort(), ["CI", "NODE_TEST_CONTEXT", "PYTEST_CURRENT_TEST"]);
	});

	for (const marker of ["PYTEST_CURRENT_TEST", "NODE_TEST_CONTEXT", "CI"]) {
		it(`throws when ${marker} is set`, () => {
			assert.throws(() => realDeps({ PATH: "/bin", [marker]: "1" }), new RegExp(`refused.*${marker}`, "s"));
		});
	}

	// Relies on `node --test` setting NODE_TEST_CONTEXT in the process that runs this file.
	it("throws with the ambient env of this node --test run", () => {
		assert.throws(() => realDeps(), /refused/);
	});

	it("builds the real deps when no marker is set, starting nothing", () => {
		const deps = realDeps({ PATH: "/bin", CI: "" });
		assert.equal(deps.runProcess, spawnProcess);
		assert.equal(deps.repoRoot, REPO);
		assert.deepEqual(deps.env, { PATH: "/bin", CI: "" });
		assert.equal(typeof deps.withObsidian, "function");
	});

	it("testDeps never reaches a real process unless one is handed in", async () => {
		const deps = testDeps();
		assert.notEqual(deps.runProcess, spawnProcess);
		await assert.rejects(async () => deps.runProcess({ command: "x", args: [] }), /not faked/);
	});
});

describe("tmp_base cross-check: Python and Node pick the same temp root", () => {
	const PYTHON = path.join(REPO, "venv/bin/python");
	const SNIPPET = "import sys; sys.path.insert(0, sys.argv[1]); import live_walk_common as c; print(c.tmp_base())";
	const VARS = ["TMPDIR", "TMP", "TEMP"];

	const base = realpathSync(mkdtempSync(path.join(tmpdir(), "lw-tmpbase-")));
	made.push(base);
	const realDir = path.join(base, "real");
	mkdirSync(realDir);
	const link = path.join(base, "link");
	symlinkSync(realDir, link);

	/** Node's realTmpBase() under `vars`, with the process env restored afterwards. */
	function nodeAnswer(vars) {
		const saved = Object.fromEntries(VARS.map((name) => [name, process.env[name]]));
		try {
			for (const name of VARS) {
				if (vars[name] === undefined) delete process.env[name];
				else process.env[name] = vars[name];
			}
			return realTmpBase();
		} finally {
			for (const name of VARS) {
				if (saved[name] === undefined) delete process.env[name];
				else process.env[name] = saved[name];
			}
		}
	}

	async function pythonAnswer(vars) {
		const env = { PATH: process.env.PATH ?? "/usr/bin:/bin" };
		for (const name of VARS) if (vars[name] !== undefined) env[name] = vars[name];
		const result = await spawnProcess({ command: PYTHON, args: ["-c", SNIPPET, path.join(REPO, "scripts/lib")], env, timeoutMs: 30_000 });
		assert.equal(result.code, 0, result.stderr);
		return result.stdout.trim();
	}

	for (const [label, vars, expected] of [
		["TMPDIR set", { TMPDIR: realDir }, realDir],
		["TMPDIR through a symbolic link, trailing slash", { TMPDIR: `${link}/` }, realDir],
		["TMPDIR empty, TMP through a link", { TMPDIR: "", TMP: link, TEMP: base }, realDir],
		["only TEMP, through a link", { TEMP: link }, realDir],
	]) {
		it(`agrees with ${label}`, async () => {
			const fromNode = nodeAnswer(vars);
			assert.equal(fromNode, expected);
			assert.equal(await pythonAnswer(vars), fromNode);
		});
	}
});
