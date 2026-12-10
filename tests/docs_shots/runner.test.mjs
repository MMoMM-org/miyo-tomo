// runner.test.mjs — pins the docs-shots run (scripts/docs-shots/shoot.mjs and
// lib/capture.mjs) without an Obsidian or a Python: the order of a run
// (arguments, host, temp root, builder, profile, Obsidian), the steps of one
// note picture, the atomic write that leaves a failed picture's file alone,
// the output lines and exit codes, `--keep`, and what an interrupt removes.
// Obsidian (withObsidian + the CDP page), the builder and the process are
// fakes; the files are real ones under the OS temp dir.
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, writeFileSync } from "node:fs";
import * as fsp from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { after, describe, it } from "node:test";

import { closeOverlaysSnippet, tmpPathFor } from "../../scripts/docs-shots/lib/capture.mjs";
import { createEmergencyCleanup } from "../../scripts/docs-shots/lib/emergency.mjs";
import { createTempRoot, removableDirs, removeSession, ROOT_PREFIX, writeProfile } from "../../scripts/docs-shots/lib/session.mjs";
import { cleanStateSnippet, lightThemeSnippet, loadShots, noteShownSnippet, openNoteSnippet, probeRegionSnippet } from "../../scripts/docs-shots/lib/shots.mjs";
import { builderCommand, run } from "../../scripts/docs-shots/shoot.mjs";

const TMP = realpathSync(tmpdir());
const BIN = "/fake/Obsidian.app/Contents/MacOS/Obsidian";
const note = (name, document) => ({ name, file: `docs/images/${name}.png`, page: "docs/workflows/x.md", document, view: "note", region: "note-content" });
const SHOTS = [note("alpha", "doc_a"), note("beta", "doc_b"), note("gamma", "doc_c")];
const DOCUMENTS = { doc_a: "100 Inbox/a.md", doc_b: "100 Inbox/b.md", doc_c: "100 Inbox/c.md", instructions_md: "100 Inbox/instructions.md" };
const RECT = { x: 300, y: 40, width: 880, height: 700 };
const png = (name) => Buffer.from(`PNG of ${name}`);

const madeDirs = [];
after(() => {
	for (const dir of madeDirs) rmSync(dir, { recursive: true, force: true });
});

/**
 * The Obsidian page: answers the harness's snippets and CDP calls and logs
 * them by name. `probes[path]` is the region probe of a note (a list is
 * answered one per probe), `absent` the notes the vault lacks, `neverShown`
 * the notes that never render, `captureError[path]` fails the screenshot.
 */
function fakePage({ probes = {}, absent = [], neverShown = [], captureError = {} } = {}) {
	const names = Object.fromEntries(SHOTS.map((shot) => [DOCUMENTS[shot.document], shot.name]));
	names[DOCUMENTS.instructions_md] = "instructions";
	const paths = Object.keys(names);
	const log = [];
	let current = null;
	const probeOf = (notePath) => {
		const probe = probes[notePath] ?? { found: true, rect: RECT, overflow: 0 };
		return Array.isArray(probe) ? (probe.length > 1 ? probe.shift() : probe[0]) : probe;
	};
	return {
		log,
		async evaluate(expression) {
			if (expression === closeOverlaysSnippet()) return log.push("close"), true;
			if (expression === lightThemeSnippet()) return log.push("light"), true;
			if (expression === cleanStateSnippet()) return log.push("clean"), true;
			if (expression === probeRegionSnippet("note-content")) return log.push("probe"), probeOf(current);
			for (const notePath of paths) {
				if (expression === openNoteSnippet(notePath)) {
					log.push(`open:${notePath}`);
					if (absent.includes(notePath)) return false;
					current = notePath;
					return true;
				}
				if (expression === noteShownSnippet(notePath)) {
					if (log.at(-1) !== `shown?:${notePath}`) log.push(`shown?:${notePath}`);
					return current === notePath && !neverShown.includes(notePath);
				}
			}
			throw new Error(`The fake page does not know this snippet: ${expression.slice(0, 80)}`);
		},
		async send(method, params) {
			if (method === "Emulation.setDeviceMetricsOverride") return log.push(`viewport:${params.width}x${params.height}@${params.deviceScaleFactor}`), {};
			if (method === "Input.dispatchMouseEvent") return log.push(`mouse:${params.type}:${params.x},${params.y}`), {};
			if (method === "Emulation.clearDeviceMetricsOverride") return log.push("clear"), {};
			if (method === "Page.captureScreenshot") {
				log.push(`capture:${params.format}:${JSON.stringify(params.clip)}`);
				if (captureError[current]) throw new Error(captureError[current]);
				return { data: png(names[current]).toString("base64") };
			}
			throw new Error(`The fake page does not know ${method}`);
		},
	};
}

