// version: 0.1.1
// container.test.mjs — pins container.mjs (spec 049 T3.2): the walk's own
// `docker run` list keeps parity with the launcher template (ADR-2), the image
// is only inspected and never built (F2-AC4), a turn's token travels by name
// only (F3-AC1), a timed-out turn kills the run container (F5-AC2),
// and stop addresses the exact run label. Every docker call goes to a fake.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, it } from "node:test";
import { fileURLToPath } from "node:url";

import {
	ContainerError,
	createContainer,
	IMAGE_NAME,
	ImageCheckError,
	parseStreamJson,
	RUN_LABEL,
	runArgs,
} from "../../scripts/live-walk/lib/container.mjs";
import { testDeps } from "../../scripts/live-walk/lib/deps.mjs";
import { fakeProcess } from "./fakes.mjs";

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const TEMPLATE = path.join(REPO, "scripts/lib/begin-tomo.sh.template");

const CONFIG = Object.freeze({
	runId: "20261216T120000Z-r1",
	instancePath: "/private/var/folders/xx/T/tomo-live-walk-r1/instance-root/live-walk-r1",
	instanceName: "live-walk-r1",
	homeDir: "/private/var/folders/xx/T/tomo-live-walk-r1/home",
	tomoVersion: "0.99.0",
	tz: "Europe/Berlin",
});
const CONTAINER_NAME = `tomo-live-walk-${CONFIG.runId}`;
const FAKE_TOKEN = "fake-oauth-value-not-a-real-token";
const SESSION = "11111111-2222-4333-8444-555555555555";

const depsWith = (run, env = { PATH: "/usr/bin:/bin", HOME: "/Users/someone" }) => testDeps({ runProcess: run, env });

// ── Template parsing ──────────────────────────────────────────────────────

/** Shell words of one line, double quotes removed; `${X[@]}` array expansions are dropped. */
function shellWords(line) {
	const words = [];
	const pattern = /"([^"]*)"|(\S+)/g;
	for (const match of line.matchAll(pattern)) words.push(match[1] ?? match[2]);
	return words.filter((word) => !/^\$\{[A-Z_]+\[@\]\}$/.test(word));
}

/** The argument words of the template's `docker run` block, `docker run` itself excluded. */
function templateRunWords() {
	const lines = readFileSync(TEMPLATE, "utf8").split("\n");
	const start = lines.findIndex((line) => /^docker run /.test(line));
	assert.notEqual(start, -1, "the template has a docker run block");
	const block = [];
	for (let i = start; i < lines.length; i++) {
		block.push(lines[i].replace(/\\\s*$/, ""));
		if (!/\\\s*$/.test(lines[i])) break;
	}
	return shellWords(block.join(" ")).slice(2);
}

/** The template's IMAGE_NAME assignment. */
function templateImageName() {
	const match = readFileSync(TEMPLATE, "utf8").match(/^IMAGE_NAME="([^"]+)"$/m);
	assert.ok(match, "the template assigns IMAGE_NAME");
	return match[1];
}

/** `[flag, value]` pairs for the flags that take a value. */
const VALUE_FLAGS = new Set(["--name", "--label", "--hostname", "--add-host", "-w", "-e", "-v"]);
function flagPairs(words) {
	const pairs = [];
	for (let i = 0; i < words.length; i++) {
		if (VALUE_FLAGS.has(words[i])) {
			pairs.push([words[i], words[i + 1]]);
			i++;
		}
	}
	return pairs;
}

/** Template variables → value shape. */
const TEMPLATE_SHAPES = [
	["$INSTANCE_PATH", "<instance>"],
	["$INSTANCE_NAME", "<name>"],
	["$INSTANCE_VERSION", "<version>"],
	["$HOME_DIR", "<home>"],
	["$HOST_TZ", "<tz>"],
];
const templateShape = (value) => TEMPLATE_SHAPES.reduce((text, [variable, shape]) => text.split(variable).join(shape), value);

