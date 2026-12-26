// hashi.mjs — what the one picture of Hashi's preview needs beyond a note
// picture: the Hashi users install (the latest GitHub release, downloaded
// into the temp demo vault on every run, never the local checkout), the page
// snippets that bring its preview up and tell when it is gone, and the proof
// that looking at the preview changed nothing in the vault. It exists so that
// the only network access of a docs-shots run, and the only plugin that could
// write to the vault, sit in one small file. The preview is only ever closed
// with Escape keys; nothing here can press its Execute button.

import { mkdir, readdir, stat, writeFile } from "node:fs/promises";
import path from "node:path";

export const HASHI_ID = "miyo-tomo-hashi";
/** Hashi's palette command "Execute instructions document"; in confirm mode it opens the preview first. */
export const HASHI_COMMAND = `${HASHI_ID}:execute-instructions-document`;
export const HASHI_RELEASE_URL = "https://github.com/MMoMM-org/miyo-tomo-hashi/releases/latest/download/";
export const HASHI_ASSETS = ["main.js", "manifest.json", "styles.css"];
/** The longest one asset may take. */
export const FETCH_TIMEOUT_MS = 30_000;
/**
 * The settings the picture needs, over Hashi's defaults: no Tomo instance
 * chosen, no IDE bridge (it would open a port), the preview before anything
 * is executed, and the inbox folder (the demo vault's and the live-walk
 * golden's `100 Inbox`), where Hashi lists the sets it can execute.
 */
export const HASHI_DATA = { chosenInstanceName: null, ideBridgeEnabled: false, executionMode: "confirm", tomoInboxFolder: "100 Inbox" };

const OBSIDIAN_DIR = ".obsidian";
const DOTTED_NUMBER = /^\d+(\.\d+)*$/;

const reason = (error) => (error instanceof Error ? error.message : String(error));

const INTERRUPTED = "the run was interrupted";

async function download(asset, fetch, timeoutMs, signal) {
	const timeout = AbortSignal.timeout(timeoutMs);
	try {
		const response = await fetch(HASHI_RELEASE_URL + asset, { redirect: "follow", signal: signal ? AbortSignal.any([signal, timeout]) : timeout });
		if (!response.ok) throw new Error(`HTTP ${response.status}`);
		return Buffer.from(await response.arrayBuffer());
	} catch (error) {
		if (signal?.aborted) throw new Error(`${asset}: ${INTERRUPTED}`);
		throw new Error(`${asset}: ${error?.name === "TimeoutError" ? `no answer within ${timeoutMs} ms` : reason(error)}`);
	}
}

/** `{ version, minAppVersion }` of a downloaded manifest.json; throws on one the run cannot rely on. */
function readManifest(bytes) {
	let manifest;
	try {
		manifest = JSON.parse(bytes.toString("utf8"));
	} catch (error) {
		throw new Error(`manifest.json: not a JSON document (${reason(error)})`);
	}
	if (manifest?.id !== HASHI_ID) throw new Error(`manifest.json: the plugin id is ${JSON.stringify(manifest?.id)}, not "${HASHI_ID}"`);
	const { version, minAppVersion } = manifest;
	if (typeof version !== "string" || version.trim() === "") throw new Error(`manifest.json: no usable "version" (${JSON.stringify(version)})`);
	// A value like "1.x" would compare as NaN and let any Obsidian pass.
	if (typeof minAppVersion !== "string" || !DOTTED_NUMBER.test(minAppVersion)) throw new Error(`manifest.json: no usable "minAppVersion" (${JSON.stringify(minAppVersion)})`);
	return { version, minAppVersion };
}

/**
 * Downloads the latest Hashi release into `vault` and enables it: the three
 * assets and the settings ({@link HASHI_DATA}) in
 * `.obsidian/plugins/miyo-tomo-hashi/`, the plugin listed in
 * `.obsidian/community-plugins.json`. Resolves `{ version, minAppVersion }`
 * from the downloaded manifest.json. Throws naming the asset when a download
 * fails or takes longer than `timeoutMs`, or the manifest is unusable; the
 * vault is written to only after all three assets arrived. Once `signal`
 * aborts (the run was interrupted, its temp root is being removed) the
 * downloads stop and nothing more is written: it throws instead.
 *
 * @param {string} vault
 * @param {{ fetch?: typeof fetch, timeoutMs?: number, signal?: AbortSignal }} [options]
 */
