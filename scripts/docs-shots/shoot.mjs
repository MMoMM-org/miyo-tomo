#!/usr/bin/env node
// shoot.mjs — the command that retakes the documentation pictures:
//   node scripts/docs-shots/shoot.mjs [--only <name>[,<name>…]] [--keep]
// It exists so that the pictures in docs/images/ come from one repeatable
// run instead of hand-made screenshots: build the demo vault in a temp root,
// start a separate Obsidian on it, take every registered picture
// (shots.json), write docs/images/, remove the temp root. macOS only.
// The one picture of Hashi's preview needs the network: the latest Hashi
// release is downloaded into the demo vault, and only when that picture is
// selected; if that fails, only that picture fails.
// Exit 0: every selected picture written; 1: a picture, the builder or
// Obsidian failed; 2: wrong arguments or a host that cannot run this.
// `--keep` leaves the demo vault and prints its path. Until Obsidian runs,
// this file owns the temp root's removal (the whole root, also with `--keep`:
// a half-built vault is nothing to keep); after that `withObsidian` does.

import { spawn } from "node:child_process";
import { existsSync, realpathSync, rmSync } from "node:fs";
import { readFile, rm } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import { takePictures } from "./lib/capture.mjs";
import { createEmergencyCleanup } from "./lib/emergency.mjs";
import { installHashi } from "./lib/hashi.mjs";
import { hostFailure, resolveHost } from "./lib/host.mjs";
import { withObsidian } from "./lib/launch.mjs";
import { createTempRoot, removableDirs, writeProfile } from "./lib/session.mjs";
import { loadShots, parseShotArgs, selectShots, UsageError } from "./lib/shots.mjs";

const REPO_ROOT = fileURLToPath(new URL("../../", import.meta.url));
const DEFAULT_PYTHON = "./venv/bin/python";
const MANIFEST = ".docs-demo.json";

const reason = (error) => (error instanceof Error ? error.message : String(error));

/**
 * The builder's command line. `DOCS_SHOTS_PYTHON` replaces the repo's venv
 * Python: a bare name is looked up on PATH, a path counts from the repo root.
 */
export function builderCommand(env, vault, repoRoot) {
	const python = env.DOCS_SHOTS_PYTHON || DEFAULT_PYTHON;
	return {
		command: python.includes("/") ? path.resolve(repoRoot, python) : python,
		args: ["scripts/lib/docs_demo.py", "build", "--out", vault],
		cwd: repoRoot,
	};
}

/** Runs the builder; resolves `{ code, stderr }` (code null when it could not start or was killed). */
function runBuilder({ command, args, cwd, signal }) {
	return new Promise((resolve) => {
		const child = spawn(command, args, { cwd, signal, stdio: ["ignore", "ignore", "pipe"] });
		let stderr = "";
		child.stderr.on("data", (chunk) => {
			stderr += chunk;
		});
		child.once("error", (error) => resolve({ code: null, stderr: `Cannot run ${command}: ${error.message}` }));
		child.once("close", (code) => resolve({ code, stderr }));
	});
}

const defaultDeps = () => ({
	platform: process.platform,
	nodeVersion: process.versions.node,
	env: process.env,
	exists: existsSync,
	repoRoot: REPO_ROOT,
	stdout: (line) => console.log(line),
	stderr: (line) => console.error(line),
	now: Date.now,
	loadShots,
	createTempRoot,
	writeProfile,
	runBuilder,
	readFile,
	fetch: (url, init) => fetch(url, init),
	withObsidian,
	removeDir: (dir) => rm(dir, { recursive: true, force: true }),
	emergency: createEmergencyCleanup(process, (dir) => rmSync(dir, { recursive: true, force: true })),
});

/** Builds the demo vault into `session.vault` and returns its manifest; throws with the builder's stderr. */
async function buildDemoVault(session, signal, deps) {
	const built = await deps.runBuilder({ ...builderCommand(deps.env, session.vault, deps.repoRoot), signal });
	if (built.code !== 0) {
		const how = built.code === null ? "could not start or was killed" : `exit ${built.code}`;
		throw new Error(`The demo builder failed (${how}); no picture was taken.\n${built.stderr.trim()}`);
	}
	const file = path.join(session.vault, MANIFEST);
	const manifest = JSON.parse(await deps.readFile(file, "utf8"));
	const documents = manifest?.documents;
	const usable = manifest?.version === 1 && typeof documents === "object" && documents !== null && !Array.isArray(documents);
	if (!usable) throw new Error(`${file}: not a version 1 manifest with "documents"`);
	return manifest;
}