/** Concrete walk values → the same value shape (longest first, so no value eats another). */
const WALK_SHAPES = [
	[CONFIG.instancePath, "<instance>"],
	[CONFIG.homeDir, "<home>"],
	[CONFIG.tomoVersion, "<version>"],
	[CONFIG.instanceName, "<name>"],
	[CONFIG.tz, "<tz>"],
].sort((a, b) => b[0].length - a[0].length);
const walkShape = (value) => WALK_SHAPES.reduce((text, [concrete, shape]) => text.split(concrete).join(shape), value);

const REQUIRED = [
	["--add-host", "host.docker.internal:host-gateway"],
	["-w", "<instance>"],
	["-e", "TZ=<tz>"],
	["-e", "TOMO_INSTANCE_DIR=<instance>"],
	["-e", "TOMO_INSTANCE_NAME=<name>"],
	["-e", "TOMO_VERSION=<version>"],
	["-e", "CLAUDE_CODE_DISABLE_TERMINAL_TITLE=1"],
	["-v", "<instance>:<instance>"],
	["-v", "<home>:/home/coder"],
];
const hasPair = (pairs, [flag, value]) => pairs.some(([f, v]) => f === flag && v === value);

describe("runArgs: parity with the launcher template (ADR-2)", () => {
	const templatePairs = flagPairs(templateRunWords()).map(([flag, value]) => [flag, templateShape(value)]);
	const walkArgs = runArgs(CONFIG);
	const walkPairs = flagPairs(walkArgs).map(([flag, value]) => [flag, walkShape(value)]);

	for (const required of REQUIRED) {
		it(`both lists carry ${required.join(" ")}`, () => {
			assert.ok(hasPair(templatePairs, required), `template lacks ${required.join(" ")}`);
			assert.ok(hasPair(walkPairs, required), `walk lacks ${required.join(" ")}`);
		});
	}

	it("uses the template's image, as it is", () => {
		assert.equal(IMAGE_NAME, templateImageName());
		assert.ok(walkArgs.includes(IMAGE_NAME));
	});

	it("carries the exact run label", () => {
		assert.ok(hasPair(flagPairs(walkArgs), ["--label", `${RUN_LABEL}=${CONFIG.runId}`]));
	});

	it("runs detached and removed on exit, keeping itself alive with sleep infinity", () => {
		assert.deepEqual(walkArgs.slice(0, 3), ["run", "-d", "--rm"]);
		assert.deepEqual(walkArgs.slice(-3), [IMAGE_NAME, "sleep", "infinity"]);
	});

	it("has no published port, no terminal and no build", () => {
		for (const banned of ["-p", "--publish", "-P", "--publish-all", "-it", "-i", "-t", "--interactive", "--tty", "build", "--build"]) {
			assert.ok(!walkArgs.includes(banned), `walk argv carries ${banned}`);
		}
		assert.ok(!walkArgs.some((arg) => arg.startsWith("--publish") || arg.startsWith("-p=")));
	});

	it("passes no token and no notify port into the container", () => {
		assert.ok(!walkArgs.some((arg) => arg.includes("OAUTH") || arg.includes("DEV_NOTIFY_PORT")));
	});

	it("refuses a run id that would widen the label filter", () => {
		for (const runId of ["", "a b", "x=y", "../r"]) {
			assert.throws(() => runArgs({ ...CONFIG, runId }), /run id/);
		}
	});
});

