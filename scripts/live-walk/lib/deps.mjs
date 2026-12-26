// version: 0.3.3
// deps.mjs — the one place that hands the live-walk runner its real world
// (processes, Obsidian, files, clock, env) and the one place that refuses to
// do so inside a test run or CI (spec 049, F8-AC2). Every other module takes a
// `deps` object, so tests pass `testDeps(...)` with fakes and a real docker,
// op, Python or Obsidian can only start through `realDeps()`.
import { spawn, spawnSync } from "node:child_process";
import { existsSync, rmSync } from "node:fs";
import * as fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { createEmergencyCleanup } from "../../docs-shots/lib/emergency.mjs";
import { freePort, withObsidian } from "../../docs-shots/lib/launch.mjs";

export const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");

/** Set by pytest, by `node --test` in its test processes, and by CI services. */
export const TEST_RUN_MARKERS = Object.freeze(["PYTEST_CURRENT_TEST", "NODE_TEST_CONTEXT", "CI"]);

/** After SIGTERM on a timeout, the child gets this long before SIGKILL. */
const KILL_GRACE_MS = 5_000;

const isPositiveMs = (value) => typeof value === "number" && Number.isFinite(value) && value > 0;

/**
 * Runs one process without a shell and resolves `{code, signal, stdout,
 * stderr, timedOut, spawnError}`; it never rejects. The child sees `env` only.
 * After `timeoutMs` it is sent SIGTERM, SIGKILL after `killGraceMs`, and
 * `timedOut` is true. `spawnError` is the error code when the command could
 * not start. A missing, non-finite or non-positive `timeoutMs` or
 * `killGraceMs` is a caller bug: it throws a TypeError synchronously, before
 * anything starts.
 */
export function spawnProcess({ command, args = [], env = {}, timeoutMs, cwd, killGraceMs = KILL_GRACE_MS }) {
	if (!isPositiveMs(timeoutMs)) throw new TypeError(`spawnProcess: timeoutMs must be a positive finite number of ms (got ${timeoutMs})`);
	if (!isPositiveMs(killGraceMs)) throw new TypeError(`spawnProcess: killGraceMs must be a positive finite number of ms (got ${killGraceMs})`);
	return new Promise((resolve) => {
		const out = [];
		const err = [];
		let timedOut = false;
		let spawnError = null;
		let killTimer = null;
		let settled = false;
		const child = spawn(command, args, { env, cwd, stdio: ["ignore", "pipe", "pipe"] });
		const timer = setTimeout(() => {
			timedOut = true;
			child.kill("SIGTERM");
			killTimer = setTimeout(() => child.kill("SIGKILL"), killGraceMs);
		}, timeoutMs);
		const finish = (code, signal) => {
			if (settled) return;
			settled = true;
			clearTimeout(timer);
			clearTimeout(killTimer);
			resolve({
				code: timedOut || spawnError ? null : code,
				signal: signal ?? null,
				stdout: Buffer.concat(out).toString("utf8"),
				stderr: Buffer.concat(err).toString("utf8"),
				timedOut,
				spawnError,
			});
		};
		child.stdout.on("data", (chunk) => out.push(chunk));
		child.stderr.on("data", (chunk) => err.push(chunk));
		child.on("error", (error) => {
			// A child that did spawn still ends with "close"; only a failed start resolves here.
			if (child.pid !== undefined) return;
			spawnError = error.code ?? error.message;
			finish(null, null);
		});
		child.on("close", finish);
	});
}

/**
 * The synchronous twin of spawnProcess for the emergency cleanup, which runs
 * inside a signal handler and cannot wait for a promise. Returns `{code,
 * stdout, stderr, timedOut}`; a command that cannot start answers code null.
 * Never throws once the arguments are valid; a missing, non-finite or
 * non-positive `timeoutMs` throws a TypeError before anything starts.
 */
export function spawnProcessSync({ command, args = [], env = {}, timeoutMs }) {
	if (!isPositiveMs(timeoutMs)) throw new TypeError(`spawnProcessSync: timeoutMs must be a positive finite number of ms (got ${timeoutMs})`);
	const result = spawnSync(command, args, { env, timeout: timeoutMs, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });
	return { code: result.status, stdout: result.stdout ?? "", stderr: result.stderr ?? "", timedOut: result.error?.code === "ETIMEDOUT" };
}

/** The marker names set (non-empty) in `env`. */
function testRunMarkers(env) {
	return TEST_RUN_MARKERS.filter((name) => typeof env[name] === "string" && env[name] !== "");
}

/**
 * The real deps. Throws when `env` carries a test-run or CI marker: a walk
 * started from pytest, `node --test` or CI must never reach a real
 * container, token or Obsidian. Every child started through
 * `runProcess` by callHelper inherits this whole `env`; a later module that
 * wants a minimal env must pass that env explicitly to `runProcess`.
 */
export function realDeps(env = process.env) {
	const markers = testRunMarkers(env);
	if (markers.length > 0) {
		throw new Error(`live walk refused: a real run cannot start inside a test run or CI (${markers.join(", ")} set)`);
	}
	return {
		env,
		repoRoot: REPO_ROOT,
		platform: process.platform,
		nodeVersion: process.versions.node,
		exists: existsSync,
		stdinIsTTY: process.stdin.isTTY === true,
		now: Date.now,
		stdout: (line) => console.log(line),
		stderr: (line) => console.error(line),
		runProcess: spawnProcess,
		withObsidian,
		fs,
		runProcessSync: spawnProcessSync,
		removeFileSync: (file) => rmSync(file, { force: true }),
		freePort,
		emergency: createEmergencyCleanup(process, (dir) => rmSync(dir, { recursive: true, force: true })),
	};
}

const notFaked = (name) => async () => {
	throw new Error(`testDeps: ${name} is not faked; pass it in the overrides`);
};

const notFakedSync = (name) => () => {
	throw new Error(`testDeps: ${name} is not faked; pass it in the overrides`);
};

/**
 * Deps for tests: every part that would reach outside the process fails
 * loudly until the test hands in a fake. Later modules add their parts here
 * as plain keys; `overrides` replaces any of them.
 */
export function testDeps(overrides = {}) {
	return {
		env: {},
		repoRoot: REPO_ROOT,
		platform: "darwin",
		nodeVersion: "22.0.0",
		exists: notFakedSync("exists"),
		stdinIsTTY: false,
		now: () => 0,
		stdout: () => {},
		stderr: () => {},
		runProcess: notFaked("runProcess"),
		withObsidian: notFaked("withObsidian"),
		runProcessSync: notFakedSync("runProcessSync"),
		removeFileSync: notFakedSync("removeFileSync"),
		freePort: notFaked("freePort"),
		emergency: { register: notFakedSync("emergency.register"), listenerCount: () => 0 },
		fs: { readFile: notFaked("fs.readFile"), writeFile: notFaked("fs.writeFile"), mkdir: notFaked("fs.mkdir"), rm: notFaked("fs.rm") },
		...overrides,
	};
}
