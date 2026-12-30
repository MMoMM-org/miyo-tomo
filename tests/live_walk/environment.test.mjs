// version: 0.2.6
// environment.test.mjs — pins environment.mjs (spec 049 T3.5, SDD Runtime
// View steps 4, 5, 9 and the Error Handling table; PRD F2-AC6, F2-AC7,
// F3-AC4, F11-AC1/AC2): the build order, the abort kind and teardown of each
// setup failure, the fixed teardown order, --keep, and that nothing but this
// run's own folders and container is ever addressed. Python, docker and
// Obsidian are fakes; only the run's temp root is real, made under the real
// OS temp dir because the removal guard compares real paths.
import assert from "node:assert/strict";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from "node:fs";
import * as realFs from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { afterEach, describe, it } from "node:test";

import { createEmergencyCleanup } from "../../scripts/docs-shots/lib/emergency.mjs";
import { RUN_LABEL } from "../../scripts/live-walk/lib/container.mjs";
import { testDeps } from "../../scripts/live-walk/lib/deps.mjs";
import { createFolderRegistry, FORBIDDEN_KADO_PORTS, OWNER_KADO_PORTS, runPaths, withRunEnvironment } from "../../scripts/live-walk/lib/environment.mjs";
import { LIVE_WALK_SESSION } from "../../scripts/live-walk/lib/session-options.mjs";
import { planSession } from "../../scripts/docs-shots/lib/session.mjs";
import { TOKEN_ENV } from "../../scripts/live-walk/lib/login.mjs";
import { routedProcess } from "./fakes.mjs";

const TMP = realpathSync(tmpdir());
// Synthetic stand-ins; never read or written (the fakes answer for Python).
const GOLDEN = "/Users/someone/.tomo/live-walk/golden";
const REVIEW_SETUP = "/repo/tomo-instance/config/vault-config.yaml";
const TOKEN = "synthetic-oauth-value-for-environment-tests-only";
const KADO_PORT = 41234;
const WALK = Object.freeze({ name: "review-weekly-cold", seed: [{ kind: "dailies", from: "2026-09-01", to: "2026-09-06" }], limits: { max_turns: 8, max_cost_usd: 6, turn_timeout_s: 1500 } });

let counter = 0;
const created = [];
afterEach(() => {
	for (const dir of created.splice(0)) rmSync(dir, { recursive: true, force: true });
});

function tokenLogin() {
	const login = { mode: "token" };
	Object.defineProperty(login, "env", { value: { [TOKEN_ENV]: TOKEN }, enumerable: false });
	return login;
}

const pyAnswer = (object) => ({ code: 0, stdout: JSON.stringify(object) });
const pyRefuse = (reason) => ({ code: 2, stdout: JSON.stringify({ ok: false, error: reason }) });

/**
 * One fake world. `python[sub]` answers a live_walk.py subcommand (an answer
 * object or a function of the call); `docker[verb]` a docker call; `log`
 * records every step in order; `paths` every path or argument any fake saw.
 */
