// version: 0.1.3
// dialogue.test.mjs — pins how dialogue.mjs plays a walk against a fake
// container (spec 049 T3.4): answers by label and free text, the three abort
// kinds, the limits, the approval tick and the per-turn and session cost.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { playWalk } from "../../scripts/live-walk/lib/dialogue.mjs";
import { validateWalk } from "../../scripts/live-walk/lib/definition.mjs";
import { HarnessError, HelperRefusal } from "../../scripts/live-walk/lib/python.mjs";
import { fakeContainer } from "./fakes.mjs";

const FIXTURES = path.join(path.dirname(fileURLToPath(import.meta.url)), "../fixtures/049-live-walks");
const KADO = { port: 41234, keyFile: "/tmp/fake-root/key" };
const LIMITS = { max_turns: 8, max_cost_usd: 6.0, turn_timeout_s: 1500 };
const END = "Next: review and apply the instruction set";

function walk(steps, overrides = {}) {
	return validateWalk({ name: "t", period: "2026-W36", seed: [], steps, end: END, limits: LIMITS, ...overrides });
}

function resultEvent(text, { cost = 0.1, total = 0.1, extra = {} } = {}) {
	return {
		type: "result",
		subtype: "success",
		is_error: false,
		api_error_status: null,
		result: text,
		session_id: "s",
		duration_ms: 4000,
		total_cost_usd: total,
		model_usage_since_last_result: { "model-a": { costUSD: cost } },
		subagent_stats: { started_in_background: 0 },
		...extra,
	};
}

/** One turn whose result text is `text`; `before` are events ahead of the result. */
function turn(text, opts = {}) {
	return { events: [{ type: "system", subtype: "init" }, ...(opts.before ?? []), resultEvent(text, opts)], timedOut: false };
}

const fakePython = (answers = []) => {
	const calls = [];
	const queue = [...answers];
	async function python(subcommand, args) {
		calls.push({ subcommand, args });
		const next = queue.shift();
		if (next instanceof Error) throw next;
		return next ?? { ok: true };
	}
	return { python, calls };
};

const play = (w, container, extra = {}) => playWalk(w, { container, python: fakePython().python, kado: KADO, ...extra });

test("an answer by option label survives renumbering", async () => {
	const steps = [{ send: "/review 2026-W36" }, { expect: "open review", answer: { option: "^Discard$" } }];
	for (const [line, number] of [
		["1 Continue · 2 Start over · 3 Discard · 4 Abort", "3"],
		["1 Discard · 2 Continue · 3 Start over · 4 Abort", "1"],
	]) {
		const container = fakeContainer([turn(`There is an open review.\n\n${line}`), turn(END)]);
		const run = await play(walk(steps), container);
		assert.equal(run.abort, null);
		assert.equal(container.calls[1].text, number);
		assert.equal(run.turns[1].sent, number);
		assert.equal(run.finished, true);
	}
});

test("a free-text answer is sent as given", async () => {
	const steps = [{ send: "/review 2026-W36" }, { expect: "Which week", answer: { free: "the one before, please" } }];
	const container = fakeContainer([turn("Which week do you mean?"), turn(END)]);
	const run = await play(walk(steps), container);
	assert.equal(run.abort, null);
	assert.equal(container.calls[1].text, "the one before, please");
});

test("the first turn starts the session and later turns resume it", async () => {
	const steps = [{ send: "/review 2026-W36" }, { expect: "Which week", answer: { free: "x" } }];
	const container = fakeContainer([turn("Which week?"), turn(END)]);
	const run = await play(walk(steps), container, { newSessionId: () => "fixed-uuid" });
	assert.equal(run.session_id, "fixed-uuid");
	assert.deepEqual(
		container.calls.map((c) => [c.options.sessionId, c.options.resume, c.options.timeoutS]),
		[["fixed-uuid", false, 1500], ["fixed-uuid", true, 1500]],
	);
});

test("an unexpected question aborts as behaviour with the full text", async () => {
	const text = "Before I start…\n1 Continue · 2 Start over · 3 Discard · 4 Abort";
	const container = fakeContainer([turn(text)]);
	const run = await play(walk([{ send: "/review 2026-W36" }, { expect: "^Review document written", answer: { free: "x" } }]), container);
	assert.equal(run.abort.kind, "behaviour");
	assert.match(run.abort.reason, /unexpected question/);
	assert.equal(run.abort.text, text);
	assert.equal(run.turns.length, 1);
});

