// capture.mjs — takes the selected pictures in the running demo Obsidian, one
// after the other: bring the picture's view up, normalise the window (fixed
// viewport, light theme, no caret/tooltips/notices), clip to the region and
// write the PNG. It exists so that one picture failing costs only that
// picture: its file is written through a temp file and a rename, so a failed
// or interrupted capture leaves the picture of the last good run in place.
// Ported from Hakobi's scripts/docs-screenshots.ts.

import { rmSync } from "node:fs";
import { mkdir, rename, rm, writeFile } from "node:fs/promises";
import path from "node:path";

import { changedPaths, commandRegisteredSnippet, ESCAPE_KEY_EVENTS, HASHI_COMMAND, previewShownSnippet, previewStateSnippet, runCommandSnippet, snapshotVault } from "./hashi.mjs";
import { tryEvaluate } from "./launch.mjs";
import { cleanStateSnippet, grownHeight, lightThemeSnippet, noteShownSnippet, openNoteSnippet, probeRegionSnippet } from "./shots.mjs";
import { waitFor } from "./wait.mjs";

/** Every picture is this wide at scale 1; the height grows per picture (see `grownHeight`). */
export const VIEWPORT = { width: 1200, height: 900, scale: 1 };
/** The longest one step of a picture may take. */
export const STEP_TIMEOUT_MS = 20_000;
/** Settle time after a theme change or a resize, and after the mouse moved away. */
const SETTLE_MS = 600;
const MOUSE_SETTLE_MS = 200;

const reason = (error) => (error instanceof Error ? error.message : String(error));

/** Closes open dialogs and removes notices left by the picture before. */
export function closeOverlaysSnippet() {
	return `(() => {
		for (let i = 0; i < 10; i++) {
			const button = [...document.querySelectorAll(".modal-container .modal-close-button")].pop();
			if (!button) break;
			button.click();
		}
		document.querySelectorAll(".notice").forEach((notice) => notice.remove());
		return true;
	})()`;
}

/** The temp file a picture is written to before the rename: `<dir>/.<name>.tmp`. */
export function tmpPathFor(target) {
	return path.join(path.dirname(target), `.${path.basename(target)}.tmp`);
}

const realFs = { mkdir, writeFile, rename, rm };
const realPause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const realRemoveFileSync = (file) => rmSync(file, { force: true });

/**
 * Writes `data` to `target` through {@link tmpPathFor} and a rename. While the
 * temp file may exist it is registered with `emergency` (as the entry's
 * synchronous `kill` step, with no dirs), so Ctrl-C removes it as well.
 */
async function writeAtomic(target, data, { fs, emergency, removeFileSync }) {
	const temp = tmpPathFor(target);
	const unregister = emergency.register({ kill: () => removeFileSync(temp), dirs: [] });
	try {
		await fs.mkdir(path.dirname(target), { recursive: true });
		await fs.writeFile(temp, data);
		await fs.rename(temp, target);
	} catch (error) {
		await fs.rm(temp, { force: true });
		throw error;
	} finally {
		unregister();
	}
}

/** `view: note`: opens the picture's document in reading view and waits until it has rendered. */
async function noteScene(shot, { cdp, manifest, stepTimeoutMs }) {
	const notePath = manifest.documents[shot.document];
	if (typeof notePath !== "string") throw new Error(`The demo vault's manifest has no "${shot.document}" document`);
	if (!(await cdp.evaluate(openNoteSnippet(notePath), stepTimeoutMs))) throw new Error(`No note at ${notePath} in the demo vault`);
	await waitFor(() => tryEvaluate(cdp, noteShownSnippet(notePath)), { timeoutMs: stepTimeoutMs, what: `${notePath} in reading view` });
}

/**
 * Closes Hashi's modal with Escape keys alone, two at most: Escape on the
 * preview cancels it into Hashi's summary (every action skipped, nothing
 * written), Escape on the summary closes the modal. Nothing is clicked.
 */
async function closePreview({ cdp, stepTimeoutMs }) {
	const pressEscape = async () => {
		for (const event of ESCAPE_KEY_EVENTS) await cdp.send("Input.dispatchKeyEvent", event, stepTimeoutMs);
	};
	const stateWhen = (wanted) =>
		waitFor(
			async () => {
				const state = await tryEvaluate(cdp, previewStateSnippet());
				return wanted(state) ? state : null;
			},
			{ timeoutMs: stepTimeoutMs, what: "the Hashi preview to close on Escape" },
		);
	await pressEscape();
	const state = await stateWhen((now) => now === "summary" || now === "closed");
	if (state === "closed") return;
	await pressEscape();
	await stateWhen((now) => now === "closed");
}

/**
 * `view: hashi-preview`: opens the picture's instruction set and runs Hashi's
 * execute command, which shows the preview first. What leaves the scene again
 * is registered before anything opens: Escape (never the Execute button),
 * then the check that no file outside `.obsidian/` changed since before the
 * instruction set was opened. The check runs also when the preview would not
 * close, and a changed vault is then reported next to that.
 */