function world({ python = {}, docker = {}, obsidianFails = null, ports = [KADO_PORT], keepRoot = false, rootIsLinkTo = null } = {}) {
	const runId = `t${process.pid}-${Date.now()}-${counter++}`;
	const root = path.join(TMP, `tomo-live-walk-${runId}`);
	created.push(root);
	const name = `live-walk-${runId}`;
	const log = [];
	const seen = [];
	const pythonDefaults = {
		"prepare-vault": () => {
			const { vault, keyFile } = runPaths(root, name);
			mkdirSync(vault);
			writeFileSync(keyFile, "kado_synthetic");
			return pyAnswer({ ok: true, vault, key_ref: keyFile, port: KADO_PORT, seeded: [], seed_skipped: [] });
		},
		probe: () => pyAnswer({ ok: true, ready: true, write_ok: true, owner_refused: { 23026: true, 23027: true }, owner_status: {} }),
		install: () => {
			const { instance, home, credentials } = runPaths(root, name);
			mkdirSync(instance, { recursive: true });
			mkdirSync(path.dirname(credentials), { recursive: true });
			writeFileSync(credentials, "{}");
			// config_file as live_walk_install.Paths answers it: beside the instance, not inside it.
			return pyAnswer({ ok: true, name, instance_path: instance, home, config_file: path.join(path.dirname(instance), "tomo-install.json"), port: KADO_PORT, login: "token" });
		},
	};
	const dockerDefaults = { exec: { code: 0, stdout: "" }, run: { code: 0, stdout: "cid1\n" }, ps: { code: 0, stdout: "cid1\n" }, stop: { code: 0 } };
	const answer = (table, key, call) => {
		const entry = table[key];
		return typeof entry === "function" ? entry(call) : entry;
	};
	const run = routedProcess((call) => {
		seen.push(call.command, ...call.args);
		if (call.command === "docker") {
			log.push(`docker ${call.args[0]}`);
			return answer({ ...dockerDefaults, ...docker }, call.args[0], call);
		}
		const sub = call.args[1];
		log.push(`python ${sub}`);
		return answer({ ...pythonDefaults, ...python }, sub, call);
	});
	const syncCalls = [];
	const runProcessSync = (call) => {
		syncCalls.push(call);
		seen.push(call.command, ...call.args);
		log.push(`sync docker ${call.args[0]}`);
		return call.args[0] === "ps" ? { code: 0, stdout: "cid1\n", stderr: "" } : { code: 0, stdout: "", stderr: "" };
	};
	const obsidianCalls = [];
	const withObsidian = async (session, fn, options) => {
		obsidianCalls.push({ session, options });
		seen.push(...Object.values(session));
		log.push("obsidian start");
		try {
			if (obsidianFails) throw new Error(obsidianFails);
			return await fn({ session, port: 9333, appVersion: "1.9.0" });
		} finally {
			log.push("obsidian quit");
		}
	};
	const describePath = (p) => {
		if (p === root) return "root";
		if (p.endsWith(path.join("home", ".claude", ".credentials.json"))) return "credentials";
		return path.relative(root, p);
	};
	const fs = {
		...realFs,
		mkdir: async (p, options) => {
			seen.push(p);
			log.push(`mkdir ${describePath(p)}`);
			if (keepRoot && p === root) {
				const error = new Error("exists");
				error.code = "EEXIST";
				throw error;
			}
			// A root swapped for a symbolic link between creation and check.
			if (rootIsLinkTo && p === root) return realFs.symlink(rootIsLinkTo, root);
			return realFs.mkdir(p, options);
		},
		rm: async (p, options) => {
			seen.push(p);
			log.push(`rm ${describePath(p)}`);
			return realFs.rm(p, options);
		},
	};
	const portQueue = [...ports];
	const proc = { pid: 4242, handlers: {}, kills: [] };
	proc.on = (event, handler) => {
		(proc.handlers[event] ??= []).push(handler);
	};
	proc.off = (event, handler) => {
		proc.handlers[event] = (proc.handlers[event] ?? []).filter((h) => h !== handler);
	};
	proc.kill = (pid, signal) => proc.kills.push({ pid, signal });
	proc.emit = (event) => [...(proc.handlers[event] ?? [])].forEach((h) => h(event));
	const removedSync = [];
	const emergency = createEmergencyCleanup(proc, (dir) => {
		removedSync.push(dir);
		rmSync(dir, { recursive: true, force: true });
	});
	const lines = [];
	const deps = testDeps({
		env: { PATH: "/usr/bin:/bin", HOME: "/Users/someone" },
		runProcess: run.run,
		runProcessSync,
		removeFileSync: (file) => {
			seen.push(file);
			log.push(`sync rm ${describePath(file)}`);
			rmSync(file, { force: true });
		},
		withObsidian,
		fs,
		freePort: async () => {
			log.push("freePort");
			return portQueue.shift();
		},
		emergency,
		stdout: (line) => lines.push(line),
	});
	const opts = { runId, golden: GOLDEN, reviewSetupFrom: REVIEW_SETUP, login: tokenLogin(), tomoVersion: "0.99.0", tz: "Europe/Berlin", obsidianBin: "/Applications/Other Obsidian.app/Contents/MacOS/Obsidian" };
	return { runId, root, name, log, seen, deps, opts, calls: run.calls, syncCalls, obsidianCalls, proc, emergency, removedSync, lines };
}

const fnRecording = (w, value = { verdict: "PASS" }) => async (env) => {
	w.log.push("fn");
	w.env = env;
	return value;
};

describe("withRunEnvironment build order", () => {
	it("is root → prepare-vault → Obsidian → probe → install → container, then fn", async () => {
		const w = world();
		const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.deepEqual(out.result, { verdict: "PASS" });
		assert.equal(out.abort, null);
		const build = w.log.slice(0, w.log.indexOf("fn") + 1);
		assert.deepEqual(build, ["mkdir root", "mkdir profile", "freePort", "python prepare-vault", "obsidian start", "python probe", "python install", "docker run", "fn"]);
	});

	it("hands fn the container, the run's Kado, the paths and the login mode, never the token", async () => {
		const w = world();
		await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		const { env } = w;
		assert.equal(typeof env.container.turn, "function");
		assert.deepEqual(env.kado, { port: KADO_PORT, keyFile: path.join(w.root, "key") });
		assert.deepEqual(env.paths, {
			root: w.root,
			vault: path.join(w.root, "vault"),
			instance: path.join(w.root, "instance-root", w.name, "instance"),
			home: path.join(w.root, "home"),
		});
		assert.equal(env.login, "token");
		assert.equal(env.runId, w.runId);
		assert.equal(JSON.stringify(env).includes(TOKEN), false);
	});

	it("passes prepare-vault the golden folder, the run's vault, port and seeds, and install every pinned path", async () => {
		const w = world();
		await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		const prepare = w.calls.find((c) => c.args[1] === "prepare-vault").args.slice(2);
		assert.deepEqual(prepare, ["--golden", GOLDEN, "--dest", path.join(w.root, "vault"), "--port", String(KADO_PORT), "--seeds", JSON.stringify(WALK.seed)]);
		const install = w.calls.find((c) => c.args[1] === "install").args.slice(2);
		assert.deepEqual(install, [
			"--root", w.root, "--name", w.name, "--vault", path.join(w.root, "vault"), "--port", String(KADO_PORT),
			"--key-file", path.join(w.root, "key"), "--review-block-from", REVIEW_SETUP, "--login", "token",
		]);
		const probe = w.calls.find((c) => c.args[1] === "probe").args.slice(2);
		assert.deepEqual(probe, ["--port", String(KADO_PORT), "--key-file", path.join(w.root, "key"), "--owner-ports", "23026,23027"]);
	});

	it("starts Obsidian on the run's vault with its own profile, the live-walk guard options and keep, so it removes only the profile", async () => {
		const w = world();
		await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		const [{ session, options }] = w.obsidianCalls;
		assert.equal(session.vault, path.join(w.root, "vault"));
		assert.equal(session.profile, path.join(w.root, "profile"));
		assert.equal(options.keep, true);
		assert.equal(options.session.rootPrefix, "tomo-live-walk-");
		assert.equal(options.deps.emergency, w.emergency);
		assert.equal(options.bin, "/Applications/Other Obsidian.app/Contents/MacOS/Obsidian");
		assert.equal(options.minAppVersion, null);
	});

	it("creates the root 0700 directly under the real OS temp dir", async () => {
		const w = world();
		let mode = null;
		await withRunEnvironment(WALK, w.opts, async () => {
			mode = (await realFs.stat(w.root)).mode & 0o777;
		}, { deps: w.deps });
		assert.equal(mode, 0o700);
		assert.equal(path.dirname(w.root), TMP);
	});

	it("passes the token to the container only by name, and fallback mode passes none", async () => {
		const w = world();
		await withRunEnvironment(WALK, w.opts, async (env) => {
			await env.container.turn("hi", { sessionId: "11111111-2222-4333-8444-555555555555", resume: false, timeoutS: 5 });
		}, { deps: { ...w.deps, runProcess: w.deps.runProcess } });
		const exec = w.calls.find((c) => c.command === "docker" && c.args[0] === "exec");
		assert.ok(exec.args.includes(TOKEN_ENV));
		assert.equal(exec.args.includes(TOKEN), false);
		assert.equal(exec.env[TOKEN_ENV], TOKEN);
		for (const call of w.calls.filter((c) => c.command !== "docker")) assert.equal(JSON.stringify(call).includes(TOKEN), false);

		const f = world();
		f.opts.login = { mode: "fallback", maxDurationS: 12000 };
		await withRunEnvironment(WALK, f.opts, fnRecording(f), { deps: f.deps });
		assert.deepEqual(f.calls.find((c) => c.args[1] === "install").args.slice(-4), ["--login", "fallback", "--max-duration-s", "12000"]);
		assert.equal(f.env.login, "fallback");
	});
});

