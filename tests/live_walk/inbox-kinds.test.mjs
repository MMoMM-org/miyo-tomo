// version: 0.1.0
// inbox-kinds.test.mjs — the walk kinds `inbox` and `garden-audit` (spec 052
// T5.2a): what a walk file may say, how a reply, a background agent and an
// edit outside the inbox are played, and what the runner hands to the checks
// and to the environment. Every process is a fake; the existing kinds are
// asked again wherever a rule was widened.
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, it } from "node:test";

import { loadWalk, validateWalk, WalkError } from "../../scripts/live-walk/lib/definition.mjs";
import { backgroundAgents, classifyTurn, playWalk } from "../../scripts/live-walk/lib/dialogue.mjs";
import { CHANGED_FILES, gradeRun, hashSeededNotes } from "../../scripts/live-walk/lib/run-steps.mjs";
import { testDeps } from "../../scripts/live-walk/lib/deps.mjs";
import { fakeContainer, routedProcess } from "./fakes.mjs";

const SOURCE = "100 Inbox/Walk Autolyse.md";
const DAILY = "Atlas/202 Notes/Walk Daily/2026-10-06.md";
const LIMITS = { max_turns: 4, max_cost_usd: 8, turn_timeout_s: 1500 };
const inboxWalk = (over = {}) => ({
	name: "inbox-x", kind: "inbox", setup: "inbox", set_check: "required",
	seed: [{ kind: "inbox", path: SOURCE, fixture: "a.md" }, { kind: "note", path: DAILY, fixture: "d.md" }],
	steps: [{ send: "/inbox" }], end: "Pass 2 complete", limits: LIMITS, ...over,
});
const gardenWalk = (over = {}) => inboxWalk({ kind: "garden-audit", ...over });
const reviewWalk = (over = {}) => ({ name: "r", period: "2026-W36", seed: [], steps: [{ send: "/review" }], end: "x", limits: LIMITS, ...over });
const amendWalk = (over = {}) => ({ name: "a", kind: "amend", set_check: "none", seed: [], steps: [{ send: "/amend" }], end: "x", limits: LIMITS, ...over });
const withVault = (vault, over) => inboxWalk({ steps: [{ send: "/inbox" }, { vault }], ...over });

function refused(raw, reason, field) {
	assert.throws(() => validateWalk(raw), (error) => {
		assert.ok(error instanceof WalkError, String(error));
		assert.deepEqual([error.reason, error.field], [reason, field]);
		return true;
	});
}

