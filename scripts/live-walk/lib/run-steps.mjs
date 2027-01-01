// version: 0.7.0
// run-steps.mjs — the steps of one walk run that talk to the host or to
// live_walk.py (spec 049 T3.6, SDD Runtime View steps 1, 2, 7, 8, 10): the
// preconditions before anything starts, the owner-state hash, the grading and
// set check, the secret scan and the versions for the report. walk.mjs holds
// their order; each step here is one call with its failure turned into the
// value the verdict needs, so the order stays readable in one place.
import { createHash } from "node:crypto";
import { existsSync } from "node:fs";
import path from "node:path";

import { INBOX_KINDS, loadWalk, sharedGraderDir, WalkError } from "./definition.mjs";
import { TOKEN_ENV } from "./login.mjs";
import { callHelper, HelperRefusal } from "./python.mjs";
import { claudeVersion, pluginVersion, versionHeader } from "./report.mjs";
import { errorText, HostError, UsageError } from "./args.mjs";

const GIT_TIMEOUT_MS = 30_000;
const KADO_PLUGIN = "miyo-kado";
const HASHI_PLUGIN = "miyo-tomo-hashi";
/** The vault files the run changed, one per line; walk.mjs writes it, an amend walk's checks read it. */
export const CHANGED_FILES = "changed-files.txt";

/** `git check-ignore` must say the results area is ignored, or nothing starts (F8-AC3). */
export async function assertResultsIgnored(layout, deps) {
	const probe = path.relative(layout.repoRoot, path.join(layout.resultsRoot, "x"));
	const result = await deps.runProcess({
		command: "git",
		args: ["-C", layout.repoRoot, "check-ignore", "-q", probe],
		env: { PATH: deps.env.PATH ?? "/usr/bin:/bin", HOME: deps.env.HOME ?? "" },
		timeoutMs: GIT_TIMEOUT_MS,
	});
	if (result.code !== 0) throw new HostError(`the results area ${probe.replace(/\/x$/, "")} is not ignored by git (git check-ignore exit ${result.code ?? result.spawnError ?? "none"}); refusing to start`);
}

/** The golden folder and its manifest; resolves the manifest (its `source` is the test vault). */
export async function readGolden(layout, deps) {
	let manifest;
	try {
		const info = await deps.fs.stat(layout.golden);
		if (!info.isDirectory()) throw new Error("not a folder");
		manifest = JSON.parse(await deps.fs.readFile(layout.goldenManifest, "utf8"));
	} catch (error) {
		throw new HostError(`golden folder ${layout.golden} or its manifest is missing or unreadable (${error.code ?? error.message}); run snapshot first`);
	}
	if (typeof manifest?.source !== "string" || !path.isAbsolute(manifest.source)) throw new HostError(`${layout.goldenManifest} names no absolute source; run snapshot again`);
	return manifest;
}

export function loadWalkByName(layout, name) {
	const file = path.join(layout.walksDir, `${name}.json`);
	if (!existsSync(file)) throw new UsageError(`no walk named ${name} in ${layout.walksDir}; see "list"`);
	let walk;
	try {
		walk = loadWalk(file);
	} catch (error) {
		if (error instanceof WalkError) throw new UsageError(`walk ${name} is invalid: ${error.message}`);
		throw error;
	}
	if (walk.name !== name) throw new UsageError(`walk file ${name}.json names the walk ${JSON.stringify(walk.name)}`);
	return walk;
}

/**
 * A SHA-256 of each seeded note in the vault copy ("missing" when it is gone).
 * The vault snapshot compares mtime and size only; a seeded note is the target
 * an amend walk must leave untouched, so its content is compared as well.
 */
export async function hashSeededNotes(walk, vault, deps) {
	const hashes = {};
	for (const seed of walk.seed.filter((entry) => entry.kind !== "dailies")) {
		try {
			hashes[seed.path] = createHash("sha256").update(await deps.fs.readFile(path.join(vault, seed.path))).digest("hex");
		} catch {
			hashes[seed.path] = "missing";
		}
	}
	return hashes;
}

/** The changed list with every seeded note whose content hash differs, sorted and unique. */
export function withChangedSeeds(changed, before, after) {
	const differing = Object.keys(before).filter((rel) => before[rel] !== after[rel]);
	return [...new Set([...changed, ...differing])].sort();
}

export function ownerPaths(layout, golden) {
	return [layout.ownerState.registry, layout.ownerState.instance, layout.ownerState.home, golden.source];
}

