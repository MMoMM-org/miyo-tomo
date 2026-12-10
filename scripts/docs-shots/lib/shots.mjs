// shots.mjs — the pure half of the docs-shots harness: it loads the picture
// registry (shots.json, the one list of the docs' pictures, shared with
// pytest), parses the command line against it, and builds the page snippets
// the run evaluates in Obsidian over CDP. Snippets embed only literals that
// pass `textLiteral` / `pathLiteral`, never free text. Nothing here needs an
// Obsidian; tests/docs_shots/shots.test.mjs pins it.
// Ported from Hakobi's test/obsidian/docShots.ts.

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

export const REGISTRY_PATH = fileURLToPath(new URL("../shots.json", import.meta.url));
export const SHOT_USAGE = "Usage: node scripts/docs-shots/shoot.mjs [--only <name>[,<name>…]] [--keep]";
/** The tallest viewport a picture may grow to, in px. */
export const MAX_VIEWPORT_HEIGHT = 2000;

const SHOT_FIELDS = ["name", "file", "page", "document", "view", "region"];
const VIEWS = ["note", "hashi-preview"];

/** A wrong command line; the entry point prints the message and exits with `exitCode`. */
export class UsageError extends Error {
	exitCode = 2;
	name = "UsageError";
}

/** The registered pictures, in registry order. Throws on a registry the harness cannot work with. */
export function loadShots(file = REGISTRY_PATH) {
	const registry = JSON.parse(readFileSync(file, "utf8"));
	if (registry.version !== 1) throw new Error(`${file}: the harness reads registry version 1, not ${JSON.stringify(registry.version)}`);
	if (!Array.isArray(registry.shots)) throw new Error(`${file}: no "shots" list`);
	const names = new Set();
	for (const shot of registry.shots) {
		const label = `${file}: picture ${JSON.stringify(shot?.name)}`;
		for (const field of SHOT_FIELDS) if (typeof shot?.[field] !== "string" || shot[field] === "") throw new Error(`${label}: "${field}" is missing`);
		if (!VIEWS.includes(shot.view)) throw new Error(`${label}: unknown view "${shot.view}"`);
		if (!REGIONS.includes(shot.region)) throw new Error(`${label}: unknown region "${shot.region}"`);
		if (names.has(shot.name)) throw new Error(`${label} is registered twice`);
		names.add(shot.name);
	}
	return registry.shots;
}

/**
 * `--only a,b` / `--only=a,b`: the pictures to take (null: all); `--keep`.
 * An unknown name or argument throws a UsageError; for a name it lists the registered names.
 */
export function parseShotArgs(argv, names) {
	let only = null;
	let keep = false;
	for (let i = 0; i < argv.length; i++) {
		const arg = argv[i] ?? "";
		if (arg === "--keep") {
			keep = true;
			continue;
		}
		const inline = arg.startsWith("--only=") ? arg.slice("--only=".length) : null;
		if (arg !== "--only" && inline === null) throw new UsageError(`Unknown argument "${arg}". ${SHOT_USAGE}`);
		const value = inline ?? argv[++i] ?? "";
		const list = value.split(",").map((name) => name.trim()).filter((name) => name !== "");
		if (list.length === 0) throw new UsageError(`--only needs picture names, e.g. --only ${names[0] ?? "<name>"}`);
		for (const name of list) if (!names.includes(name)) throw new UsageError(`Unknown picture "${name}". Registered names: ${names.join(", ")}`);
		only = [...new Set([...(only ?? []), ...list])];
	}
	return { only, keep };
}

/** The pictures to take, in registry order: all of them, or those named in `only`. */
export function selectShots(shots, only) {
	return only === null ? shots : shots.filter((shot) => only.includes(shot.name));
}

/** A quoted JS string literal for fixed tokens; refuses anything outside the whitelist. */
export function textLiteral(text) {
	if (!/^[A-Za-z0-9 _-]+$/.test(text)) throw new Error(`Not a plain text: ${JSON.stringify(text)}`);
	return `"${text}"`;
}