/**
 * One run of the command; resolves the exit code. `overrides` replaces what
 * the run reaches (host facts, output, builder, Obsidian, files, clock), so
 * the unit tests start neither Python nor Obsidian and reach no network
 * (`fetch`, `hashiFetchTimeoutMs`). The capture's own deps (`fs`, `pause`,
 * `removeFileSync`, `stepTimeoutMs`, `scenes`) pass through.
 */
export async function run(argv, overrides = {}) {
	const deps = { ...defaultDeps(), ...overrides };
	let keep;
	let shots;
	try {
		const registered = deps.loadShots();
		const args = parseShotArgs(argv, registered.map((shot) => shot.name));
		keep = args.keep;
		shots = selectShots(registered, args.only);
	} catch (error) {
		if (!(error instanceof UsageError)) throw error;
		deps.stderr(error.message);
		return error.exitCode;
	}
	const host = resolveHost({ platform: deps.platform, nodeVersion: deps.nodeVersion, env: deps.env, exists: deps.exists });
	const wrongHost = hostFailure(host);
	if (wrongHost !== null) {
		deps.stderr(wrongHost.message);
		return wrongHost.exitCode;
	}

	const startedAt = deps.now();
	const session = await deps.createTempRoot();
	const builder = new AbortController();
	// No usable vault before the hand-over, so `--keep` has nothing to keep: the whole root goes, on an interrupt and on a failure.
	const ownDirs = removableDirs(session, false);
	const release = deps.emergency.register({ kill: () => builder.abort(), dirs: ownDirs });
	let manifest;
	// Null: no selected picture needs Hashi. Else the installed `{ version, minAppVersion }`, or `{ error }`: then only the Hashi picture fails.
	let hashi = null;
	try {
		manifest = await buildDemoVault(session, builder.signal, deps);
		if (shots.some((shot) => shot.view === "hashi-preview")) {
			hashi = await installHashi(session.vault, { fetch: deps.fetch, timeoutMs: deps.hashiFetchTimeoutMs, signal: builder.signal }).catch((error) => {
				// Interrupted: the root is gone already, so the run ends here instead of going on without Hashi.
				if (builder.signal.aborted) throw error;
				return { error: `Hashi could not be installed: ${reason(error)}` };
			});
		}
		await deps.writeProfile(session);
	} catch (error) {
		try {
			for (const dir of ownDirs) await deps.removeDir(dir);
		} finally {
			release();
		}
		deps.stderr(reason(error));
		return 1;
	}

	const { fs, pause, removeFileSync, stepTimeoutMs, scenes } = deps;
	const captureDeps = { fs, pause, removeFileSync, stepTimeoutMs, scenes };
	// Kept here too: Obsidian can still fail (its stop, the removal) after the pictures were taken.
	let result = null;
	const pictures = async ({ cdp }) => {
		result = await takePictures({ cdp, shots, manifest, repoRoot: deps.repoRoot, say: deps.stdout, emergency: deps.emergency, vault: session.vault, hashi, deps: captureDeps });
		return result;
	};
	// withObsidian registers its own cleanup of the same dirs before its first await, and removes them at its end.
	// The running Obsidian must be able to load the downloaded Hashi; without Hashi the demo needs no minimum.
	const running = deps.withObsidian(session, pictures, { bin: host.bin, minAppVersion: hashi?.minAppVersion ?? null, keep, deps: { emergency: deps.emergency } });
	release();
	let obsidianFailed = false;
	try {
		await running;
	} catch (error) {
		obsidianFailed = true;
		deps.stderr(`Obsidian run failed: ${reason(error)}`);
	}
	if (typeof hashi?.version === "string") deps.stdout(`Hashi ${hashi.version}`);
	if (keep) deps.stdout(`Demo vault kept: ${session.vault}`);
	if (result === null) return 1;
	const seconds = ((deps.now() - startedAt) / 1000).toFixed(1);
	deps.stdout(`${result.written.length} written, ${result.failed.length} failed in ${seconds} s`);
	return obsidianFailed || result.failed.length > 0 ? 1 : 0;
}

const invokedDirectly = process.argv[1] !== undefined && existsSync(process.argv[1]) && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href;
if (invokedDirectly) {
	run(process.argv.slice(2)).then(
		(code) => {
			process.exitCode = code;
		},
		(error) => {
			console.error(reason(error));
			process.exitCode = 1;
		},
	);
}