export async function installHashi(vault, { fetch = globalThis.fetch, timeoutMs = FETCH_TIMEOUT_MS, signal } = {}) {
	const files = await Promise.all(HASHI_ASSETS.map((asset) => download(asset, fetch, timeoutMs, signal)));
	const installed = readManifest(files[HASHI_ASSETS.indexOf("manifest.json")]);
	const pluginDir = path.join(vault, OBSIDIAN_DIR, "plugins", HASHI_ID);
	const writes = [
		() => mkdir(pluginDir, { recursive: true }),
		...HASHI_ASSETS.map((asset, index) => () => writeFile(path.join(pluginDir, asset), files[index])),
		() => writeFile(path.join(pluginDir, "data.json"), `${JSON.stringify(HASHI_DATA, null, 2)}\n`, "utf8"),
		() => writeFile(path.join(vault, OBSIDIAN_DIR, "community-plugins.json"), `${JSON.stringify([HASHI_ID])}\n`, "utf8"),
	];
	for (const write of writes) {
		// An interrupt removes the temp root; a write after it would bring the root back.
		if (signal?.aborted) throw new Error(`not installed: ${INTERRUPTED}`);
		await write();
	}
	return installed;
}

/** Every file of `vault` outside `.obsidian/`: vault-relative path → its mtime and size. */
export async function snapshotVault(vault) {
	const files = new Map();
	const walk = async (dir) => {
		for (const entry of await readdir(dir, { withFileTypes: true })) {
			const full = path.join(dir, entry.name);
			if (dir === vault && entry.name === OBSIDIAN_DIR) continue;
			if (entry.isDirectory()) {
				await walk(full);
				continue;
			}
			const info = await stat(full);
			files.set(path.relative(vault, full).split(path.sep).join("/"), `${info.mtimeMs}:${info.size}`);
		}
	};
	await walk(vault);
	return files;
}

/** The paths that changed, appeared or vanished between two {@link snapshotVault}s, sorted. */
export function changedPaths(before, after) {
	const changed = [...before.keys()].filter((file) => after.get(file) !== before.get(file));
	for (const file of after.keys()) if (!before.has(file)) changed.push(file);
	return changed.sort();
}

const COMMAND = JSON.stringify(HASHI_COMMAND);
/** The element Hashi marks: its modal's content element (Hashi's previewView.ts). */
const PREVIEW = ".modal-container .hashi-execution-modal";

/** True once Hashi has loaded and registered its command. */
export function commandRegisteredSnippet() {
	return `typeof app !== "undefined" && !!app.commands?.commands?.[${COMMAND}]`;
}

/** Runs the command on the active note; false when Obsidian has no such command. */
export function runCommandSnippet() {
	return `app.commands.executeCommandById(${COMMAND}) !== false`;
}

/** True once the preview has rendered its action list (the modal is blank while Hashi prepares). */
export function previewShownSnippet() {
	return `!!document.querySelector("${PREVIEW} .hashi-execution-modal-body")`;
}

/**
 * Where Hashi's modal stands: `"closed"` (no Hashi modal left), `"summary"`
 * (its "Run complete" view, known by the stats line only that view has) or
 * `"open"` (anything else: the preview, or the modal still blank).
 */
export function previewStateSnippet() {
	return `(() => {
		const modal = [...document.querySelectorAll("${PREVIEW}")].pop();
		if (!modal) return "closed";
		return modal.querySelector(".hashi-execution-modal-stats") ? "summary" : "open";
	})()`;
}

/** The Escape key, down and up, as CDP `Input.dispatchKeyEvent` parameters. */
export const ESCAPE_KEY_EVENTS = ["keyDown", "keyUp"].map((type) => ({ type, key: "Escape", code: "Escape", windowsVirtualKeyCode: 27, nativeVirtualKeyCode: 27 }));
