// version: 0.1.0
// python.mjs — the one place the live-walk runner starts live_walk.py and
// reads its answer (spec 049). The helper's contract (one JSON object on
// stdout, exit 0 usable, exit 2 refusal, stderr apart) is checked here
// once, so every caller gets either a parsed object or a typed error.
import path from "node:path";

/** Default subprocess timeout per subcommand, in ms. */
export const HELPER_TIMEOUTS_MS = Object.freeze({
	// Copies the whole test vault once per snapshot.
	snapshot: 600_000,
	// Copies the golden folder and mints one key.
	"prepare-vault": 300_000,
	// install-tomo.sh is given 300 s by live_walk_install.py; this sits above it.
	install: 360_000,
	// Documented worst case about 135 s with two owner ports (live_walk_kado.py); a 429 storm is not waited out.
	probe: 180_000,
	// At most 6 sends of up to 30 s each (live_walk_kado.py), plus margin.
	"vault-action": 240_000,
	// Local file reads and pattern checks only.
	grade: 120_000,
	"validate-set": 60_000,
	"scan-secrets": 120_000,
	// Hashes the owner-state trees, which may be large.
	"hash-state": 300_000,
});

const EXIT_OK = 0;
const EXIT_REFUSED = 2;

/** live_walk.py answered exit 2: a guard, an argument or the file system refused. */
export class HelperRefusal extends Error {
	constructor(subcommand, reason) {
		super(`live_walk.py ${subcommand} refused: ${reason}`);
		this.name = "HelperRefusal";
		this.subcommand = subcommand;
		this.reason = reason;
	}
}

/** live_walk.py could not be used: no start, a timeout, a signal, an unexpected exit or an output off contract. `stderr` is kept apart. */
export class HarnessError extends Error {
	constructor(subcommand, problem, stderr = "") {
		super(`live_walk.py ${subcommand}: ${problem}`);
		this.name = "HarnessError";
		this.subcommand = subcommand;
		this.stderr = stderr;
	}
}

/** The one JSON object of `stdout`, or null when it is not exactly one object. */
function parseObject(stdout) {
	try {
		const value = JSON.parse(stdout);
		return value !== null && typeof value === "object" && !Array.isArray(value) ? value : null;
	} catch {
		return null;
	}
}

/**
 * Runs `live_walk.py <subcommand> ...args` through `deps.runProcess` and
 * resolves its JSON object (exit 0, `ok:false` verdicts included). Rejects
 * with HelperRefusal on exit 2 and HarnessError otherwise. The child's env
 * is `deps.env` plus `env`; neither is ever logged or put into an error.
 * The interpreter is `LIVE_WALK_PYTHON` or the repo's `venv/bin/python`.
 */
export async function callHelper(subcommand, args = [], { deps, timeoutMs, env = {} } = {}) {
	if (!Object.hasOwn(HELPER_TIMEOUTS_MS, subcommand)) {
		throw new HarnessError(subcommand, "unknown live_walk.py subcommand");
	}
	const timeout = timeoutMs ?? HELPER_TIMEOUTS_MS[subcommand];
	const python = deps.env.LIVE_WALK_PYTHON || path.join(deps.repoRoot, "venv/bin/python");
	const script = path.join(deps.repoRoot, "scripts/lib/live_walk.py");
	const result = await deps.runProcess({
		command: python,
		args: [script, subcommand, ...args],
		env: { ...deps.env, ...env },
		timeoutMs: timeout,
	});
	const stderr = result.stderr ?? "";
	if (result.spawnError) throw new HarnessError(subcommand, `could not start ${python} (${result.spawnError})`, stderr);
	if (result.timedOut) throw new HarnessError(subcommand, `timed out after ${Math.round(timeout / 1000)} s`, stderr);
	if (result.code !== EXIT_OK && result.code !== EXIT_REFUSED) {
		const how = result.code === null ? `killed by ${result.signal ?? "a signal"}` : `exit ${result.code}`;
		throw new HarnessError(subcommand, `unexpected ${how}`, stderr);
	}
	const answer = parseObject(result.stdout ?? "");
	if (answer === null) throw new HarnessError(subcommand, `stdout is not one JSON object (exit ${result.code})`, stderr);
	if (result.code === EXIT_REFUSED) {
		if (typeof answer.error !== "string") throw new HarnessError(subcommand, "exit 2 without an error reason", stderr);
		throw new HelperRefusal(subcommand, answer.error);
	}
	return answer;
}
