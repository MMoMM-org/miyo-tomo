// session.test.mjs — pins the docs-shots temp session without an Obsidian:
// where every file of a run goes (never the owner's Obsidian profile), the
// profile registry, the deletion guard, what --keep leaves, and the
// Ctrl-C / exit cleanup driven by a fake process.
import assert from "node:assert/strict";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, writeFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import path from "node:path";
import { afterEach, beforeEach, describe, it } from "node:test";
import { fileURLToPath } from "node:url";

import { createEmergencyCleanup } from "../../scripts/docs-shots/lib/emergency.mjs";
import {
	assertRemovable,
	cleanupDirs,
	createTempRoot,
	planSession,
	plannedPaths,
	profileRegistry,
	removableDirs,
	removeSession,
	ROOT_PREFIX,
	writeProfile,
} from "../../scripts/docs-shots/lib/session.mjs";

const OWNER_PROFILE = path.join(homedir(), "Library", "Application Support", "obsidian");
const isUnder = (child, parent) => child === parent || child.startsWith(parent + path.sep);

describe("session plan", () => {
	it("names the demo vault, the profile and its registry inside the root", () => {
		assert.deepEqual(planSession("/t/tomo-docs-shots-abc"), {
			root: "/t/tomo-docs-shots-abc",
			vault: "/t/tomo-docs-shots-abc/Tomo-Demo",
			profile: "/t/tomo-docs-shots-abc/profile",
			registry: "/t/tomo-docs-shots-abc/profile/obsidian.json",
		});
	});

	it("puts every path of a real run under one $TMPDIR/tomo-docs-shots-* root, none in the owner's profile", async () => {
		const session = await createTempRoot();
		try {
			const tmpBase = realpathSync(tmpdir());
			assert.equal(path.dirname(session.root), tmpBase);
			assert.ok(path.basename(session.root).startsWith("tomo-docs-shots-"), session.root);
			const paths = plannedPaths(session);
			assert.deepEqual([...paths].sort(), [session.root, session.vault, session.profile, session.registry].sort());
			for (const planned of paths) {
				assert.ok(isUnder(planned, session.root), `${planned} is outside ${session.root}`);
				assert.ok(!isUnder(planned, OWNER_PROFILE), `${planned} is in the owner's Obsidian profile`);
			}
			assert.deepEqual(removableDirs(session, false), [session.root]);
		} finally {
			rmSync(session.root, { recursive: true, force: true });
		}
	});
});

describe("profileRegistry", () => {
	it("lists only the demo vault, open, with app updates off", () => {
		assert.deepEqual(JSON.parse(profileRegistry("/t/Tomo-Demo", "abcd", 42)), {
			updateDisabled: true,
			vaults: { abcd: { path: "/t/Tomo-Demo", ts: 42, open: true } },
		});
	});
});