describe("a walk file of kind inbox or garden-audit", () => {
	it("loads without a period, with one set and Obsidian's own link setting by default", () => {
		for (const walk of [validateWalk(inboxWalk()), validateWalk(gardenWalk())]) {
			assert.deepEqual([walk.period, walk.setup, walk.sets, walk.link_updates, walk.set_check], [null, "inbox", 1, null, "required"]);
		}
	});

	it("needs a setup and a set check", () => {
		for (const make of [inboxWalk, gardenWalk]) {
			refused(make({ setup: undefined }), "missing_setup", "setup");
			refused(make({ set_check: undefined }), "missing_set_check", "set_check");
		}
	});

	it("takes a setup by its folder name, and only where one is read", () => {
		for (const setup of ["../x", "A", "", 3, null]) refused(inboxWalk({ setup }), "invalid_setup", "setup");
		refused(amendWalk({ setup: "inbox" }), "invalid_setup", "setup");
		assert.equal(validateWalk(reviewWalk({ setup: "review" })).setup, "review");
		assert.equal(validateWalk(reviewWalk()).setup, null);
	});

	it("takes ask or always for the link setting", () => {
		for (const link_updates of ["ask", "always"]) assert.equal(validateWalk(inboxWalk({ link_updates })).link_updates, link_updates);
		for (const link_updates of ["never", true, ""]) refused(inboxWalk({ link_updates }), "invalid_link_updates", "link_updates");
	});

	it("takes a number of sets only where sets are required and counted", () => {
		assert.equal(validateWalk(inboxWalk({ sets: 2 })).sets, 2);
		for (const sets of [0, 1.5, "2"]) refused(inboxWalk({ sets }), "invalid_sets", "sets");
		refused(inboxWalk({ sets: 2, set_check: "none" }), "invalid_sets", "sets");
		refused(reviewWalk({ sets: 1 }), "invalid_sets", "sets");
		refused(amendWalk({ sets: 1, set_check: "required" }), "invalid_sets", "sets");
	});

	it("seeds notes and pictures into the inbox it empties, and no other kind does", () => {
		const seed = [{ kind: "inbox", path: SOURCE, fixture: "a.md" }, { kind: "inbox", path: "100 Inbox/walk-jar.png", fixture: "jar.png" }];
		assert.equal(validateWalk(inboxWalk({ seed })).seed.length, 2);
		assert.equal(validateWalk(gardenWalk({ seed })).seed.length, 2);
		refused(reviewWalk({ seed }), "invalid_seed", "seed[0].kind");
		refused(amendWalk({ seed }), "invalid_seed", "seed[0].kind");
	});

	it("refuses an inbox seed that leaves the inbox, comes twice or has another kind of file", () => {
		const one = (path_, fixture = "a.md") => inboxWalk({ seed: [{ kind: "inbox", path: path_, fixture }] });
		for (const bad of ["Atlas/x.md", "100 Inbox", "100 Inbox/../x.md", "/100 Inbox/x.md", "100 Inbox/.x.md", "100 Inbox/x.txt", "100 Inbox/x.json", "100 Inbox\\x.md"]) refused(one(bad), "seed_path_refused", "seed[0].path");
		for (const fixture of ["../a.md", "a.png", "a"]) refused(one(SOURCE, fixture), "invalid_seed", "seed[0].fixture");
		refused(inboxWalk({ seed: [1, 2].map(() => ({ kind: "inbox", path: SOURCE, fixture: "a.md" })) }), "invalid_seed", "seed[1].path");
		refused(inboxWalk({ seed: [{ kind: "inbox", path: SOURCE, fixture: "a.md", text: "x" }] }), "invalid_seed", "seed[0].text");
	});

	it("reads a note as text, a picture as base64, and names a missing setup or fixture", (t) => {
		const dir = mkdtempSync(path.join(tmpdir(), "inbox-kinds-"));
		t.after(() => rmSync(dir, { recursive: true, force: true }));
		mkdirSync(path.join(dir, "_seed"));
		writeFileSync(path.join(dir, "_seed", "a.md"), "Text ü\n");
		writeFileSync(path.join(dir, "_seed", "jar.png"), Buffer.from([0x89, 0xff, 0x00]));
		const seed = [{ kind: "inbox", path: SOURCE, fixture: "a.md" }, { kind: "inbox", path: "100 Inbox/walk-jar.png", fixture: "jar.png" }];
		const file = path.join(dir, "inbox-x.json");
		writeFileSync(file, JSON.stringify(inboxWalk({ seed })));
		const reasonOf = () => {
			try {
				loadWalk(file);
				return null;
			} catch (error) {
				return error.reason;
			}
		};
		assert.equal(reasonOf(), "missing_setup");
		mkdirSync(path.join(dir, "_setup", "inbox"), { recursive: true });
		const walk = loadWalk(file);
		assert.equal(walk.setup_dir, path.join(dir, "_setup", "inbox"));
		assert.deepEqual(walk.seed.map((entry) => ({ ...entry })), [
			{ kind: "inbox", path: SOURCE, content: "Text ü\n" },
			{ kind: "inbox", path: "100 Inbox/walk-jar.png", content_base64: "if8A" },
		]);
		rmSync(path.join(dir, "_seed", "jar.png"));
		assert.equal(reasonOf(), "missing_seed_fixture");
	});
});