/**
 * Everything `run` reaches, faked or pointed at temp dirs. The fake builder
 * writes the vault and its manifest; the fake withObsidian does what the real
 * one promises: registers its emergency entry, runs `fn`, removes the
 * session's dirs (only the profile with `keep`).
 */
function setup({ page = fakePage(), shots = SHOTS, builder = {}, env = {}, obsidianError = null, overrides = {} } = {}) {
	const repoRoot = mkdtempSync(path.join(TMP, "tomo-runner-test-repo-"));
	madeDirs.push(repoRoot);
	const out = [];
	const err = [];
	const calls = { builder: [], withObsidian: [], ownRemoved: [], syncRemoved: [], obsidianKilled: 0, roots: [] };
	const proc = Object.assign(new EventEmitter(), { pid: 4242, raised: [], kill: (pid, signal) => proc.raised.push([pid, signal]) });
	const emergency = createEmergencyCleanup(proc, (dir) => {
		calls.syncRemoved.push(dir);
		rmSync(dir, { recursive: true, force: true });
	});
	const times = [0, 12_340];
	const deps = {
		platform: "darwin",
		nodeVersion: "22.3.0",
		env: { OBSIDIAN_BIN: BIN, ...env },
		exists: (file) => file === BIN,
		repoRoot,
		stdout: (line) => out.push(line),
		stderr: (line) => err.push(line),
		now: () => (times.length > 1 ? times.shift() : times[0]),
		loadShots: () => shots,
		createTempRoot: async () => {
			const session = await createTempRoot();
			madeDirs.push(session.root);
			calls.roots.push(session);
			return session;
		},
		writeProfile,
		runBuilder: async (command) => {
			calls.builder.push(command);
			if (builder.during) await builder.during();
			if (builder.code !== undefined) return { code: builder.code, stderr: builder.stderr ?? "" };
			const vault = command.args.at(-1);
			await fsp.mkdir(vault);
			await fsp.writeFile(path.join(vault, ".docs-demo.json"), builder.manifest ?? JSON.stringify({ version: 1, documents: DOCUMENTS }));
			return { code: 0, stderr: "" };
		},
		withObsidian: async (session, fn, options) => {
			calls.withObsidian.push({ session, options, profileWritten: existsSync(session.registry) });
			const unregister = options.deps.emergency.register({ kill: () => calls.obsidianKilled++, dirs: removableDirs(session, options.keep) });
			try {
				if (obsidianError) throw new Error(obsidianError);
				return await fn({ session, cdp: page, port: 45_123, appVersion: "1.14.4", exited: new Promise(() => {}) });
			} finally {
				await removeSession(session, { keep: options.keep });
				unregister();
			}
		},
		removeDir: async (dir) => {
			calls.ownRemoved.push(dir);
			await fsp.rm(dir, { recursive: true, force: true });
		},
		emergency,
		pause: async () => {},
		...overrides,
	};
	const image = (name) => path.join(repoRoot, "docs", "images", `${name}.png`);
	const imageFiles = () => (existsSync(path.dirname(image("x"))) ? readdirSync(path.dirname(image("x"))).sort() : []);
	return { deps, out, err, calls, proc, emergency, page, repoRoot, image, imageFiles, root: () => calls.roots[0]?.root };
}

/** Puts a picture from an earlier run in place. */
function existingImage(t, name, bytes = "the picture of an earlier run") {
	mkdirSync(path.dirname(t.image(name)), { recursive: true });
	writeFileSync(t.image(name), bytes);
	return bytes;
}