describe("temp session on disk", () => {
	let tmpRoot;

	beforeEach(() => {
		tmpRoot = realpathSync(mkdtempSync(path.join(tmpdir(), "tomo-docs-shots-test-")));
	});
	afterEach(() => rmSync(tmpRoot, { recursive: true, force: true }));

	it("creates an empty root; the profile is written separately", async () => {
		const session = await createTempRoot({ tmpRoot });
		assert.equal(path.dirname(session.root), tmpRoot);
		assert.ok(path.basename(session.root).startsWith(ROOT_PREFIX));
		assert.deepEqual(readdirSync(session.root), []);

		await writeProfile(session, { tmpBase: tmpRoot });
		assert.deepEqual(readdirSync(session.root), ["profile"]);
		assert.deepEqual(readdirSync(session.profile), ["obsidian.json"]);
		const registry = JSON.parse(readFileSync(session.registry, "utf8"));
		assert.equal(registry.updateDisabled, true);
		const vaults = Object.entries(registry.vaults);
		assert.equal(vaults.length, 1);
		assert.match(vaults[0][0], /^[0-9a-f]{16}$/);
		assert.equal(vaults[0][1].path, session.vault);
		assert.equal(vaults[0][1].open, true);
	});

	it("replaces a stale profile left by a killed run", async () => {
		const session = await createTempRoot({ tmpRoot });
		mkdirSync(session.profile);
		writeFileSync(path.join(session.profile, "SingletonLock"), "stale");
		await writeProfile(session, { tmpBase: tmpRoot });
		assert.deepEqual(readdirSync(session.profile), ["obsidian.json"]);
	});

	it("writes no profile into a root the guard refuses", async () => {
		const elsewhere = path.join(tmpRoot, "not-a-shots-root");
		mkdirSync(elsewhere);
		await assert.rejects(writeProfile(planSession(elsewhere), { tmpBase: tmpRoot }), /Refusing to delete/);
		assert.deepEqual(readdirSync(elsewhere), []);
	});

	it("removes the whole root at the end", async () => {
		const session = await createTempRoot({ tmpRoot });
		await writeProfile(session, { tmpBase: tmpRoot });
		mkdirSync(session.vault);
		assert.deepEqual(await removeSession(session, { keep: false, tmpBase: tmpRoot }), [session.root]);
		assert.deepEqual(readdirSync(tmpRoot), []);
	});

	it("with --keep removes only profile/ and leaves the vault", async () => {
		const session = await createTempRoot({ tmpRoot });
		await writeProfile(session, { tmpBase: tmpRoot });
		mkdirSync(session.vault);
		writeFileSync(path.join(session.vault, "Note.md"), "kept");
		assert.deepEqual(await removeSession(session, { keep: true, tmpBase: tmpRoot }), [session.profile]);
		assert.deepEqual(readdirSync(session.root), ["Tomo-Demo"]);
		assert.equal(readFileSync(path.join(session.vault, "Note.md"), "utf8"), "kept");
	});

	it("deletes nothing when the guard refuses the session", async () => {
		const elsewhere = path.join(tmpRoot, "not-a-shots-root");
		mkdirSync(path.join(elsewhere, "profile"), { recursive: true });
		await assert.rejects(removeSession(planSession(elsewhere), { keep: false, tmpBase: tmpRoot }), /Refusing to delete/);
		await assert.rejects(removeSession(planSession(elsewhere), { keep: true, tmpBase: tmpRoot }), /Refusing to delete/);
		assert.ok(existsSync(path.join(elsewhere, "profile")));
	});
});

describe("cleanupDirs", () => {
	const session = planSession("/t");

	it("is the whole temp root, or only the profile with --keep", () => {
		assert.deepEqual(cleanupDirs(session, false), ["/t"]);
		assert.deepEqual(cleanupDirs(session, true), ["/t/profile"]);
	});
});

describe("deletion guard", () => {
	const tmpBase = "/var/tmp-base";
	const root = `${tmpBase}/tomo-docs-shots-abc123`;
	const session = planSession(root);

	it("accepts the temp root and its profile", () => {
		assert.doesNotThrow(() => assertRemovable(root, session, tmpBase));
		assert.doesNotThrow(() => assertRemovable(`${root}/profile`, session, tmpBase));
		assert.deepEqual(removableDirs(session, false, tmpBase), [root]);
		assert.deepEqual(removableDirs(session, true, tmpBase), [`${root}/profile`]);
	});

	it("rejects anything else inside or beside the root", () => {
		for (const dir of [`${root}/Tomo-Demo`, `${root}/..`, `${root}/profile/../Tomo-Demo`, `${tmpBase}/tomo-docs-shots-other`, tmpBase, OWNER_PROFILE, "/"]) {
			assert.throws(() => assertRemovable(dir, session, tmpBase), /Refusing to delete/, dir);
		}
	});

	it("rejects a root that is not a tomo-docs-shots-* folder directly under the temp dir", () => {
		const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
		const roots = [repo, "/", homedir(), OWNER_PROFILE, tmpBase, `${tmpBase}/other-abc`, `${tmpBase}/nested/tomo-docs-shots-abc`, "/elsewhere/tomo-docs-shots-abc"];
		for (const bad of roots) {
			const s = planSession(bad);
			assert.throws(() => removableDirs(s, false, tmpBase), /Refusing to delete/, bad);
			assert.throws(() => removableDirs(s, true, tmpBase), /Refusing to delete/, bad);
		}
	});

	it("checks against the real OS temp dir by default", () => {
		assert.throws(() => removableDirs(session, false), /Refusing to delete/);
		const real = planSession(path.join(realpathSync(tmpdir()), "tomo-docs-shots-xyz"));
		assert.deepEqual(removableDirs(real, true), [real.profile]);
	});
});