test("a question after the last step aborts as behaviour with the full text", async () => {
	const text = "Anything else?\n1 Yes · 2 No";
	const run = await play(walk([{ send: "/review 2026-W36" }]), fakeContainer([turn(text)]));
	assert.equal(run.abort.kind, "behaviour");
	assert.match(run.abort.reason, /unexpected question/);
	assert.equal(run.abort.text, text);
});

test("a turn without a question and without the end line aborts as behaviour", async () => {
	for (const steps of [
		[{ send: "/review 2026-W36" }, { expect: "Which week", answer: { free: "x" } }],
		[{ send: "/review 2026-W36" }],
		[{ send: "/review 2026-W36" }, { expect_end_of_pass: "Edit the document in Obsidian" }],
	]) {
		const run = await play(walk(steps), fakeContainer([turn("I wrote some things.\nDone for now.")]));
		assert.equal(run.abort.kind, "behaviour", JSON.stringify(steps));
		assert.match(run.abort.reason, /without a question and without the end line/);
		assert.equal(run.abort.text, "I wrote some things.\nDone for now.");
		assert.equal(run.finished, false);
	}
});

test("an option that matches zero or two times aborts as behaviour", async () => {
	for (const [pattern, count] of [["^Delete$", 0], ["^(Continue|Discard)$", 2]]) {
		const steps = [{ send: "/review 2026-W36" }, { expect: "open review", answer: { option: pattern } }];
		const run = await play(walk(steps), fakeContainer([turn("An open review.\n1 Continue · 2 Discard")]));
		assert.equal(run.abort.kind, "behaviour");
		assert.equal(run.abort.reason, `option matched ${count} times`);
		assert.equal(run.abort.text, "1 Continue · 2 Discard");
		assert.equal(run.turns.length, 1);
	}
});

test("expect_end_of_pass continues with the next step", async () => {
	const steps = [{ send: "/review 2026-W36" }, { expect_end_of_pass: "Edit the document in Obsidian" }, { send: "/review 2026-W36" }];
	const container = fakeContainer([turn("Written.\nEdit the document in Obsidian, then run /review again."), turn(END)]);
	const run = await play(walk(steps), container);
	assert.equal(run.abort, null);
	assert.equal(run.finished, true);
	assert.deepEqual(container.calls.map((c) => c.text), ["/review 2026-W36", "/review 2026-W36"]);
});

// ---- the approval tick -----------------------------------------------------

function reviewDocWrite(id, docPath, { asBlocks = false } = {}) {
	const output = JSON.stringify({ status: "written", stem: "2026-W36_review", doc_path: docPath, target: "x" });
	return [
		{ type: "assistant", message: { content: [{ type: "tool_use", id, name: "Bash", input: { command: "python3 scripts/review-doc.py write --stem 2026-W36_review --proposals p.json" } }] } },
		{ type: "user", message: { content: [{ type: "tool_result", tool_use_id: id, content: asBlocks ? [{ type: "text", text: output }] : output, is_error: false }] } },
	];
}

function reviewDocParse(id, docPath) {
	return [
		{ type: "assistant", message: { content: [{ type: "tool_use", id, name: "Bash", input: { command: "python3 scripts/review-doc.py parse --stem 2026-W36_review" } }] } },
		{ type: "user", message: { content: [{ type: "tool_result", tool_use_id: id, content: JSON.stringify({ status: "ok", doc_path: docPath }) }] } },
	];
}

const TICK_STEPS = [
	{ send: "/review 2026-W36" },
	{ expect_end_of_pass: "Edit the document in Obsidian" },
	{ vault: { tick: { path_from: "doc_path", approve: true, sections: "first-with-items", items: 1 } } },
	{ send: "/review 2026-W36" },
];
const PASS1_END = "Edit the document in Obsidian";

