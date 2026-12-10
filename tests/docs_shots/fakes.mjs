// fakes.mjs — the stand-ins the docs-shots run tests share (runner.test.mjs,
// hashi.test.mjs): the Obsidian page behind CDP, everything `run` reaches
// (builder, withObsidian, process, clock) and the GitHub download. It exists
// so that no test starts an Obsidian or a Python or reaches the network; the
// files are real ones under the OS temp dir. Not a test file itself (the
// runner picks up `*.test.mjs` only).
import { EventEmitter } from "node:events";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, realpathSync, rmSync, writeFileSync } from "node:fs";
import * as fsp from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";

import { closeOverlaysSnippet } from "../../scripts/docs-shots/lib/capture.mjs";
import { createEmergencyCleanup } from "../../scripts/docs-shots/lib/emergency.mjs";
import { commandRegisteredSnippet, HASHI_ASSETS, HASHI_ID, HASHI_RELEASE_URL, previewShownSnippet, previewStateSnippet, runCommandSnippet } from "../../scripts/docs-shots/lib/hashi.mjs";
import { createTempRoot, removableDirs, removeSession, writeProfile } from "../../scripts/docs-shots/lib/session.mjs";
import { cleanStateSnippet, lightThemeSnippet, noteShownSnippet, openNoteSnippet, probeRegionSnippet } from "../../scripts/docs-shots/lib/shots.mjs";

export const TMP = realpathSync(tmpdir());
export const BIN = "/fake/Obsidian.app/Contents/MacOS/Obsidian";
const note = (name, document) => ({ name, file: `docs/images/${name}.png`, page: "docs/workflows/x.md", document, view: "note", region: "note-content" });
export const SHOTS = [note("alpha", "doc_a"), note("beta", "doc_b"), note("gamma", "doc_c")];
export const HASHI_SHOT = { name: "hashi", file: "docs/images/hashi.png", page: "docs/workflows/x.md", document: "instructions_md", view: "hashi-preview", region: "modal" };
export const DOCUMENTS = { doc_a: "100 Inbox/a.md", doc_b: "100 Inbox/b.md", doc_c: "100 Inbox/c.md", instructions_md: "100 Inbox/instructions.md" };
export const RECT = { x: 300, y: 40, width: 880, height: 700 };
export const MODAL_RECT = { x: 350, y: 220, width: 500, height: 360 };
const HASHI_MANIFEST = { id: HASHI_ID, name: "MiYo Tomo Hashi", version: "0.33.4", minAppVersion: "1.14.4" };
export const png = (name) => Buffer.from(`PNG of ${name}`);

const madeDirs = [];
/** Removes every temp dir the fakes made; each test file calls it in `after`. */
export function removeMadeDirs() {
	for (const dir of madeDirs) rmSync(dir, { recursive: true, force: true });
}

/**
 * The Obsidian page: answers the harness's snippets and CDP calls and logs
 * them by name (`log`), and keeps every evaluated snippet (`evaluated`) and
 * key event (`keys`). `probes[path]` is the region probe of a note (a list is
 * answered one per probe), `absent` the notes the vault lacks, `neverShown`
 * the notes that never render, `captureError[path]` fails the screenshot
 * (`captureError.modal` the one of the Hashi preview).
 * `hashi`: `registered` (the command exists), `preview` (the command brings
 * the preview up), `escapeCloses` (Escape cancels the preview into the
 * summary), `summaryCloses` (Escape closes the summary), `probe` (the modal
 * region's probe) and the hooks `onOpen(path)`, `onCommand()`, `onEscape()`.
 */
