// version: 0.1.5
// dialogue.mjs — plays a validated walk turn by turn against a Tomo container
// and decides, after every turn, whether the run goes on, has finished or
// aborts, and of which kind (spec 049 T3.4, PRD F4/F5, SDD "Implementation
// Examples"). It owns no process: the container's `turn` and the Python
// helper come in injected, so tests replay recorded or synthetic streams.
//
// playWalk never throws for a run that goes wrong: every abort returns the
// RunState with the turns played so far (F5-AC6).
//
// Rules:
// - Every turn must be accounted for by the next step: an `expect` (its
//   question), an `expect_end_of_pass` (its last line), or, when no step is
//   left, the walk's `end` pattern on any line of the result text. A turn
//   nothing accounts for aborts as behaviour: "unexpected question" when the
//   last line is a question (numbered options or a trailing "?"), otherwise
//   "turn ended without a question and without the end line".
// - When the steps run out, the last turn must hold the `end` line, also
//   when the last step was an expect_end_of_pass or a vault step; otherwise
//   the run aborts as behaviour "turn ended without the end line".
// - max_turns is checked before each new turn. max_cost_usd ("reached"
//   means >=) is checked before each new turn and once more after the last.
// - Turn end classification order: timeout, no result event, is_error /
//   api_error_status (model), agent still pending (harness).

import { randomUUID } from "node:crypto";

import { INBOX_FOLDER, isInboxPath } from "./definition.mjs";

/** Options look like "1 Continue · 2 Start over · 3 Discard · 4 Abort". */
const OPTION = /(\d+)\s+([^·]+?)\s*(?=·|$)/g;
const REVIEW_DOC_WRITE = /review-doc\.py\s+write\b/;

const lastLine = (text) => text.trim().split("\n").at(-1) ?? "";
const parseOptions = (line) => [...line.matchAll(OPTION)].map((m) => ({ n: m[1], label: m[2].trim() }));
const isQuestion = (text) => {
	const line = lastLine(text).trim();
	return parseOptions(line).length > 0 || line.endsWith("?");
};

/** True when the last line of `resultText` ends the pass an `expect_end_of_pass` step names. */
export function matchesEndOfPass(step, resultText) {
	return new RegExp(step.expect_end_of_pass).test(lastLine(resultText));
}

/** True when any line of `resultText` holds the walk's `end` line. */
export function matchesEnd(walk, resultText) {
	const end = new RegExp(walk.end);
	return resultText.split("\n").some((line) => end.test(line));
}

/**
 * The answer to send for an `expect` step, or the abort it leads to.
 * `resultText` is the `.result` of the turn's last result event. `expect` is
 * tested against the whole result text; the options come from its last line only.
 */
export function answerFor(step, resultText) {
	const line = lastLine(resultText);
	if (!new RegExp(step.expect).test(resultText)) return unaccounted(resultText);
	if (step.answer.free !== undefined) return { send: step.answer.free };
	const hit = parseOptions(line).filter((o) => new RegExp(step.answer.option).test(o.label));
	if (hit.length !== 1) return { abort: { kind: "behaviour", reason: `option matched ${hit.length} times`, text: line } };
	return { send: hit[0].n };
}

function unaccounted(resultText) {
	const reason = isQuestion(resultText) ? "unexpected question" : "turn ended without a question and without the end line";
	return { abort: { kind: "behaviour", reason, text: resultText } };
}

const sumCost = (usage) => Object.values(usage ?? {}).reduce((sum, model) => sum + (Number(model?.costUSD) || 0), 0);

const messageOf = (error) => (error instanceof Error ? error.message : String(error));

/** Why the docker exec gave no result event: its spawn error or its exit code, never its stderr. */
function execCause({ spawnError, code } = {}) {
	if (spawnError) return `: docker exec could not start (${messageOf(spawnError)})`;
	if (typeof code === "number") return `: docker exec exited ${code}`;
	return "";
}

/**
 * Classifies a finished turn: `{abort}` or `{resultText, cost, sessionCost, pending}`.
 * `exec` carries the container's `killError`, `spawnError` and `code`;
 * its stderr is never read, since it may hold anything.
 */