describe("the vault steps of these walks", () => {
	it("load as written", () => {
		for (const vault of [
			{ tick_box: { file: ".*_suggestions\\.md", label: "Approved" } },
			{ tick_box: { file: ".*_suggestions\\.md", below: "**Source:** [[Walk Autolyse]]", label: "Approve" } },
			{ replace_lines: { file: ".*_suggestions\\.md", find: "\\*\\*Placement:\\*\\* .*", with: "", count: 3 } },
			{ replace_lines: { file: ".*_suggestions\\.md", find: "x", with: "" } },
			{ edit_seed: { path: DAILY, find: "Reading:: 30", with: "" } },
			{ occupy_destination: { source: SOURCE } },
		]) assert.equal(validateWalk(withVault(vault)).steps[1].kind, "vault");
	});

	it("refuse what could only fail", () => {
		const at = "steps[1].vault";
		refused(withVault({ tick_box: { file: "(", label: "x" } }), "invalid_regex", `${at}.tick_box.file`);
		refused(withVault({ tick_box: { file: "x", label: "" } }), "invalid_vault_action", `${at}.tick_box.label`);
		refused(withVault({ tick_box: { file: "x", label: "x", below: "" } }), "invalid_vault_action", `${at}.tick_box.below`);
		refused(withVault({ tick_box: { path: "x", label: "x" } }), "invalid_vault_action", `${at}.tick_box.path`);
		refused(withVault({ replace_lines: { file: "x", find: "[", with: "", count: 1 } }), "invalid_regex", `${at}.replace_lines.find`);
		for (const count of [0, 1.5, undefined]) refused(withVault({ replace_lines: { file: "x", find: "x", with: "", count } }), "invalid_vault_action", `${at}.replace_lines.count`);
		refused(withVault({ edit_seed: { path: DAILY, find: "", with: "" } }), "invalid_vault_action", `${at}.edit_seed.find`);
	});

	it("edit outside the inbox only what the walk itself seeded", () => {
		const at = "steps[1].vault";
		for (const other of ["Atlas/202 Notes/Mine.md", "../x.md", "/etc/hosts"]) refused(withVault({ edit_seed: { path: other, find: "a", with: "b" } }), "not_seeded", `${at}.edit_seed.path`);
		for (const other of [DAILY, "100 Inbox/Mine.md"]) refused(withVault({ occupy_destination: { source: other } }), "not_seeded", `${at}.occupy_destination.source`);
		refused(withVault({ replace: { path: DAILY, find: "a", with: "b" } }), "vault_path_outside_inbox", `${at}.replace.path`);
	});
});

// ---- the dialogue -----------------------------------------------------------

const agent = (id) => ({ type: "system", subtype: "task_started", task_type: "local_agent", task_id: id });
const reported = (id) => ({ type: "system", subtype: "task_notification", task_id: id });
const result = (text, cost, total, background = 0) => ({ type: "result", result: text, total_cost_usd: total, model_usage_since_last_result: { m: { costUSD: cost } }, subagent_stats: { started_in_background: background } });
const turnOf = (...events) => ({ events, timedOut: false });

describe("a turn whose agents ran in the background", () => {
	const woken = [agent("a"), agent("b"), result("Waiting.", 0.2, 0.2, 2), reported("a"), reported("b"), result("Pass 1 complete: 2 items", 0.3, 0.5, 2)];

	it("is whole once every agent reported: all its replies, all its cost", () => {
		const facts = classifyTurn(1, woken, false, LIMITS, {}, true);
		assert.deepEqual([facts.abort, facts.resultText, facts.cost, facts.sessionCost], [undefined, "Waiting.\nPass 1 complete: 2 items", 0.5, 0.5]);
	});

	it("aborts while one is out", () => {
		assert.equal(classifyTurn(1, woken.filter((e) => e.task_id !== "b" || e.subtype === "task_started"), false, LIMITS, {}, true).abort.reason, "agent still pending at turn end");
	});

	it("still aborts a review or amend walk", () => {
		assert.equal(classifyTurn(1, woken, false, LIMITS).abort.reason, "agent still pending at turn end");
		assert.deepEqual(["inbox", "garden-audit", "review", "amend"].map((kind) => backgroundAgents({ kind })), [true, true, false, false]);
	});
});

async function play(walk, turns, answers = {}) {
	const calls = [];
	const container = fakeContainer(turns);
	const run = await playWalk(validateWalk(walk), {
		container, vault: "/run/vault", kado: { port: 41234, keyFile: "/run/key" }, newSessionId: () => "s",
		python: async (sub, args) => {
			calls.push([sub, ...args]);
			return answers[sub] ?? { ok: true };
		},
	});
	return { run, calls, sent: container.calls.map((call) => call.text) };
}