export function fakePage({ probes = {}, absent = [], neverShown = [], captureError = {}, hashi = {} } = {}) {
	const { registered = true, preview = true, escapeCloses = true, summaryCloses = true, probe: modalProbe = { found: true, rect: MODAL_RECT, overflow: 0 } } = hashi;
	const names = Object.fromEntries(SHOTS.map((shot) => [DOCUMENTS[shot.document], shot.name]));
	names[DOCUMENTS.instructions_md] = "instructions";
	const paths = Object.keys(names);
	const log = [];
	const evaluated = [];
	const keys = [];
	let current = null;
	// Hashi's modal as ExecutionModal.handleEsc drives it: Escape cancels the preview into the summary, Escape there closes it.
	let modal = "closed";
	const once = (entry) => {
		if (log.at(-1) !== entry) log.push(entry);
	};
	const probeOf = (notePath) => {
		const probe = probes[notePath] ?? { found: true, rect: RECT, overflow: 0 };
		return Array.isArray(probe) ? (probe.length > 1 ? probe.shift() : probe[0]) : probe;
	};
	return {
		log,
		evaluated,
		keys,
		async evaluate(expression) {
			evaluated.push(expression);
			if (expression === closeOverlaysSnippet()) return log.push("close"), true;
			if (expression === lightThemeSnippet()) return log.push("light"), true;
			if (expression === cleanStateSnippet()) return log.push("clean"), true;
			if (expression === probeRegionSnippet("note-content")) return log.push("probe"), probeOf(current);
			if (expression === probeRegionSnippet("modal")) return log.push("probe:modal"), modal !== "closed" ? modalProbe : { found: false, rect: { x: 0, y: 0, width: 0, height: 0 }, overflow: 0 };
			if (expression === commandRegisteredSnippet()) return once("command?"), registered;
			if (expression === runCommandSnippet()) {
				log.push("run-command");
				hashi.onCommand?.();
				modal = preview ? "preview" : "closed";
				return true;
			}
			if (expression === previewShownSnippet()) return once("preview?"), modal === "preview";
			if (expression === previewStateSnippet()) return once("state?"), modal === "preview" ? "open" : modal;
			for (const notePath of paths) {
				if (expression === openNoteSnippet(notePath)) {
					log.push(`open:${notePath}`);
					if (absent.includes(notePath)) return false;
					hashi.onOpen?.(notePath);
					current = notePath;
					return true;
				}
				if (expression === noteShownSnippet(notePath)) {
					once(`shown?:${notePath}`);
					return current === notePath && !neverShown.includes(notePath);
				}
			}
			throw new Error(`The fake page does not know this snippet: ${expression.slice(0, 80)}`);
		},
		async send(method, params) {
			if (method === "Emulation.setDeviceMetricsOverride") return log.push(`viewport:${params.width}x${params.height}@${params.deviceScaleFactor}`), {};
			if (method === "Input.dispatchMouseEvent") return log.push(`mouse:${params.type}:${params.x},${params.y}`), {};
			if (method === "Emulation.clearDeviceMetricsOverride") return log.push("clear"), {};
			if (method === "Input.dispatchKeyEvent") {
				keys.push(params);
				log.push(`key:${params.type}:${params.key}`);
				if (params.type === "keyDown" && params.key === "Escape") {
					hashi.onEscape?.();
					if (modal === "preview" && escapeCloses) modal = "summary";
					else if (modal === "summary" && summaryCloses) modal = "closed";
				}
				return {};
			}
			if (method === "Page.captureScreenshot") {
				log.push(`capture:${params.format}:${JSON.stringify(params.clip)}`);
				const failure = modal !== "closed" ? captureError.modal : captureError[current];
				if (failure) throw new Error(failure);
				return { data: png(modal !== "closed" ? "the hashi preview" : names[current]).toString("base64") };
			}
			throw new Error(`The fake page does not know ${method}`);
		},
	};
}

/**
 * GitHub's release download: answers the three asset URLs and keeps every
 * call (`calls`: `{ url, init }`). `manifest` replaces fields of the
 * downloaded manifest.json, `status[asset]` answers that HTTP status,
 * `reject[asset]` rejects with that message, `hang` lists assets that only
 * end when the request's signal aborts.
 */
export function fakeHashiFetch({ manifest = {}, status = {}, reject = {}, hang = [] } = {}) {
	const bodies = { "main.js": "/* hashi main */", "manifest.json": JSON.stringify({ ...HASHI_MANIFEST, ...manifest }), "styles.css": ".hashi-execution-modal-body { max-height: 50vh; }" };
	const calls = [];
	const fetch = async (url, init) => {
		calls.push({ url, init });
		const asset = HASHI_ASSETS.find((name) => url === HASHI_RELEASE_URL + name);
		if (asset === undefined) throw new Error(`The fake download does not know ${url}`);
		if (reject[asset]) throw new TypeError(reject[asset]);
		if (hang.includes(asset)) {
			// Like an open socket: the timer of AbortSignal.timeout alone does not keep Node running.
			const open = setInterval(() => {}, 1000);
			return new Promise((_, fail) => init.signal.addEventListener("abort", () => (clearInterval(open), fail(init.signal.reason))));
		}
		const code = status[asset] ?? 200;
		return { ok: code >= 200 && code < 300, status: code, arrayBuffer: async () => new TextEncoder().encode(bodies[asset]).buffer };
	};
	fetch.calls = calls;
	fetch.bodies = bodies;
	return fetch;
}

/**
 * Everything `run` reaches, faked or pointed at temp dirs. The fake builder
 * writes the vault, its manifest and (with the default manifest) its
 * documents; the fake withObsidian does what the real one promises: registers
 * its emergency entry, runs `fn`, removes the session's dirs (only the
 * profile with `keep`). `fetch` fails a test that reaches it unasked.
 */
export function setup({ page = fakePage(), shots = SHOTS, builder = {}, env = {}, obsidianError = null, overrides = {} } = {}) {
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
			if (builder.manifest === undefined) {
				for (const document of Object.values(DOCUMENTS)) {
					await fsp.mkdir(path.dirname(path.join(vault, document)), { recursive: true });
					await fsp.writeFile(path.join(vault, document), `# ${document}\n`);
				}
			}
			return { code: 0, stderr: "" };
		},
		withObsidian: async (session, fn, options) => {
			const pluginDir = path.join(session.vault, ".obsidian", "plugins", HASHI_ID);
			calls.withObsidian.push({ session, options, profileWritten: existsSync(session.registry), hashiFiles: existsSync(pluginDir) ? readdirSync(pluginDir).sort() : null });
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
		fetch: async (url) => {
			throw new Error(`A test reached the network unasked: ${url}`);
		},
		...overrides,
	};
	const image = (name) => path.join(repoRoot, "docs", "images", `${name}.png`);
	const imageFiles = () => (existsSync(path.dirname(image("x"))) ? readdirSync(path.dirname(image("x"))).sort() : []);
	return { deps, out, err, calls, proc, emergency, page, repoRoot, image, imageFiles, root: () => calls.roots[0]?.root, vault: () => calls.roots[0]?.vault };
}

/** Puts a picture from an earlier run in place. */
export function existingImage(t, name, bytes = "the picture of an earlier run") {
	mkdirSync(path.dirname(t.image(name)), { recursive: true });
	writeFileSync(t.image(name), bytes);
	return bytes;
}
