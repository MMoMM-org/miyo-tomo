// version: 0.3.0
// walk.mjs — the owner's command for automated live walks (spec 049 T3.6):
//   node scripts/live-walk/walk.mjs run <walk> [--keep] [--hold] [--runs N]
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
import { hostFailure, resolveHost } from "../docs-shots/lib/host.mjs";
import { defaultLayout, errorText, EXIT_FAIL, EXIT_HOST, EXIT_PASS, HostError, parseArgs } from "./lib/args.mjs";
import { commandList, commandSnapshot } from "./lib/commands.mjs";
import { createContainer } from "./lib/container.mjs";
import { realDeps } from "./lib/deps.mjs";
import { backgroundAgents, classifyTurn, playWalk } from "./lib/dialogue.mjs";
import { withRunEnvironment } from "./lib/environment.mjs";
import { waitForOwner } from "./lib/hold.mjs";
import { LoginAbort, unlockLogin } from "./lib/login.mjs";
import { callHelper } from "./lib/python.mjs";
import {
	buildRunRecord,
	changedOwnerPaths,
	copyTranscripts,
	createResultsDir,
	renderTerminalTail,
	teardownFailures,
	turnLine,
	utcStamp,
	VERDICTS,
	versionHeader,
	writeReport,
	writeTurnFile,
} from "./lib/report.mjs";
import { assertResultsIgnored, CHANGED_FILES, gradeRun, hashOwnerState, hashSeededNotes, loadWalkByName, ownerPaths, readGolden, readVersions, scanResults, withChangedSeeds } from "./lib/run-steps.mjs";

/** A delivered instruction set in the run vault's changed files: the pair the owner applies during a hold. */
const DELIVERED_SET = /^100 Inbox\/[^/]+_instructions\.(?:json|md)$/;

/**
 * The one way a run record is built: a run's fixed facts (`walk`, `runId`,
 * `resultsDir`, `startedMs`, `login`) plus what is known so far; every part
 * not given is empty, and `endedMs` is now.
 */
function recordFor({ walk, runId, resultsDir, startedMs, login }, parts, deps) {
	return buildRunRecord({
		walk: walk.name, runId, resultsDir, startedMs, endedMs: deps.now(), login,
		abort: null, run: null, checks: [], secrets: null, ownerState: null, versions: {},
		changedFiles: [], transcripts: [], kept: null, teardownErrors: [], held: false,
		...parts,
	});
}

