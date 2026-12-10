// launch.test.mjs — pins how docs-shots starts and stops its separate
// Obsidian, without ever starting one: the spawn arguments (own profile and
// debug port, never the system launcher), the checks that abort a run (vault
// chooser, wrong vault, too-old version), turning community plugins on, the
// SIGTERM-then-SIGKILL stop, the removal of the session's temp dirs at the
// end, and the emergency registration around the run. The child process, the
// CDP page, the remover and the emergency registry are fakes. The fake page
// really evaluates the harness's expressions (node:vm) against a small `app`,
// and it reloads the way Obsidian does: a moment after it was asked to, with
// no `app` while it is away.
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { realpathSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, it } from "node:test";
import { runInNewContext } from "node:vm";

import { freePort, obsidianArgs, stopProcess, TIMEOUTS, withObsidian } from "../../scripts/docs-shots/lib/launch.mjs";
import { planSession, removableDirs, ROOT_PREFIX } from "../../scripts/docs-shots/lib/session.mjs";

const BIN = "/fake/Obsidian.app/Contents/MacOS/Obsidian";
const PORT = 45_123;
const WORKSPACE = { id: "1", type: "page", title: "Tomo-Demo", url: "app://obsidian.md/index.html", webSocketDebuggerUrl: "ws://127.0.0.1:45123/devtools/page/1" };
const CHOOSER = { id: "2", type: "page", title: "Obsidian", url: "app://obsidian.md/starter.html", webSocketDebuggerUrl: "ws://127.0.0.1:45123/devtools/page/2" };
const SHORT = { window: 40, layout: 40, plugins: 40, quit: 40, kill: 40 };
/** Long enough for the fake page's reload (its own delay plus `reloadMs`) and the next poll after it. */
const ACROSS_RELOAD = { timeouts: { ...SHORT, layout: 2_000 } };
const APP_ID = "0123456789abcdef";
/** Fails a mocked-timer test whose promise never settles, instead of hanging the run. */
const MOCKED_TIMERS = { timeout: 2_000 };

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

/**
 * A session under the real temp dir (nothing is created) plus fakes for
 * everything withObsidian reaches. `removeError` makes the fake remover fail.
 */