describe("withRunEnvironment Kado port", () => {
	it("skips the owner ports and privileged ports freePort answers", async () => {
		assert.deepEqual([...OWNER_KADO_PORTS], [23026, 23027]);
		assert.deepEqual([...FORBIDDEN_KADO_PORTS].sort(), [23026, 23027, 23030]);
		const w = world({ ports: [23026, 23030, 80, 23027, KADO_PORT] });
		await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		const prepare = w.calls.find((c) => c.args[1] === "prepare-vault").args;
		assert.equal(prepare[prepare.indexOf("--port") + 1], String(KADO_PORT));
	});

	it("aborts as harness when no usable port comes", async () => {
		const w = world({ ports: [23026, 23027, 23030, 22, 443, 1023, 23026, 23026] });
		const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.equal(out.abort.kind, "harness");
		assert.match(out.abort.reason, /port/);
		assert.equal(w.log.includes("python prepare-vault"), false);
		assert.equal(existsSync(w.root), false);
	});
});

describe("withRunEnvironment setup failures (SDD Error Handling)", () => {
	const TEARDOWN_AFTER_OBSIDIAN = ["obsidian quit", "rm credentials", "rm root"];

	it("a root that exists already aborts as harness and removes nothing", async () => {
		const w = world({ keepRoot: true });
		const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.equal(out.abort.kind, "harness");
		assert.match(out.abort.reason, /temp root/);
		assert.deepEqual(w.log, ["mkdir root"]);
		assert.equal(w.emergency.listenerCount(), 0);
	});

	it("a root that turns out to be a symbolic link aborts before anything is registered, made or removed, keep included", async () => {
		for (const keep of [false, true]) {
			const outside = realpathSync(mkdtempSync(path.join(TMP, "t35-outside-")));
			created.push(outside);
			writeFileSync(path.join(outside, "marker"), "owner");
			const w = world({ rootIsLinkTo: outside });
			w.opts.keep = keep;
			const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
			assert.equal(out.abort.kind, "harness");
			assert.match(out.abort.reason, /Refusing to delete/);
			assert.deepEqual(w.log, ["mkdir root"]);
			assert.equal(w.emergency.listenerCount(), 0);
			assert.equal(readFileSync(path.join(outside, "marker"), "utf8"), "owner");
		}
	});

	it("a refused prepare-vault aborts as harness; credentials and root go, no Obsidian, no docker", async () => {
		const w = world({ python: { "prepare-vault": pyRefuse("golden folder missing Kado settings") } });
		const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.equal(out.abort.kind, "harness");
		assert.match(out.abort.reason, /prepare-vault/);
		assert.deepEqual(w.log.slice(w.log.indexOf("python prepare-vault")), ["python prepare-vault", "rm credentials", "rm root"]);
		assert.equal(existsSync(w.root), false);
	});

	it("Obsidian that cannot start aborts as harness and tears down the rest", async () => {
		const w = world({ obsidianFails: "Obsidian exited during start" });
		const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.equal(out.abort.kind, "harness");
		assert.match(out.abort.reason, /Obsidian exited during start/);
		assert.equal(w.log.includes("python probe"), false);
		assert.equal(w.log.some((l) => l.startsWith("docker")), false);
		assert.deepEqual(w.log.slice(-3), TEARDOWN_AFTER_OBSIDIAN);
	});

	it("a probe that is not ok (Kado not ready, write refused, owner port accepts) aborts as harness with full teardown", async () => {
		const w = world({ python: { probe: pyAnswer({ ok: false, ready: true, write_ok: true, owner_refused: { 23026: false, 23027: true }, owner_status: { 23026: "200" } }) } });
		const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.equal(out.abort.kind, "harness");
		assert.match(out.abort.reason, /probe/);
		assert.match(out.abort.reason, /23026/);
		assert.equal(w.log.includes("python install"), false);
		assert.deepEqual(w.log.slice(-3), TEARDOWN_AFTER_OBSIDIAN);
	});

	it("a probe that throws (helper harness error) aborts as harness", async () => {
		const w = world({ python: { probe: { code: 1, stdout: "" } } });
		const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.equal(out.abort.kind, "harness");
		assert.match(out.abort.reason, /probe/);
	});

	it("a refused install (failure, timeout, name registered, login too short, .mcp.json guard) aborts as harness with full teardown", async () => {
		const w = world({ python: { install: pyRefuse(".mcp.json servers are not exactly kado") } });
		const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.equal(out.abort.kind, "harness");
		assert.match(out.abort.reason, /install.*\.mcp\.json/);
		assert.equal(w.log.some((l) => l.startsWith("docker")), false);
		assert.deepEqual(w.log.slice(-3), TEARDOWN_AFTER_OBSIDIAN);
	});

	for (const [what, change] of [
		["another port", { port: 23026 }],
		["another name", { name: "live-walk-other" }],
		["an instance outside the run root", { instance_path: "/Volumes/Moon/Apps/tomo/instance" }],
		["another home", { home: "/Users/someone/tomo-home" }],
	]) {
		it(`an install answer with ${what} is refused before any container starts`, async () => {
			const install = (call) => {
				const arg = (flag) => call.args[call.args.indexOf(flag) + 1];
				const [root, name] = [arg("--root"), arg("--name")];
				const { instance, home } = runPaths(root, name);
				return pyAnswer({ ok: true, name, instance_path: instance, home, port: KADO_PORT, login: "token", ...change });
			};
			const w = world({ python: { install } });
			const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
			assert.equal(out.abort.kind, "harness");
			assert.match(out.abort.reason, /install/);
			assert.equal(w.log.some((l) => l.startsWith("docker")), false);
			assert.deepEqual(w.log.slice(-3), TEARDOWN_AFTER_OBSIDIAN);
		});
	}

	it("a failed docker run aborts as harness; the container is still stopped by label, then the rest", async () => {
		const w = world({ docker: { run: { code: 125, stderr: "no such image" } } });
		const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.equal(out.abort.kind, "harness");
		assert.match(out.abort.reason, /docker run/);
		assert.equal(w.log.includes("fn"), false);
		assert.deepEqual(w.log.slice(-5), ["docker ps", "docker stop", ...TEARDOWN_AFTER_OBSIDIAN]);
	});

	it("an error with exit code 2 (a host problem) is rethrown after the teardown", async () => {
		const w = world({ python: { probe: () => {
			const error = new Error("host unfit");
			error.exitCode = 2;
			throw error;
		} } });
		await assert.rejects(withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps }), /host unfit/);
		assert.deepEqual(w.log.slice(-3), TEARDOWN_AFTER_OBSIDIAN);
		assert.equal(existsSync(w.root), false);
	});
});

