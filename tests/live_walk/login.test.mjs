// version: 0.1.1
// login.test.mjs — pins how a walk gets its Claude login (spec 049 T3.3,
// F3-AC1/AC3/AC4): a present op:// reference is unlocked once through a fake
// `op`, the token lives only in the returned env map, a failed or cancelled
// unlock is a harness abort with a reason, a missing reference selects the
// fallback with max_turns × turn_timeout_s, and the token never shows in a
// logged line, an error or a serialised result. No real `op` runs here.
import assert from "node:assert/strict";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import * as fs from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { after, describe, it } from "node:test";
import { inspect } from "node:util";

import { testDeps } from "../../scripts/live-walk/lib/deps.mjs";
import {
	DEFAULT_REF_RELATIVE,
	installLoginArgs,
	LoginAbort,
	OP_TIMEOUT_MS,
	opEnv,
	removeCredentials,
	unlockLogin,
} from "../../scripts/live-walk/lib/login.mjs";
import { fakeProcess } from "./fakes.mjs";

// Synthetic and deliberately not sk- shaped (the secret hook), never a real credential.
const TOKEN = "synthetic-oauth-value-SYNTHETICtokenVALUEforTESTSonly0123456789";
const REF = "op://Synthetic Vault/live-walk-token/credential";
const LIMITS = { max_turns: 8, max_cost_usd: 6.0, turn_timeout_s: 1500 };

const made = [];
after(() => {
	for (const dir of made) rmSync(dir, { recursive: true, force: true });
});

function tempDir() {
	const dir = mkdtempSync(path.join(tmpdir(), "t33-login-"));
	made.push(dir);
	return dir;
}

function refFile(content) {
	const file = path.join(tempDir(), "claude-token.ref");
	writeFileSync(file, content);
	return file;
}

/** Deps with a fake op and a log collector; the real fs reads only temp files. */
function harness(answers, env = { PATH: "/usr/bin", HOME: "/fake/home" }) {
	const proc = fakeProcess(answers);
	const logged = [];
	const deps = testDeps({
		env,
		runProcess: proc.run,
		fs,
		stdout: (line) => logged.push(line),
		stderr: (line) => logged.push(line),
	});
	return { deps, proc, logged };
}

async function abortOf(promise) {
	try {
		await promise;
	} catch (error) {
		assert.ok(error instanceof LoginAbort, `expected LoginAbort, got ${error}`);
		return error;
	}
	assert.fail("expected a LoginAbort");
}

describe("unlockLogin: token mode", () => {
	it("runs op read <ref> once and returns the token only in the env map", async () => {
		const { deps, proc } = harness([{ code: 0, stdout: `${TOKEN}\n` }]);
		const login = await unlockLogin({ limits: LIMITS, deps, refPath: refFile(`${REF}\n`) });
		assert.equal(proc.calls.length, 1);
		assert.equal(proc.calls[0].command, "op");
		assert.deepEqual(proc.calls[0].args, ["read", REF]);
		assert.equal(proc.calls[0].timeoutMs, OP_TIMEOUT_MS);
		assert.equal(login.mode, "token");
		assert.deepEqual(Object.keys(login.env), ["CLAUDE_CODE_OAUTH_TOKEN"]);
		assert.equal(login.env.CLAUDE_CODE_OAUTH_TOKEN, TOKEN);
		for (const [key, value] of Object.entries(login)) {
			if (key === "env") continue;
			assert.ok(!String(value).includes(TOKEN), `token leaked into field ${key}`);
		}
	});

	it("strips a trailing CRLF from op's answer", async () => {
		const { deps } = harness([{ code: 0, stdout: `${TOKEN}\r\n` }]);
		const login = await unlockLogin({ limits: LIMITS, deps, refPath: refFile(REF) });
		assert.equal(login.env.CLAUDE_CODE_OAUTH_TOKEN, TOKEN);
	});

	it("accepts a reference in double quotes and surrounding blank lines", async () => {
		const { deps, proc } = harness([{ code: 0, stdout: TOKEN }]);
		await unlockLogin({ limits: LIMITS, deps, refPath: refFile(`\n"${REF}"\n\n`) });
		assert.deepEqual(proc.calls[0].args, ["read", REF]);
	});

	it("reads the default reference under HOME when no path is given", async () => {
		const home = tempDir();
		const dir = path.join(home, path.dirname(DEFAULT_REF_RELATIVE));
		await fs.mkdir(dir, { recursive: true });
		writeFileSync(path.join(home, DEFAULT_REF_RELATIVE), REF);
		const { deps, proc } = harness([{ code: 0, stdout: TOKEN }], { PATH: "/usr/bin", HOME: home });
		const login = await unlockLogin({ limits: LIMITS, deps });
		assert.equal(login.mode, "token");
		assert.deepEqual(proc.calls[0].args, ["read", REF]);
	});

	for (const env of [{ PATH: "/usr/bin" }, { PATH: "/usr/bin", HOME: "" }, { PATH: "/usr/bin", HOME: "relative/home" }]) {
		it(`aborts with home_unset, never falls back, when HOME is ${JSON.stringify(env.HOME)} and no path is given`, async () => {
			const { deps, proc } = harness([], env);
			const error = await abortOf(unlockLogin({ limits: LIMITS, deps }));
			assert.equal(error.kind, "harness");
			assert.equal(error.reason, "home_unset");
			assert.equal(proc.calls.length, 0);
		});
	}

	it("gives op an allowlisted env, never the token variable or unrelated secrets", () => {
		const env = opEnv({
			PATH: "/bin",
			HOME: "/h",
			USER: "u",
			LANG: "C",
			LC_ALL: "C",
			OP_ACCOUNT: "acct",
			ANTHROPIC_API_KEY: "secret",
			CLAUDE_CODE_OAUTH_TOKEN: "x",
			GITHUB_TOKEN: "g",
		});
		assert.deepEqual(Object.keys(env).sort(), ["HOME", "LANG", "LC_ALL", "OP_ACCOUNT", "PATH", "USER"]);
	});
});