describe("builderCommand", () => {
	it("is the venv Python of the repo on docs_demo.py build --out <vault>", () => {
		assert.deepEqual(builderCommand({}, "/tmp/r/Tomo-Demo", "/repo"), {
			command: "/repo/venv/bin/python",
			args: ["scripts/lib/docs_demo.py", "build", "--out", "/tmp/r/Tomo-Demo"],
			cwd: "/repo",
		});
	});

	it("takes DOCS_SHOTS_PYTHON instead: a bare name as it is, a path against the repo", () => {
		assert.equal(builderCommand({ DOCS_SHOTS_PYTHON: "python3" }, "/v", "/repo").command, "python3");
		assert.equal(builderCommand({ DOCS_SHOTS_PYTHON: "/opt/py/bin/python" }, "/v", "/repo").command, "/opt/py/bin/python");
		assert.equal(builderCommand({ DOCS_SHOTS_PYTHON: ".venv/bin/python" }, "/v", "/repo").command, "/repo/.venv/bin/python");
	});
});

describe("run: before Obsidian", () => {
	it("runs the builder once, into <root>/Tomo-Demo, and writes the profile before Obsidian starts", async () => {
		const t = setup();
		assert.equal(await run([], t.deps), 0);
		assert.equal(t.calls.builder.length, 1);
		assert.deepEqual(t.calls.builder[0].args, ["scripts/lib/docs_demo.py", "build", "--out", path.join(t.root(), "Tomo-Demo")]);
		assert.equal(t.calls.builder[0].command, path.join(t.repoRoot, "venv/bin/python"));
		assert.equal(t.calls.builder[0].cwd, t.repoRoot);
		assert.equal(path.dirname(t.root()), TMP);
		assert.ok(path.basename(t.root()).startsWith(ROOT_PREFIX));
		assert.equal(t.calls.withObsidian.length, 1);
		assert.equal(t.calls.withObsidian[0].profileWritten, true);
		assert.equal(t.calls.withObsidian[0].options.bin, BIN);
		assert.equal(t.calls.withObsidian[0].options.keep, false);
	});

	it("runs the builder with DOCS_SHOTS_PYTHON", async () => {
		const t = setup({ env: { DOCS_SHOTS_PYTHON: "python3.13" } });
		await run([], t.deps);
		assert.equal(t.calls.builder[0].command, "python3.13");
	});

	it("stops on a builder failure before Obsidian, shows its stderr, removes the root, exits 1", async () => {
		const t = setup({ builder: { code: 1, stderr: "docs_demo build: DemoBuildError: no such input\n" } });
		assert.equal(await run([], t.deps), 1);
		assert.equal(t.calls.withObsidian.length, 0);
		assert.match(t.err.join("\n"), /docs_demo build: DemoBuildError: no such input/);
		assert.equal(existsSync(t.root()), false);
		assert.equal(t.emergency.listenerCount(), 0);
		assert.deepEqual(t.out, []);
	});

	it("removes the whole root after a builder failure with --keep too, and names no kept vault", async () => {
		const t = setup({ builder: { code: 1, stderr: "boom" } });
		assert.equal(await run(["--keep"], t.deps), 1);
		assert.equal(existsSync(t.root()), false);
		assert.deepEqual(t.out, []);
	});

	it("says that the builder could not start or was killed when it left no exit code", async () => {
		const t = setup({ builder: { code: null, stderr: "Cannot run /repo/venv/bin/python: spawn ENOENT" } });
		assert.equal(await run([], t.deps), 1);
		assert.match(t.err.join("\n"), /The demo builder failed \(could not start or was killed\); no picture was taken\.\nCannot run \/repo\/venv\/bin\/python: spawn ENOENT/);
		assert.doesNotMatch(t.err.join("\n"), /null/);
		assert.equal(t.calls.withObsidian.length, 0);
	});

	it("names the exit code of a builder that failed", async () => {
		const t = setup({ builder: { code: 3, stderr: "boom" } });
		assert.equal(await run([], t.deps), 1);
		assert.match(t.err.join("\n"), /The demo builder failed \(exit 3\)/);
	});

	it("stops on a manifest whose documents are a list, removes the root, exits 1", async () => {
		const t = setup({ builder: { manifest: JSON.stringify({ version: 1, documents: ["100 Inbox/a.md"] }) } });
		assert.equal(await run([], t.deps), 1);
		assert.equal(t.calls.withObsidian.length, 0);
		assert.match(t.err.join("\n"), /\.docs-demo\.json: not a version 1 manifest/);
		assert.equal(existsSync(t.root()), false);
	});

	it("stops on a manifest it cannot read as version 1, removes the root, exits 1", async () => {
		const t = setup({ builder: { manifest: JSON.stringify({ version: 2, documents: {} }) } });
		assert.equal(await run([], t.deps), 1);
		assert.equal(t.calls.withObsidian.length, 0);
		assert.match(t.err.join("\n"), /\.docs-demo\.json/);
		assert.equal(existsSync(t.root()), false);
	});

	it("removes the root when the profile cannot be written, exits 1", async () => {
		const t = setup({
			overrides: {
				writeProfile: async () => {
					throw new Error("disk full");
				},
			},
		});
		assert.equal(await run([], t.deps), 1);
		assert.equal(t.calls.withObsidian.length, 0);
		assert.match(t.err.join("\n"), /disk full/);
		assert.equal(existsSync(t.root()), false);
		assert.equal(t.emergency.listenerCount(), 0);
	});

	it("exits 2 on an unknown --only name with the registered names, and creates no temp root", async () => {
		const t = setup();
		assert.equal(await run(["--only", "alpha,nope"], t.deps), 2);
		assert.match(t.err.join("\n"), /Unknown picture "nope"\. Registered names: alpha, beta, gamma/);
		assert.equal(t.calls.roots.length, 0);
		assert.equal(t.calls.builder.length, 0);
		assert.equal(t.calls.withObsidian.length, 0);
	});

	it("exits 2 on an unknown argument and creates nothing", async () => {
		const t = setup();
		assert.equal(await run(["--fast"], t.deps), 2);
		assert.match(t.err.join("\n"), /Usage: node scripts\/docs-shots\/shoot\.mjs/);
		assert.equal(t.calls.roots.length, 0);
	});

	it("exits 2 on a wrong host, names what is missing, and creates nothing", async () => {
		const t = setup({ overrides: { platform: "linux", exists: () => false } });
		assert.equal(await run([], t.deps), 2);
		assert.match(t.err.join("\n"), /a macOS host \(this is linux\)/);
		assert.match(t.err.join("\n"), /Obsidian at /);
		assert.equal(t.calls.roots.length, 0);
		assert.equal(t.calls.builder.length, 0);
	});

	it("reports an Obsidian that cannot be used and exits 1, without removing anything itself", async () => {
		const t = setup({ obsidianError: "Obsidian opened /elsewhere, not the demo vault" });
		assert.equal(await run([], t.deps), 1);
		assert.deepEqual(t.err, ["Obsidian run failed: Obsidian opened /elsewhere, not the demo vault"]);
		assert.deepEqual(t.calls.ownRemoved, []);
		assert.deepEqual(t.imageFiles(), []);
		assert.deepEqual(t.out, []);
	});

	it("still says what was written when Obsidian fails after the pictures, and exits 1", async () => {
		const t = setup({
			overrides: {
				withObsidian: async (session, fn) => {
					await fn({ session, cdp: t.page });
					throw new Error("EBUSY: resource busy or locked, rmdir");
				},
			},
		});
		assert.equal(await run(["--only", "alpha"], t.deps), 1);
		assert.deepEqual(t.err, ["Obsidian run failed: EBUSY: resource busy or locked, rmdir"]);
		assert.deepEqual(t.out, ["✓ alpha → docs/images/alpha.png", "1 written, 0 failed in 12.3 s"]);
		assert.deepEqual(readFileSync(t.image("alpha")), png("alpha"));
	});
});

