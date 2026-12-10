// launch.test.mjs — pins how docs-shots starts and stops its separate
// Obsidian, without ever starting one: the spawn arguments (own profile and
// debug port, never the system launcher), the checks that abort a run (vault
// chooser, wrong vault, too-old version), turning community plugins on, the
// SIGTERM-then-SIGKILL stop, and the emergency registration around the run.
// The child process, the CDP page and the emergency registry are fakes.
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { realpathSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, it } from "node:test";

import { freePort, obsidianArgs, stopProcess, TIMEOUTS, withObsidian } from "../../scripts/docs-shots/lib/launch.mjs";
import { planSession, ROOT_PREFIX } from "../../scripts/docs-shots/lib/session.mjs";

const BIN = "/fake/Obsidian.app/Contents/MacOS/Obsidian";
const PORT = 45_123;
const WORKSPACE = { id: "1", type: "page", title: "Tomo-Demo", url: "app://obsidian.md/index.html", webSocketDebuggerUrl: "ws://127.0.0.1:45123/devtools/page/1" };
const CHOOSER = { id: "2", type: "page", title: "Obsidian", url: "app://obsidian.md/starter.html", webSocketDebuggerUrl: "ws://127.0.0.1:45123/devtools/page/2" };
const SHORT = { window: 40, layout: 40, plugins: 40 };

const flush = () => new Promise((resolve) => setImmediate(resolve));

/** A child process that exits when it gets one of `exitOn`. */
function fakeChild({ exitOn = ["SIGTERM"] } = {}) {
	const child = new EventEmitter();
	child.exitCode = null;
	child.signalCode = null;
	child.signals = [];
	child.kill = (signal) => {
		child.signals.push(signal);
		if (exitOn.includes(signal)) {
			child.signalCode = signal;
			child.emit("exit", null, signal);
		}
		return true;
	};
	return child;
}

/** A session under the real temp dir (nothing is created) plus fakes for everything withObsidian reaches. */
function setup({ child = fakeChild(), targets = [WORKSPACE], page: pageOverrides = {} } = {}) {
	const session = planSession(path.join(realpathSync(tmpdir()), `${ROOT_PREFIX}launch-test`));
	const page = {
		layoutReady: true,
		pluginsOn: true,
		flagWorks: true,
		setEnableWorks: true,
		basePath: session.vault,
		userAgent: "Mozilla/5.0 (Macintosh) obsidian/1.14.4 Chrome/142.0.0.0 Electron/39.0.0 Safari/537.36",
		flagWrites: 0,
		setEnableCalls: 0,
		...pageOverrides,
	};
	const log = [];
	const spawned = [];
	const connected = [];
	const entries = [];
	const client = {
		closed: false,
		async evaluate(expression) {
			if (expression.includes("enable-plugin-")) {
				page.flagWrites++;
				if (page.flagWorks) page.pluginsOn = true;
				return true;
			}
			if (expression.includes("setEnable")) {
				page.setEnableCalls++;
				if (page.setEnableWorks) page.pluginsOn = true;
				return null;
			}
			if (expression.includes("isEnabled")) return page.layoutReady && page.pluginsOn;
			if (expression.includes("layoutReady")) return page.layoutReady;
			if (expression.includes("basePath")) return page.basePath;
			if (expression.includes("userAgent")) return page.userAgent;
			throw new Error(`unexpected expression: ${expression}`);
		},
		close() {
			client.closed = true;
			log.push("cdp-close");
		},
	};
	const deps = {
		spawn(bin, args, options) {
			log.push("spawn");
			spawned.push({ bin, args, options });
			return child;
		},
		freePort: async () => PORT,
		listTargets: async () => targets,
		connect: async (url) => {
			connected.push(url);
			return client;
		},
		emergency: {
			register(entry) {
				log.push("register");
				entries.push(entry);
				return () => log.push("unregister");
			},
		},
	};
	const run = (fn = async () => "done", options = {}) => withObsidian(session, fn, { bin: BIN, timeouts: SHORT, deps, ...options });
	return { session, page, log, spawned, connected, entries, client, child, run };
}

