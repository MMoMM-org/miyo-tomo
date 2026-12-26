// version: 0.1.5
// report.mjs — turns one live walk's outcome into its verdict, its
// `report.md` and its machine twin `run.json`, and stores what the run left
// behind in a new results folder (spec 049 T3.6, PRD F7, SDD "Run record").
// It exists so that the verdict rules live in one place: an abort keeps its
// kind, a failed check, a secret in the results, a scan that could not see
// everything, or a change to the owner's state is a FAIL. The report is
// rendered from the record, so the two can never disagree. It starts no
// process; every file access goes through the injected `fs`.
import path from "node:path";

export const VERDICTS = Object.freeze({ pass: "PASS", fail: "FAIL", aborted: "ABORTED" });

/** Files that never go into the results, whatever folder they sit in. */
export const FORBIDDEN_RESULT_NAMES = Object.freeze([".credentials.json", ".claude.json", ".mcp.json", "tomo-install.json", "data.json"]);
/** The only file kind copied from the run home's session folder. */
const TRANSCRIPT_EXTENSION = ".jsonl";
/** The session transcripts, relative to the run home. */
export const TRANSCRIPT_SOURCE = path.join(".claude", "projects");

/** Teardown steps whose failure leaves a secret or a running container behind: the run is a FAIL. */
const FAILING_TEARDOWN_STEPS = Object.freeze(["credentials", "container"]);
const failsRun = (error) => FAILING_TEARDOWN_STEPS.includes(error?.step);

/** The failures a run's teardown errors give: one `teardown failed: <step>: <message>` per failed credentials removal or container stop. */
export function teardownFailures(teardownErrors = []) {
	return teardownErrors.filter(failsRun).map((error) => `teardown failed: ${error.step}: ${error.message}`);
}

const PASS_MARK = "✓";
const FAIL_MARK = "✗";
const UNKNOWN = "unknown";
const VERSION_HEADER = /^#\s*version:\s*(\S+)/m;

/** `20261215T160012Z` for a millisecond time. */
export function utcStamp(ms) {
	return new Date(ms).toISOString().replace(/\.\d{3}Z$/, "Z").replace(/[-:]/g, "");
}

/**
 * Creates `<root>/<stamp>-<walk>` (or `…-2`, `…-3` when taken) and resolves
 * its path. Never reuses or empties an existing folder, never removes one.
 */
export async function createResultsDir(root, stamp, walkName, { fs }) {
	await fs.mkdir(root, { recursive: true });
	for (let attempt = 1; ; attempt += 1) {
		const dir = path.join(root, attempt === 1 ? `${stamp}-${walkName}` : `${stamp}-${walkName}-${attempt}`);
		try {
			await fs.mkdir(dir);
			return dir;
		} catch (error) {
			if (error.code !== "EEXIST") throw error;
		}
	}
}

/** `turn-<n>.jsonl` in `<dir>/turns`: the raw stream, or the events one per line when no raw stream came. */
export async function writeTurnFile(dir, n, answer, { fs }) {
	const turns = path.join(dir, "turns");
	await fs.mkdir(turns, { recursive: true });
	const events = Array.isArray(answer?.events) ? answer.events : [];
	const text = typeof answer?.stdout === "string" ? answer.stdout : events.map((event) => JSON.stringify(event)).join("\n") + (events.length ? "\n" : "");
	const file = path.join(turns, `turn-${n}.jsonl`);
	await fs.writeFile(file, text, { mode: 0o600 });
	return file;
}

const isForbidden = (name) => FORBIDDEN_RESULT_NAMES.includes(name);

/**
 * Copies the session transcripts (`*.jsonl` below `<home>/.claude/projects`)
 * into `<dest>/transcripts`, keeping their relative paths. Links are not
 * followed; a forbidden name is never copied, whatever its extension.
 * Resolves the copied relative paths; a missing source folder copies nothing.
 */
export async function copyTranscripts(home, dest, { fs }) {
	const source = path.join(home, TRANSCRIPT_SOURCE);
	const target = path.join(dest, "transcripts");
	const copied = [];
	const walk = async (dir) => {
		let entries;
		try {
			entries = await fs.readdir(dir, { withFileTypes: true });
		} catch (error) {
			if (error.code === "ENOENT" && dir === source) return;
			throw error;
		}
		for (const entry of entries) {
			const full = path.join(dir, entry.name);
			if (entry.isDirectory()) {
				await walk(full);
				continue;
			}
			if (!entry.isFile() || isForbidden(entry.name) || path.extname(entry.name) !== TRANSCRIPT_EXTENSION) continue;
			const relative = path.relative(source, full);
			await fs.mkdir(path.join(target, path.dirname(relative)), { recursive: true });
			await fs.copyFile(full, path.join(target, relative));
			copied.push(relative.split(path.sep).join("/"));
		}
	};
	await walk(source);
	return copied.sort();
}

