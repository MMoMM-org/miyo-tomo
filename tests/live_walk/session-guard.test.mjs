// session-guard.test.mjs — pins the removal guard of docs-shots' session.mjs
// with the live-walk options (spec 049, F8-AC1): only this run's own
// `tomo-live-walk-<runid>` root and its listed children may go; the home
// folder, the repo, the golden copy, a `..` walk out and a symbolic link
// leading out are refused, and so is a missing path. It also pins that
// withObsidian checks the folders before it registers them with the
// emergency cleanup. Every folder is made here under a fresh temp dir that
// stands in for the OS temp dir; the golden folder is a stand-in too.
import assert from "node:assert/strict";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import path from "node:path";
import { afterEach, beforeEach, describe, it } from "node:test";
import { fileURLToPath } from "node:url";

import { withObsidian } from "../../scripts/docs-shots/lib/launch.mjs";
import { LIVE_WALK_SESSION } from "../../scripts/live-walk/lib/session-options.mjs";
import {
	assertRemovable,
	DOCS_SHOTS_SESSION,
	PROFILE,
	planSession,
	realTmpBase,
	removableDirs,
	removeSession,
	ROOT_PREFIX,
	VAULT,
} from "../../scripts/docs-shots/lib/session.mjs";

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const CHILDREN = ["vault", "profile", "instance-root", "home"];
const RUN_ID = "20261215T120000-ab12";
const REFUSED = /Refusing to delete/;

describe("docs-shots defaults", () => {
	it("are today's prefix, vault name and profile, compared as written", () => {
		assert.deepEqual({ ...DOCS_SHOTS_SESSION, removableChildren: [...DOCS_SHOTS_SESSION.removableChildren] }, {
			rootPrefix: ROOT_PREFIX,
			vaultName: VAULT,
			removableChildren: [PROFILE],
			resolveLinks: false,
		});
		assert.equal(ROOT_PREFIX, "tomo-docs-shots-");
		assert.equal(planSession("/t/r").vault, "/t/r/Tomo-Demo");
	});

	it("export the real OS temp dir", () => {
		assert.equal(realTmpBase(), realpathSync(tmpdir()));
	});
});

describe("live-walk session options", () => {
	it("resolve links, use the tomo-live-walk- prefix, the vault/ folder and the four run children, and cannot be changed", () => {
		assert.equal(LIVE_WALK_SESSION.resolveLinks, true);
		assert.equal(LIVE_WALK_SESSION.rootPrefix, "tomo-live-walk-");
		assert.equal(LIVE_WALK_SESSION.vaultName, "vault");
		assert.deepEqual([...LIVE_WALK_SESSION.removableChildren], CHILDREN);
		assert.ok(Object.isFrozen(LIVE_WALK_SESSION));
		assert.ok(Object.isFrozen(LIVE_WALK_SESSION.removableChildren));
	});
});

