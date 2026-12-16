// session.mjs — the throw-away files of one docs-shots run: a temp root
// holding the demo vault (`Tomo-Demo/`) and an isolated Obsidian profile
// (`profile/`), plus the guard every deletion passes. It exists so that the
// capture can never read, write or delete the owner's own Obsidian profile
// or vaults. Ported from Hakobi's test/obsidian/session.ts.
// The root prefix, vault name and removable children are options (defaults:
// docs-shots) so the live walks (spec 049) share this one guard instead of a
// copy; they also turn on `resolveLinks`, which checks real paths.

import { randomBytes } from "node:crypto";
import { existsSync, realpathSync } from "node:fs";
import { mkdir, mkdtemp, realpath, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";

/** Name prefix of the temp root; the deletion guard refuses any other folder. */
export const ROOT_PREFIX = "tomo-docs-shots-";
export const VAULT = "Tomo-Demo";
export const PROFILE = "profile";
export const REGISTRY = "obsidian.json";

/**
 * The session options and their docs-shots defaults. `rootPrefix`: the name
 * the temp root starts with; `vaultName`: the vault folder in the root;
 * `removableChildren`: the folders in the root the guard lets go besides the
 * root itself; `resolveLinks`: compare real paths (symbolic links resolved,
 * a missing path refused) instead of the paths as written.
 */
export const DOCS_SHOTS_SESSION = Object.freeze({ rootPrefix: ROOT_PREFIX, vaultName: VAULT, removableChildren: Object.freeze([PROFILE]), resolveLinks: false });

const isName = (value) => typeof value === "string" && value !== "";
const isSegment = (value) => isName(value) && value !== "." && value !== ".." && !value.includes("/") && !value.includes(path.sep) && !value.includes("\0");

/**
 * The options over the defaults; throws on an invalid value. A key given as
 * undefined keeps its default, except `resolveLinks`: its default is off, so
 * an explicit undefined is rejected rather than silently turning the check off.
 */
function withDefaults(options = {}) {
	const given = Object.fromEntries(Object.entries(options ?? {}).filter(([key, value]) => value !== undefined || key === "resolveLinks"));
	const merged = { ...DOCS_SHOTS_SESSION, ...given };
	const invalid = (what) => {
		throw new Error(`Invalid session option: ${what}`);
	};
	if (!isName(merged.rootPrefix)) invalid(`rootPrefix must be a non-empty string, got ${JSON.stringify(merged.rootPrefix)}`);
	if (!isName(merged.vaultName)) invalid(`vaultName must be a non-empty string, got ${JSON.stringify(merged.vaultName)}`);
	if (typeof merged.resolveLinks !== "boolean") invalid(`resolveLinks must be a boolean, got ${JSON.stringify(merged.resolveLinks)}`);
	if (!Array.isArray(merged.removableChildren)) invalid("removableChildren must be a list");
	for (const child of merged.removableChildren) {
		if (!isSegment(child)) invalid(`removableChildren entry ${JSON.stringify(child)} is not one plain path segment`);
	}
	return merged;
}

/** The paths of a run, all inside `root`. Pure. */
export function planSession(root, options = {}) {
	const { vaultName } = withDefaults(options);
	const profile = path.join(root, PROFILE);
	return { root, vault: path.join(root, vaultName), profile, registry: path.join(profile, REGISTRY) };
}

/** Every path a run creates or hands to Obsidian. */
export function plannedPaths(session) {
	return [session.root, session.vault, session.profile, session.registry];
}

/** A vault id as Obsidian generates them (16 hex chars). */
export function newVaultId() {
	return randomBytes(8).toString("hex");
}

/**
 * The profile's vault registry: only the demo vault, open; app updates off,
 * so Obsidian opens that vault without a chooser and never downloads an update.
 */
export function profileRegistry(vaultPath, vaultId, now) {
	return JSON.stringify({ updateDisabled: true, vaults: { [vaultId]: { path: vaultPath, ts: now, open: true } } });
}

/** The OS temp dir as a real path: the only parent the guard accepts for a root. */
export const realTmpBase = () => realpathSync(tmpdir());

/** Creates the empty temp root (real path, so it compares equal to Obsidian's `basePath`). */
export async function createTempRoot({ tmpRoot = tmpdir(), session: options } = {}) {
	const { rootPrefix } = withDefaults(options);
	return planSession(await realpath(await mkdtemp(path.join(tmpRoot, rootPrefix))), options);
}

/**
 * Writes a fresh `profile/obsidian.json`. A profile left by a killed run goes
 * first: Electron's single-instance lock lives in it.
 */
export async function writeProfile(session, { tmpBase = realTmpBase(), vaultId = newVaultId(), now = Date.now(), session: options } = {}) {
	assertRemovable(session.profile, session, tmpBase, options);
	await rm(session.profile, { recursive: true, force: true });
	await mkdir(session.profile);
	await writeFile(session.registry, profileRegistry(session.vault, vaultId, now), "utf8");
}

/** What to delete afterwards: the profile always, the whole root unless `keep`. */
export function cleanupDirs(session, keep) {
	return keep ? [session.profile] : [session.root];
}

// TOCTOU limit: the caller's rm acts on the original path string after this check; only the `keep` path (a child) is exposed to a swap meanwhile.
/** The real path of `p`, or null when it does not exist. */
function realOrNull(p) {
	if (!existsSync(p)) return null;
	return realpathSync(p);
}

/**
 * Defence in depth before anything is deleted: the root must be a
 * `<rootPrefix>*` folder directly under `tmpBase` (the real OS temp dir),
 * and `dir` must be that root or one of its `removableChildren`. With
 * `resolveLinks` both are compared as real paths, so a `..` walk or a
 * symbolic link leading out is refused, and so is a missing path or a root
 * that is itself a link.
 * Throws otherwise.
 */
export function assertRemovable(dir, session, tmpBase, options = {}) {
	const { rootPrefix, removableChildren, resolveLinks } = withDefaults(options);
	const resolve = resolveLinks ? realOrNull : (p) => path.resolve(p);
	const root = resolve(session.root);
	const target = resolve(dir);
	const rootOk = root !== null && root === path.resolve(session.root) && path.basename(root).startsWith(rootPrefix) && path.dirname(root) === path.resolve(tmpBase);
	const dirOk = target !== null && (target === root || removableChildren.some((child) => target === path.join(root, child)));
	const shown = target ?? path.resolve(dir);
	const children = removableChildren.map((child) => `${child}/`).join(", ");
	if (!rootOk || !dirOk) throw new Error(`Refusing to delete ${shown}: not a ${rootPrefix}* temp folder (or its ${children}) directly under ${tmpBase}`);
}

/** {@link cleanupDirs}, each checked by {@link assertRemovable} against the real OS temp dir. */
export function removableDirs(session, keep, tmpBase = realTmpBase(), options = {}) {
	const dirs = cleanupDirs(session, keep);
	for (const dir of dirs) assertRemovable(dir, session, tmpBase, options);
	return dirs;
}

/** Deletes {@link removableDirs} and returns them; nothing is deleted when the guard refuses. */
export async function removeSession(session, { keep = false, tmpBase = realTmpBase(), session: options } = {}) {
	const dirs = removableDirs(session, keep, tmpBase, options);
	for (const dir of dirs) await rm(dir, { recursive: true, force: true });
	return dirs;
}