describe("withRunEnvironment teardown", () => {
	it("runs container stop → Obsidian quit → credentials removal → root removal", async () => {
		const w = world();
		await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.deepEqual(w.log.slice(w.log.indexOf("fn")), ["fn", "docker ps", "docker stop", "obsidian quit", "rm credentials", "rm root"]);
		assert.equal(existsSync(w.root), false);
		assert.equal(w.emergency.listenerCount(), 0);
	});

	it("stops only the containers carrying this run's exact label", async () => {
		const w = world();
		await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		const ps = w.calls.find((c) => c.command === "docker" && c.args[0] === "ps");
		assert.deepEqual(ps.args, ["ps", "-q", "--filter", `label=${RUN_LABEL}=${w.runId}`]);
		const stop = w.calls.find((c) => c.command === "docker" && c.args[0] === "stop");
		assert.deepEqual(stop.args, ["stop", "cid1"]);
	});

	it("rejects with an Error carrying a falsy value fn throws as its cause, instead of swallowing it", async () => {
		const w = world();
		await assert.rejects(
			withRunEnvironment(WALK, w.opts, async () => {
				throw undefined;
			}, { deps: w.deps }),
			(error) => error instanceof Error && error.message === "undefined" && "cause" in error && error.cause === undefined && Array.isArray(error.teardownErrors),
		);
		assert.equal(existsSync(w.root), false);
	});

	it("still tears down in order when fn throws, then rethrows", async () => {
		const w = world();
		await assert.rejects(
			withRunEnvironment(WALK, w.opts, async () => {
				w.log.push("fn");
				throw new Error("dialogue bug");
			}, { deps: w.deps }),
			/dialogue bug/,
		);
		assert.deepEqual(w.log.slice(w.log.indexOf("fn")), ["fn", "docker ps", "docker stop", "obsidian quit", "rm credentials", "rm root"]);
		assert.equal(w.emergency.listenerCount(), 0);
	});

	it("goes on with Obsidian, credentials and root when the container stop fails, and reports it", async () => {
		const w = world({ docker: { stop: { code: 1, stderr: "daemon gone" } } });
		const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.deepEqual(out.result, { verdict: "PASS" });
		assert.equal(out.teardownErrors.length, 1);
		assert.equal(out.teardownErrors[0].step, "container");
		assert.match(out.teardownErrors[0].message, /docker stop/);
		assert.deepEqual(w.log.slice(-3), ["obsidian quit", "rm credentials", "rm root"]);
		assert.equal(existsSync(w.root), false);
	});

	/** `w.deps.fs.rm` that throws for the paths `fails` picks, and removes everything else. */
	const failingRm = (w, fails) => {
		const rm = w.deps.fs.rm;
		w.deps.fs.rm = async (p, options) => {
			if (fails(p)) {
				w.log.push(`rm failed ${path.basename(p)}`);
				throw new Error(`EPERM: operation not permitted, rm '${p}'`);
			}
			return rm(p, options);
		};
	};

	it("tags a failed credentials removal with step 'credentials' and still removes the root", async () => {
		const w = world();
		failingRm(w, (p) => p.endsWith(".credentials.json"));
		const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.deepEqual(out.teardownErrors.map((e) => e.step), ["credentials"]);
		assert.match(out.teardownErrors[0].message, /EPERM/);
		assert.equal(existsSync(w.root), false);
	});

	it("tags a failed folder removal with step 'folders'", async () => {
		const w = world();
		failingRm(w, (p) => p === w.root);
		const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.deepEqual(out.teardownErrors.map((e) => e.step), ["folders"]);
		assert.ok(out.teardownErrors[0].message.includes(w.root));
	});

	it("tags a failed Obsidian quit with step 'obsidian', after fn ran", async () => {
		const w = world();
		const withObsidian = w.deps.withObsidian;
		w.deps.withObsidian = async (...args) => {
			await withObsidian(...args);
			throw new Error("Obsidian did not quit");
		};
		const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.deepEqual(out.result, { verdict: "PASS" });
		assert.deepEqual(out.teardownErrors, [{ step: "obsidian", message: "Obsidian did not quit" }]);
	});

	it("attaches the teardown errors to fn's own error, without wrapping it", async () => {
		const w = world();
		failingRm(w, (p) => p.endsWith(".credentials.json"));
		const thrown = new Error("dialogue bug");
		const caught = await withRunEnvironment(WALK, w.opts, async () => {
			throw thrown;
		}, { deps: w.deps }).catch((error) => error);
		assert.equal(caught, thrown);
		assert.deepEqual(caught.teardownErrors.map((e) => e.step), ["credentials"]);
		assert.equal(existsSync(w.root), false);
	});

	it("attaches the teardown errors to a rethrown host error (exit code 2), without wrapping it", async () => {
		const thrown = Object.assign(new Error("host unfit"), { exitCode: 2 });
		const w = world({ python: { probe: () => {
			throw thrown;
		} } });
		failingRm(w, (p) => p.endsWith(".credentials.json"));
		const caught = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps }).catch((error) => error);
		assert.equal(caught, thrown);
		assert.equal(caught.exitCode, 2);
		assert.deepEqual(caught.teardownErrors.map((e) => e.step), ["credentials"]);
	});

	it("a primitive fn throws comes back as an Error with the teardown errors and the primitive as cause", async () => {
		const w = world();
		failingRm(w, (p) => p.endsWith(".credentials.json"));
		const caught = await withRunEnvironment(WALK, w.opts, async () => {
			throw "boom";
		}, { deps: w.deps }).catch((error) => error);
		assert.ok(caught instanceof Error);
		assert.equal(caught.message, "boom");
		assert.equal(caught.cause, "boom");
		assert.deepEqual(caught.teardownErrors.map((e) => e.step), ["credentials"]);
	});

	it("a frozen host error comes back as an Error that keeps its message, exit code 2 and the teardown errors", async () => {
		const thrown = Object.freeze(Object.assign(new Error("host unfit"), { exitCode: 2 }));
		const w = world({ python: { probe: () => {
			throw thrown;
		} } });
		failingRm(w, (p) => p.endsWith(".credentials.json"));
		const caught = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps }).catch((error) => error);
		assert.notEqual(caught, thrown);
		assert.equal(caught.cause, thrown);
		assert.equal(caught.message, "host unfit");
		assert.equal(caught.exitCode, 2);
		assert.deepEqual(caught.teardownErrors.map((e) => e.step), ["credentials"]);
	});

	it("a teardown step that throws a primitive is recorded with its text, not 'undefined'", async () => {
		const w = world();
		const rm = w.deps.fs.rm;
		w.deps.fs.rm = async (p, options) => {
			if (p.endsWith(".credentials.json")) throw "EPERM as a string";
			return rm(p, options);
		};
		const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.deepEqual(out.teardownErrors, [{ step: "credentials", message: "credentials removal: EPERM as a string" }]);
	});

	it("a clean teardown attaches an empty list to fn's error", async () => {
		const w = world();
		const caught = await withRunEnvironment(WALK, w.opts, async () => {
			throw new Error("dialogue bug");
		}, { deps: w.deps }).catch((error) => error);
		assert.deepEqual(caught.teardownErrors, []);
	});

	it("removes only folders the guard accepted at registration", async () => {
		const w = world();
		await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		const removed = w.log.filter((l) => l.startsWith("rm ") && l !== "rm credentials");
		assert.deepEqual(removed, ["rm root"]);
	});
});