export function classifyTurn(n, events, timedOut, limits, exec = {}) {
	if (timedOut) {
		const kill = exec.killError ? ` (container kill failed: ${messageOf(exec.killError)})` : "";
		return { abort: { kind: "harness", reason: `turn ${n} exceeded ${limits.turn_timeout_s}s${kill}`, limit: "turn_timeout_s", value: limits.turn_timeout_s } };
	}
	const last = events.filter((e) => e?.type === "result").at(-1);
	if (!last) return { abort: { kind: "harness", reason: `no result event (process died)${execCause(exec)}` } };
	if (last.is_error || last.api_error_status) {
		return { abort: { kind: "model", reason: String(last.api_error_status ?? last.subtype ?? "is_error") } };
	}
	const started = events.filter((e) => e?.subtype === "task_started" && e.task_type === "local_agent").map((e) => e.task_id);
	const done = new Set(events.filter((e) => e?.subtype === "task_notification").map((e) => e.task_id));
	const pending = started.filter((id) => !done.has(id)).length;
	const background = Number(last.subagent_stats?.started_in_background) || 0;
	const turnFacts = {
		resultText: typeof last.result === "string" ? last.result : "",
		cost: sumCost(last.model_usage_since_last_result),
		sessionCost: Number(last.total_cost_usd) || 0,
		pending,
		durationS: typeof last.duration_ms === "number" ? last.duration_ms / 1000 : null,
	};
	if (pending > 0 || background > 0) return { ...turnFacts, abort: { kind: "harness", reason: "agent still pending at turn end" } };
	return turnFacts;
}

/** Text of a tool_result's content: a string or a list of text blocks. */
function toolResultText(content) {
	if (typeof content === "string") return content;
	if (Array.isArray(content)) return content.filter((b) => b?.type === "text").map((b) => b.text).join("");
	return "";
}

/** `doc_path` of the last `review-doc.py write` result across `turns`, or null. */
export function lastReviewDocPath(turns) {
	const writes = new Set();
	let docPath = null;
	for (const event of turns.flatMap((t) => t.events)) {
		for (const block of event?.message?.content ?? []) {
			if (block?.type === "tool_use" && REVIEW_DOC_WRITE.test(block.input?.command ?? "")) writes.add(block.id);
			if (block?.type === "tool_result" && writes.has(block.tool_use_id)) {
				try {
					const output = JSON.parse(toolResultText(block.content).trim());
					if (typeof output?.doc_path === "string") docPath = output.doc_path;
				} catch {
					// Not the JSON object review-doc.py prints; this write gave no path.
				}
			}
		}
	}
	return docPath;
}

/**
 * Plays `walk` (validated by definition.mjs) and resolves its RunState:
 *   {session_id, turns: [{n, sent, events, result_text, cost_usd,
 *    session_cost_usd, duration_s, pending_agents}], session_cost_usd,
 *    vault_actions: [{step, action, result}], finished,
 *    abort: {kind: behaviour|model|harness, reason, limit?, value?, text?} | null}
 * `container.turn(text, {sessionId, resume, timeoutS})` → {events, timedOut};
 * `python(subcommand, args)` → the helper's JSON object (may throw
 * HelperRefusal / HarnessError); `kado` = {port, keyFile} of the run's Kado.
 */