/** The `# version: X.Y.Z` of a file's text, or "unknown". */
export function versionHeader(text) {
	return VERSION_HEADER.exec(String(text ?? ""))?.[1] ?? UNKNOWN;
}

/** `version` of `<vault>/.obsidian/plugins/<id>/manifest.json`, or "unknown". */
export async function pluginVersion(vault, id, { fs }) {
	try {
		const manifest = JSON.parse(await fs.readFile(path.join(vault, ".obsidian", "plugins", id, "manifest.json"), "utf8"));
		return typeof manifest?.version === "string" && manifest.version !== "" ? manifest.version : UNKNOWN;
	} catch {
		return UNKNOWN;
	}
}

/** `claude_code_version` of the first `system`/`init` event across the turns, or "unknown". */
export function claudeVersion(turns) {
	for (const turn of turns ?? []) {
		for (const event of turn.events ?? []) {
			if (event?.type === "system" && event.subtype === "init" && typeof event.claude_code_version === "string") return event.claude_code_version;
		}
	}
	return UNKNOWN;
}

/** The owner-state paths whose hash differs between `before` and `after`, sorted. */
export function changedOwnerPaths(before, after) {
	const keys = new Set([...Object.keys(before ?? {}), ...Object.keys(after ?? {})]);
	return [...keys].filter((key) => before?.[key] !== after?.[key]).sort();
}

/**
 * The verdict of a run: `{verdict, failures}`. An abort gives ABORTED unless
 * one of the findings that are failures in any run is present: a secret hit,
 * a scan that could not run, a changed or unhashed owner state, a failed
 * credentials removal or container stop. Without an abort, any failed check
 * is a FAIL too. Other teardown errors never change the verdict.
 */
export function decideVerdict({ abort, checks = [], secrets, ownerState, teardownErrors = [] }) {
	const findings = [];
	if (secrets?.error) findings.push(`secret scan could not see everything: ${secrets.error}`);
	for (const hit of secrets?.hits ?? []) findings.push(`secret in results: ${hit.file} (${hit.kind})`);
	if (ownerState?.error) findings.push(`owner state not checked: ${ownerState.error}`);
	else if (ownerState && ownerState.unchanged === false) findings.push(`owner state changed: ${ownerState.changed.join(", ")}`);
	findings.push(...teardownFailures(teardownErrors));
	if (findings.length > 0) return { verdict: VERDICTS.fail, failures: [...findings, ...failedChecks(checks)] };
	if (abort) return { verdict: VERDICTS.aborted, failures: [] };
	const failed = failedChecks(checks);
	return { verdict: failed.length > 0 ? VERDICTS.fail : VERDICTS.pass, failures: failed };
}

function failedChecks(checks) {
	return checks.filter((check) => !check.passed).map((check) => `check failed: ${check.name}${check.detail ? ` (${check.detail})` : ""}`);
}

const round4 = (value) => (typeof value === "number" && Number.isFinite(value) ? Math.round(value * 10_000) / 10_000 : null);

/**
 * The run record (`run.json`). `input`: `{walk, runId, resultsDir, startedMs,
 * endedMs, login, abort, run (dialogue RunState or null), checks, secrets,
 * ownerState, versions, changedFiles, transcripts, kept, teardownErrors, held}`.
 */
export function buildRunRecord(input) {
	const run = input.run ?? null;
	const { verdict, failures } = decideVerdict(input);
	const abort = input.abort ?? null;
	return {
		walk: input.walk,
		run_id: input.runId,
		verdict,
		abort_kind: abort?.kind ?? null,
		abort_reason: abort ? abort.reason ?? abort.message ?? null : null,
		abort_text: typeof abort?.text === "string" ? abort.text : null,
		failures,
		started_at: new Date(input.startedMs).toISOString(),
		duration_s: Math.round((input.endedMs - input.startedMs) / 100) / 10,
		login: input.login ?? null,
		turns: (run?.turns ?? []).map((turn) => ({
			n: turn.n,
			sent: turn.sent,
			cost_usd: round4(turn.cost_usd),
			duration_s: turn.duration_s,
			pending_agents: turn.pending_agents,
		})),
		vault_actions: (run?.vault_actions ?? []).map(({ step, action, result }) => ({ step, action: Object.keys(action ?? {})[0] ?? null, path: result?.path ?? null, ok: result?.ok === true })),
		session_cost_usd: round4(run?.session_cost_usd ?? 0),
		graders: (input.checks ?? []).map(({ name, turn, passed, detail }) => ({ name, turn: turn ?? null, passed: passed === true, detail: detail ?? null })),
		secrets: input.secrets ?? null,
		versions: { tomo: UNKNOWN, kado: UNKNOWN, hashi: UNKNOWN, claude: UNKNOWN, ...(input.versions ?? {}) },
		owner_state: input.ownerState ?? null,
		changed_vault_files: input.changedFiles ?? [],
		transcripts: input.transcripts ?? [],
		kept: input.kept ?? null,
		teardown_errors: input.teardownErrors ?? [],
		held: input.held === true,
		results: input.resultsDir,
	};
}