describe("live-walk removal guard", () => {
	let tmpBase;
	let root;
	let golden;
	let session;

	beforeEach(() => {
		tmpBase = realpathSync(mkdtempSync(path.join(tmpdir(), "tomo-live-walk-guard-test-")));
		root = path.join(tmpBase, `tomo-live-walk-${RUN_ID}`);
		for (const child of CHILDREN) mkdirSync(path.join(root, child), { recursive: true });
		golden = path.join(tmpBase, "golden");
		mkdirSync(golden);
		writeFileSync(path.join(golden, "keep.md"), "golden");
		session = planSession(root, LIVE_WALK_SESSION);
	});
	afterEach(() => rmSync(tmpBase, { recursive: true, force: true }));

	const refuses = (dir, s = session) => assert.throws(() => assertRemovable(dir, s, tmpBase, LIVE_WALK_SESSION), REFUSED, dir);

	it("plans the vault under the given vault name", () => {
		assert.equal(session.vault, path.join(root, "vault"));
	});

	it("allows the run's root and each listed child", () => {
		for (const dir of [root, ...CHILDREN.map((child) => path.join(root, child))]) {
			assert.doesNotThrow(() => assertRemovable(dir, session, tmpBase, LIVE_WALK_SESSION), dir);
		}
		assert.deepEqual(removableDirs(session, false, tmpBase, LIVE_WALK_SESSION), [root]);
		assert.deepEqual(removableDirs(session, true, tmpBase, LIVE_WALK_SESSION), [path.join(root, "profile")]);
	});

	it("refuses the home folder", () => {
		refuses(homedir());
	});

	it("refuses the repo root", () => {
		refuses(REPO);
	});

	it("refuses the golden folder", () => {
		refuses(golden);
	});

	it("refuses a path that walks out with ..", () => {
		refuses(path.join(root, "vault", "..", ".."));
		refuses(`${root}/vault/../..`);
		refuses(`${root}/home/../../golden`);
	});

	it("refuses a listed child that is a symbolic link leading outside the root", () => {
		rmSync(path.join(root, "vault"), { recursive: true });
		symlinkSync(golden, path.join(root, "vault"));
		refuses(path.join(root, "vault"));
	});

	it("refuses a root that is a symbolic link leading elsewhere", () => {
		const linked = path.join(tmpBase, "tomo-live-walk-linked");
		symlinkSync(golden, linked);
		const s = planSession(linked, LIVE_WALK_SESSION);
		refuses(linked, s);
		assert.throws(() => removableDirs(s, false, tmpBase, LIVE_WALK_SESSION), REFUSED);
	});

	it("refuses a root that is a symbolic link to another run's root", () => {
		const linked = path.join(tmpBase, "tomo-live-walk-linked");
		symlinkSync(root, linked);
		const s = planSession(linked, LIVE_WALK_SESSION);
		refuses(linked, s);
		refuses(path.join(linked, "home"), s);
	});

	it("refuses a missing path, an unlisted child and another run's root", () => {
		rmSync(path.join(root, "home"), { recursive: true });
		refuses(path.join(root, "home"));
		mkdirSync(path.join(root, "other"));
		refuses(path.join(root, "other"));
		const otherRun = path.join(tmpBase, "tomo-live-walk-other-run");
		mkdirSync(otherRun);
		refuses(otherRun);
	});

	it("refuses a root that is not directly under the temp dir or lacks the prefix", () => {
		const nested = path.join(golden, `tomo-live-walk-${RUN_ID}`);
		mkdirSync(nested);
		refuses(nested, planSession(nested, LIVE_WALK_SESSION));
		const unprefixed = path.join(tmpBase, `tomo-docs-shots-${RUN_ID}`);
		mkdirSync(unprefixed);
		refuses(unprefixed, planSession(unprefixed, LIVE_WALK_SESSION));
		for (const bad of [homedir(), REPO, golden]) refuses(bad, planSession(bad, LIVE_WALK_SESSION));
	});

	it("allows the root given with a trailing slash or as a relative path", () => {
		assert.doesNotThrow(() => assertRemovable(`${root}/`, session, tmpBase, LIVE_WALK_SESSION));
		const relative = path.relative(process.cwd(), root);
		assert.doesNotThrow(() => assertRemovable(relative, planSession(relative, LIVE_WALK_SESSION), tmpBase, LIVE_WALK_SESSION));
		assert.doesNotThrow(() => assertRemovable(path.join(relative, "home"), planSession(relative, LIVE_WALK_SESSION), tmpBase, LIVE_WALK_SESSION));
	});

	it("refuses a missing root", () => {
		const missing = path.join(tmpBase, "tomo-live-walk-missing");
		refuses(missing, planSession(missing, LIVE_WALK_SESSION));
	});

	it("with resolveLinks off compares paths as written, as docs-shots does", () => {
		const pathOnly = { ...LIVE_WALK_SESSION, resolveLinks: false };
		assert.throws(() => assertRemovable(`${root}/vault/../..`, session, tmpBase, pathOnly), REFUSED);
		rmSync(path.join(root, "vault"), { recursive: true });
		symlinkSync(golden, path.join(root, "vault"));
		assert.doesNotThrow(() => assertRemovable(path.join(root, "vault"), session, tmpBase, pathOnly));
	});

	it("checks against the real OS temp dir by default", () => {
		assert.throws(() => removableDirs(session, false, undefined, LIVE_WALK_SESSION), REFUSED);
	});

	it("deletes nothing when the root is a link to the golden folder", async () => {
		const linked = path.join(tmpBase, "tomo-live-walk-linked");
		symlinkSync(golden, linked);
		await assert.rejects(removeSession(planSession(linked, LIVE_WALK_SESSION), { tmpBase, session: LIVE_WALK_SESSION }), REFUSED);
		assert.equal(readFileSync(path.join(golden, "keep.md"), "utf8"), "golden");
	});

	it("removes the run's root", async () => {
		assert.deepEqual(await removeSession(session, { tmpBase, session: LIVE_WALK_SESSION }), [root]);
		assert.equal(existsSync(root), false);
		assert.equal(existsSync(golden), true);
	});
});