describe("spawn arguments", () => {
	it("are exactly the session's profile and the debug port", () => {
		const session = planSession("/tmp/root");
		assert.deepEqual(obsidianArgs(session, 9222), ["--user-data-dir=/tmp/root/profile", "--remote-debugging-port=9222"]);
	});

	it("start the given binary directly, never through `open` or an obsidian:// URL", async () => {
		const { run, spawned, session } = setup();
		await run();
		assert.equal(spawned.length, 1);
		assert.equal(spawned[0].bin, BIN);
		assert.deepEqual(spawned[0].args, [`--user-data-dir=${session.profile}`, `--remote-debugging-port=${PORT}`]);
		const words = [spawned[0].bin, ...spawned[0].args];
		assert.ok(words.every((word) => word !== "open" && !word.includes("obsidian://")));
		assert.notEqual(spawned[0].options.shell, true);
		assert.notEqual(spawned[0].options.detached, true);
	});
});

describe("withObsidian", () => {
	it("hands the body the vault window's client, port and version, and returns its result", async () => {
		const { run, session, client, connected } = setup();
		let seen = null;
		const result = await run(async (obsidian) => {
			seen = obsidian;
			return 42;
		});
		assert.equal(result, 42);
		assert.deepEqual(connected, [WORKSPACE.webSocketDebuggerUrl]);
		assert.equal(seen.session, session);
		assert.equal(seen.cdp, client);
		assert.equal(seen.port, PORT);
		assert.equal(seen.appVersion, "1.14.4");
	});

	it("stops Obsidian and closes the client after the body returned", async () => {
		const { run, child, client } = setup();
		let signalsInBody = null;
		await run(async () => {
			signalsInBody = [...child.signals];
		});
		assert.deepEqual(signalsInBody, []);
		assert.deepEqual(child.signals, ["SIGTERM"]);
		assert.equal(client.closed, true);
	});

	it("passes the body's error through with Obsidian stopped", async () => {
		const { run, child, client, log } = setup();
		const failure = new Error("picture failed");
		await assert.rejects(
			run(async () => {
				throw failure;
			}),
			(error) => error === failure,
		);
		assert.deepEqual(child.signals, ["SIGTERM"]);
		assert.equal(client.closed, true);
		assert.equal(log.at(-1), "unregister");
	});

	it("resolves `exited` when Obsidian quits", async () => {
		const { run, child } = setup();
		let exited = false;
		await run(async (obsidian) => {
			obsidian.exited.then(() => {
				exited = true;
			});
			await flush();
			assert.equal(exited, false);
			child.kill("SIGTERM");
			await flush();
			assert.equal(exited, true);
		});
	});

	it("waits for the workspace layout before it reads the vault path", async () => {
		const { run, page } = setup({ page: { layoutReady: false } });
		setTimeout(() => {
			page.layoutReady = true;
		}, 10);
		const error = await run(undefined, { timeouts: { ...SHORT, layout: 2_000 } }).then(
			() => null,
			(e) => e,
		);
		assert.equal(error, null);
	});

	it("aborts when the layout never gets ready", async () => {
		const { run, child } = setup({ page: { layoutReady: false } });
		await assert.rejects(run(), /workspace layout/);
		assert.deepEqual(child.signals, ["SIGTERM"]);
	});
});

