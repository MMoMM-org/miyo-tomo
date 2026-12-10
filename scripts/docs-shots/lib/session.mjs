// session.mjs — the throw-away files of one docs-shots run: a temp root
// holding the demo vault (`Tomo-Demo/`) and an isolated Obsidian profile
// (`profile/`), plus the guard every deletion passes. It exists so that the
// capture can never read, write or delete the owner's own Obsidian profile
// or vaults. Ported from Hakobi's test/obsidian/session.ts.

import { randomBytes } from "node:crypto";
import { realpathSync } from "node:fs";
import { mkdir, mkdtemp, realpath, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";

/** Name prefix of the temp root; the deletion guard refuses any other folder. */
export const ROOT_PREFIX = "tomo-docs-shots-";
export const VAULT = "Tomo-Demo";
export const PROFILE = "profile";
export const REGISTRY = "obsidian.json";

/** The paths of a run, all inside `root`. Pure. */
export function planSession(root) {
	const profile = path.join(root, PROFILE);
	return { root, vault: path.join(root, VAULT), profile, registry: path.join(profile, REGISTRY) };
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

const realTmpBase = () => realpathSync(tmpdir());

/** Creates the empty temp root (real path, so it compares equal to Obsidian's `basePath`). */
export async function createTempRoot({ tmpRoot = tmpdir() } = {}) {
	return planSession(await realpath(await mkdtemp(path.join(tmpRoot, ROOT_PREFIX))));
}

/**
 * Writes a fresh `profile/obsidian.json`. A profile left by a killed run goes
 * first: Electron's single-instance lock lives in it.
 */
export async function writeProfile(session, { tmpBase = realTmpBase(), vaultId = newVaultId(), now = Date.now() } = {}) {
	assertRemovable(session.profile, session, tmpBase);
	await rm(session.profile, { recursive: true, force: true });
	await mkdir(session.profile);
	await writeFile(session.registry, profileRegistry(session.vault, vaultId, now), "utf8");
}

/** What to delete afterwards: the profile always, the whole root unless `keep`. */
export function cleanupDirs(session, keep) {
	return keep ? [session.profile] : [session.root];
}

/**
 * Defence in depth before anything is deleted: the root must be a
 * `tomo-docs-shots-*` folder directly under `tmpBase` (the real OS temp dir),
 * and `dir` must be that root or its profile. Throws otherwise.
 */
export function assertRemovable(dir, session, tmpBase) {
	const root = path.resolve(session.root);
	const target = path.resolve(dir);
	const rootOk = path.basename(root).startsWith(ROOT_PREFIX) && path.dirname(root) === path.resolve(tmpBase);
	const dirOk = target === root || target === path.join(root, PROFILE);
	if (!rootOk || !dirOk) throw new Error(`Refusing to delete ${target}: not a ${ROOT_PREFIX}* temp folder (or its ${PROFILE}/) directly under ${tmpBase}`);
}

/** {@link cleanupDirs}, each checked by {@link assertRemovable} against the real OS temp dir. */
export function removableDirs(session, keep, tmpBase = realTmpBase()) {
	const dirs = cleanupDirs(session, keep);
	for (const dir of dirs) assertRemovable(dir, session, tmpBase);
	return dirs;
}

/** Deletes {@link removableDirs} and returns them; nothing is deleted when the guard refuses. */
export async function removeSession(session, { keep = false, tmpBase = realTmpBase() } = {}) {
	const dirs = removableDirs(session, keep, tmpBase);
	for (const dir of dirs) await rm(dir, { recursive: true, force: true });
	return dirs;
}
