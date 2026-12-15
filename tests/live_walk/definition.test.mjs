// definition.test.mjs — pins the walk definition loader (spec 049, F4-AC1,
// F4-AC8): a valid walk loads with its period, seeds, steps, end and limits,
// and every invalid definition is refused with one named reason before
// anything starts. Each refusal test mutates one field of a valid walk, so the
// reason it asserts belongs to that field alone.
import assert from "node:assert/strict";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { after, describe, it } from "node:test";

import { loadWalk, WalkError } from "../../scripts/live-walk/lib/definition.mjs";

const workDir = mkdtempSync(path.join(tmpdir(), "live-walk-definition-"));
after(() => rmSync(workDir, { recursive: true, force: true }));

let fileCounter = 0;

function validWalk() {
	return {
		name: "review-weekly-cold",
		period: "2026-W36",
		seed: [{ kind: "dailies", from: "2026-09-01", to: "2026-09-06" }],
		steps: [
			{ send: "/review 2026-W36" },
			{ expect_end_of_pass: "Edit the document in Obsidian" },
			{ vault: { tick: { path_from: "doc_path", approve: true, sections: "first-with-items", items: 1 } } },
			{ vault: { create: { path: "100 Inbox/extra.md", content: "# Extra\n" } } },
			{ vault: { replace: { path: "100 Inbox/sub/note.md", find: "old", with: "new" } } },
			{ send: "/review 2026-W36" },
			{ expect: "Deliver", answer: { option: "^Deliver$" } },
			{ expect: "What should the title be", answer: { free: "Week 36" } },
		],
		end: "instruction set waits for Hashi|Next: review and apply the instruction set",
		limits: { max_turns: 8, max_cost_usd: 6.0, turn_timeout_s: 1500 },
	};
}

function writeWalk(walk) {
	fileCounter += 1;
	const file = path.join(workDir, `walk-${fileCounter}.json`);
	writeFileSync(file, typeof walk === "string" ? walk : JSON.stringify(walk));
	return file;
}

function assertRefused(walk, reason) {
	const file = writeWalk(walk);
	assert.throws(
		() => loadWalk(file),
		(error) => {
			assert.ok(error instanceof WalkError, `expected WalkError, got ${error}`);
			assert.equal(error.reason, reason, `reason: ${error.message}`);
			assert.ok(error.message.length > 0);
			return true;
		},
	);
}

function mutated(change) {
	const walk = validWalk();
	change(walk);
	return walk;
}

describe("loadWalk: a valid walk", () => {
	it("loads with its period, seeds, steps, end and limits", () => {
		const walk = loadWalk(writeWalk(validWalk()));
		assert.equal(walk.name, "review-weekly-cold");
		assert.equal(walk.period, "2026-W36");
		assert.deepEqual(walk.periodRange, { kind: "week", from: "2026-08-31", to: "2026-09-06" });
		assert.deepEqual(walk.seed, [{ kind: "dailies", from: "2026-09-01", to: "2026-09-06" }]);
		assert.deepEqual(
			walk.steps.map((step) => step.kind),
			["send", "expect_end_of_pass", "vault", "vault", "vault", "send", "answer", "answer"],
		);
		assert.equal(walk.steps[0].send, "/review 2026-W36");
		assert.equal(walk.steps[2].vault.tick.items, 1);
		assert.equal(walk.steps[6].answer.option, "^Deliver$");
		assert.equal(walk.end, "instruction set waits for Hashi|Next: review and apply the instruction set");
		assert.deepEqual(walk.limits, { max_turns: 8, max_cost_usd: 6.0, turn_timeout_s: 1500 });
	});

	it("keeps the steps in the order the file gives them", () => {
		const walk = loadWalk(writeWalk(validWalk()));
		assert.deepEqual(walk.steps.map(({ kind, ...rest }) => rest), validWalk().steps);
	});

	it("accepts an empty seed list", () => {
		const walk = loadWalk(writeWalk(mutated((w) => (w.seed = []))));
		assert.deepEqual(walk.seed, []);
	});

	it("accepts a list of section headings in a tick", () => {
		const walk = loadWalk(
			writeWalk(mutated((w) => (w.steps[2].vault.tick.sections = ["Wins", "Next week"]))),
		);
		assert.deepEqual(walk.steps[2].vault.tick.sections, ["Wins", "Next week"]);
	});

	it("resolves ISO weeks by the week-1-contains-January-4 rule", () => {
		const range = (period) => loadWalk(writeWalk(mutated((w) => {
			w.period = period;
			w.seed = [];
		}))).periodRange;
		assert.deepEqual(range("2026-W01"), { kind: "week", from: "2025-12-29", to: "2026-01-04" });
		assert.deepEqual(range("2020-W53"), { kind: "week", from: "2020-12-28", to: "2021-01-03" });
		assert.deepEqual(range("2021-W01"), { kind: "week", from: "2021-01-04", to: "2021-01-10" });
	});

	it("resolves a month and a quarter period", () => {
		const range = (period) => loadWalk(writeWalk(mutated((w) => {
			w.period = period;
			w.seed = [];
		}))).periodRange;
		assert.deepEqual(range("2028-02"), { kind: "month", from: "2028-02-01", to: "2028-02-29" });
		assert.deepEqual(range("2026-Q3"), { kind: "quarter", from: "2026-07-01", to: "2026-09-30" });
	});
});