test("the tick resolves doc_path from the last review-doc.py write result and calls vault-action", async () => {
	const before = [
		...reviewDocWrite("toolu_a", "100 Inbox/old Review.md"),
		...reviewDocWrite("toolu_b", "100 Inbox/2026-W36 Review.md", { asBlocks: true }),
		...reviewDocParse("toolu_c", "100 Inbox/not-this.md"),
	];
	const { python, calls } = fakePython([{ ok: true, path: "100 Inbox/2026-W36 Review.md", attempts: 1, conflict_retries: 0, ticked: 3 }]);
	const container = fakeContainer([turn(PASS1_END, { before }), turn(END)]);
	const run = await playWalk(walk(TICK_STEPS), { container, python, kado: KADO });
	assert.equal(run.abort, null);
	assert.equal(calls.length, 1);
	assert.equal(calls[0].subcommand, "vault-action");
	const args = calls[0].args;
	assert.equal(args[args.indexOf("--port") + 1], "41234");
	assert.equal(args[args.indexOf("--key-file") + 1], KADO.keyFile);
	assert.deepEqual(JSON.parse(args[args.indexOf("--action") + 1]), {
		tick: { path_from: "doc_path", approve: true, sections: "first-with-items", items: 1, path: "100 Inbox/2026-W36 Review.md" },
	});
	assert.equal(run.vault_actions[0].result.ticked, 3);
});

test("a tick path outside 100 Inbox aborts as harness without calling vault-action", async () => {
	for (const bad of ["200 Notes/2026-W36 Review.md", "100 Inbox/../secret.md", "/100 Inbox/x.md", "100 Inbox"]) {
		const { python, calls } = fakePython();
		const container = fakeContainer([turn(PASS1_END, { before: reviewDocWrite("toolu_a", bad) })]);
		const run = await playWalk(walk(TICK_STEPS), { container, python, kado: KADO });
		assert.equal(run.abort.kind, "harness", bad);
		assert.match(run.abort.reason, /outside 100 Inbox/);
		assert.equal(calls.length, 0);
		assert.equal(run.turns.length, 1);
	}
});

test("a tick without a review-doc.py write result aborts as behaviour", async () => {
	const { python, calls } = fakePython();
	const container = fakeContainer([turn(PASS1_END, { before: reviewDocParse("toolu_c", "100 Inbox/x.md") })]);
	const run = await playWalk(walk(TICK_STEPS), { container, python, kado: KADO });
	assert.equal(run.abort.kind, "behaviour");
	assert.match(run.abort.reason, /review-doc\.py write/);
	assert.equal(calls.length, 0);
});

test("a vault-action that refuses, fails or answers ok:false aborts as harness", async () => {
	for (const answer of [new HelperRefusal("vault-action", "path refused"), new HarnessError("vault-action", "timed out after 240 s"), { ok: false, error: "nothing to tick" }]) {
		const { python } = fakePython([answer]);
		const container = fakeContainer([turn(PASS1_END, { before: reviewDocWrite("toolu_a", "100 Inbox/w.md") })]);
		const run = await playWalk(walk(TICK_STEPS), { container, python, kado: KADO });
		assert.equal(run.abort.kind, "harness");
		assert.match(run.abort.reason, /vault-action/);
		assert.equal(run.turns.length, 1);
	}
});

// ---- limits ----------------------------------------------------------------

test("max_turns aborts naming the limit", async () => {
	const steps = [{ send: "a" }, { expect: "Q1", answer: { free: "x" } }, { expect: "Q2", answer: { free: "y" } }];
	const container = fakeContainer([turn("Q1?"), turn("Q2?")]);
	const run = await play(walk(steps, { limits: { ...LIMITS, max_turns: 2 } }), container);
	assert.equal(run.abort.kind, "behaviour");
	assert.equal(run.abort.limit, "max_turns");
	assert.equal(run.abort.value, 2);
	assert.match(run.abort.reason, /max_turns 2/);
	assert.equal(run.turns.length, 2);
	assert.equal(container.calls.length, 2);
});

test("max_cost_usd aborts naming the limit", async () => {
	const steps = [{ send: "a" }, { expect: "Q1", answer: { free: "x" } }];
	const container = fakeContainer([turn("Q1?", { cost: 1.5, total: 1.5 })]);
	const run = await play(walk(steps), container, { limits: { ...LIMITS, max_cost_usd: 1.0 } });
	assert.equal(run.abort.kind, "behaviour");
	assert.equal(run.abort.limit, "max_cost_usd");
	assert.equal(run.abort.value, 1.0);
	assert.match(run.abort.reason, /max_cost_usd 1/);
	assert.equal(run.turns.length, 1);
	assert.equal(container.calls.length, 1);
});

