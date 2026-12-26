// definition.test.mjs — pins the walk definition loader (spec 049, F4-AC1,
// F4-AC8): a valid walk loads with its period, seeds, steps, end and limits,
// and every invalid definition is refused with one named reason before
// anything starts. Each refusal test mutates one field of a valid walk, so the
// reason it asserts belongs to that field alone.
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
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

/** The range a walk with this period (and no seeds) resolves to. */
function periodRangeOf(period) {
	return loadWalk(writeWalk(mutated((w) => {
		w.period = period;
		w.seed = [];
	}))).periodRange;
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
		assert.deepEqual(periodRangeOf("2026-W01"), { kind: "week", from: "2025-12-29", to: "2026-01-04" });
		assert.deepEqual(periodRangeOf("2020-W53"), { kind: "week", from: "2020-12-28", to: "2021-01-03" });
		assert.deepEqual(periodRangeOf("2021-W01"), { kind: "week", from: "2021-01-04", to: "2021-01-10" });
	});

	it("accepts a nested inbox path with a space on create and replace", () => {
		const walk = loadWalk(writeWalk(mutated((w) => {
			w.steps[3].vault.create.path = "100 Inbox/sub/a b.md";
			w.steps[4].vault.replace.path = "100 Inbox/sub/a b.md";
		})));
		assert.equal(walk.steps[3].vault.create.path, "100 Inbox/sub/a b.md");
		assert.equal(walk.steps[4].vault.replace.path, "100 Inbox/sub/a b.md");
	});

	it("resolves a month and a quarter period", () => {
		assert.deepEqual(periodRangeOf("2028-02"), { kind: "month", from: "2028-02-01", to: "2028-02-29" });
		assert.deepEqual(periodRangeOf("2026-Q3"), { kind: "quarter", from: "2026-07-01", to: "2026-09-30" });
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

	// Index 3 is the create step, index 4 the replace step of validWalk().
	for (const [action, index] of [["create", 3], ["replace", 4]]) {
		for (const [label, badPath] of [
			["a '.' segment", "100 Inbox/./x.md"],
			["an empty segment", "100 Inbox//x.md"],
			["a trailing slash", "100 Inbox/"],
			["a backslash", "100 Inbox\\x.md"],
			["a backslash inside an inbox segment", "100 Inbox/sub\\..\\..\\200 Notes\\x.md"],
			["a '..' that comes back into the inbox", "100 Inbox/../100 Inbox/x.md"],
			["a Cyrillic lookalike of the inbox", "100 Іnbox/x.md"],
			["a control character", "100 Inbox/x\u0000.md"],
			["a newline", "100 Inbox/x\n.md"],
		]) {
			it(`refuses a vault ${action} path with ${label}`, () => assertRefused(mutated((w) => (w.steps[index].vault[action].path = badPath)), "vault_path_outside_inbox"));
		}
	}

	it("refuses a send with empty text", () => assertRefused(mutated((w) => (w.steps[0].send = "")), "invalid_step"));

	it("refuses an unknown answer field", () => assertRefused(mutated((w) => (w.steps[6].answer.label = "Deliver")), "invalid_step"));

	it("refuses an empty free answer", () => assertRefused(mutated((w) => (w.steps[7].answer.free = "")), "answer_empty"));

	it("refuses an answer that is not an object", () => assertRefused(mutated((w) => (w.steps[6].answer = "Deliver")), "answer_empty"));

	for (const [label, change] of [
		["an unknown create field", (w) => (w.steps[3].vault.create.mode = "append")],
		["an action that is not an object", (w) => (w.steps[3].vault.create = "100 Inbox/x.md")],
		["create content that is not text", (w) => (w.steps[3].vault.create.content = 42)],
		["an empty replace find", (w) => (w.steps[4].vault.replace.find = "")],
		["a replace with that is not text", (w) => (w.steps[4].vault.replace.with = null)],
		["a tick path_from other than doc_path", (w) => (w.steps[2].vault.tick.path_from = "last_note")],
		["a tick approve that is not a boolean", (w) => (w.steps[2].vault.tick.approve = "yes")],
		["tick sections that are neither the keyword nor a list", (w) => (w.steps[2].vault.tick.sections = "all")],
		["an empty tick sections list", (w) => (w.steps[2].vault.tick.sections = [])],
	]) {
		it(`refuses ${label}`, () => assertRefused(mutated(change), "invalid_vault_action"));
	}

	it("refuses an unknown limit", () => assertRefused(mutated((w) => (w.limits.max_tokens = 10)), "unknown_field"));

	it("refuses a max_turns that is not a whole number", () => assertRefused(mutated((w) => (w.limits.max_turns = 8.5)), "invalid_limit"));

	it("refuses a seed whose from lies after its to", () => assertRefused(mutated((w) => {
		w.seed[0].from = "2026-09-05";
		w.seed[0].to = "2026-09-02";
	}), "invalid_seed"));

	it("refuses an unknown seed field", () => assertRefused(mutated((w) => (w.seed[0].count = 3)), "invalid_seed"));

	it("refuses a seed entry that is not an object", () => assertRefused(mutated((w) => (w.seed = ["2026-09-01"])), "invalid_seed"));

	it("refuses a seed outside a month period", () => assertRefused(mutated((w) => {
		w.period = "2026-09";
		w.seed = [{ kind: "dailies", from: "2026-08-31", to: "2026-09-02" }];
	}), "seed_outside_period"));

	it("refuses a seed outside a quarter period", () => assertRefused(mutated((w) => {
		w.period = "2026-Q3";
		w.seed = [{ kind: "dailies", from: "2026-09-29", to: "2026-10-01" }];
	}), "seed_outside_period"));

	it("refuses a year before 1000", () => assertRefused(mutated((w) => {
		w.period = "0999-W10";
		w.seed = [];
	}), "invalid_period"));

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

// ---- spec 051 T5.2a: walk kind -------------------------------------------------

/** A minimal amend walk: no period, no seed. */
function amendWalk() {
	const walk = validWalk();
	walk.kind = "amend";
	delete walk.period;
	walk.seed = [];
	walk.set_check = "required";
	return walk;
}

describe("loadWalk: kind (spec 051 T5.2a)", () => {
	it("defaults kind to review", () => {
		assert.equal(loadWalk(writeWalk(validWalk())).kind, "review");
	});

	it("loads an amend walk without a period, period and range null", () => {
		const walk = loadWalk(writeWalk(amendWalk()));
		assert.equal(walk.kind, "amend");
		assert.equal(walk.period, null);
		assert.equal(walk.periodRange, null);
	});

	it("still checks the period of an amend walk that names one", () => assertRefused({ ...amendWalk(), period: "2026-W99" }, "invalid_period"));

	it("refuses an unknown kind", () => assertRefused(mutated((w) => (w.kind = "note")), "invalid_kind"));

	it("refuses a review walk without a period", () => assertRefused({ ...amendWalk(), kind: "review" }, "missing_period"));

	it("refuses a dailies seed on a walk without a period", () => assertRefused(
		{ ...amendWalk(), seed: [{ kind: "dailies", from: "2026-09-01", to: "2026-09-02" }] },
		"seed_needs_period",
	));
});

// ---- spec 051 T5.2a: note seeds ------------------------------------------------

/** Writes `walk` into its own folder with a `_seed/` beside it holding `fixtures`. */
function writeWalkWithSeeds(walk, fixtures = {}) {
	fileCounter += 1;
	const dir = path.join(workDir, `seeded-${fileCounter}`);
	mkdirSync(path.join(dir, "_seed"), { recursive: true });
	for (const [name, text] of Object.entries(fixtures)) writeFileSync(path.join(dir, "_seed", name), text);
	const file = path.join(dir, "walk.json");
	writeFileSync(file, JSON.stringify(walk));
	return file;
}

const noteSeed = (overrides = {}) => ({ kind: "note", path: "Atlas/202 Notes/Ikigai.md", fixture: "ikigai.md", ...overrides });

function assertSeedRefused(seed, reason, fixtures = { "ikigai.md": "# Ikigai\n" }) {
	const file = writeWalkWithSeeds({ ...amendWalk(), seed: [seed] }, fixtures);
	assert.throws(() => loadWalk(file), (error) => error instanceof WalkError && error.reason === reason, reason);
}

describe("loadWalk: note seeds (spec 051 T5.2a)", () => {
	it("reads the fixture from _seed/ beside the walk into content", () => {
		const walk = loadWalk(writeWalkWithSeeds({ ...amendWalk(), seed: [noteSeed()] }, { "ikigai.md": "# Ikigai\n\n## Hintergrund: Ikigai\n" }));
		assert.deepEqual(walk.seed, [{ kind: "note", path: "Atlas/202 Notes/Ikigai.md", content: "# Ikigai\n\n## Hintergrund: Ikigai\n" }]);
	});

	it("needs no period", () => {
		assert.equal(loadWalk(writeWalkWithSeeds({ ...amendWalk(), seed: [noteSeed()] }, { "ikigai.md": "x" })).period, null);
	});

	it("refuses a missing fixture", () => assertSeedRefused(noteSeed({ fixture: "missing.md" }), "missing_seed_fixture"));

	for (const fixture of ["../ikigai.md", "sub/ikigai.md", ".hidden.md", "ikigai.txt", ""]) {
		it(`refuses the fixture name ${JSON.stringify(fixture)}`, () => assertSeedRefused(noteSeed({ fixture }), "invalid_seed"));
	}

	for (const notePath of ["/abs/Note.md", "../Note.md", "A/../Note.md", "A/./Note.md", "A//Note.md", "A\\Note.md", "100 Inbox/Note.md", "100 Inbox", ".obsidian/Note.md", "A/.hidden/Note.md", "Note.txt", ""]) {
		it(`refuses the note path ${JSON.stringify(notePath)}`, () => assertSeedRefused(noteSeed({ path: notePath }), "seed_path_refused"));
	}

	it("refuses an unknown note seed field", () => assertSeedRefused(noteSeed({ content: "x" }), "invalid_seed"));

	it("refuses two note seeds on one path", () => {
		const file = writeWalkWithSeeds({ ...amendWalk(), seed: [noteSeed(), noteSeed()] }, { "ikigai.md": "x" });
		assert.throws(() => loadWalk(file), (error) => error instanceof WalkError && error.reason === "invalid_seed");
	});
});

// ---- spec 051 T5.2a: disallowed_tools ------------------------------------------

describe("loadWalk: disallowed_tools (spec 051 T5.2a)", () => {
	it("defaults to an empty list", () => {
		assert.deepEqual(loadWalk(writeWalk(validWalk())).disallowed_tools, []);
	});

	it("accepts and freezes a list of tool names", () => {
		const walk = loadWalk(writeWalk(mutated((w) => (w.disallowed_tools = ["AskUserQuestion", "Web_Fetch2"]))));
		assert.deepEqual(walk.disallowed_tools, ["AskUserQuestion", "Web_Fetch2"]);
		assert.ok(Object.isFrozen(walk.disallowed_tools));
	});

	for (const [label, value] of [
		["not a list", "AskUserQuestion"],
		["an empty list", []],
		["an empty name", [""]],
		["a name starting with -", ["-p"]],
		["a name with a space", ["Ask User"]],
		["a name with a dash", ["Ask-User"]],
		["a non-string", [3]],
		["a duplicate", ["AskUserQuestion", "AskUserQuestion"]],
	]) {
		it(`refuses ${label}`, () => assertRefused(mutated((w) => (w.disallowed_tools = value)), "invalid_disallowed_tools"));
	}
});

// ---- spec 051 T5.2a: shared_graders --------------------------------------------

/** Writes `walk` into its own folder with `_graders/<group>/` for each of `groups`. */
function writeWalkWithGroups(walk, groups = []) {
	fileCounter += 1;
	const dir = path.join(workDir, `grouped-${fileCounter}`);
	for (const group of groups) mkdirSync(path.join(dir, "_graders", group), { recursive: true });
	const file = path.join(dir, "walk.json");
	writeFileSync(file, JSON.stringify(walk));
	return file;
}

describe("loadWalk: shared_graders (spec 051 T5.2a)", () => {
	it("defaults to an empty list", () => {
		assert.deepEqual(loadWalk(writeWalk(validWalk())).shared_graders, []);
	});

	it("loads groups whose folders exist in _graders/ beside the walk", () => {
		const walk = loadWalk(writeWalkWithGroups({ ...validWalk(), shared_graders: ["amend-common", "amend-delivered"] }, ["amend-common", "amend-delivered"]));
		assert.deepEqual(walk.shared_graders, ["amend-common", "amend-delivered"]);
		assert.ok(Object.isFrozen(walk.shared_graders));
	});

	it("refuses a group whose folder is missing", () => {
		const file = writeWalkWithGroups({ ...validWalk(), shared_graders: ["amend-common", "amend-gone"] }, ["amend-common"]);
		assert.throws(() => loadWalk(file), (error) => error instanceof WalkError && error.reason === "missing_shared_graders" && /amend-gone/.test(error.message));
	});

	for (const [label, value] of [["not a list", "amend-common"], ["an empty list", []], ["a path", ["../evals"]], ["a nested name", ["a/b"]], ["an upper-case name", ["Amend"]], ["a duplicate", ["a", "a"]], ["a non-string", [1]]]) {
		it(`refuses ${label}`, () => assertRefused(mutated((w) => (w.shared_graders = value)), "invalid_shared_graders"));
	}
});

// ---- spec 051 T5.2a: set_check -------------------------------------------------

describe("loadWalk: set_check (spec 051 T5.2a)", () => {
	it("is required for a review walk, which needs no field", () => {
		assert.equal(loadWalk(writeWalk(validWalk())).set_check, "required");
		assert.equal(loadWalk(writeWalk(mutated((w) => (w.set_check = "required")))).set_check, "required");
	});

	for (const value of ["required", "if-delivered", "none"]) {
		it(`loads an amend walk with set_check ${value}`, () => {
			assert.equal(loadWalk(writeWalk({ ...amendWalk(), set_check: value })).set_check, value);
		});
	}

	it("refuses an amend walk that does not say whether it delivers", () => {
		const walk = amendWalk();
		delete walk.set_check;
		assertRefused(walk, "missing_set_check");
	});

	for (const value of ["if-delivered", "none"]) {
		it(`refuses ${value} on a review walk`, () => assertRefused(mutated((w) => (w.set_check = value)), "invalid_set_check"));
	}

	for (const value of ["always", "", true, null]) {
		it(`refuses the value ${JSON.stringify(value)}`, () => assertRefused({ ...amendWalk(), set_check: value }, "invalid_set_check"));
	}
});