describe("checks that abort the run", () => {
	it("a vault chooser: names it, never calls the body, stops Obsidian", async () => {
		const { run, child, connected, log } = setup({ targets: [CHOOSER] });
		let called = false;
		await assert.rejects(
			run(async () => {
				called = true;
			}),
			/vault chooser/,
		);
		assert.equal(called, false);
		assert.deepEqual(connected, []);
		assert.deepEqual(child.signals, ["SIGTERM"]);
		assert.equal(log.at(-1), "unregister");
	});

	it("no window at all: times out without blaming the vault chooser", async () => {
		const { run } = setup({ targets: [] });
		await assert.rejects(run(), (error) => /vault window/.test(error.message) && !/vault chooser/.test(error.message));
	});

	it("a basePath mismatch: names the opened and the expected vault, stops Obsidian", async () => {
		const { run, child, session, client } = setup({ page: { basePath: "/Users/owner/Vaults/Private" } });
		let called = false;
		await assert.rejects(
			run(async () => {
				called = true;
			}),
			(error) => error.message.includes("/Users/owner/Vaults/Private") && error.message.includes(session.vault),
		);
		assert.equal(called, false);
		assert.deepEqual(child.signals, ["SIGTERM"]);
		assert.equal(client.closed, true);
	});

	it("a basePath mismatch aborts before community plugins are touched", async () => {
		const { run, page } = setup({ page: { basePath: "/elsewhere", pluginsOn: false } });
		await assert.rejects(run());
		assert.equal(page.flagWrites, 0);
		assert.equal(page.setEnableCalls, 0);
	});

	it("an Obsidian below the needed version: names found and needed, stops Obsidian", async () => {
		const { run, child } = setup({ page: { userAgent: "Mozilla/5.0 obsidian/1.8.10 Chrome/130" } });
		let called = false;
		await assert.rejects(
			run(
				async () => {
					called = true;
				},
				{ minAppVersion: "1.14.4" },
			),
			(error) => error.message.includes("1.8.10") && error.message.includes("1.14.4"),
		);
		assert.equal(called, false);
		assert.deepEqual(child.signals, ["SIGTERM"]);
	});

	it("without a minimum version any Obsidian passes", async () => {
		const { run } = setup({ page: { userAgent: "Mozilla/5.0 obsidian/0.9.0 Chrome/90" } });
		assert.equal(await run(async (obsidian) => obsidian.appVersion), "0.9.0");
	});

	it("an Obsidian that exits during the start", async () => {
		const child = fakeChild();
		child.exitCode = 1;
		const { run } = setup({ child, targets: [] });
		await assert.rejects(run(), /exited during start/);
		assert.deepEqual(child.signals, []);
	});

	it("a binary that cannot be started: names it and signals nothing", async () => {
		const child = fakeChild();
		const { run, log } = setup({ child, targets: [] });
		setImmediate(() => {
			child.exitCode = -2; // what Node sets on ENOENT
			child.emit("error", new Error("spawn ENOENT"));
		});
		await assert.rejects(run(undefined, { timeouts: { ...SHORT, window: 5_000 } }), (error) => error.message.includes(`Cannot start ${BIN}`));
		assert.deepEqual(child.signals, []);
		assert.equal(log.at(-1), "unregister");
	});
});

describe("community plugins", () => {
	it("are left alone when already on", async () => {
		const { run, page } = setup();
		await run();
		assert.equal(page.flagWrites, 0);
		assert.equal(page.setEnableCalls, 0);
	});

	it("are turned on through the vault's trust flag before the body runs", async () => {
		const { run, page } = setup({ page: { pluginsOn: false } });
		const onInBody = await run(async () => page.pluginsOn);
		assert.equal(onInBody, true);
		assert.equal(page.flagWrites, 1);
		assert.equal(page.setEnableCalls, 0);
	});

	it("fall back to the plugin API when the trust flag does nothing", async () => {
		const { run, page } = setup({ page: { pluginsOn: false, flagWorks: false } });
		const onInBody = await run(async () => page.pluginsOn);
		assert.equal(onInBody, true);
		assert.equal(page.setEnableCalls, 1);
	});

	it("abort the run when they cannot be turned on", async () => {
		const { run, child } = setup({ page: { pluginsOn: false, flagWorks: false, setEnableWorks: false } });
		let called = false;
		await assert.rejects(
			run(async () => {
				called = true;
			}),
			/community plugins/,
		);
		assert.equal(called, false);
		assert.deepEqual(child.signals, ["SIGTERM"]);
	});
});