describe("loadWalk: refusals, each with a named reason", () => {
	it("refuses a file that is missing", () => {
		assert.throws(() => loadWalk(path.join(workDir, "no-such-walk.json")), (error) => error instanceof WalkError && error.reason === "unreadable_file");
	});

	it("refuses a file that is not JSON", () => assertRefused("{ not json", "invalid_json"));

	it("refuses a top-level field nobody reads", () => assertRefused(mutated((w) => (w.stpes = [])), "unknown_field"));

	it("refuses a missing name", () => assertRefused(mutated((w) => delete w.name), "missing_name"));

	it("refuses a missing period", () => assertRefused(mutated((w) => delete w.period), "missing_period"));

	it("refuses a period it cannot read", () => assertRefused(mutated((w) => (w.period = "today")), "invalid_period"));

	// 2027 starts on a Friday, so it has 52 ISO weeks (2026, starting on a Thursday, has 53).
	it("refuses an ISO week the year does not have", () => assertRefused(mutated((w) => (w.period = "2027-W53")), "invalid_period"));

	it("refuses week 0", () => assertRefused(mutated((w) => (w.period = "2026-W00")), "invalid_period"));

	it("refuses a limit that is not a number", () => assertRefused(mutated((w) => (w.limits.max_turns = "8")), "invalid_limit"));

	it("refuses a missing seed list", () => assertRefused(mutated((w) => delete w.seed), "invalid_seed"));

	it("refuses an unknown seed kind", () => assertRefused(mutated((w) => (w.seed[0].kind = "weeklies")), "invalid_seed"));

	it("refuses a seed date that is not a date", () => assertRefused(mutated((w) => (w.seed[0].to = "2026-09-31")), "invalid_seed"));

	it("refuses a seed date before the period", () => assertRefused(mutated((w) => (w.seed[0].from = "2026-08-30")), "seed_outside_period"));

	it("refuses a seed date after the period", () => assertRefused(mutated((w) => (w.seed[0].to = "2026-09-07")), "seed_outside_period"));

	it("refuses missing or empty steps", () => {
		assertRefused(mutated((w) => delete w.steps), "missing_steps");
		assertRefused(mutated((w) => (w.steps = [])), "missing_steps");
	});

	it("refuses a walk whose first step does not send", () => assertRefused(mutated((w) => w.steps.shift()), "first_step_not_send"));

	it("refuses an unknown step kind", () => assertRefused(mutated((w) => w.steps.push({ click: "Deliver" })), "unknown_step_kind"));

	it("refuses a step that mixes two kinds", () => assertRefused(mutated((w) => (w.steps[1].send = "x")), "mixed_step_kinds"));

	it("refuses an answer without expect", () => assertRefused(mutated((w) => delete w.steps[6].expect), "answer_without_expect"));

	it("refuses an expect without an answer", () => assertRefused(mutated((w) => delete w.steps[6].answer), "expect_without_answer"));

	it("refuses an answer with both option and free", () => assertRefused(mutated((w) => (w.steps[6].answer.free = "Deliver")), "answer_option_and_free"));

	it("refuses an answer with neither option nor free", () => assertRefused(mutated((w) => (w.steps[6].answer = {})), "answer_empty"));

	it("refuses a vault create outside 100 Inbox", () => assertRefused(mutated((w) => (w.steps[3].vault.create.path = "200 Notes/extra.md")), "vault_path_outside_inbox"));

	it("refuses a vault replace that climbs out of 100 Inbox", () => assertRefused(mutated((w) => (w.steps[4].vault.replace.path = "100 Inbox/../200 Notes/x.md")), "vault_path_outside_inbox"));

	it("refuses an absolute vault path", () => assertRefused(mutated((w) => (w.steps[3].vault.create.path = "/100 Inbox/extra.md")), "vault_path_outside_inbox"));

	it("refuses a vault path that is the inbox folder itself", () => assertRefused(mutated((w) => (w.steps[3].vault.create.path = "100 Inbox")), "vault_path_outside_inbox"));

	it("refuses a folder whose name only starts like the inbox", () => assertRefused(mutated((w) => (w.steps[3].vault.create.path = "100 Inbox Old/extra.md")), "vault_path_outside_inbox"));

	it("refuses an unknown vault action", () => assertRefused(mutated((w) => (w.steps[3].vault = { delete: { path: "100 Inbox/x.md" } })), "unknown_vault_action"));

	it("refuses tick.items of 0", () => assertRefused(mutated((w) => (w.steps[2].vault.tick.items = 0)), "tick_items_below_one"));

	it("refuses a tick without items", () => assertRefused(mutated((w) => delete w.steps[2].vault.tick.items), "tick_items_below_one"));

	it("refuses a missing end", () => assertRefused(mutated((w) => delete w.end), "missing_end"));

	for (const limit of ["max_turns", "max_cost_usd", "turn_timeout_s"]) {
		it(`refuses a missing ${limit}`, () => assertRefused(mutated((w) => delete w.limits[limit]), "missing_limit"));
		it(`refuses a zero ${limit}`, () => assertRefused(mutated((w) => (w.limits[limit] = 0)), "non_positive_limit"));
		it(`refuses a negative ${limit}`, () => assertRefused(mutated((w) => (w.limits[limit] = -1)), "non_positive_limit"));
	}

	it("refuses a missing limits block", () => assertRefused(mutated((w) => delete w.limits), "missing_limit"));

	for (const [label, change] of [
		["expect", (w) => (w.steps[6].expect = "Deliver(")],
		["answer.option", (w) => (w.steps[6].answer.option = "[Deliver")],
		["expect_end_of_pass", (w) => (w.steps[1].expect_end_of_pass = "*Edit")],
		["end", (w) => (w.end = "waits for (Hashi")],
	]) {
		it(`refuses a ${label} regex that does not compile`, () => assertRefused(mutated(change), "invalid_regex"));
	}
});