describe("run: the pictures", () => {
	it("takes a note picture as open → wait → normalise → probe → capture, then clears the viewport", async () => {
		const t = setup();
		assert.equal(await run(["--only", "alpha"], t.deps), 0);
		assert.deepEqual(t.page.log, [
			"close",
			"open:100 Inbox/a.md",
			"shown?:100 Inbox/a.md",
			"viewport:1200x900@1",
			"light",
			"clean",
			"mouse:mouseMoved:1,1",
			"probe",
			`capture:png:${JSON.stringify({ ...RECT, scale: 1 })}`,
			"clear",
		]);
	});

	it("writes the PNG bytes to the registered file through <dir>/.<name>.tmp and a rename", async () => {
		const ops = [];
		const fs = {
			mkdir: fsp.mkdir,
			rm: fsp.rm,
			writeFile: async (file, data) => {
				ops.push(`write:${file}`);
				await fsp.writeFile(file, data);
			},
			rename: async (from, to) => {
				ops.push(`rename:${from}→${to}:${readFileSync(from).equals(png("alpha"))}`);
				await fsp.rename(from, to);
			},
		};
		const t = setup({ overrides: { fs } });
		assert.equal(await run(["--only", "alpha"], t.deps), 0);
		const tmp = path.join(t.repoRoot, "docs", "images", ".alpha.png.tmp");
		assert.equal(tmpPathFor(t.image("alpha")), tmp);
		assert.deepEqual(ops, [`write:${tmp}`, `rename:${tmp}→${t.image("alpha")}:true`]);
		assert.deepEqual(readFileSync(t.image("alpha")), png("alpha"));
		assert.deepEqual(t.imageFiles(), ["alpha.png"]);
	});

	it("takes the selected pictures in registry order and replaces existing files", async () => {
		const t = setup();
		existingImage(t, "beta");
		assert.equal(await run([], t.deps), 0);
		for (const name of ["alpha", "beta", "gamma"]) assert.deepEqual(readFileSync(t.image(name)), png(name));
		assert.deepEqual(t.imageFiles(), ["alpha.png", "beta.png", "gamma.png"]);
		assert.deepEqual(t.out.slice(0, 3), ["✓ alpha → docs/images/alpha.png", "✓ beta → docs/images/beta.png", "✓ gamma → docs/images/gamma.png"]);
		assert.deepEqual(t.page.log.filter((entry) => entry.startsWith("open:")), ["open:100 Inbox/a.md", "open:100 Inbox/b.md", "open:100 Inbox/c.md"]);
	});

	it("captures only the pictures --only names", async () => {
		const t = setup();
		assert.equal(await run(["--only", "gamma,alpha"], t.deps), 0);
		assert.deepEqual(t.imageFiles(), ["alpha.png", "gamma.png"]);
		assert.deepEqual(t.page.log.filter((entry) => entry.startsWith("open:")), ["open:100 Inbox/a.md", "open:100 Inbox/c.md"]);
		assert.equal(t.out.at(-1), "2 written, 0 failed in 12.3 s");
	});

	it("grows the viewport by the hidden overflow plus 24 px and probes again before the capture", async () => {
		const grown = { found: true, rect: { ...RECT, height: 824 }, overflow: 0 };
		const t = setup({ page: fakePage({ probes: { "100 Inbox/a.md": [{ found: true, rect: RECT, overflow: 100 }, grown] } }) });
		assert.equal(await run(["--only", "alpha"], t.deps), 0);
		assert.deepEqual(t.page.log.slice(6), ["mouse:mouseMoved:1,1", "probe", "viewport:1200x1024@1", "probe", `capture:png:${JSON.stringify({ ...grown.rect, scale: 1 })}`, "clear"]);
	});

	it("never grows the viewport past 2000 px", async () => {
		const t = setup({ page: fakePage({ probes: { "100 Inbox/a.md": { found: true, rect: RECT, overflow: 9000 } } }) });
		assert.equal(await run(["--only", "alpha"], t.deps), 0);
		assert.deepEqual(t.page.log.filter((entry) => entry.startsWith("viewport:")), ["viewport:1200x900@1", "viewport:1200x2000@1"]);
	});

	it("leaves the file of a failed capture byte-identical, prints the reason, takes the others, exits 1", async () => {
		const t = setup({ page: fakePage({ captureError: { "100 Inbox/b.md": "Page.captureScreenshot timed out after 20000 ms" } }) });
		const before = existingImage(t, "beta");
		assert.equal(await run([], t.deps), 1);
		assert.equal(readFileSync(t.image("beta"), "utf8"), before);
		assert.deepEqual(t.imageFiles(), ["alpha.png", "beta.png", "gamma.png"]);
		assert.deepEqual(readFileSync(t.image("gamma")), png("gamma"));
		assert.deepEqual(t.out, [
			"✓ alpha → docs/images/alpha.png",
			"✗ beta: Page.captureScreenshot timed out after 20000 ms",
			"✓ gamma → docs/images/gamma.png",
			"2 written, 1 failed in 12.3 s",
		]);
		assert.equal(t.page.log.filter((entry) => entry === "clear").length, 3);
	});

	it("fails a picture whose region is missing, without a capture", async () => {
		const t = setup({ page: fakePage({ probes: { "100 Inbox/a.md": { found: false, rect: { x: 0, y: 0, width: 0, height: 0 }, overflow: 0 } } }) });
		const before = existingImage(t, "alpha");
		assert.equal(await run(["--only", "alpha"], t.deps), 1);
		assert.equal(t.out[0], '✗ alpha: Region "note-content" not found');
		assert.equal(readFileSync(t.image("alpha"), "utf8"), before);
		assert.deepEqual(t.page.log.filter((entry) => entry.startsWith("capture")), []);
		assert.equal(t.page.log.at(-1), "clear");
	});

	it("fails a picture whose note the vault lacks", async () => {
		const t = setup({ page: fakePage({ absent: ["100 Inbox/a.md"] }) });
		assert.equal(await run(["--only", "alpha,beta"], t.deps), 1);
		assert.equal(t.out[0], "✗ alpha: No note at 100 Inbox/a.md in the demo vault");
		assert.equal(t.out[1], "✓ beta → docs/images/beta.png");
	});

	it("fails a picture whose document the manifest lacks", async () => {
		const t = setup({ builder: { manifest: JSON.stringify({ version: 1, documents: { doc_b: "100 Inbox/b.md" } }) } });
		assert.equal(await run(["--only", "alpha,beta"], t.deps), 1);
		assert.equal(t.out[0], '✗ alpha: The demo vault\'s manifest has no "doc_a" document');
		assert.equal(t.out[1], "✓ beta → docs/images/beta.png");
		assert.equal(t.out[2], "1 written, 1 failed in 12.3 s");
	});

	it("fails a picture whose note does not render within the step timeout", async () => {
		const t = setup({ page: fakePage({ neverShown: ["100 Inbox/a.md"] }), overrides: { stepTimeoutMs: 30 } });
		assert.equal(await run(["--only", "alpha"], t.deps), 1);
		assert.match(t.out[0], /^✗ alpha: Timed out after 30 ms waiting for 100 Inbox\/a\.md in reading view$/);
		assert.deepEqual(t.imageFiles(), []);
	});

	it("removes the .tmp file when the rename fails and leaves the existing file alone", async () => {
		const fs = {
			mkdir: fsp.mkdir,
			rm: fsp.rm,
			writeFile: fsp.writeFile,
			rename: async () => {
				throw new Error("EXDEV: cross-device link");
			},
		};
		const t = setup({ overrides: { fs } });
		const before = existingImage(t, "alpha");
		assert.equal(await run(["--only", "alpha"], t.deps), 1);
		assert.equal(t.out[0], "✗ alpha: EXDEV: cross-device link");
		assert.deepEqual(t.imageFiles(), ["alpha.png"]);
		assert.equal(readFileSync(t.image("alpha"), "utf8"), before);
	});

	it("fails the Hashi preview with its reason and takes the note pictures of the registry", async () => {
		const registry = loadShots();
		const documents = Object.fromEntries(registry.map((shot) => [shot.document, DOCUMENTS.doc_a]));
		const t = setup({ shots: registry, builder: { manifest: JSON.stringify({ version: 1, documents }) } });
		assert.equal(await run([], t.deps), 1);
		assert.deepEqual(t.out.filter((line) => line.startsWith("✗")), ['✗ inbox-hashi-preview: No capture for the view "hashi-preview" yet']);
		assert.equal(t.out.filter((line) => line.startsWith("✓")).length, registry.length - 1);
		assert.equal(t.out.at(-1), `${registry.length - 1} written, 1 failed in 12.3 s`);
		assert.equal(existsSync(t.image("inbox-hashi-preview")), false);
	});
});