describe("withRunEnvironment --keep (F11-AC1, F3-AC4)", () => {
	it("keeps vault, instance and home, removes the credentials file and the profile, and prints the paths", async () => {
		const w = world();
		w.opts.keep = true;
		const out = await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		const instance = path.join(w.root, "instance-root", w.name, "instance");
		assert.deepEqual(out.kept, { vault: path.join(w.root, "vault"), instance, home: path.join(w.root, "home") });
		assert.ok(existsSync(path.join(w.root, "vault")));
		assert.ok(existsSync(instance));
		assert.ok(existsSync(path.join(w.root, "home")));
		assert.equal(existsSync(path.join(w.root, "home", ".claude", ".credentials.json")), false);
		assert.equal(existsSync(path.join(w.root, "profile")), false);
		assert.deepEqual(w.log.slice(w.log.indexOf("fn")), ["fn", "docker ps", "docker stop", "obsidian quit", "rm credentials", "rm profile"]);
		const printed = w.lines.join("\n");
		for (const p of Object.values(out.kept)) assert.ok(printed.includes(p), p);
	});

	it("removes the credentials file in every outcome", async () => {
		for (const python of [{}, { probe: pyAnswer({ ok: false, ready: false, write_ok: false, owner_refused: {}, owner_status: {} }) }]) {
			for (const keep of [false, true]) {
				const w = world({ python });
				w.opts.keep = keep;
				await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
				assert.ok(w.log.includes("rm credentials"), JSON.stringify({ keep, python: Object.keys(python) }));
			}
		}
	});
});