function setup({ child = fakeChild(), targets = [WORKSPACE], page: pageOverrides = {}, removeError = null } = {}) {
	const session = planSession(path.join(realpathSync(tmpdir()), `${ROOT_PREFIX}launch-test`));
	const page = {
		layoutReady: true,
		pluginsOn: true,
		flagWorks: true,
		setEnableWorks: true,
		reloads: true,
		reloadMs: 20,
		basePath: session.vault,
		userAgent: "Mozilla/5.0 (Macintosh) obsidian/1.14.4 Chrome/142.0.0.0 Electron/39.0.0 Safari/537.36",
		flagWrites: 0,
		setEnableCalls: 0,
		/** Counts the page loads: 0 is the page Obsidian started with. */
		generation: 0,
		reloading: false,
		window: {},
		events: [],
		...pageOverrides,
	};
	const reload = () => {
		if (!page.reloads) return;
		page.events.push("reload");
		page.generation++;
		page.window = {};
		page.reloading = true;
		setTimeout(() => {
			page.reloading = false;
			page.events.push("back");
		}, page.reloadMs);
	};
	/** What an expression sees: no `app` while the page reloads, no `app.vault` before the layout is ready. */
	const globals = () => {
		const browser = {
			window: page.window,
			performance: { timeOrigin: 1_000 + page.generation },
			navigator: { userAgent: page.userAgent },
			location: { reload },
			setTimeout,
			localStorage: {
				// Obsidian reads this flag in `isEnabled()`, so the page that is about to reload answers true already.
				setItem(key, value) {
					if (key !== `enable-plugin-${APP_ID}` || value !== "true") return;
					page.flagWrites++;
					page.events.push("flag");
					if (page.flagWorks) page.pluginsOn = true;
				},
			},
		};
		if (page.reloading) return browser;
		const app = {
			appId: APP_ID,
			workspace: { layoutReady: page.layoutReady },
			vault: page.layoutReady ? { adapter: { basePath: page.basePath } } : undefined,
			plugins: {
				isEnabled: () => page.pluginsOn,
				setEnable(on) {
					page.setEnableCalls++;
					page.events.push(`setEnable@${page.generation}`);
					if (on === true && page.setEnableWorks) page.pluginsOn = true;
				},
			},
		};
		return { ...browser, app };
	};
	const log = [];
	const spawned = [];
	const connected = [];
	const entries = [];
	const removed = [];
	const sendSignal = child.kill;
	child.kill = (signal) => {
		log.push(`kill:${signal}`);
		return sendSignal(signal);
	};
	const client = {
		closed: false,
		async evaluate(expression) {
			return runInNewContext(expression, globals());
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
		removeDir: async (dir) => {
			log.push("remove");
			removed.push(dir);
			if (removeError) throw removeError;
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
	return { session, page, log, spawned, connected, entries, removed, client, child, run };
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

	// The fake page has no `app.vault` while the layout is not ready.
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
		const onInBody = await run(async () => page.pluginsOn, ACROSS_RELOAD);
		assert.equal(onInBody, true);
		assert.equal(page.flagWrites, 1);
		assert.equal(page.setEnableCalls, 0);
	});

	// Live, `isEnabled()` answered true on the old page and the reload came 75 ms after the hand-over.
	it("hand over the reloaded page: the body runs only after the reload, and its first evaluate finds `app`", async () => {
		const { run, page } = setup({ page: { pluginsOn: false } });
		const seen = await run(async ({ cdp }) => {
			page.events.push("body");
			return { generation: page.generation, reloading: page.reloading, app: await cdp.evaluate(`typeof app !== "undefined"`) };
		}, ACROSS_RELOAD);
		assert.deepEqual(page.events, ["flag", "reload", "back", "body"]);
		assert.deepEqual(seen, { generation: 1, reloading: false, app: true });
	});

	it("wait for the reloaded page's layout too", async () => {
		const { run, page } = setup({ page: { pluginsOn: false, reloadMs: 300 } });
		const seen = await run(async () => ({ generation: page.generation, reloading: page.reloading }), ACROSS_RELOAD);
		assert.deepEqual(seen, { generation: 1, reloading: false });
	});

	it("abort the run when the page never reloads, although the old page reports them on", async () => {
		const { run, page, child } = setup({ page: { pluginsOn: false, reloads: false } });
		let called = false;
		await assert.rejects(
			run(async () => {
				called = true;
			}),
			/after the reload/,
		);
		assert.equal(page.pluginsOn, true);
		assert.equal(called, false);
		assert.deepEqual(child.signals, ["SIGTERM"]);
	});

	it("fall back to the plugin API when the trust flag does nothing, on the reloaded page", async () => {
		const { run, page } = setup({ page: { pluginsOn: false, flagWorks: false } });
		const onInBody = await run(async () => page.pluginsOn, ACROSS_RELOAD);
		assert.equal(onInBody, true);
		assert.equal(page.setEnableCalls, 1);
		assert.deepEqual(page.events, ["flag", "reload", "back", "setEnable@1"]);
	});

	it("abort the run when they cannot be turned on", async () => {
		const { run, child } = setup({ page: { pluginsOn: false, flagWorks: false, setEnableWorks: false } });
		let called = false;
		await assert.rejects(
			run(async () => {
				called = true;
			}, ACROSS_RELOAD),
			/community plugins/,
		);
		assert.equal(called, false);
		assert.deepEqual(child.signals, ["SIGTERM"]);
	});
});

