// version: 0.1.2
// walk.mjs — the owner's command for automated live walks (spec 049 T3.6):
//   node scripts/live-walk/walk.mjs run <walk> [--keep] [--runs N]
//   node scripts/live-walk/walk.mjs snapshot [--source <test vault>]
//   node scripts/live-walk/walk.mjs list
// It exists to hold the order of a run in one place (SDD Runtime View):
// preconditions → owner state → login → environment → dialogue → grade and
// set check → report, transcripts, secret scan → teardown → owner state
// again → exit. Every check that reads the run's vault copy or home runs
// inside the environment, before teardown removes them. Exit codes: 0 PASS,
// 1 FAIL or ABORTED, 2 usage or host problems. Tests call `run(argv,
// overrides)`; the real world comes only from realDeps(), which refuses in
// a test run or CI.
import { randomBytes, randomUUID } from "node:crypto";
import { existsSync, realpathSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

import { changedPaths, snapshotVault } from "../docs-shots/lib/hashi.mjs";
import { createContainer } from "./lib/container.mjs";
import { loadWalk, WalkError } from "./lib/definition.mjs";
import { realDeps } from "./lib/deps.mjs";
import { classifyTurn, playWalk } from "./lib/dialogue.mjs";
import { withRunEnvironment } from "./lib/environment.mjs";
import { LoginAbort, TOKEN_ENV, unlockLogin } from "./lib/login.mjs";
import { callHelper, HarnessError, HelperRefusal } from "./lib/python.mjs";
import {
	buildRunRecord,
	changedOwnerPaths,
	claudeVersion,
	copyTranscripts,
	createResultsDir,
	pluginVersion,
	renderTerminalTail,
	turnLine,
	utcStamp,
	VERDICTS,
	versionHeader,
	writeReport,
	writeTurnFile,
} from "./lib/report.mjs";

const EXIT_PASS = 0;
const EXIT_FAIL = 1;
const EXIT_HOST = 2;
// Every run spends model money: the cap stops a typo like --runs 200 before it starts.
const MAX_RUNS = 20;
const WALK_NAME = /^[a-z0-9][a-z0-9-]*$/;
const GIT_TIMEOUT_MS = 30_000;
const KADO_PLUGIN = "miyo-kado";
const HASHI_PLUGIN = "miyo-tomo-hashi";

const USAGE = [
	"usage: node scripts/live-walk/walk.mjs run <walk> [--keep] [--runs N]",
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

/** Parses argv into `{command, walk?, keep, runs, source?}`; throws UsageError. */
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
	const args = { command, walk: null, keep: false, runs: 1 };
	for (let i = 0; i < rest.length; i += 1) {
		const arg = rest[i];
		if (arg === "--keep") args.keep = true;
		else if (arg === "--runs") {
			const value = rest[(i += 1)];
			if (!/^\d+$/.test(value ?? "") || Number(value) < 1 || Number(value) > MAX_RUNS) throw new UsageError(`--runs needs a whole number from 1 to ${MAX_RUNS}`);
			args.runs = Number(value);
		} else if (!arg.startsWith("-") && args.walk === null) args.walk = arg;
		else throw new UsageError(`unknown argument ${JSON.stringify(arg)}\n${USAGE}`);
	}
	if (args.walk === null) throw new UsageError(`run needs a walk name\n${USAGE}`);
	if (!WALK_NAME.test(args.walk)) throw new UsageError(`walk name ${JSON.stringify(args.walk)} is not [a-z0-9-]`);
	return args;
}

const errorText = (error) => (error instanceof Error ? error.message : String(error));

/** `git check-ignore` must say the results area is ignored, or nothing starts (F8-AC3). */
async function assertResultsIgnored(layout, deps) {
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
async function readGolden(layout, deps) {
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

function loadWalkByName(layout, name) {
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

function ownerPaths(layout, golden) {
	return [layout.ownerState.registry, layout.ownerState.instance, layout.ownerState.home, golden.source];
}

async function hashOwnerState(paths, deps) {
	return callHelper("hash-state", ["--paths", ...paths], { deps });
}

/**
 * The checks inside the environment, while the vault copy and home exist:
 * grade (transcript and vault graders), the canary, validate-set. Only a run
 * that finished is graded. A refused or failed check is a failed check.
 */
async function gradeRun(walk, run, { resultsDir, layout, vault, deps }) {
	if (run.abort || !run.finished) return [];
	const checks = [];
	const graders = path.join(layout.walksDir, walk.name, "graders");
	try {
		const graded = await callHelper("grade", ["--turns", path.join(resultsDir, "turns"), "--graders", graders, "--vault", vault], { deps });
		for (const result of graded.results ?? []) checks.push({ name: result.name, turn: result.turn ?? null, passed: result.passed === true, detail: result.detail ?? null });
		checks.push({ name: "subagent-canary", turn: null, passed: graded.canary === true, detail: graded.canary === true ? null : "no subagent event in the trace" });
	} catch (error) {
		checks.push({ name: "grade", turn: null, passed: false, detail: errorText(error) });
	}
	try {
		const set = await callHelper("validate-set", ["--vault", vault, "--period", walk.period], { deps });
		checks.push({ name: "set-valid", turn: null, passed: set.ok === true, detail: set.ok === true ? null : (set.errors ?? []).join("; ") || "not ok" });
	} catch (error) {
		checks.push({ name: "set-valid", turn: null, passed: false, detail: errorText(error) });
	}
	return checks;
}

/** scan-secrets over the results; a refusal (exit 2) or any other failure is `{error}`, which fails the run. */
async function scanResults(resultsDir, keyFile, login, deps) {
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

async function readVersions(layout, vault, turns, deps) {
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

/** One run: own results folder, owner state before and after, the environment. Resolves `{verdict, exitCode, record}`. */
async function runOnce(walk, { keep, login, golden, layout, tomoVersion, deps, seams }) {
	const startedMs = deps.now();
	const stamp = utcStamp(startedMs);
	const runId = `${stamp}-${seams.newRunSuffix()}`;
	const resultsDir = await createResultsDir(layout.resultsRoot, stamp, walk.name, deps);
	deps.stdout(`[live-walk] ${walk.name} run ${runId}`);
	const statePaths = ownerPaths(layout, golden);
	const before = await hashOwnerState(statePaths, deps).catch((error) => {
		throw new HostError(`owner state could not be hashed before the run: ${errorText(error)}`);
	});

	let inside = null;
	let envAbort = null;
	let teardownErrors = [];
	let kept = null;
	let hostError = null;
	try {
		const outcome = await seams.withRunEnvironment(walk, { runId, golden: layout.golden, reviewSetupFrom: layout.reviewSetupFrom, login, tomoVersion, keep }, async (env) => {
			const vaultBefore = await snapshotVault(env.paths.vault);
			let turnNumber = 0;
			const container = {
				turn: async (text, options) => {
					const answer = await env.container.turn(text, options);
					turnNumber += 1;
					await writeTurnFile(resultsDir, turnNumber, answer, deps);
					const facts = classifyTurn(turnNumber, Array.isArray(answer?.events) ? answer.events : [], Boolean(answer?.timedOut), walk.limits, answer ?? {});
					deps.stdout(turnLine({ n: turnNumber, sent: text, duration_s: facts.durationS ?? null, cost_usd: facts.cost ?? 0 }));
					return answer;
				},
			};
			const python = (subcommand, args) => callHelper(subcommand, args, { deps });
			const run = await seams.playWalk(walk, { container, python, limits: walk.limits, kado: env.kado, newSessionId: seams.newSessionId });
			const checks = await gradeRun(walk, run, { resultsDir, layout, vault: env.paths.vault, deps });
			const changedFiles = changedPaths(vaultBefore, await snapshotVault(env.paths.vault));
			await deps.fs.writeFile(path.join(resultsDir, "changed-files.txt"), changedFiles.map((file) => `${file}\n`).join(""), { mode: 0o600 });
			const transcripts = await copyTranscripts(env.paths.home, resultsDir, deps);
			const versions = await readVersions(layout, env.paths.vault, run.turns, deps);
			// The report so far goes into the results before the scan, so the scan sees it too.
			await writeReport(buildRunRecord({ walk: walk.name, runId, resultsDir, startedMs, endedMs: deps.now(), login: login.mode, abort: run.abort, run, checks, secrets: null, ownerState: null, versions, changedFiles, transcripts }), deps);
			const secrets = await scanResults(resultsDir, env.kado.keyFile, login, deps);
			return { run, checks, changedFiles, transcripts, versions, secrets };
		}, { deps });
		inside = outcome.result;
		envAbort = outcome.abort;
		teardownErrors = outcome.teardownErrors ?? [];
		kept = outcome.kept;
	} catch (error) {
		if (error?.exitCode === EXIT_HOST) hostError = error;
		else envAbort = { kind: "harness", reason: `run error: ${errorText(error)}` };
	}

	let ownerState;
	try {
		const after = await hashOwnerState(statePaths, deps);
		const changed = changedOwnerPaths(before, after);
		ownerState = { before, after, unchanged: changed.length === 0, changed };
	} catch (error) {
		ownerState = { before, after: null, unchanged: false, changed: [], error: errorText(error) };
	}

	const versions = inside?.versions ?? (await readVersions(layout, null, [], deps));
	const record = buildRunRecord({
		walk: walk.name,
		runId,
		resultsDir,
		startedMs,
		endedMs: deps.now(),
		login: login.mode,
		abort: envAbort ?? inside?.run?.abort ?? (hostError ? { kind: "harness", reason: errorText(hostError) } : null),
		run: inside?.run ?? null,
		checks: inside?.checks ?? [],
		secrets: inside?.secrets ?? null,
		ownerState,
		versions,
		changedFiles: inside?.changedFiles ?? [],
		transcripts: inside?.transcripts ?? [],
		kept,
		teardownErrors,
	});
	await writeReport(record, deps);
	for (const line of renderTerminalTail(record)) deps.stdout(line);
	if (hostError) {
		deps.stderr(errorText(hostError));
		return { verdict: record.verdict, exitCode: EXIT_HOST, record };
	}
	return { verdict: record.verdict, exitCode: record.verdict === VERDICTS.pass ? EXIT_PASS : EXIT_FAIL, record };
}

/** A login that could not be had: one results folder with an ABORTED(harness) report; nothing else ran. */
async function reportLoginAbort(walk, error, { layout, tomoVersion, deps }) {
	const startedMs = deps.now();
	const stamp = utcStamp(startedMs);
	const resultsDir = await createResultsDir(layout.resultsRoot, stamp, walk.name, deps);
	const record = buildRunRecord({
		walk: walk.name, runId: `${stamp}-login`, resultsDir, startedMs, endedMs: deps.now(), login: null,
		abort: { kind: "harness", reason: error.message }, run: null, checks: [], secrets: null, ownerState: null,
		versions: { tomo: tomoVersion },
	});
	await writeReport(record, deps);
	for (const line of renderTerminalTail(record)) deps.stdout(line);
	return EXIT_FAIL;
}

async function commandRun(args, layout, deps, seams) {
	if (deps.platform !== "darwin") throw new HostError(`live walks run on macOS only (platform ${deps.platform})`);
	const walk = loadWalkByName(layout, args.walk);
	await assertResultsIgnored(layout, deps);
	await seams.checkImage(deps);
	const golden = await readGolden(layout, deps);
	let tomoVersion;
	try {
		tomoVersion = versionHeader(await deps.fs.readFile(layout.tomoVersionFile, "utf8"));
	} catch (error) {
		throw new HostError(`cannot read the Tomo version from ${layout.tomoVersionFile} (${error.code ?? error.message})`);
	}

	let login;
	try {
		login = await seams.unlockLogin({ limits: walk.limits, deps });
	} catch (error) {
		if (error instanceof LoginAbort) return reportLoginAbort(walk, error, { layout, tomoVersion, deps });
		throw error;
	}

	const tally = { [VERDICTS.pass]: 0, [VERDICTS.fail]: 0, [VERDICTS.aborted]: 0 };
	let exitCode = EXIT_PASS;
	for (let n = 1; n <= args.runs; n += 1) {
		const outcome = await runOnce(walk, { keep: args.keep, login, golden, layout, tomoVersion, deps, seams });
		tally[outcome.verdict] += 1;
		if (outcome.exitCode === EXIT_HOST) return EXIT_HOST;
		if (outcome.exitCode !== EXIT_PASS) exitCode = EXIT_FAIL;
	}
	if (args.runs > 1) deps.stdout(`${args.runs} runs: ${tally.PASS} PASS, ${tally.FAIL} FAIL, ${tally.ABORTED} ABORTED`);
	return exitCode;
}

async function commandList(layout, deps) {
	let names;
	try {
		names = (await deps.fs.readdir(layout.walksDir)).filter((name) => name.endsWith(".json")).map((name) => name.slice(0, -".json".length)).sort();
	} catch (error) {
		if (error.code !== "ENOENT") throw error;
		names = [];
	}
	if (names.length === 0) deps.stdout(`no walks in ${layout.walksDir}`);
	for (const name of names) {
		try {
			const walk = loadWalk(path.join(layout.walksDir, `${name}.json`));
			deps.stdout(`${name}  ${walk.period}  ${walk.steps.length} steps`);
		} catch (error) {
			deps.stdout(`${name}  invalid: ${errorText(error)}`);
		}
	}
	return EXIT_PASS;
}

async function commandSnapshot(args, layout, deps) {
	const source = args.source ?? layout.testVault;
	let answer;
	try {
		answer = await callHelper("snapshot", ["--source", source, "--dest", layout.golden], { deps });
	} catch (error) {
		if (error instanceof HelperRefusal || error instanceof HarnessError) throw new HostError(errorText(error));
		throw error;
	}
	deps.stdout(`golden: ${answer.dest}  ${answer.files} files  ${answer.bytes} bytes`);
	deps.stdout(`plugins: ${(answer.plugins ?? []).join(", ")}`);
	deps.stdout(`excluded: ${(answer.excluded ?? []).join(", ")}`);
	deps.stdout(`manifest: ${answer.manifest}`);
	return EXIT_PASS;
}

const realSeams = {
	withRunEnvironment,
	playWalk,
	unlockLogin,
	checkImage: (deps) => createContainer(deps, { runId: "image-check" }).checkImage(),
	newRunSuffix: () => randomBytes(3).toString("hex"),
	newSessionId: randomUUID,
};

/**
 * One invocation; resolves the exit code. `overrides` are deps (see
 * deps.mjs `testDeps`) plus the seams `withRunEnvironment`, `playWalk`,
 * `unlockLogin`, `checkImage`, `newRunSuffix`, `newSessionId` and a full
 * `layout` (see `defaultLayout`). Without overrides the real deps are used,
 * which refuse inside a test run or CI.
 */
export async function run(argv, overrides = null) {
	let deps;
	try {
		deps = overrides === null ? realDeps(process.env) : overrides;
	} catch (error) {
		console.error(errorText(error));
		return EXIT_HOST;
	}
	const seams = Object.fromEntries(Object.entries(realSeams).map(([name, real]) => [name, deps[name] ?? real]));
	try {
		const args = parseArgs(argv);
		const layout = deps.layout ?? defaultLayout(deps);
		if (args.command === "list") return await commandList(layout, deps);
		if (args.command === "snapshot") return await commandSnapshot(args, layout, deps);
		return await commandRun(args, layout, deps, seams);
	} catch (error) {
		if (error?.exitCode === EXIT_HOST) {
			deps.stderr(errorText(error));
			return EXIT_HOST;
		}
		throw error;
	}
}

const invokedDirectly = process.argv[1] !== undefined && existsSync(process.argv[1]) && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href;
if (invokedDirectly) {
	run(process.argv.slice(2)).then(
		(code) => {
			process.exitCode = code;
		},
		(error) => {
			console.error(errorText(error));
			process.exitCode = EXIT_HOST;
		},
	);
}