describe("run: cleanup and --keep", () => {
	it("leaves the removal after a normal run to withObsidian: the root is gone, nothing is registered", async () => {
		const t = setup();
		assert.equal(await run([], t.deps), 0);
		assert.equal(existsSync(t.root()), false);
		assert.deepEqual(t.calls.ownRemoved, []);
		assert.deepEqual(t.calls.syncRemoved, []);
		assert.equal(t.emergency.listenerCount(), 0);
		assert.equal(t.out.some((line) => line.includes(t.root())), false);
	});

	it("with --keep prints the absolute <root>/Tomo-Demo path, and that directory still exists", async () => {
		const t = setup();
		assert.equal(await run(["--keep", "--only", "alpha"], t.deps), 0);
		const vault = path.join(t.root(), "Tomo-Demo");
		assert.ok(path.isAbsolute(vault));
		assert.ok(t.out.includes(`Demo vault kept: ${vault}`));
		assert.equal(t.calls.withObsidian[0].options.keep, true);
		assert.equal(existsSync(path.join(vault, ".docs-demo.json")), true);
		assert.equal(existsSync(path.join(t.root(), "profile")), false);
	});

	it("on SIGINT during a write removes the .tmp file, kills Obsidian, removes the root and re-raises", async () => {
		const seen = {};
		const fs = {
			mkdir: fsp.mkdir,
			rm: fsp.rm,
			rename: fsp.rename,
			writeFile: async (file, data) => {
				await fsp.writeFile(file, data);
				seen.tmpWritten = existsSync(file);
				t.proc.emit("SIGINT", "SIGINT");
				seen.tmpAfter = existsSync(file);
				seen.rootAfter = existsSync(t.root());
			},
		};
		const t = setup({ overrides: { fs } });
		await run(["--only", "alpha"], t.deps);
		assert.deepEqual(seen, { tmpWritten: true, tmpAfter: false, rootAfter: false });
		assert.equal(t.calls.obsidianKilled, 1);
		assert.deepEqual(t.calls.syncRemoved, [t.root()]);
		assert.deepEqual(t.proc.raised, [[4242, "SIGINT"]]);
		assert.deepEqual(t.imageFiles(), []);
	});

	it("holds no emergency entry of its own while Obsidian runs, nor one for a written picture", async () => {
		const t = setup({
			overrides: {
				withObsidian: async (session, fn) => {
					const result = await fn({ session, cdp: t.page });
					t.proc.emit("SIGINT", "SIGINT");
					return result;
				},
			},
		});
		await run(["--only", "alpha"], t.deps);
		assert.deepEqual(readFileSync(t.image("alpha")), png("alpha"));
		assert.deepEqual(t.proc.raised, []);
	});

	it("on SIGINT while the builder runs removes the root, stops the builder and re-raises", async () => {
		const seen = {};
		const t = setup({
			builder: {
				during: async () => {
					seen.rootBefore = existsSync(t.root());
					seen.abortedBefore = t.calls.builder[0].signal.aborted;
					t.proc.emit("SIGINT", "SIGINT");
					seen.rootAfter = existsSync(t.root());
					seen.abortedAfter = t.calls.builder[0].signal.aborted;
				},
				code: 130,
			},
		});
		await run([], t.deps);
		assert.deepEqual(seen, { rootBefore: true, abortedBefore: false, rootAfter: false, abortedAfter: true });
		assert.deepEqual(t.calls.syncRemoved, [t.root()]);
		assert.deepEqual(t.proc.raised, [[4242, "SIGINT"]]);
		assert.equal(t.calls.withObsidian.length, 0);
	});

	// A half-built vault is nothing to keep: the same as after a builder failure.
	it("on SIGINT while the builder runs removes the whole root with --keep too", async () => {
		const seen = {};
		const t = setup({
			builder: {
				during: async () => {
					mkdirSync(path.join(t.root(), "Tomo-Demo"));
					t.proc.emit("SIGINT", "SIGINT");
					seen.rootAfter = existsSync(t.root());
				},
				code: 130,
			},
		});
		await run(["--keep"], t.deps);
		assert.deepEqual(seen, { rootAfter: false });
		assert.deepEqual(t.calls.syncRemoved, [t.root()]);
		assert.deepEqual(t.out, []);
	});

	it("with --keep lets go of the whole root once Obsidian took over: an interrupt then leaves the vault", async () => {
		const t = setup({
			overrides: {
				withObsidian: async () => {
					await Promise.resolve();
					t.proc.emit("SIGINT", "SIGINT");
					return { written: [], failed: [] };
				},
			},
		});
		await run(["--keep"], t.deps);
		assert.deepEqual(t.calls.syncRemoved, []);
		assert.equal(existsSync(path.join(t.root(), "Tomo-Demo", ".docs-demo.json")), true);
	});
});