describe("the session's temp dirs", () => {
	const ABORTS = [
		{ name: "a vault chooser", options: { targets: [CHOOSER] }, reason: /vault chooser/ },
		{ name: "a basePath mismatch", options: { page: { basePath: "/Users/owner/Vaults/Private" } }, reason: /not the demo vault/ },
		{ name: "a too-old Obsidian", options: { page: { userAgent: "Mozilla/5.0 obsidian/1.8.10 Chrome/130" } }, run: { minAppVersion: "1.14.4" }, reason: /1\.8\.10/ },
	];

	it("are removed after a normal end: exactly the guarded dirs, the whole root", async () => {
		const { run, session, removed } = setup();
		let removedInBody = null;
		await run(async () => {
			removedInBody = [...removed];
		});
		assert.deepEqual(removedInBody, []);
		assert.deepEqual(removed, removableDirs(session, false));
		assert.deepEqual(removed, [session.root]);
	});

	it("with keep only the profile is removed, the vault stays", async () => {
		const { run, session, removed } = setup();
		await run(undefined, { keep: true });
		assert.deepEqual(removed, removableDirs(session, true));
		assert.deepEqual(removed, [session.profile]);
	});

	it("are removed when the body throws, and the body's error still arrives", async () => {
		const { run, session, removed } = setup();
		const failure = new Error("picture failed");
		await assert.rejects(
			run(async () => {
				throw failure;
			}),
			(error) => error === failure,
		);
		assert.deepEqual(removed, [session.root]);
	});

	for (const abort of ABORTS) {
		it(`are removed when ${abort.name} aborts the run`, async () => {
			const { run, session, removed } = setup(abort.options);
			await assert.rejects(run(undefined, abort.run), abort.reason);
			assert.deepEqual(removed, [session.root]);
		});

		it(`with keep only the profile is removed when ${abort.name} aborts the run`, async () => {
			const { run, session, removed } = setup(abort.options);
			await assert.rejects(run(undefined, { ...abort.run, keep: true }), abort.reason);
			assert.deepEqual(removed, [session.profile]);
		});
	}

	it("are removed after Obsidian stopped and before the emergency cleanup lets go", async () => {
		const { run, log } = setup();
		await run();
		assert.deepEqual(log.slice(-3), ["kill:SIGTERM", "remove", "unregister"]);
	});

	it("are removed in the same order when the run aborts", async () => {
		const { run, log } = setup({ page: { basePath: "/elsewhere" } });
		await assert.rejects(run());
		assert.deepEqual(log.slice(-3), ["kill:SIGTERM", "remove", "unregister"]);
	});

	it("a failing removal does not hide the body's error, and the emergency cleanup still lets go", async (t) => {
		const warn = t.mock.method(console, "warn", () => undefined);
		const { run, log } = setup({ removeError: new Error("EBUSY") });
		const failure = new Error("picture failed");
		await assert.rejects(
			run(async () => {
				throw failure;
			}),
			(error) => error === failure,
		);
		assert.equal(log.at(-1), "unregister");
		assert.equal(warn.mock.callCount(), 1);
		assert.match(String(warn.mock.calls[0].arguments[1]), /EBUSY/);
	});

	it("a failing removal after a normal end is reported, and the emergency cleanup still lets go", async () => {
		const removeError = new Error("EBUSY");
		const { run, log } = setup({ removeError });
		await assert.rejects(run(), (error) => error === removeError);
		assert.equal(log.at(-1), "unregister");
	});
});

describe("emergency cleanup", () => {
	it("is registered before the spawn and unregistered after the stop and the removal", async () => {
		const { run, log } = setup();
		await run(async () => log.push("body"));
		assert.deepEqual(log, ["register", "spawn", "body", "cdp-close", "kill:SIGTERM", "remove", "unregister"]);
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
			removeDir: unreachable("removeDir"),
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
	it("sends SIGTERM first and SIGKILL only after 10 s", MOCKED_TIMERS, async (t) => {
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

	it("sends no SIGKILL when the process exits in time", MOCKED_TIMERS, async (t) => {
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

	it("gives up a bounded time after SIGKILL when the process still does not exit", MOCKED_TIMERS, async (t) => {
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