describe("withRunEnvironment emergency (Ctrl-C / SIGTERM)", () => {
	it("on SIGINT stops the container by label, removes the credentials and the registered root, and re-raises", async () => {
		const w = world();
		await withRunEnvironment(WALK, w.opts, async () => {
			w.log.push("fn");
			w.proc.emit("SIGINT");
		}, { deps: w.deps });
		const [ps, stop] = w.syncCalls;
		assert.equal(w.syncCalls.length, 2);
		assert.deepEqual(ps.args, ["ps", "-q", "--filter", `label=${RUN_LABEL}=${w.runId}`]);
		assert.deepEqual(stop.args, ["stop", "cid1"]);
		assert.deepEqual(w.removedSync, [w.root]);
		assert.deepEqual(w.proc.kills, [{ pid: 4242, signal: "SIGINT" }]);
		const sigint = w.log.indexOf("sync rm credentials");
		assert.deepEqual(w.log.slice(sigint, sigint + 3), ["sync rm credentials", "sync docker ps", "sync docker stop"]);
	});

	it("on SIGINT before the container starts (during the probe) runs no docker, removes the credentials and the root", async () => {
		let w = null;
		const probe = () => {
			w.proc.emit("SIGINT");
			return pyAnswer({ ok: true, ready: true, write_ok: true, owner_refused: { 23026: true, 23027: true }, owner_status: {} });
		};
		w = world({ python: { probe } });
		await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.ok(w.log.indexOf("sync rm credentials") > w.log.indexOf("python probe"));
		assert.deepEqual(w.syncCalls, []);
		assert.deepEqual(w.removedSync, [w.root]);
		assert.equal(existsSync(w.root), false);
	});

	it("removes the credentials even when the synchronous docker stop throws, and stops the container even when the removal throws", async () => {
		const w = world();
		w.opts.keep = true;
		w.deps.runProcessSync = () => {
			w.log.push("sync docker threw");
			throw new Error("docker hung");
		};
		await withRunEnvironment(WALK, w.opts, async () => w.proc.emit("SIGINT"), { deps: w.deps });
		assert.deepEqual(w.log.filter((l) => l.startsWith("sync")), ["sync rm credentials", "sync docker threw"]);
		assert.equal(existsSync(path.join(w.root, "home", ".claude", ".credentials.json")), false);

		const v = world();
		v.deps.removeFileSync = () => {
			v.log.push("sync rm threw");
			throw new Error("EACCES");
		};
		await withRunEnvironment(WALK, v.opts, async () => v.proc.emit("SIGINT"), { deps: v.deps });
		assert.deepEqual(v.log.filter((l) => l.startsWith("sync")), ["sync rm threw", "sync docker ps", "sync docker stop"]);
	});

	it("is registered only while the run lives, and with keep registers the profile, not the root", async () => {
		const w = world();
		w.opts.keep = true;
		let during = null;
		await withRunEnvironment(WALK, w.opts, async () => {
			during = w.emergency.listenerCount();
			w.proc.emit("SIGTERM");
		}, { deps: w.deps });
		assert.ok(during > 0);
		assert.deepEqual(w.removedSync, [path.join(w.root, "profile")]);
		assert.equal(w.emergency.listenerCount(), 0);
	});
});