describe("emergency cleanup", () => {
	it("is registered before the spawn and unregistered after the stop", async () => {
		const { run, log } = setup();
		await run(async () => log.push("body"));
		assert.deepEqual(log, ["register", "spawn", "body", "cdp-close", "unregister"]);
	});

	it("owns the whole temp root, or only the profile with keep", async () => {
		const whole = setup();
		await whole.run();
		assert.deepEqual(whole.entries[0].dirs, [whole.session.root]);
		const kept = setup();
		await kept.run(undefined, { keep: true });
		assert.deepEqual(kept.entries[0].dirs, [kept.session.profile]);
	});

	it("refuses a session outside the temp dir before anything is registered or spawned", async () => {
		const foreign = planSession("/Users/owner/Library/Application Support/obsidian");
		const unreachable = (name) => () => assert.fail(`${name} reached`);
		const deps = {
			spawn: unreachable("spawn"),
			freePort: unreachable("freePort"),
			listTargets: unreachable("listTargets"),
			connect: unreachable("connect"),
			emergency: { register: unreachable("register") },
		};
		await assert.rejects(withObsidian(foreign, unreachable("body"), { bin: BIN, deps }), /Refusing to delete/);
	});

	it("kills a running Obsidian with SIGKILL and leaves an exited one alone", async () => {
		const { run, child, entries } = setup();
		await run(async () => {
			entries[0].kill();
			assert.deepEqual(child.signals, ["SIGKILL"]);
		});
		const before = child.signals.length;
		child.exitCode = 0;
		entries[0].kill();
		assert.equal(child.signals.length, before);
	});
});

describe("stopProcess", () => {
	it("sends SIGTERM first and SIGKILL only after 10 s", async (t) => {
		t.mock.timers.enable({ apis: ["setTimeout"] });
		const child = fakeChild({ exitOn: ["SIGKILL"] });
		const stopped = stopProcess(child);
		assert.deepEqual(child.signals, ["SIGTERM"]);
		t.mock.timers.tick(9_999);
		await flush();
		assert.deepEqual(child.signals, ["SIGTERM"]);
		t.mock.timers.tick(1);
		await stopped;
		assert.deepEqual(child.signals, ["SIGTERM", "SIGKILL"]);
	});

	it("waits 10 s by default", () => {
		assert.equal(TIMEOUTS.quit, 10_000);
	});

	it("sends no SIGKILL when the process exits in time", async (t) => {
		t.mock.timers.enable({ apis: ["setTimeout"] });
		const child = fakeChild({ exitOn: [] });
		const stopped = stopProcess(child);
		t.mock.timers.tick(3_000);
		child.exitCode = 0;
		child.emit("exit", 0, null);
		await stopped;
		t.mock.timers.tick(60_000);
		await flush();
		assert.deepEqual(child.signals, ["SIGTERM"]);
	});

	it("gives up a bounded time after SIGKILL when the process still does not exit", async (t) => {
		t.mock.timers.enable({ apis: ["setTimeout"] });
		const child = fakeChild({ exitOn: [] });
		let settled = false;
		const stopped = stopProcess(child).then(() => {
			settled = true;
		});
		t.mock.timers.tick(TIMEOUTS.quit);
		await flush();
		assert.deepEqual(child.signals, ["SIGTERM", "SIGKILL"]);
		assert.equal(settled, false);
		t.mock.timers.tick(TIMEOUTS.kill);
		await stopped;
		assert.equal(settled, true);
	});

	it("signals nothing when the process is already gone", async () => {
		const child = fakeChild();
		child.exitCode = 0;
		await stopProcess(child);
		assert.deepEqual(child.signals, []);
	});
});

describe("freePort", () => {
	it("answers a usable local port", async () => {
		const port = await freePort();
		assert.ok(Number.isInteger(port) && port > 1023 && port < 65_536, String(port));
	});
});