/** One run: owner state before (no folder exists yet if it fails), own results folder, the environment, owner state after. Resolves `{verdict, exitCode, record}`. */
async function runOnce(walk, { keep, hold, login, golden, layout, tomoVersion, obsidianBin, deps, seams }) {
	const startedMs = deps.now();
	const stamp = utcStamp(startedMs);
	const runId = `${stamp}-${seams.newRunSuffix()}`;
	const statePaths = ownerPaths(layout, golden);
	const before = await hashOwnerState(statePaths, deps).catch((error) => {
		throw new HostError(`owner state could not be hashed before the run: ${errorText(error)}`);
	});
	const resultsDir = await createResultsDir(layout.resultsRoot, stamp, walk.name, deps);
	const facts = { walk, runId, resultsDir, startedMs, login: login.mode };
	deps.stdout(`[live-walk] ${walk.name} run ${runId}`);

	let inside = null;
	let envAbort = null;
	let teardownErrors = [];
	let kept = null;
	let hostError = null;
	// Set by the scan inside fn on either path; a throw inside fn would otherwise lose it.
	let secrets = null;
	/** Everything inside the environment: dialogue, checks, copies, report so far, secret scan. */
	async function walkInside(env) {
		const vaultBefore = await snapshotVault(env.paths.vault);
		const seedsBefore = await hashSeededNotes(walk, env.paths.vault, deps);
		let turnNumber = 0;
		const container = {
			turn: async (text, options) => {
				const answer = await env.container.turn(text, options);
				turnNumber += 1;
				await writeTurnFile(resultsDir, turnNumber, answer, deps);
				const turnFacts = classifyTurn(turnNumber, Array.isArray(answer?.events) ? answer.events : [], Boolean(answer?.timedOut), walk.limits, answer ?? {}, backgroundAgents(walk));
				deps.stdout(turnLine({ n: turnNumber, sent: text, duration_s: turnFacts.durationS ?? null, cost_usd: turnFacts.cost ?? 0 }));
				return answer;
			},
		};
		const python = (subcommand, args) => callHelper(subcommand, args, { deps });
		const run = await seams.playWalk(walk, { container, python, limits: walk.limits, kado: env.kado, vault: env.paths.vault, newSessionId: seams.newSessionId });
		// The changed list goes into the results before the grading, which reads it (vault_changed, an amend set).
		const changedFiles = withChangedSeeds(changedPaths(vaultBefore, await snapshotVault(env.paths.vault)), seedsBefore, await hashSeededNotes(walk, env.paths.vault, deps));
		await deps.fs.writeFile(path.join(resultsDir, CHANGED_FILES), changedFiles.map((file) => `${file}\n`).join(""), { mode: 0o600 });
		const checks = await gradeRun(walk, run, { resultsDir, layout, vault: env.paths.vault, deps });
		const transcripts = await copyTranscripts(env.paths.home, resultsDir, deps);
		const versions = await readVersions(layout, env.paths.vault, run.turns, deps);
		// The report so far goes into the results before the scan, so the scan sees it too.
		await writeReport(recordFor(facts, { abort: run.abort, run, checks, versions, changedFiles, transcripts }, deps), deps);
		secrets = await scanResults(resultsDir, env.kado.keyFile, login, deps);
		return { run, checks, changedFiles, transcripts, versions, secrets };
	}
	let held = false;
	/** After the grading, with the container and the credentials gone: the run's Obsidian stays open for the owner. */
	async function holdForOwner({ vault, result }) {
		const soFar = recordFor(facts, { abort: result?.run?.abort ?? null, run: result?.run ?? null, checks: result?.checks ?? [], secrets: result?.secrets ?? null }, deps);
		const label = soFar.verdict === VERDICTS.aborted ? `ABORTED(${soFar.abort_kind ?? "harness"})` : soFar.verdict;
		deps.stdout(`[live-walk] holding: verdict so far ${label} (before teardown and the owner-state check)`);
		deps.stdout(`vault: ${vault}`);
		const delivered = (result?.changedFiles ?? []).filter((file) => DELIVERED_SET.test(file));
		if (delivered.length === 0) deps.stdout("no instruction set was delivered");
		for (const file of delivered) deps.stdout(`delivered: ${file}`);
		deps.stdout("Apply the set in Hashi in this run's Obsidian window, never in your own Obsidian. Press Enter or Ctrl-C to end the hold and tear down.");
		held = true;
		const how = await seams.waitForOwner(deps);
		deps.stdout(`[live-walk] hold ended (${how}); tearing down`);
	}
	const envOpts = { runId, golden: layout.golden, reviewSetupFrom: layout.reviewSetupFrom, login, tomoVersion, obsidianBin, keep, ...(hold ? { hold: holdForOwner } : {}) };
	try {
		const outcome = await seams.withRunEnvironment(walk, envOpts, async (env) => {
			try {
				return await walkInside(env);
			} catch (error) {
				// Turn files may already be in the results: scan them while the key file still exists, then rethrow unchanged.
				secrets = await scanResults(resultsDir, env.kado.keyFile, login, deps);
				throw error;
			}
		}, { deps });
		inside = outcome.result;
		envAbort = outcome.abort;
		teardownErrors = outcome.teardownErrors ?? [];
		kept = outcome.kept;
	} catch (error) {
		// The environment sets them on its rejection: a failed teardown must reach the verdict on this path too.
		teardownErrors = Array.isArray(error?.teardownErrors) ? error.teardownErrors : [];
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
	const record = recordFor(facts, {
		...(inside ?? {}),
		secrets,
		abort: envAbort ?? inside?.run?.abort ?? (hostError ? { kind: "harness", reason: errorText(hostError) } : null),
		ownerState,
		versions,
		kept,
		teardownErrors,
		held,
	}, deps);
	await writeReport(record, deps);
	for (const line of renderTerminalTail(record)) deps.stdout(line);
	if (hostError) {
		deps.stderr(errorText(hostError));
		for (const failure of teardownFailures(teardownErrors)) deps.stderr(failure);
		return { verdict: record.verdict, exitCode: EXIT_HOST, record };
	}
	return { verdict: record.verdict, exitCode: record.verdict === VERDICTS.pass ? EXIT_PASS : EXIT_FAIL, record };
}

/** A login that could not be had: one results folder with an ABORTED(harness) report; nothing else ran. */
async function reportLoginAbort(walk, error, { layout, tomoVersion, deps }) {
	const startedMs = deps.now();
	const stamp = utcStamp(startedMs);
	const resultsDir = await createResultsDir(layout.resultsRoot, stamp, walk.name, deps);
	const record = recordFor({ walk, runId: `${stamp}-login`, resultsDir, startedMs, login: null }, { abort: { kind: "harness", reason: error.message }, versions: { tomo: tomoVersion } }, deps);
	await writeReport(record, deps);
	for (const line of renderTerminalTail(record)) deps.stdout(line);
	return EXIT_FAIL;
}

async function commandRun(args, layout, deps, seams) {
	if (args.hold && deps.stdinIsTTY !== true) throw new HostError("--hold needs a terminal: stdin is not a terminal");
	// Docker is checked by checkImage below: a docker that cannot start or answer exits 2 there.
	// Absolute before the check, so a relative OBSIDIAN_BIN is checked and passed on as the same path.
	const env = deps.env.OBSIDIAN_BIN ? { ...deps.env, OBSIDIAN_BIN: path.resolve(deps.env.OBSIDIAN_BIN) } : deps.env;
	const host = resolveHost({ platform: deps.platform, nodeVersion: deps.nodeVersion, env, exists: deps.exists });
	const wrongHost = hostFailure(host);
	if (wrongHost !== null) throw new HostError(`live walk cannot run here; missing: ${wrongHost.missing.join("; ")}.`);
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
		const outcome = await runOnce(walk, { keep: args.keep, hold: args.hold, login, golden, layout, tomoVersion, obsidianBin: host.bin, deps, seams });
		tally[outcome.verdict] += 1;
		if (outcome.exitCode === EXIT_HOST) return EXIT_HOST;
		if (outcome.exitCode !== EXIT_PASS) exitCode = EXIT_FAIL;
	}
	if (args.runs > 1) deps.stdout(`${args.runs} runs: ${tally.PASS} PASS, ${tally.FAIL} FAIL, ${tally.ABORTED} ABORTED`);
	return exitCode;
}

const realSeams = {
	withRunEnvironment,
	playWalk,
	unlockLogin,
	checkImage: (deps) => createContainer(deps, { runId: "image-check" }).checkImage(),
	newRunSuffix: () => randomBytes(3).toString("hex"),
	newSessionId: randomUUID,
	waitForOwner: () => waitForOwner(process.stdin),
};

/**
 * One invocation; resolves the exit code. `overrides` are deps (see
 * deps.mjs `testDeps`) plus the seams `withRunEnvironment`, `playWalk`,
 * `unlockLogin`, `checkImage`, `newRunSuffix`, `newSessionId`, `waitForOwner` and a full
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