describe("withRunEnvironment safety (F2-AC6, F2-AC7)", () => {
	const OWNER = [/^\/Volumes\/Moon\/Apps\/tomo/, /tomo-home/];

	function assertOnlyOwnThings(w) {
		const strings = w.seen.filter((s) => typeof s === "string");
		for (const [i, s] of strings.entries()) {
			for (const pattern of OWNER) assert.equal(pattern.test(s), false, `addressed ${s}`);
			if (s.includes("/.tomo/")) assert.equal(s, GOLDEN, `addressed ${s}`);
			if (s.includes("tomo-instance")) assert.equal(s, REVIEW_SETUP, `addressed ${s}`);
			void i;
		}
		// --golden and --review-block-from are the only places those two appear.
		for (const call of w.calls) {
			call.args.forEach((arg, i) => {
				if (arg === GOLDEN) assert.equal(call.args[i - 1], "--golden");
				if (arg === REVIEW_SETUP) assert.equal(call.args[i - 1], "--review-block-from");
			});
		}
		const docker = [...w.calls, ...w.syncCalls].filter((c) => c.command === "docker");
		for (const call of docker) {
			const { args } = call;
			if (args.includes("--name")) assert.equal(args[args.indexOf("--name") + 1], `tomo-live-walk-${w.runId}`);
			if (args[0] === "exec") assert.ok(args.includes(`tomo-live-walk-${w.runId}`));
			if (args[0] === "ps") assert.deepEqual(args.slice(2), ["--filter", `label=${RUN_LABEL}=${w.runId}`]);
			if (args[0] === "stop") assert.deepEqual(args, ["stop", "cid1"]);
			assert.ok(["run", "exec", "ps", "stop"].includes(args[0]), `docker ${args[0]}`);
		}
		const removed = strings.filter((s) => s.startsWith("/") && !s.startsWith(w.root) && s !== GOLDEN && s !== REVIEW_SETUP && !s.endsWith("python") && !s.endsWith("live_walk.py"));
		assert.deepEqual(removed, [], "every other path lies in the run root");
	}

	it("addresses only the run's own paths and container on a full run", async () => {
		const w = world();
		await withRunEnvironment(WALK, w.opts, async (env) => {
			await env.container.turn("hi", { sessionId: "11111111-2222-4333-8444-555555555555", resume: false, timeoutS: 5 });
		}, { deps: w.deps });
		assertOnlyOwnThings(w);
	});

	it("and on an interrupted, kept run", async () => {
		const w = world();
		w.opts.keep = true;
		await withRunEnvironment(WALK, w.opts, async () => w.proc.emit("SIGINT"), { deps: w.deps });
		assertOnlyOwnThings(w);
	});

	it("refuses a run id that is not one plain name before anything is made", async () => {
		const w = world();
		for (const runId of ["../x", "a/b", "", "-x"]) {
			await assert.rejects(withRunEnvironment(WALK, { ...w.opts, runId }, fnRecording(w), { deps: w.deps }), /run id/);
		}
		assert.deepEqual(w.log, []);
	});

	it("refuses an Obsidian binary that is not an absolute path before anything is made", async () => {
		const w = world();
		for (const obsidianBin of [undefined, "", "Obsidian"]) {
			await assert.rejects(withRunEnvironment(WALK, { ...w.opts, obsidianBin }, fnRecording(w), { deps: w.deps }), /obsidianBin/);
		}
		assert.deepEqual(w.log, []);
	});
});

describe("createFolderRegistry (the register-time guard)", () => {
	it("refuses a folder that is not the run's root or a listed child, and keeps it out of the list", () => {
		const runRoot = path.join(TMP, `tomo-live-walk-reg-${process.pid}-${Date.now()}`);
		const foreign = path.join(TMP, `tomo-live-walk-other-${process.pid}-${Date.now()}`);
		for (const dir of [runRoot, path.join(runRoot, "vault"), path.join(runRoot, "unlisted"), foreign]) mkdirSync(dir, { recursive: true });
		created.push(runRoot, foreign);
		const registry = createFolderRegistry(planSession(runRoot, LIVE_WALK_SESSION), TMP);
		for (const dir of [foreign, path.join(runRoot, "unlisted"), TMP, `${runRoot}/vault/../..`]) {
			assert.throws(() => registry.register(dir), /Refusing to delete/, dir);
		}
		assert.deepEqual(registry.dirs, []);
		registry.register(path.join(runRoot, "vault"));
		registry.register(runRoot);
		assert.deepEqual(registry.dirs, [path.join(runRoot, "vault"), runRoot]);
	});
});