describe("playing an inbox walk", () => {
	const steps = [
		{ send: "/inbox" }, { expect_in_reply: "^Pass 1 complete: 1 items? " },
		{ vault: { tick_box: { file: ".*_suggestions\\.md", label: "Approved" } } },
		{ send: "/inbox" }, { expect_in_reply: "Pass 2 complete" },
		{ vault: { edit_seed: { path: DAILY, find: "30", with: "35" } } },
		{ vault: { occupy_destination: { source: SOURCE } } },
	];
	const pass1 = turnOf(result("Pass 1 complete: 1 items analysed.\nWARN: a tracker has no keywords", 0.1, 0.1));
	const pass2 = turnOf(result("> Pass 2 complete — 1 source doc(s).", 0.1, 0.2));

	it("takes the report from any line and plays the edits after the set was delivered", async () => {
		const { run, calls, sent } = await play(inboxWalk({ steps }), [pass1, pass2]);
		assert.deepEqual([run.finished, run.abort, sent], [true, null, ["/inbox", "/inbox"]]);
		assert.deepEqual(calls, [
			["vault-action", "--port", "41234", "--key-file", "/run/key", "--action", JSON.stringify(steps[2].vault)],
			["user-edit", "--vault", "/run/vault", "--action", JSON.stringify(steps[5].vault)],
			["user-edit", "--vault", "/run/vault", "--action", JSON.stringify(steps[6].vault)],
		]);
	});

	it("plays two turns with agents woken in the background", async () => {
		const woken = turnOf(agent("a"), result("Waiting.", 0.1, 0.1, 1), reported("a"), result("Pass 1 complete: 1 items analysed.", 0.1, 0.2, 1));
		const { run } = await play(inboxWalk({ steps }), [woken, pass2]);
		assert.deepEqual([run.finished, run.turns[0].cost_usd], [true, 0.2]);
	});

	it("aborts on another reply, before any edit", async () => {
		const { run, calls } = await play(inboxWalk({ steps }), [turnOf(result("Inbox is idle.", 0.1, 0.1))]);
		assert.deepEqual([run.abort.kind, run.abort.text, calls.length], ["behaviour", "Inbox is idle.", 0]);
	});

	it("aborts on an edit that did not land, with the helper's reason", async () => {
		const { run } = await play(inboxWalk({ steps }), [pass1], { "vault-action": { ok: false, error: { kind: "TickError", message: "no box" } } });
		assert.equal(run.abort.reason, 'vault-action not ok: {"kind":"TickError","message":"no box"}');
		const after = await play(inboxWalk({ steps }), [pass1, pass2], { "user-edit": { ok: false, error: "the text to replace is not in the note" } });
		assert.equal(after.run.abort.reason, "user-edit not ok: the text to replace is not in the note");
	});
});

describe("the checks after an inbox walk", () => {
	const world = (canary) => {
		const seen = [];
		const process_ = routedProcess((call) => {
			seen.push(call.args.slice(1));
			return { code: 0, stdout: JSON.stringify(call.args[1] === "grade" ? { results: [], canary } : { ok: true, delivered: true, errors: [] }) };
		});
		return { seen, deps: testDeps({ runProcess: process_.run, env: { PATH: "/bin" } }) };
	};
	const grade = async (raw, canary = true) => {
		const { seen, deps } = world(canary);
		const checks = await gradeRun(validateWalk(raw), { finished: true, abort: null }, { resultsDir: "/results", layout: { walksDir: "/walks" }, vault: "/run/vault", deps });
		return { checks, set: seen.find((args) => args[0] === "validate-set") };
	};

	it("ask for its number of sets among the changed files, and for the canary", async () => {
		for (const make of [inboxWalk, gardenWalk]) {
			const { checks, set } = await grade(make({ sets: 2 }));
			assert.deepEqual(set, ["validate-set", "--vault", "/run/vault", "--kind", "inbox", "--sets", "2", "--changed-files", path.join("/results", CHANGED_FILES)]);
			assert.deepEqual(checks.map((c) => [c.name, c.passed]), [["subagent-canary", true], ["set-valid", true]]);
			assert.equal((await grade(make(), false)).checks[0].passed, false);
		}
	});

	it("are the same as before for a review and an amend walk", async () => {
		assert.deepEqual((await grade(reviewWalk())).set, ["validate-set", "--vault", "/run/vault", "--period", "2026-W36"]);
		assert.deepEqual((await grade(amendWalk({ set_check: "if-delivered" }))).set, ["validate-set", "--vault", "/run/vault", "--kind", "amend", "--changed-files", path.join("/results", CHANGED_FILES), "--optional"]);
	});

	it("compare a seeded source by its content too", async () => {
		const deps = testDeps({ fs: { readFile: async (file) => Buffer.from(file) } });
		assert.deepEqual(Object.keys(await hashSeededNotes(validateWalk(inboxWalk()), "/v", deps)), [SOURCE, DAILY]);
	});
});