describe("unlockLogin: harness aborts", () => {
	const cases = [
		["a non-zero exit", { code: 1, stderr: "[ERROR] something went wrong" }, "op_failed"],
		["a cancelled prompt", { code: 1, stderr: "[ERROR] authorization prompt dismissed, please try again" }, "op_cancelled"],
		["a denied unlock", { code: 1, stderr: "[ERROR] operation was cancelled by the user" }, "op_cancelled"],
		["a missing item", { code: 1, stderr: '[ERROR] "live-walk-token" isn\'t an item in the "Synthetic Vault" vault' }, "op_item_not_found"],
		["no sign-in", { code: 1, stderr: "[ERROR] You are not currently signed in." }, "op_not_signed_in"],
		["a timeout", { timedOut: true }, "op_timeout"],
		["a kill by signal", { signal: "SIGINT" }, "op_cancelled"],
		["op not installed", { spawnError: "ENOENT" }, "op_missing"],
		["an empty answer", { code: 0, stdout: "\n" }, "empty_token"],
		["a whitespace answer", { code: 0, stdout: "   \n" }, "empty_token"],
		["a multi-line answer", { code: 0, stdout: `${TOKEN}\nsecond\n` }, "malformed_token"],
	];
	for (const [label, answer, reason] of cases) {
		it(`${label} aborts with reason ${reason}`, async () => {
			const { deps } = harness([answer]);
			const error = await abortOf(unlockLogin({ limits: LIMITS, deps, refPath: refFile(REF) }));
			assert.equal(error.kind, "harness");
			assert.equal(error.reason, reason);
			assert.ok(error.message.length > 0);
		});
	}

	const malformed = [
		["an empty file", ""],
		["two references", `${REF}\n${REF}\n`],
		["a non-op scheme", "https://example.invalid/token\n"],
		["a placeholder", "op://<vault>/<item>/credential\n"],
		["a bare op:// with nothing after it", "op://\n"],
	];
	for (const [label, content] of malformed) {
		it(`${label} in the reference file aborts before op runs and names the file`, async () => {
			const { deps, proc } = harness([]);
			const file = refFile(content);
			const error = await abortOf(unlockLogin({ limits: LIMITS, deps, refPath: file }));
			assert.equal(error.kind, "harness");
			assert.equal(error.reason, "ref_malformed");
			assert.ok(error.message.includes(file));
			assert.equal(proc.calls.length, 0);
			// The scheme itself may be named; anything beyond it may not.
			if (content.trim().length > "op://".length) assert.ok(!error.message.includes(content.trim()), "file content leaked into the message");
		});
	}

	it("an unreadable reference (not missing) aborts rather than falling back", async () => {
		const { deps, proc } = harness([]);
		const dir = tempDir(); // a directory: readFile answers EISDIR
		const error = await abortOf(unlockLogin({ limits: LIMITS, deps, refPath: dir }));
		assert.equal(error.reason, "ref_unreadable");
		assert.ok(error.message.includes(dir));
		assert.equal(proc.calls.length, 0);
	});
});