/** A quoted JS string literal for a vault-relative path; the whitelist of `textLiteral` plus `/` and `.`. */
export function pathLiteral(vaultPath) {
	const plain = /^[A-Za-z0-9 _./-]+$/.test(vaultPath) && !vaultPath.startsWith("/") && !vaultPath.split("/").includes("..");
	if (!plain) throw new Error(`Not a plain vault path: ${JSON.stringify(vaultPath)}`);
	return `"${vaultPath}"`;
}

/** Switches to the light base theme (the docs' pictures are all light). */
export function lightThemeSnippet() {
	return `(() => {
		if (typeof app.changeTheme === "function") app.changeTheme("moonstone");
		else if (typeof app.setTheme === "function") app.setTheme("moonstone");
		document.body.classList.remove("theme-dark");
		document.body.classList.add("theme-light");
		return true;
	})()`;
}

/** Hides caret, tooltips, notices, the status bar and scrollbars. */
export const CLEAN_CSS = "*, *::before, *::after { caret-color: transparent !important; } .tooltip, .notice-container, .notice, .status-bar, ::-webkit-scrollbar { display: none !important; }";
if (/["\\\n]/.test(CLEAN_CSS)) throw new Error("CLEAN_CSS must not need escaping");
const MARK = "data-tomo-docs-shot";

/** Applies CLEAN_CSS (once) and takes the focus off whatever has it. */
export function cleanStateSnippet() {
	return `(() => {
		let style = document.querySelector("style[" + ${textLiteral(MARK)} + "]");
		if (!style) { style = document.createElement("style"); style.setAttribute(${textLiteral(MARK)}, ""); document.head.append(style); }
		style.textContent = "${CLEAN_CSS}";
		if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();
		return true;
	})()`;
}

/** Opens the note at `vaultPath` in reading view; resolves false when the vault has no such file. */
export function openNoteSnippet(vaultPath) {
	return `(async () => {
		const file = app.vault.getAbstractFileByPath(${pathLiteral(vaultPath)});
		if (!file) return false;
		await app.workspace.getLeaf(false).openFile(file, { state: { mode: "preview" } });
		return true;
	})()`;
}

/** True once the active note is `vaultPath` and its reading view has rendered. */
export function noteShownSnippet(vaultPath) {
	return `(() => {
		const view = app.workspace.getMostRecentLeaf()?.view;
		const preview = view?.containerEl?.querySelector(".markdown-preview-view");
		return view?.file?.path === ${pathLiteral(vaultPath)} && !!preview && preview.children.length > 0;
	})()`;
}

/**
 * Per region: the element a picture is clipped to. `modal` is Hashi's modal:
 * the element Hashi marks with `hashi-execution-modal` (its modal's content
 * element), so no other dialog can be taken for it.
 */
const REGION_ELEMENT = {
	"note-content": `app.workspace.getMostRecentLeaf()?.view?.containerEl?.querySelector(".view-content")`,
	modal: `[...document.querySelectorAll(".modal-container .hashi-execution-modal")].pop()`,
};
/** Per region: the element inside it that scrolls. */
const REGION_SCROLLER = {
	"note-content": `el.querySelector(".markdown-preview-view")`,
	modal: `el.querySelector(".hashi-execution-modal-body")`,
};
export const REGIONS = Object.keys(REGION_ELEMENT);

/**
 * The region's place in the page: `{ found, rect, overflow }`. `overflow` is
 * the content height its scroller hides; the run grows the viewport by it.
 */
export function probeRegionSnippet(region) {
	if (!REGIONS.includes(region)) throw new Error(`Unknown region "${region}"`);
	return `(() => {
		const el = ${REGION_ELEMENT[region]};
		if (!el) return { found: false, rect: { x: 0, y: 0, width: 0, height: 0 }, overflow: 0 };
		const scroller = ${REGION_SCROLLER[region]} || el;
		const b = el.getBoundingClientRect();
		return {
			found: true,
			rect: { x: Math.floor(b.x), y: Math.floor(b.y), width: Math.ceil(b.width), height: Math.ceil(b.height) },
			overflow: Math.max(0, scroller.scrollHeight - scroller.clientHeight),
		};
	})()`;
}

/** Viewport height that shows `overflow` more content than `base`, capped at `cap`. */
export function grownHeight(base, overflow, cap = MAX_VIEWPORT_HEIGHT) {
	return Math.min(cap, base + (overflow > 0 ? overflow + 24 : 0));
}