describe("emergency cleanup", () => {
	const session = planSession("/t");

	function fakeProcess() {
		const listeners = new Map();
		const proc = {
			pid: 7,
			killed: [],
			on: (event, listener) => listeners.set(event, listener),
			off: (event) => listeners.delete(event),
			kill: (pid, signal) => void proc.killed.push([pid, signal]),
		};
		return { proc, listeners };
	}

	function fakeObsidian() {
		const obsidian = { kills: 0, kill: () => void obsidian.kills++ };
		return obsidian;
	}

	it("on Ctrl-C kills Obsidian, removes the temp root and re-raises the signal", () => {
		const { proc, listeners } = fakeProcess();
		const removed = [];
		const obsidian = fakeObsidian();
		const emergency = createEmergencyCleanup(proc, (dir) => void removed.push(dir));
		emergency.register({ kill: obsidian.kill, dirs: cleanupDirs(session, false) });
		listeners.get("SIGINT")("SIGINT");
		assert.equal(obsidian.kills, 1);
		assert.deepEqual(removed, ["/t"]);
		assert.deepEqual(proc.killed, [[7, "SIGINT"]]);
		assert.equal(emergency.listenerCount(), 0);
		assert.equal(listeners.size, 0);
	});

	it("with --keep removes only the profile on Ctrl-C", () => {
		const { proc, listeners } = fakeProcess();
		const removed = [];
		const emergency = createEmergencyCleanup(proc, (dir) => void removed.push(dir));
		emergency.register({ kill: () => undefined, dirs: cleanupDirs(session, true) });
		listeners.get("SIGINT")("SIGINT");
		assert.deepEqual(removed, ["/t/profile"]);
	});

	it("on SIGTERM cleans up and re-raises SIGTERM", () => {
		const { proc, listeners } = fakeProcess();
		const removed = [];
		const obsidian = fakeObsidian();
		const emergency = createEmergencyCleanup(proc, (dir) => void removed.push(dir));
		emergency.register({ kill: obsidian.kill, dirs: ["/t"] });
		listeners.get("SIGTERM")("SIGTERM");
		assert.equal(obsidian.kills, 1);
		assert.deepEqual(removed, ["/t"]);
		assert.deepEqual(proc.killed, [[7, "SIGTERM"]]);
	});

	it("on exit (an uncaught error included) cleans up without re-raising", () => {
		const { proc, listeners } = fakeProcess();
		const removed = [];
		const obsidian = fakeObsidian();
		const emergency = createEmergencyCleanup(proc, (dir) => void removed.push(dir));
		emergency.register({ kill: obsidian.kill, dirs: ["/t"] });
		listeners.get("exit")(1);
		assert.equal(obsidian.kills, 1);
		assert.deepEqual(removed, ["/t"]);
		assert.deepEqual(proc.killed, []);
		assert.equal(emergency.listenerCount(), 0);
	});

	it("still removes every dir when kill or a removal throws", () => {
		const { proc, listeners } = fakeProcess();
		const removed = [];
		const emergency = createEmergencyCleanup(proc, (dir) => {
			if (dir === "/a") throw new Error("busy");
			removed.push(dir);
		});
		emergency.register({
			kill: () => {
				throw new Error("gone");
			},
			dirs: ["/a", "/b"],
		});
		emergency.register({ kill: () => undefined, dirs: ["/c"] });
		listeners.get("SIGINT")("SIGINT");
		assert.deepEqual(removed, ["/b", "/c"]);
		assert.deepEqual(proc.killed, [[7, "SIGINT"]]);
	});

	it("cleans a session only once", () => {
		const { proc, listeners } = fakeProcess();
		const removed = [];
		const emergency = createEmergencyCleanup(proc, (dir) => void removed.push(dir));
		emergency.register({ kill: () => undefined, dirs: ["/t"] });
		const onSignal = listeners.get("SIGINT");
		const onExit = listeners.get("exit");
		onSignal("SIGINT");
		onExit(130);
		assert.deepEqual(removed, ["/t"]);
	});

	it("installs no handlers once the session unregistered", () => {
		const { proc, listeners } = fakeProcess();
		const removed = [];
		const emergency = createEmergencyCleanup(proc, (dir) => void removed.push(dir));
		const unregister = emergency.register({ kill: () => undefined, dirs: ["/t"] });
		assert.equal(emergency.listenerCount(), 3);
		assert.deepEqual([...listeners.keys()].sort(), ["SIGINT", "SIGTERM", "exit"]);
		unregister();
		assert.equal(emergency.listenerCount(), 0);
		assert.equal(listeners.size, 0);
		assert.deepEqual(removed, []);
	});
});