export async function hashOwnerState(paths, deps) {
	return callHelper("hash-state", ["--paths", ...paths], { deps });
}

/**
 * The checks inside the environment, while the vault copy and home exist:
 * grade (transcript and vault graders), the canary (not for an amend walk),
 * validate-set as the walk's set_check says (a review walk by its period, an
 * amend, inbox or garden-audit walk from the changed files; none for "none", and no check when an
 * "if-delivered" walk delivered nothing). Only a run that finished is graded. A refused or failed check is a
 * failed check.
 */
export async function gradeRun(walk, run, { resultsDir, layout, vault, deps }) {
	if (run.abort || !run.finished) return [];
	const checks = [];
	// The walk's own graders first, then each shared group in the walk's order.
	const graderDirs = [path.join(layout.walksDir, walk.name, "graders"), ...(walk.shared_graders ?? []).map((group) => sharedGraderDir(layout.walksDir, group))];
	try {
		const graded = await callHelper("grade", ["--turns", path.join(resultsDir, "turns"), ...graderDirs.flatMap((dir) => ["--graders", dir]), "--vault", vault, "--changed-files", path.join(resultsDir, CHANGED_FILES)], { deps });
		for (const result of graded.results ?? []) checks.push({ name: result.name, turn: result.turn ?? null, passed: result.passed === true, detail: result.detail ?? null });
		// An amend walk runs in the main session only (commands/amend.md), so it has no subagent to see.
		if (walk.kind !== "amend") checks.push({ name: "subagent-canary", turn: null, passed: graded.canary === true, detail: graded.canary === true ? null : "no subagent event in the trace" });
	} catch (error) {
		checks.push({ name: "grade", turn: null, passed: false, detail: errorText(error) });
	}
	// set_check (definition.mjs): a walk that delivers nothing on a correct run asks for no set check.
	if (walk.set_check === "none") return checks;
	try {
		const fromChanged = ["--changed-files", path.join(resultsDir, CHANGED_FILES), ...(walk.set_check === "if-delivered" ? ["--optional"] : [])];
		const setArgs = INBOX_KINDS.includes(walk.kind)
			? ["--kind", "inbox", "--sets", String(walk.sets), ...fromChanged]
			: walk.kind === "amend" ? ["--kind", "amend", ...fromChanged] : ["--period", walk.period];
		const set = await callHelper("validate-set", ["--vault", vault, ...setArgs], { deps });
		if (set.delivered === false && walk.set_check === "if-delivered") return checks;
		checks.push({ name: "set-valid", turn: null, passed: set.ok === true, detail: set.ok === true ? null : (set.errors ?? []).join("; ") || "not ok" });
	} catch (error) {
		checks.push({ name: "set-valid", turn: null, passed: false, detail: errorText(error) });
	}
	return checks;
}

/** scan-secrets over the results; a refusal (exit 2) or any other failure is `{error}`, which fails the run. */
export async function scanResults(resultsDir, keyFile, login, deps) {
	// The token goes by name only; a fallback login has none, so its scan skips the env_token kinds.
	const withToken = login?.mode === "token";
	const args = ["--dir", resultsDir, "--key-file", keyFile, ...(withToken ? ["--token-env", TOKEN_ENV] : [])];
	try {
		const scan = await callHelper("scan-secrets", args, { deps, env: withToken ? { [TOKEN_ENV]: login.env[TOKEN_ENV] } : {} });
		const hits = Array.isArray(scan.hits) ? scan.hits.map(({ file, kind }) => ({ file, kind })) : [];
		if (scan.clean !== true && hits.length === 0) return { clean: false, hits, error: "the scan answered not clean without naming a file" };
		return { clean: scan.clean === true, hits, error: null };
	} catch (error) {
		return { clean: false, hits: [], error: error instanceof HelperRefusal ? error.reason : errorText(error) };
	}
}

export async function readVersions(layout, vault, turns, deps) {
	let tomo = "unknown";
	try {
		tomo = versionHeader(await deps.fs.readFile(layout.tomoVersionFile, "utf8"));
	} catch {
		// Reported as unknown.
	}
	return {
		tomo,
		kado: vault ? await pluginVersion(vault, KADO_PLUGIN, deps) : "unknown",
		hashi: vault ? await pluginVersion(vault, HASHI_PLUGIN, deps) : "unknown",
		claude: claudeVersion(turns),
	};
}