describe("checkImage", () => {
	const labels = (value) => ({ code: 0, stdout: `${JSON.stringify(value)}\n` });

	it("passes when the image carries both labels, by one docker image inspect", async () => {
		const proc = fakeProcess([labels({ "tomo.voice_enabled": "0", "tomo.has_socat": "1" })]);
		await createContainer(depsWith(proc.run), CONFIG).checkImage();
		assert.equal(proc.calls.length, 1);
		assert.equal(proc.calls[0].command, "docker");
		assert.deepEqual(proc.calls[0].args.slice(0, 2), ["image", "inspect"]);
		assert.ok(proc.calls[0].args.includes(IMAGE_NAME));
	});

	it("exits 2 when the image is missing", async () => {
		const proc = fakeProcess([{ code: 1, stderr: "Error: No such image: miyo-tomo:latest" }]);
		await assert.rejects(createContainer(depsWith(proc.run), CONFIG).checkImage(), (error) => {
			assert.ok(error instanceof ImageCheckError);
			assert.equal(error.exitCode, 2);
			assert.match(error.message, /miyo-tomo:latest/);
			return true;
		});
	});

	for (const missing of ["tomo.voice_enabled", "tomo.has_socat"]) {
		it(`exits 2 when the label ${missing} is missing or empty`, async () => {
			for (const value of [undefined, ""]) {
				const present = { "tomo.voice_enabled": "1", "tomo.has_socat": "1" };
				if (value === undefined) delete present[missing];
				else present[missing] = value;
				const proc = fakeProcess([labels(present)]);
				await assert.rejects(createContainer(depsWith(proc.run), CONFIG).checkImage(), (error) => {
					assert.ok(error instanceof ImageCheckError);
					assert.equal(error.exitCode, 2);
					assert.match(error.message, new RegExp(missing.replace(".", "\\.")));
					return true;
				});
			}
		});
	}

	it("exits 2 when the image has no labels at all, or docker cannot start", async () => {
		for (const answer of [labels(null), { spawnError: "ENOENT" }, { code: 0, stdout: "not json" }]) {
			const proc = fakeProcess([answer]);
			await assert.rejects(createContainer(depsWith(proc.run), CONFIG).checkImage(), (error) => error.exitCode === 2);
		}
	});
});

describe("start and stop", () => {
	it("start runs runArgs through docker and returns the container id", async () => {
		const proc = fakeProcess([{ code: 0, stdout: "abc123\n" }]);
		const box = createContainer(depsWith(proc.run), CONFIG);
		assert.equal(await box.start(), "abc123");
		assert.equal(proc.calls[0].command, "docker");
		assert.deepEqual(proc.calls[0].args, runArgs(CONFIG));
	});

	it("start rejects when docker run fails", async () => {
		const proc = fakeProcess([{ code: 125, stderr: "docker: conflict" }]);
		await assert.rejects(createContainer(depsWith(proc.run), CONFIG).start(), /docker run.*125/);
	});

	it("stop filters on the exact run label and stops what it found", async () => {
		const proc = fakeProcess([{ code: 0, stdout: "abc123\n" }, { code: 0, stdout: "abc123\n" }]);
		await createContainer(depsWith(proc.run), CONFIG).stop();
		const [list, stop] = proc.calls;
		assert.deepEqual(list.args, ["ps", "-q", "--filter", `label=${RUN_LABEL}=${CONFIG.runId}`]);
		assert.deepEqual(stop.args, ["stop", "abc123"]);
	});

	it("stop after a timeout kill: the container is already gone (--rm), ps lists nothing, stop succeeds", async () => {
		const proc = fakeProcess([{ timedOut: true }, { code: 0 }, { code: 0, stdout: "\n" }]);
		const box = createContainer(depsWith(proc.run), CONFIG);
		await box.turn("hi", { sessionId: SESSION, resume: false, timeoutS: 5 });
		await box.stop();
		assert.equal(proc.calls.length, 3);
		assert.deepEqual(proc.calls[2].args.slice(0, 2), ["ps", "-q"]);
	});

	it("stop starts no docker stop when no container carries the label", async () => {
		const proc = fakeProcess([{ code: 0, stdout: "" }]);
		await createContainer(depsWith(proc.run), CONFIG).stop();
		assert.equal(proc.calls.length, 1);
	});
});

const RESULT_LINE = JSON.stringify({ type: "result", subtype: "success", is_error: false, total_cost_usd: 0.1 });
const INIT_LINE = JSON.stringify({ type: "system", subtype: "init", session_id: SESSION });