const money = (value) => `$${(value ?? 0).toFixed(4)}`;
const seconds = (value) => (typeof value === "number" ? `${value.toFixed(1)} s` : "– s");

/** One turn as a line; walk.mjs prints it live, report.md lists it. */
export function turnLine(turn) {
	return `turn ${turn.n}  ${turn.sent}  ${seconds(turn.duration_s)}  ${money(turn.cost_usd)}`;
}

const verdictLabel = (record) => (record.verdict === VERDICTS.aborted ? `ABORTED(${record.abort_kind ?? "harness"})` : record.verdict);

/** The closing line: verdict, walk, turns, session cost, duration. */
export function summaryLine(record) {
	const turns = `${record.turns.length} turn${record.turns.length === 1 ? "" : "s"}`;
	return `${verdictLabel(record)} ${record.walk}  ${turns}  ${money(record.session_cost_usd)}  ${(record.duration_s / 60).toFixed(1)} min`;
}

const ABORT_TEXT_INDENT = "    ";
/** Each line of `text` indented, so that no line of it can start like a verdict or a finding line. */
const indented = (text) => text.split("\n").map((line) => `${ABORT_TEXT_INDENT}${line}`);

/**
 * Vault actions, checks, findings, versions and teardown notes: the part
 * report.md and the terminal share. `abortText(record)` gives the lines after
 * the abort line when the record has an abort text: report.md holds the full
 * text, the terminal a pointer to report.md.
 */
function findingLines(record, abortText) {
	const lines = [];
	for (const action of record.vault_actions) lines.push(`vault ${action.action} ${action.path ?? "(no path)"}  ${action.ok ? "ok" : "not ok"}`);
	for (const check of record.graders) lines.push(`${check.passed ? PASS_MARK : FAIL_MARK} ${check.name}${!check.passed && check.detail ? ` — ${check.detail}` : ""}`);
	if (record.abort_reason) lines.push(`abort: ${record.abort_reason}`);
	if (typeof record.abort_text === "string") lines.push(...abortText(record));
	if (record.secrets === null) lines.push("secret scan: not run");
	else if (record.secrets.error) lines.push(`${FAIL_MARK} secret scan could not see everything: ${record.secrets.error}`);
	else if (record.secrets.hits.length === 0) lines.push("no secret in results");
	else for (const hit of record.secrets.hits) lines.push(`${FAIL_MARK} secret in results: ${hit.file} (${hit.kind})`);
	const owner = record.owner_state;
	if (owner === null) lines.push("owner state: not checked");
	else if (owner.error) lines.push(`${FAIL_MARK} owner state not checked: ${owner.error}`);
	else if (owner.unchanged) lines.push("owner state unchanged");
	else lines.push(`${FAIL_MARK} owner state changed: ${owner.changed.join(", ")}`);
	lines.push(`changed vault files: ${record.changed_vault_files.length}`);
	const v = record.versions;
	lines.push(`versions: tomo ${v.tomo}  kado ${v.kado}  hashi ${v.hashi}  claude ${v.claude}`);
	if (record.kept) lines.push(`kept: vault ${record.kept.vault}  instance ${record.kept.instance}  home ${record.kept.home}`);
	// The run vault went to the owner after the grading (walk.mjs run --hold).
	if (record.held) lines.push("held: yes");
	for (const error of record.teardown_errors) lines.push(`${failsRun(error) ? `${FAIL_MARK} ` : ""}teardown: ${error.step}: ${error.message}`);
	return lines;
}

/** `report.md` from a run record: the verdict line first (F7-AC1), then the run, turns, findings and totals. */
export function renderReport(record) {
	const lines = [`${verdictLabel(record)} ${record.walk}`, "", `run ${record.run_id}  login ${record.login ?? "none"}  started ${record.started_at}`, ""];
	for (const turn of record.turns) lines.push(turnLine(turn));
	lines.push("", ...findingLines(record, (r) => ["abort text:", ...indented(r.abort_text)]), "", summaryLine(record), `Results: ${record.results}`);
	return `${lines.join("\n")}\n`;
}

/** What the terminal prints after the live turn lines: the findings, then the summary line, then `Results: <dir>`. */
export function renderTerminalTail(record) {
	return [...findingLines(record, () => ["abort text: in report.md"]), summaryLine(record), `Results: ${record.results}`];
}

/** Writes `report.md` and `run.json` into the record's results folder (0600). */
export async function writeReport(record, { fs }) {
	await fs.writeFile(path.join(record.results, "run.json"), `${JSON.stringify(record, null, 2)}\n`, { mode: 0o600 });
	await fs.writeFile(path.join(record.results, "report.md"), renderReport(record), { mode: 0o600 });
}