test("a turn timeout aborts as harness naming turn_timeout_s", async () => {
	const container = fakeContainer([{ events: [{ type: "system", subtype: "init" }], timedOut: true }]);
	const run = await play(walk([{ send: "a" }]), container);
	assert.equal(run.abort.kind, "harness");
	assert.equal(run.abort.limit, "turn_timeout_s");
	assert.equal(run.abort.value, 1500);
	assert.equal(run.turns.length, 1);
	assert.equal(run.turns[0].events.length, 1);
});

// ---- abort classification --------------------------------------------------

const started = (id, type = "local_agent") => ({ type: "system", subtype: "task_started", task_type: type, task_id: id });
const notified = (id) => ({ type: "system", subtype: "task_notification", task_id: id });

test("a pending local_agent without its task_notification aborts as harness", async () => {
	const before = [started("agent-1"), started("agent-2"), notified("agent-1"), started("bash-1", "local_bash")];
	const run = await play(walk([{ send: "a" }]), fakeContainer([turn(END, { before })]));
	assert.equal(run.abort.kind, "harness");
	assert.match(run.abort.reason, /agent still pending/);
	assert.equal(run.turns[0].pending_agents, 1);
});

test("subagent_stats.started_in_background > 0 aborts as harness", async () => {
	const run = await play(walk([{ send: "a" }]), fakeContainer([turn(END, { extra: { subagent_stats: { started_in_background: 1 } } })]));
	assert.equal(run.abort.kind, "harness");
	assert.match(run.abort.reason, /agent still pending/);
});

test("is_error or api_error_status aborts as model", async () => {
	for (const extra of [{ is_error: true, subtype: "error_during_execution" }, { api_error_status: 529 }]) {
		const run = await play(walk([{ send: "a" }]), fakeContainer([turn(END, { extra })]));
		assert.equal(run.abort.kind, "model", JSON.stringify(extra));
		assert.equal(run.turns.length, 1);
	}
});

test("a missing result event aborts as harness", async () => {
	const run = await play(walk([{ send: "a" }]), fakeContainer([{ events: [{ type: "system", subtype: "init" }], timedOut: false }]));
	assert.equal(run.abort.kind, "harness");
	assert.match(run.abort.reason, /no result event/);
	assert.equal(run.turns.length, 1);
});

test("a container that throws aborts as harness and keeps the turns", async () => {
	const steps = [{ send: "a" }, { expect: "Q1", answer: { free: "x" } }];
	const container = fakeContainer([turn("Q1?"), new Error("docker exec failed")]);
	const run = await play(walk(steps), container);
	assert.equal(run.abort.kind, "harness");
	assert.match(run.abort.reason, /docker exec failed/);
	assert.equal(run.turns.length, 1);
});

// ---- cost from the spike ---------------------------------------------------

function fixtureTurn(name, text) {
	const events = readFileSync(path.join(FIXTURES, name), "utf8")
		.split("\n")
		.filter((line) => line.trim())
		.map((line) => JSON.parse(line));
	const result = events.findLast((e) => e.type === "result");
	result.result = text;
	return { events, timedOut: false };
}

test("per-turn cost comes from model_usage_since_last_result and session cost from total_cost_usd (spike)", async () => {
	const steps = [{ send: "/review 2026-W36" }, { expect: "open review", answer: { option: "^Discard$" } }];
	const container = fakeContainer([
		fixtureTurn("turn-1.jsonl", "There is an open review.\n1 Continue · 2 Start over · 3 Discard · 4 Abort"),
		fixtureTurn("turn-2.jsonl", END),
	]);
	const run = await play(walk(steps), container);
	assert.equal(run.abort, null);
	assert.equal(run.turns[0].cost_usd.toFixed(4), "0.1275");
	assert.equal(run.turns[1].cost_usd.toFixed(4), "0.2141");
	assert.equal(run.session_cost_usd.toFixed(4), "0.3415");
	assert.equal(run.turns[1].pending_agents, 0);
});

// ---- after the last step ---------------------------------------------------