describe("withRunEnvironment --hold (spec 051)", () => {
	/** A hold that logs, records what it saw and whether the credentials file was still there. */
	const holdRecording = (w, { fails = null } = {}) => {
		w.holds = [];
		return async (seen) => {
			w.log.push("hold");
			w.holds.push({ ...seen, credentialsThere: existsSync(runPaths(w.root, w.name).credentials), rootThere: existsSync(w.root) });
			if (fails) throw new Error(fails);
		};
	};

	it("holds after the container stop and an early credentials removal, before Obsidian quits", async () => {
		const w = world();
		const out = await withRunEnvironment(WALK, { ...w.opts, hold: holdRecording(w) }, fnRecording(w), { deps: w.deps });
		assert.deepEqual(out.result, { verdict: "PASS" });
		assert.deepEqual(out.teardownErrors, []);
		assert.deepEqual(w.log.slice(w.log.indexOf("fn")), ["fn", "docker ps", "docker stop", "rm credentials", "hold", "obsidian quit", "rm credentials", "rm root"]);
		assert.deepEqual(w.holds, [{ vault: path.join(w.root, "vault"), result: { verdict: "PASS" }, credentialsThere: false, rootThere: true }]);
		assert.equal(existsSync(w.root), false);
	});

	it("without hold the teardown order is today's", async () => {
		const w = world();
		await withRunEnvironment(WALK, w.opts, fnRecording(w), { deps: w.deps });
		assert.deepEqual(w.log.slice(w.log.indexOf("fn")), ["fn", "docker ps", "docker stop", "obsidian quit", "rm credentials", "rm root"]);
	});

	it("does not hold after a setup abort", async () => {
		const w = world({ python: { probe: { code: 1, stdout: "" } } });
		const out = await withRunEnvironment(WALK, { ...w.opts, hold: holdRecording(w) }, fnRecording(w), { deps: w.deps });
		assert.equal(out.abort.kind, "harness");
		assert.deepEqual(w.holds, []);
	});

	it("does not hold when fn throws, and still rethrows after the teardown", async () => {
		const w = world();
		await assert.rejects(withRunEnvironment(WALK, { ...w.opts, hold: holdRecording(w) }, async () => {
			throw new Error("dialogue bug");
		}, { deps: w.deps }), /dialogue bug/);
		assert.deepEqual(w.holds, []);
	});

	it("does not hold when the container stop failed", async () => {
		const w = world({ docker: { stop: { code: 1, stderr: "daemon gone" } } });
		const out = await withRunEnvironment(WALK, { ...w.opts, hold: holdRecording(w) }, fnRecording(w), { deps: w.deps });
		assert.deepEqual(w.holds, []);
		assert.deepEqual(out.teardownErrors.map((e) => e.step), ["container"]);
	});

	it("does not hold when the early credentials removal fails, and reports it as 'credentials'", async () => {
		const w = world();
		const rm = w.deps.fs.rm;
		w.deps.fs.rm = async (p, options) => {
			if (p.endsWith(".credentials.json")) throw new Error("EPERM: operation not permitted");
			return rm(p, options);
		};
		const out = await withRunEnvironment(WALK, { ...w.opts, hold: holdRecording(w) }, fnRecording(w), { deps: w.deps });
		assert.deepEqual(w.holds, []);
		assert.ok(out.teardownErrors.length >= 1 && out.teardownErrors.every((e) => e.step === "credentials"), JSON.stringify(out.teardownErrors));
		assert.equal(existsSync(w.root), false);
	});

	it("a hold that throws is a teardown error 'hold'; the result comes back and the teardown runs", async () => {
		const w = world();
		const out = await withRunEnvironment(WALK, { ...w.opts, hold: holdRecording(w, { fails: "EIO on stdin" }) }, fnRecording(w), { deps: w.deps });
		assert.deepEqual(out.result, { verdict: "PASS" });
		assert.deepEqual(out.teardownErrors, [{ step: "hold", message: "hold: EIO on stdin" }]);
		assert.deepEqual(w.log.slice(-3), ["obsidian quit", "rm credentials", "rm root"]);
	});

	it("refuses a hold that is not a function before anything is made", async () => {
		const w = world();
		await assert.rejects(withRunEnvironment(WALK, { ...w.opts, hold: true }, fnRecording(w), { deps: w.deps }), /hold must be a function/);
		assert.deepEqual(w.log, []);
	});
});

// spec 052 T5.2a: what a walk with a setup of its own changes in the build, and that the other walks see none of it.
describe("a walk that runs /inbox", () => {
	const INBOX_WALK = Object.freeze({
		...WALK, name: "inbox-guards", kind: "inbox", setup: "inbox", setup_dir: "/repo/walks/_setup/inbox", link_updates: "ask",
		seed: [{ kind: "inbox", path: "100 Inbox/a.md", content: "x" }, { kind: "inbox", path: "100 Inbox/a.png", content_base64: "eA==" }, { kind: "note", path: "Atlas/b.md", content: "y" }],
	});
	const argsOf = (w, sub) => w.calls.find((call) => call.args[1] === sub).args.slice(2);
	const play = async (walk, options) => {
		const w = world(options);
		const out = await withRunEnvironment(walk, w.opts, fnRecording(w), { deps: w.deps });
		return { w, out };
	};

	it("empties the inbox, pins the link setting, reads its notes and takes nothing from the owner's instance", async () => {
		const { w } = await play(INBOX_WALK);
		assert.deepEqual(argsOf(w, "prepare-vault").slice(-3), ["--empty-inbox", "--link-updates", "ask"]);
		assert.deepEqual(argsOf(w, "probe").slice(-2), ["--read-paths", '["100 Inbox/a.md","Atlas/b.md"]']);
		const install = argsOf(w, "install");
		assert.equal(install[install.indexOf("--setup") + 1], INBOX_WALK.setup_dir);
		assert.ok(!install.includes("--review-block-from") && !w.seen.includes(REVIEW_SETUP));
	});

	it("aborts before the install when the run's key cannot read a seeded note, and names it", async () => {
		const { w, out } = await play(INBOX_WALK, { python: { probe: () => pyAnswer({ ok: false, ready: true, write_ok: true, owner_refused: {}, unreadable: [{ path: "Atlas/b.md", error: { kind: "KadoToolError", code: "FORBIDDEN" } }] }) } });
		assert.match(out.abort.reason, /cannot read seeded notes: Atlas\/b\.md \(FORBIDDEN\)/);
		assert.ok(!w.log.includes("python install") && !w.log.includes("docker run"));
	});

	it("keeps the inbox of a review walk with a setup", async () => {
		const { w } = await play({ ...INBOX_WALK, kind: "review", link_updates: null });
		assert.ok(!argsOf(w, "prepare-vault").includes("--empty-inbox") && !argsOf(w, "prepare-vault").includes("--link-updates"));
		assert.ok(argsOf(w, "install").includes("--setup"));
	});

	it("leaves every other walk's calls as they were", async () => {
		const { w } = await play(WALK);
		assert.deepEqual(argsOf(w, "prepare-vault").slice(-2), ["--seeds", JSON.stringify(WALK.seed)]);
		assert.deepEqual(argsOf(w, "probe").slice(-2), ["--owner-ports", OWNER_KADO_PORTS.join(",")]);
		assert.ok(argsOf(w, "install").includes("--review-block-from") && !argsOf(w, "install").includes("--setup"));
	});
});