describe("turn", () => {
	it("carries -e CLAUDE_CODE_OAUTH_TOKEN with no value; the value travels in the child's env only", async () => {
		const proc = fakeProcess([{ code: 0, stdout: `${INIT_LINE}\n${RESULT_LINE}\n` }]);
		const box = createContainer(depsWith(proc.run), { ...CONFIG, token: FAKE_TOKEN });
		await box.turn("/review weekly", { sessionId: SESSION, resume: false, timeoutS: 60 });
		const [call] = proc.calls;
		const at = call.args.indexOf("-e");
		assert.equal(call.args[at + 1], "CLAUDE_CODE_OAUTH_TOKEN");
		assert.ok(!call.args.some((arg) => arg.includes(FAKE_TOKEN)), "token value in argv");
		assert.ok(!call.args.some((arg) => arg.startsWith("CLAUDE_CODE_OAUTH_TOKEN=")));
		assert.equal(call.env.CLAUDE_CODE_OAUTH_TOKEN, FAKE_TOKEN);
	});

	it("in fallback login mode passes no token name and no token env at all", async () => {
		const proc = fakeProcess([{ code: 0, stdout: `${RESULT_LINE}\n` }]);
		const box = createContainer(depsWith(proc.run), { ...CONFIG, token: null });
		await box.turn("hi", { sessionId: SESSION, resume: false, timeoutS: 60 });
		const [call] = proc.calls;
		assert.ok(!call.args.includes("CLAUDE_CODE_OAUTH_TOKEN"));
		assert.ok(!("CLAUDE_CODE_OAUTH_TOKEN" in call.env));
	});

	it("gives the docker child only PATH, HOME and DOCKER_* from the driver's env", async () => {
		const env = { PATH: "/usr/bin", HOME: "/Users/someone", DOCKER_HOST: "unix:///x.sock", ANTHROPIC_API_KEY: "nope", GIT_DIR: "/x" };
		const proc = fakeProcess([{ code: 0, stdout: `${RESULT_LINE}\n` }]);
		await createContainer(depsWith(proc.run, env), { ...CONFIG, token: FAKE_TOKEN }).turn("hi", { sessionId: SESSION, resume: false, timeoutS: 60 });
		assert.deepEqual(Object.keys(proc.calls[0].env).sort(), ["CLAUDE_CODE_OAUTH_TOKEN", "DOCKER_HOST", "HOME", "PATH"]);
	});

	it("runs claude -p in the instance with --session-id on a first turn, stream-json and skipped permissions", async () => {
		const proc = fakeProcess([{ code: 0, stdout: `${RESULT_LINE}\n` }]);
		const box = createContainer(depsWith(proc.run), { ...CONFIG, token: FAKE_TOKEN });
		await box.turn("/review weekly", { sessionId: SESSION, resume: false, timeoutS: 90 });
		const [call] = proc.calls;
		assert.equal(call.command, "docker");
		assert.deepEqual(call.args, [
			"exec", "-e", "CLAUDE_CODE_OAUTH_TOKEN", "-w", CONFIG.instancePath, box.name,
			"claude", "-p", "/review weekly", "--session-id", SESSION,
			"--output-format", "stream-json", "--verbose", "--dangerously-skip-permissions",
		]);
		assert.equal(call.timeoutMs, 90_000);
		assert.ok(!call.args.includes("-it") && !call.args.includes("-t") && !call.args.includes("-i"));
	});

	it("uses --resume on a later turn", async () => {
		const proc = fakeProcess([{ code: 0, stdout: `${RESULT_LINE}\n` }]);
		await createContainer(depsWith(proc.run), CONFIG).turn("3", { sessionId: SESSION, resume: true, timeoutS: 60 });
		const args = proc.calls[0].args;
		assert.equal(args[args.indexOf("--resume") + 1], SESSION);
		assert.ok(!args.includes("--session-id"));
	});

	it("refuses a session id that is not a uuid, and a missing timeout", async () => {
		const box = createContainer(depsWith(fakeProcess([]).run), CONFIG);
		await assert.rejects(box.turn("hi", { sessionId: "--help", resume: false, timeoutS: 60 }), /session id/);
		await assert.rejects(box.turn("hi", { sessionId: SESSION, resume: false }), /timeoutS/);
	});

	it("returns the parsed events and the raw stream, not timed out", async () => {
		const stdout = `${INIT_LINE}\n${RESULT_LINE}\n`;
		const proc = fakeProcess([{ code: 0, stdout }]);
		const result = await createContainer(depsWith(proc.run), CONFIG).turn("hi", { sessionId: SESSION, resume: false, timeoutS: 60 });
		assert.equal(result.timedOut, false);
		assert.deepEqual(result.events.map((e) => e.type), ["system", "result"]);
		assert.equal(result.stdout, stdout);
	});

	it("on a timeout kills the exact run container by name and nothing else, then reports the timeout", async () => {
		const proc = fakeProcess([
			{ timedOut: true, signal: "SIGTERM", stdout: `${INIT_LINE}\n{"type":"assis` },
			{ code: 0, stdout: `${CONTAINER_NAME}\n` },
		]);
		const box = createContainer(depsWith(proc.run), { ...CONFIG, token: FAKE_TOKEN });
		const result = await box.turn("hi", { sessionId: SESSION, resume: false, timeoutS: 5 });
		assert.equal(box.name, CONTAINER_NAME);
		assert.equal(proc.calls.length, 2);
		assert.equal(proc.calls[1].command, "docker");
		assert.deepEqual(proc.calls[1].args, ["kill", CONTAINER_NAME]);
		assert.ok(!("CLAUDE_CODE_OAUTH_TOKEN" in proc.calls[1].env));
		assert.equal(result.timedOut, true);
		assert.equal(result.killError, null);
		assert.deepEqual(result.events.map((e) => e.type), ["system"]);
	});

	it("a turn that ends in time kills nothing", async () => {
		const proc = fakeProcess([{ code: 0, stdout: `${RESULT_LINE}\n` }]);
		const result = await createContainer(depsWith(proc.run), CONFIG).turn("hi", { sessionId: SESSION, resume: false, timeoutS: 5 });
		assert.equal(proc.calls.length, 1);
		assert.equal(result.killError, null);
	});

	it("a failing kill still yields timedOut:true, with the failure as a ContainerError, never thrown", async () => {
		for (const failed of [{ code: 1, stderr: "Error: No such container" }, { spawnError: "ENOENT" }, { timedOut: true }]) {
			const proc = fakeProcess([{ timedOut: true }, failed]);
			const result = await createContainer(depsWith(proc.run), CONFIG).turn("hi", { sessionId: SESSION, resume: false, timeoutS: 5 });
			assert.equal(result.timedOut, true);
			assert.ok(result.killError instanceof ContainerError);
			assert.match(result.killError.message, /docker kill/);
		}
	});
});