async function hashiPreviewScene(shot, context) {
	const { cdp, stepTimeoutMs, vault, hashi, say, onLeave } = context;
	if (typeof hashi?.version !== "string") throw new Error(hashi?.error ?? "Hashi is not installed in the demo vault");
	await waitFor(() => tryEvaluate(cdp, commandRegisteredSnippet()), { timeoutMs: stepTimeoutMs, what: `the command ${HASHI_COMMAND} (Hashi did not load)` });
	const before = await snapshotVault(vault);
	onLeave(async () => {
		const problems = [];
		await closePreview(context).catch((error) => problems.push(reason(error)));
		const changed = changedPaths(before, await snapshotVault(vault));
		if (changed.length > 0) problems.push(`The Hashi preview changed the demo vault: ${changed.join(", ")}`);
		if (problems.length > 0) throw new Error(problems.join("; "));
		say("vault unchanged");
	});
	await noteScene(shot, context);
	if (!(await cdp.evaluate(runCommandSnippet(), stepTimeoutMs))) throw new Error(`Obsidian has no command ${HASHI_COMMAND}`);
	await waitFor(() => tryEvaluate(cdp, previewShownSnippet()), { timeoutMs: stepTimeoutMs, what: "the Hashi preview (.hashi-execution-modal)" });
}

/**
 * Per view: what brings the picture's subject on screen. A view without an
 * entry fails its pictures. A scene that must be left again (a dialog to
 * close) hands that step to `context.onLeave`; it runs after the capture and
 * before the file is written, or after a failure, and may fail the picture.
 */
export const SCENES = { note: noteScene, "hashi-preview": hashiPreviewScene };

async function takePicture(shot, context) {
	const { cdp, repoRoot, pause, stepTimeoutMs, scenes } = context;
	const resize = (height) => cdp.send("Emulation.setDeviceMetricsOverride", { width: VIEWPORT.width, height, deviceScaleFactor: VIEWPORT.scale, mobile: false }, stepTimeoutMs);
	const probe = async () => {
		const found = await cdp.evaluate(probeRegionSnippet(shot.region), stepTimeoutMs);
		if (!found?.found) throw new Error(`Region "${shot.region}" not found`);
		return found;
	};
	const scene = scenes[shot.view];
	let leave = null;
	const left = async () => {
		const step = leave;
		leave = null;
		if (step !== null) await step();
	};
	try {
		if (scene === undefined) throw new Error(`No capture for the view "${shot.view}" yet`);
		await cdp.evaluate(closeOverlaysSnippet(), stepTimeoutMs);
		await scene(shot, { ...context, onLeave: (step) => (leave = step) });

		await resize(VIEWPORT.height);
		await cdp.evaluate(lightThemeSnippet(), stepTimeoutMs);
		await cdp.evaluate(cleanStateSnippet(), stepTimeoutMs);
		await pause(SETTLE_MS);
		await cdp.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: 1, y: 1 }, stepTimeoutMs);
		await pause(MOUSE_SETTLE_MS);

		let region = await probe();
		const height = grownHeight(VIEWPORT.height, region.overflow);
		if (height !== VIEWPORT.height) {
			await resize(height);
			await pause(SETTLE_MS);
			region = await probe();
		}

		const shotData = await cdp.send("Page.captureScreenshot", { format: "png", clip: { ...region.rect, scale: VIEWPORT.scale } }, stepTimeoutMs);
		await left();
		await writeAtomic(path.join(repoRoot, shot.file), Buffer.from(shotData.data, "base64"), context);
	} catch (error) {
		// Still leave the scene; what that finds (a changed vault) is reported next to the first failure.
		const leaving = await left().then(
			() => null,
			(leaveError) => leaveError,
		);
		if (leaving !== null) throw new Error(`${reason(error)}; ${reason(leaving)}`);
		throw error;
	} finally {
		await cdp.send("Emulation.clearDeviceMetricsOverride", undefined, stepTimeoutMs).catch(() => undefined);
	}
}

/**
 * Takes `shots` in order on the page behind `cdp`; `manifest` is the demo
 * vault's `.docs-demo.json`. Says one line per picture through `say` and
 * returns the names `{ written, failed }`. A picture that fails keeps its
 * file as it was and does not stop the others.
 *
 * @param {{ cdp: object, shots: object[], manifest: { documents: Record<string, string> }, repoRoot: string,
 *   say: (line: string) => void, emergency: object, vault?: string, hashi?: { version?: string, error?: string } | null, deps?: object }} options
 *   `vault`: the demo vault's folder; `hashi`: the installed Hashi (`version`) or why it is missing (`error`). Only the Hashi picture needs them.
 *   `deps`: `fs`, `pause`, `removeFileSync`, `stepTimeoutMs`, `scenes`; for tests and for more views. One left undefined keeps its default.
 */
export async function takePictures({ cdp, shots, manifest, repoRoot, say, emergency, vault, hashi = null, deps = {} }) {
	const { fs = realFs, pause = realPause, removeFileSync = realRemoveFileSync, stepTimeoutMs = STEP_TIMEOUT_MS, scenes = SCENES } = deps;
	const context = { fs, pause, removeFileSync, stepTimeoutMs, scenes, cdp, manifest, repoRoot, emergency, vault, hashi, say };
	const written = [];
	const failed = [];
	for (const shot of shots) {
		try {
			await takePicture(shot, context);
			written.push(shot.name);
			say(`✓ ${shot.name} → ${shot.file}`);
		} catch (error) {
			failed.push(shot.name);
			say(`✗ ${shot.name}: ${reason(error)}`);
		}
	}
	return { written, failed };
}