describe("unlockLogin: fallback mode", () => {
	it("a missing reference selects fallback with max_turns × turn_timeout_s and runs no op", async () => {
		const { deps, proc, logged } = harness([]);
		const missing = path.join(tempDir(), "claude-token.ref");
		const login = await unlockLogin({ limits: LIMITS, deps, refPath: missing });
		assert.deepEqual({ ...login }, { mode: "fallback", maxDurationS: 8 * 1500 });
		assert.equal(proc.calls.length, 0);
		assert.ok(logged.some((line) => line.includes("fallback") && line.includes(missing)));
	});

	it("installLoginArgs hands the duration to install", () => {
		assert.deepEqual(installLoginArgs({ mode: "fallback", maxDurationS: 12000 }), ["--login", "fallback", "--max-duration-s", "12000"]);
		assert.deepEqual(installLoginArgs({ mode: "token", env: { CLAUDE_CODE_OAUTH_TOKEN: TOKEN } }), ["--login", "token"]);
	});

	it("installLoginArgs refuses an unknown mode", () => {
		assert.throws(() => installLoginArgs({ mode: "other" }), /login mode/);
	});

	for (const limits of [{}, { max_turns: 0, turn_timeout_s: 10 }, { max_turns: 2, turn_timeout_s: -1 }, { max_turns: 1.5, turn_timeout_s: 10 }]) {
		it(`refuses limits ${JSON.stringify(limits)} before deciding the fallback`, async () => {
			const { deps } = harness([]);
			const missing = path.join(tempDir(), "claude-token.ref");
			const error = await abortOf(unlockLogin({ limits, deps, refPath: missing }));
			assert.equal(error.reason, "bad_limits");
		});
	}
});

describe("the token never leaves the env map", () => {
	it("is absent from every logged line, error, op argument and serialised result", async () => {
		const seen = [];
		// Success path.
		{
			const { deps, proc, logged } = harness([{ code: 0, stdout: `${TOKEN}\n` }]);
			const login = await unlockLogin({ limits: LIMITS, deps, refPath: refFile(REF) });
			seen.push(...logged, JSON.stringify(login), inspect(login, { depth: 5 }), String(login));
			for (const call of proc.calls) seen.push(JSON.stringify(call.args), JSON.stringify(call.env));
			const { env, ...rest } = login;
			seen.push(JSON.stringify(rest));
			assert.equal(env.CLAUDE_CODE_OAUTH_TOKEN, TOKEN);
		}
		// Failure paths where op printed the token on stdout or stderr anyway.
		for (const answer of [
			{ code: 1, stdout: TOKEN, stderr: `[ERROR] bad ${TOKEN}` },
			{ code: 0, stdout: `${TOKEN}\n${TOKEN}\n` },
			{ timedOut: true, stdout: TOKEN },
			// A classified branch: a later interpolation into its message must be caught too.
			{ code: 1, stdout: TOKEN, stderr: `[ERROR] item ${TOKEN} not found` },
		]) {
			const { deps, logged } = harness([answer]);
			const error = await abortOf(unlockLogin({ limits: LIMITS, deps, refPath: refFile(REF) }));
			seen.push(...logged, error.message, error.stack, JSON.stringify(error), inspect(error));
		}
		assert.ok(seen.length > 0);
		for (const text of seen) assert.ok(!String(text).includes(TOKEN), `token leaked: ${String(text).slice(0, 80)}`);
		// A fragment is a leak too.
		for (const text of seen) assert.ok(!String(text).includes(TOKEN.slice(14, 40)), "token fragment leaked");
	});
});

describe("removeCredentials", () => {
	it("removes home/.claude/.credentials.json and leaves the rest", async () => {
		const home = tempDir();
		await fs.mkdir(path.join(home, ".claude"), { recursive: true });
		writeFileSync(path.join(home, ".claude", ".credentials.json"), "{}");
		writeFileSync(path.join(home, ".claude", "keep.txt"), "x");
		const deps = testDeps({ fs });
		const removed = await removeCredentials(home, { deps });
		assert.equal(removed, path.join(home, ".claude", ".credentials.json"));
		await assert.rejects(fs.access(removed));
		await fs.access(path.join(home, ".claude", "keep.txt"));
	});

	it("is quiet when there is nothing to remove", async () => {
		const home = tempDir();
		await removeCredentials(home, { deps: testDeps({ fs }) });
		await removeCredentials(path.join(home, "missing"), { deps: testDeps({ fs }) });
	});

	it("refuses a relative or empty home", async () => {
		const deps = testDeps({ fs });
		await assert.rejects(removeCredentials("", { deps }), /absolute/);
		await assert.rejects(removeCredentials("rel/home", { deps }), /absolute/);
	});
});