describe("parseStreamJson", () => {
	it("reads one JSON per line and tolerates a trailing partial line", () => {
		assert.deepEqual(parseStreamJson(`${INIT_LINE}\n${RESULT_LINE}\n{"type":"assi`).map((e) => e.type), ["system", "result"]);
	});

	it("ignores blank lines and CRLF endings", () => {
		assert.deepEqual(parseStreamJson(`${INIT_LINE}\r\n\r\n${RESULT_LINE}\r\n`).length, 2);
	});

	it("keeps only JSON objects", () => {
		assert.deepEqual(parseStreamJson(`[1]\n"x"\n${RESULT_LINE}`).map((e) => e.type), ["result"]);
	});
});

describe("F2-AC4: the module spawns only docker", () => {
	it("a full life cycle records docker and nothing else", async () => {
		const proc = fakeProcess([
			{ code: 0, stdout: JSON.stringify({ "tomo.voice_enabled": "0", "tomo.has_socat": "1" }) },
			{ code: 0, stdout: "abc\n" },
			{ code: 0, stdout: `${RESULT_LINE}\n` },
			{ timedOut: true },
			{ code: 0 },
			{ code: 0, stdout: "abc\n" },
			{ code: 0 },
		]);
		const box = createContainer(depsWith(proc.run), { ...CONFIG, token: FAKE_TOKEN });
		await box.checkImage();
		await box.start();
		await box.turn("a", { sessionId: SESSION, resume: false, timeoutS: 5 });
		await box.turn("b", { sessionId: SESSION, resume: true, timeoutS: 5 });
		await box.stop();
		assert.equal(proc.calls.length, 7);
		assert.deepEqual([...new Set(proc.calls.map((c) => c.command))], ["docker"]);
		assert.ok(!proc.calls.some((c) => c.args.includes("build") || c.args.includes("tag")));
	});
});