describe("session options validation", () => {
	const INVALID = /Invalid session option/;
	const s = planSession("/t/tomo-live-walk-x");
	const check = (options) => () => assertRemovable("/t/tomo-live-walk-x", s, "/t", options);

	it("keeps the defaults for keys given as undefined, but refuses an undefined resolveLinks", () => {
		assert.throws(check({ ...LIVE_WALK_SESSION, resolveLinks: undefined }), INVALID);
		const docsRoot = "/t/tomo-docs-shots-x";
		assert.doesNotThrow(() => assertRemovable(docsRoot, planSession(docsRoot), "/t", { rootPrefix: undefined, vaultName: undefined, removableChildren: undefined }));
		assert.throws(() => assertRemovable("/t/x", planSession("/t/x"), "/t", { rootPrefix: undefined }), /not a tomo-docs-shots-\* temp folder/);
		assert.equal(planSession(docsRoot, { vaultName: undefined }).vault, `${docsRoot}/Tomo-Demo`);
	});

	it("rejects a resolveLinks that is not a boolean", () => {
		for (const resolveLinks of ["true", 1, null, 0]) assert.throws(check({ ...LIVE_WALK_SESSION, resolveLinks }), INVALID, String(resolveLinks));
	});

	it("rejects a root prefix or vault name that is not a non-empty string", () => {
		for (const rootPrefix of ["", 7, null]) assert.throws(check({ ...LIVE_WALK_SESSION, rootPrefix }), INVALID, String(rootPrefix));
		for (const vaultName of ["", 7, null]) assert.throws(() => planSession("/t/r", { vaultName }), INVALID, String(vaultName));
	});

	it("rejects removable children that are not one plain path segment", () => {
		for (const child of ["..", ".", "", "a/b", "../x", "/abs", 3]) {
			assert.throws(check({ ...LIVE_WALK_SESSION, removableChildren: ["home", child] }), INVALID, String(child));
		}
		assert.throws(check({ ...LIVE_WALK_SESSION, removableChildren: "home" }), INVALID);
	});
});

describe("withObsidian with the live-walk options", () => {
	let root;

	beforeEach(() => {
		root = path.join(realTmpBase(), `tomo-live-walk-${RUN_ID}-${process.pid}-${Date.now()}`);
		for (const child of CHILDREN) mkdirSync(path.join(root, child), { recursive: true });
	});
	afterEach(() => rmSync(root, { recursive: true, force: true }));

	const unreachable = (name) => () => assert.fail(`${name} reached`);

	it("refuses a symbolic-link root before anything is registered with the emergency cleanup", async () => {
		const outside = realpathSync(mkdtempSync(path.join(tmpdir(), "tomo-live-walk-other-run-")));
		const linked = `${root}-linked`;
		try {
			symlinkSync(outside, linked);
			const deps = {
				spawn: unreachable("spawn"),
				freePort: unreachable("freePort"),
				removeDir: unreachable("removeDir"),
				emergency: { register: unreachable("register") },
			};
			await assert.rejects(withObsidian(planSession(linked, LIVE_WALK_SESSION), unreachable("body"), { deps, session: LIVE_WALK_SESSION }), REFUSED);
		} finally {
			rmSync(linked, { force: true });
			rmSync(outside, { recursive: true, force: true });
		}
	});

	it("registers the checked root with the emergency cleanup", async () => {
		const entries = [];
		const removed = [];
		const deps = {
			freePort: async () => {
				throw new Error("stop after registration");
			},
			removeDir: async (dir) => void removed.push(dir),
			emergency: {
				register(entry) {
					entries.push(entry);
					return () => undefined;
				},
			},
		};
		await assert.rejects(withObsidian(planSession(root, LIVE_WALK_SESSION), unreachable("body"), { deps, session: LIVE_WALK_SESSION }), /stop after registration/);
		assert.deepEqual(entries.map((entry) => entry.dirs), [[root]]);
		assert.deepEqual(removed, [root]);
	});
});