export async function playWalk(walk, { container, python, limits, kado, newSessionId = randomUUID } = {}) {
	const lim = limits ?? walk.limits;
	const state = { session_id: newSessionId(), turns: [], session_cost_usd: 0, vault_actions: [], finished: false, abort: null };
	const stop = (abort) => {
		state.abort = abort;
		return state;
	};

	function costLimitReached() {
		if (state.session_cost_usd < lim.max_cost_usd) return null;
		return { kind: "behaviour", reason: `limit max_cost_usd ${lim.max_cost_usd} reached (session $${state.session_cost_usd.toFixed(4)})`, limit: "max_cost_usd", value: lim.max_cost_usd };
	}

	async function playTurn(text) {
		if (state.turns.length >= lim.max_turns) {
			return { kind: "behaviour", reason: `limit max_turns ${lim.max_turns} reached`, limit: "max_turns", value: lim.max_turns };
		}
		const overBudget = costLimitReached();
		if (overBudget) return overBudget;
		const n = state.turns.length + 1;
		let answer;
		try {
			answer = await container.turn(text, { sessionId: state.session_id, resume: n > 1, timeoutS: lim.turn_timeout_s, disallowedTools: walk.disallowed_tools ?? [] });
		} catch (error) {
			return { kind: "harness", reason: `turn ${n} could not run: ${error.message}` };
		}
		const events = Array.isArray(answer?.events) ? answer.events : [];
		const facts = classifyTurn(n, events, Boolean(answer?.timedOut), lim, answer ?? {});
		state.turns.push({
			n,
			sent: text,
			events,
			result_text: facts.resultText ?? null,
			cost_usd: facts.cost ?? 0,
			session_cost_usd: facts.sessionCost ?? null,
			duration_s: facts.durationS ?? null,
			pending_agents: facts.pending ?? 0,
		});
		if (facts.sessionCost !== undefined) state.session_cost_usd = facts.sessionCost;
		return facts.abort ?? null;
	}

	async function tick(step, index) {
		const docPath = lastReviewDocPath(state.turns);
		if (docPath === null) return { kind: "behaviour", reason: "tick: no review-doc.py write result with a doc_path in the trace" };
		if (!isInboxPath(docPath)) return { kind: "harness", reason: `tick: doc_path "${docPath}" lies outside ${INBOX_FOLDER}/` };
		const action = { tick: { ...step.vault.tick, path: docPath } };
		return runVaultAction(action, index);
	}

	async function runVaultAction(action, index) {
		let result;
		try {
			result = await python("vault-action", ["--port", String(kado.port), "--key-file", kado.keyFile, "--action", JSON.stringify(action)]);
		} catch (error) {
			return { kind: "harness", reason: `vault-action failed: ${error.message}` };
		}
		state.vault_actions.push({ step: index, action, result });
		// ok:false is harness: the helper's result does not separate "nothing to tick" from a failed write.
		if (!result?.ok) return { kind: "harness", reason: `vault-action not ok: ${result?.error ?? "no reason given"}` };
		return null;
	}

	try {
		// The result text of the last turn that no step has accounted for yet.
		let open = null;
		for (const [index, step] of walk.steps.entries()) {
			if (step.kind === "answer") {
				if (open === null) return stop({ kind: "harness", reason: `step ${index} expects a question but no turn is open` });
				const decision = answerFor(step, open);
				if (decision.abort) return stop(decision.abort);
				open = null;
				const abort = await playTurn(decision.send);
				if (abort) return stop(abort);
				open = state.turns.at(-1).result_text;
				continue;
			}
			if (step.kind === "expect_end_of_pass") {
				if (open === null) return stop({ kind: "harness", reason: `step ${index} expects the end of a pass but no turn is open` });
				if (!matchesEndOfPass(step, open)) return stop(unaccounted(open).abort);
				open = null;
				continue;
			}
			if (open !== null) return stop(unaccounted(open).abort);
			if (step.kind === "send") {
				const abort = await playTurn(step.send);
				if (abort) return stop(abort);
				open = state.turns.at(-1).result_text;
				continue;
			}
			const name = Object.keys(step.vault)[0];
			const abort = name === "tick" ? await tick(step, index) : await runVaultAction(step.vault, index);
			if (abort) return stop(abort);
		}
		const lastText = state.turns.at(-1)?.result_text ?? "";
		if (!matchesEnd(walk, lastText)) {
			if (open !== null) return stop(unaccounted(open).abort);
			return stop({ kind: "behaviour", reason: "turn ended without the end line", text: lastText });
		}
		const overBudget = costLimitReached();
		if (overBudget) return stop(overBudget);
		state.finished = true;
		return state;
	} catch (error) {
		return stop({ kind: "harness", reason: `dialogue error: ${error.message}` });
	}
}
