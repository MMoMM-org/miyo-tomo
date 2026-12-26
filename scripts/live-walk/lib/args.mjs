// version: 0.1.1
// args.mjs — the walk command's arguments, exit codes, error classes and
// path layout (spec 049 T3.6). It exists so that what the owner may type, and
// where every file the command reads or writes lives, sit in one small module
// that walk.mjs and its command modules share; it starts nothing.
import path from "node:path";

export const EXIT_PASS = 0;
export const EXIT_FAIL = 1;
export const EXIT_HOST = 2;
// Every run spends model money: the cap stops a typo like --runs 200 before it starts.
const MAX_RUNS = 20;
const WALK_NAME = /^[a-z0-9][a-z0-9-]*$/;

const USAGE = [
	"usage: node scripts/live-walk/walk.mjs run <walk> [--keep] [--hold] [--runs N]",
	"       node scripts/live-walk/walk.mjs snapshot [--source <test vault>]",
	"       node scripts/live-walk/walk.mjs list",
].join("\n");

/** Wrong arguments: exit 2, nothing started. */
export class UsageError extends Error {
	exitCode = EXIT_HOST;
	name = "UsageError";
}

/** The host cannot run a walk (results area not ignored, golden missing, wrong platform …): exit 2, nothing started. */
export class HostError extends Error {
	exitCode = EXIT_HOST;
	name = "HostError";
}

/**
 * Every path the command reads or writes, from the repo root and HOME. The
 * owner-state paths are hashed before and after each run and only read.
 * `testVault` is the snapshot source; a run hashes the source its golden
 * manifest names instead.
 */
export function defaultLayout({ repoRoot, env }) {
	const home = env?.HOME;
	if (typeof home !== "string" || !path.isAbsolute(home)) throw new HostError("HOME is unset or not absolute");
	const liveWalk = path.join(home, ".tomo", "live-walk");
	return {
		repoRoot,
		walksDir: path.join(repoRoot, "scripts", "live-walk", "walks"),
		resultsRoot: path.join(repoRoot, "tomo-tmp", "live-walks"),
		golden: path.join(liveWalk, "golden"),
		goldenManifest: path.join(liveWalk, "golden.json"),
		reviewSetupFrom: path.join(repoRoot, "tomo-instance", "config", "vault-config.yaml"),
		tomoVersionFile: path.join(repoRoot, "tomo", "dot_claude", "rules", "project-context.md"),
		testVault: path.resolve(repoRoot, "..", "temp", "Privat-Test"),
		ownerState: {
			registry: env.TOMO_REGISTRY_FILE || path.join(home, ".tomo", "instances.json"),
			instance: path.join(repoRoot, "tomo-instance"),
			home: path.join(repoRoot, "tomo-home"),
		},
	};
}

/** Parses argv into `{command, walk?, keep, hold, runs, source?}`; throws UsageError. */
export function parseArgs(argv) {
	const [command, ...rest] = argv;
	if (command === "list") {
		if (rest.length > 0) throw new UsageError(`list takes no arguments\n${USAGE}`);
		return { command };
	}
	if (command === "snapshot") {
		if (rest.length === 0) return { command, source: null };
		if (rest.length === 2 && rest[0] === "--source" && path.isAbsolute(rest[1])) return { command, source: rest[1] };
		throw new UsageError(`snapshot takes only --source <absolute path>\n${USAGE}`);
	}
	if (command !== "run") throw new UsageError(USAGE);
	const args = { command, walk: null, keep: false, hold: false, runs: 1 };
	for (let i = 0; i < rest.length; i += 1) {
		const arg = rest[i];
		if (arg === "--keep") args.keep = true;
		else if (arg === "--hold") args.hold = true;
		else if (arg === "--runs") {
			const value = rest[(i += 1)];
			if (!/^\d+$/.test(value ?? "") || Number(value) < 1 || Number(value) > MAX_RUNS) throw new UsageError(`--runs needs a whole number from 1 to ${MAX_RUNS}`);
			args.runs = Number(value);
		} else if (!arg.startsWith("-") && args.walk === null) args.walk = arg;
		else throw new UsageError(`unknown argument ${JSON.stringify(arg)}\n${USAGE}`);
	}
	if (args.walk === null) throw new UsageError(`run needs a walk name\n${USAGE}`);
	// The owner applies one delivered set by hand; a series would hold each run in turn.
	if (args.hold && args.runs > 1) throw new UsageError("--hold holds one run; drop --runs");
	if (!WALK_NAME.test(args.walk)) throw new UsageError(`walk name ${JSON.stringify(args.walk)} is not [a-z0-9-]`);
	return args;
}

export const errorText = (error) => (error instanceof Error ? error.message : String(error));