test("a final turn that reaches max_cost_usd aborts naming the limit", async () => {
	for (const total of [1.5, 1.0]) {
		const run = await play(walk([{ send: "a" }]), fakeContainer([turn(END, { cost: total, total })]), { limits: { ...LIMITS, max_cost_usd: 1.0 } });
		assert.equal(run.abort?.kind, "behaviour", String(total));
		assert.equal(run.abort.limit, "max_cost_usd");
		assert.equal(run.abort.value, 1.0);
		assert.equal(run.finished, false);
		assert.equal(run.turns.length, 1);
	}
	const under = await play(walk([{ send: "a" }]), fakeContainer([turn(END, { cost: 0.99, total: 0.99 })]), { limits: { ...LIMITS, max_cost_usd: 1.0 } });
	assert.equal(under.abort, null);
	assert.equal(under.finished, true);
});

test("a walk ending on expect_end_of_pass still needs the end line", async () => {
	const steps = [{ send: "/review 2026-W36" }, { expect_end_of_pass: "Edit the document in Obsidian" }];
	const missing = await play(walk(steps), fakeContainer([turn(PASS1_END)]));
	assert.equal(missing.abort?.kind, "behaviour");
	assert.equal(missing.abort.reason, "turn ended without the end line");
	assert.equal(missing.abort.text, PASS1_END);
	assert.equal(missing.finished, false);
	const seen = await play(walk(steps), fakeContainer([turn(`${END}\n${PASS1_END}`)]));
	assert.equal(seen.abort, null);
	assert.equal(seen.finished, true);
});

test("a walk ending on a vault step still needs the end line", async () => {
	const { python, calls } = fakePython([{ ok: true, path: "100 Inbox/w.md", attempts: 1, conflict_retries: 0, ticked: 3 }]);
	const container = fakeContainer([turn(PASS1_END, { before: reviewDocWrite("toolu_a", "100 Inbox/w.md") })]);
	const run = await playWalk(walk(TICK_STEPS.slice(0, 3)), { container, python, kado: KADO });
	assert.equal(calls.length, 1);
	assert.equal(run.abort?.kind, "behaviour");
	assert.equal(run.abort.reason, "turn ended without the end line");
	assert.equal(run.finished, false);
});

// ---- container failure causes ----------------------------------------------

test("a failed container kill after a timeout is named in the abort and the turn is kept", async () => {
	const container = fakeContainer([{ events: [], timedOut: true, killError: new Error("docker kill x failed") }]);
	const run = await play(walk([{ send: "a" }]), container);
	assert.equal(run.abort.kind, "harness");
	assert.equal(run.abort.limit, "turn_timeout_s");
	assert.match(run.abort.reason, /exceeded 1500s \(container kill failed: docker kill x failed\)/);
	assert.equal(run.turns.length, 1);
	assert.equal(run.turns[0].sent, "a");
});

test("a turn without a result event names the spawn error or the exit code, never stderr", async () => {
	const cases = [
		[{ events: [], timedOut: false, spawnError: "ENOENT", code: null, stderr: "SECRET-STDERR" }, /no result event \(process died\): docker exec could not start \(ENOENT\)$/],
		[{ events: [], timedOut: false, code: 137, stderr: "SECRET-STDERR" }, /no result event \(process died\): docker exec exited 137$/],
	];
	for (const [answer, reason] of cases) {
		const run = await play(walk([{ send: "a" }]), fakeContainer([answer]));
		assert.equal(run.abort.kind, "harness");
		assert.match(run.abort.reason, reason);
		assert.doesNotMatch(JSON.stringify(run.abort), /SECRET-STDERR/);
		assert.equal(run.turns.length, 1);
	}
});

test("every turn gets the walk's disallowed tools, and [] when the walk names none (spec 051 T5.2a)", async () => {
	const steps = [{ send: "/amend x" }, { expect: "Deliver", answer: { option: "^Deliver$" } }];
	for (const [names, expected] of [[["AskUserQuestion"], ["AskUserQuestion"]], [undefined, []]]) {
		const container = fakeContainer([turn("View.\n1 Deliver · 2 Change something · 3 Abort"), turn(END)]);
		const w = walk(steps, names === undefined ? {} : { disallowed_tools: names });
		const state = await play(w, container);
		assert.equal(state.finished, true, JSON.stringify(state.abort));
		assert.deepEqual(container.calls.map((c) => c.options.disallowedTools), [expected, expected]);
	}
});
