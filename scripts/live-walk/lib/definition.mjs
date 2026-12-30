// version: 0.7.0
// definition.mjs — loads a walk file (scripts/live-walk/walks/<name>.json) and
// validates it statically, so that a walk which could only fail, or could
// write outside the inbox, is refused before a container, a vault copy or a
// single turn exists. It runs nothing. Every refusal is a WalkError with a
// stable machine-readable `reason`, the offending `field` and a message for
// people; tests/live_walk/definition.test.mjs pins each reason.
//
// Shape (spec 049 SDD, "Walk definition"):
//   name     non-empty string
//   kind     "review" (default), "amend" (spec 051), "inbox" or "garden-audit"
//            (spec 052): what the runner checks after the dialogue
//            (run-steps.mjs gradeRun). An inbox or garden-audit walk starts
//            with an empty inbox in its vault copy (INBOX_KINDS), because
//            /inbox takes every note it finds there
//   period   "YYYY-Www" (ISO-8601 week, week 1 holds January 4), "YYYY-MM" or
//            "YYYY-Qn"; always explicit, "today" never decides the period.
//            Required for a review walk; the other kinds may leave it out
//            (then period and periodRange are null)
//   seed     list, may be empty, of
//              {kind: "dailies", from, to} with YYYY-MM-DD dates inside the
//              period, from <= to (needs a period), or
//              {kind: "note", path, fixture}: a filed note written into the
//              run's vault copy before Obsidian starts (spec 051). `fixture`
//              is a file name in the `_seed/` folder beside the walk file;
//              loadWalk reads it and the loaded seed is {kind, path, content}.
//              `path` is a vault-relative `.md` path outside the inbox with no
//              segment starting with "."; one path per walk, or
//              {kind: "inbox", path, fixture} (spec 052, INBOX_KINDS only): a
//              source below the inbox, `.md` or a picture (`.png`); a picture
//              is loaded as {kind, path, content_base64}
//   setup    name of a folder `_setup/<name>/` beside the walk file (spec 052):
//            the instance's whole configuration for this walk, so nothing is
//            read from the owner's instance (live_walk_install.py says which
//            files). Required for an inbox and a garden-audit walk, whose fresh
//            instance has no trackers and no caches; a review walk may name one
//   link_updates  "ask" or "always" (spec 052): Obsidian's setting
//            "Automatically update internal links" in the vault copy. Default:
//            as the golden copy has it
//   sets     how many instruction sets an inbox or garden-audit walk delivers
//            (default 1)
//   steps    ordered, the first one a `send`; each step is exactly one kind:
//              {send: text}
//              {expect: regex, answer: {option: regex} | {free: text}}
//              {expect_end_of_pass: regex}      on the reply's last line
//              {expect_in_reply: regex}         on any line of the reply
//              {vault: {<one vault action>: {...}}}
//   set_check  whether the runner checks a delivered instruction set:
//            "required" (a set must be delivered and valid), "if-delivered"
//            (checked only when one was delivered) or "none". A review walk
//            is always "required" and may leave the field out; every other
//            walk must name it.
//   disallowed_tools  optional list of tool names (spec 051), each passed to
//            every turn as `claude -p … --disallowedTools <names>`; unique
//            names of letters, digits and "_", starting with a letter.
//            Default [].
//   shared_graders  optional list of group names (spec 051): grader folders
//            `_graders/<group>/` beside the walk file, graded after the walk's
//            own `<name>/graders/`; names are lowercase letters, digits and
//            "-". loadWalk refuses a group whose folder is missing. Default [].
//   end      regex on the line that marks a finished run
//   limits   {max_turns: positive integer, max_cost_usd: positive number,
//            turn_timeout_s: positive number}
//
// Vault actions (a Kado write into the inbox only):
//   tick     {path_from: "doc_path", approve?: boolean,
//            sections: "first-with-items" | [heading, ...], items: integer >= 1}
//            Its path comes from the run's trace, so the inbox check for a
//            tick is the runner's job at run time, not this loader's.
//   create   {path, content}          path under "100 Inbox/"
//   replace  {path, find, with}       path under "100 Inbox/"; `find` is
//            literal text, not a regex
//   tick_box {file, label, below?}    the first box `- [ ] <label>` below the
//            first line that holds the literal text `below`, before the next
//            heading; without `below` the first box of that label
//   replace_lines  {file, find, with, count}  every line the regex `find`
//            matches as a whole becomes `with`; other than `count` lines fail
//            `file` is a regex on the whole name of an inbox file, because a
//            document of /inbox carries the time in its name; the newest is meant
// Edits the user makes in the vault copy itself (live_walk_user.py), for what
// lies outside the inbox, where the run's Kado key may not write:
//   edit_seed  {path, find, with}     a note this walk seeded; `find` literal
//   occupy_destination  {source}      a note where the delivered set files the
//            note made of the seeded inbox note `source`
// A path is refused when it is absolute, holds a backslash or a control
// character, has a "..", "." or empty segment, or does not lie strictly below
// the "100 Inbox" folder.
//
// Regexes (expect, answer.option, expect_end_of_pass, expect_in_reply, end, file, find) are compiled as JS
// RegExp without flags; one that does not compile refuses the walk.

import { readFileSync, statSync } from "node:fs";
import path from "node:path";

export const INBOX_FOLDER = "100 Inbox";
export const LIMIT_NAMES = Object.freeze(["max_turns", "max_cost_usd", "turn_timeout_s"]);

const TOP_LEVEL_FIELDS = new Set(["name", "kind", "period", "seed", "steps", "end", "limits", "disallowed_tools", "shared_graders", "set_check", "setup", "link_updates", "sets"]);
export const SET_CHECKS = Object.freeze(["required", "if-delivered", "none"]);
export const SHARED_GRADERS_FOLDER = "_graders";
const GROUP_NAME = /^[a-z0-9][a-z0-9-]*$/;
/** A tool name as `--disallowedTools` takes it; shared with container.mjs. */
export const TOOL_NAME = /^[A-Za-z][A-Za-z0-9_]*$/;
export const WALK_KINDS = Object.freeze(["review", "amend", "inbox", "garden-audit"]);
/** The kinds whose dialogue runs /inbox: they start with an empty inbox, need a setup, and their agents may run in the background. */
export const INBOX_KINDS = Object.freeze(["inbox", "garden-audit"]);
const STEP_FIELDS = new Set(["send", "expect", "answer", "expect_end_of_pass", "expect_in_reply", "vault"]);
/** The vault actions the helper plays on the vault copy's files (`user-edit`); every other one goes through the run's Kado. */
export const USER_EDITS = Object.freeze(["edit_seed", "occupy_destination"]);
const VAULT_ACTIONS = new Set(["tick", "replace", "create", "tick_box", "replace_lines", ...USER_EDITS]);
const SEED_KINDS = new Set(["dailies", "note", "inbox"]);
export const SEED_FOLDER = "_seed";
export const SETUP_FOLDER = "_setup";
export const LINK_UPDATES = Object.freeze(["ask", "always"]);
const INBOX_FIXTURE = /^[A-Za-z0-9][A-Za-z0-9._-]*\.(md|png)$/;
const FIXTURE_NAME = /^[A-Za-z0-9][A-Za-z0-9._-]*\.md$/;
const DATE_PATTERN = /^(\d{4})-(\d{2})-(\d{2})$/;
const CONTROL_CHARACTER = /[\u0000-\u001f]/;
/** Date.UTC maps years 0-99 onto 1900-1999; no walk reviews a year before 1000. */
const MIN_YEAR = 1000;

/** A walk definition that cannot be run; `reason` is the stable code. */
export class WalkError extends Error {
	constructor(reason, message, field = null) {
		super(field ? `${field}: ${message}` : message);
		this.name = "WalkError";
		this.reason = reason;
		this.field = field;
	}
}

const isPlainObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);
const isNonEmptyString = (value) => typeof value === "string" && value.length > 0;

/** Reads, parses and validates the walk at `walkPath`; throws WalkError. */
export function loadWalk(walkPath) {
	let text;
	try {
		text = readFileSync(walkPath, "utf8");
	} catch (error) {
		throw new WalkError("unreadable_file", `cannot read walk file ${walkPath} (${error.code ?? error.message})`);
	}
	let raw;
	try {
		raw = JSON.parse(text);
	} catch (error) {
		throw new WalkError("invalid_json", `walk file ${walkPath} is not JSON (${error.message})`);
	}
	const walk = withSeedContent(validateWalk(raw), path.dirname(walkPath));
	assertSharedGradersExist(walk, path.dirname(walkPath));
	return withSetupDir(walk, path.dirname(walkPath));
}

const isFolder = (dir) => {
	try {
		return statSync(dir).isDirectory();
	} catch {
		return false;
	}
};

/** The walk with `setup_dir`, the absolute folder of its setup; unchanged without one. */
function withSetupDir(walk, walkDir) {
	if (walk.setup === null) return walk;
	const dir = path.resolve(walkDir, SETUP_FOLDER, walk.setup);
	if (!isFolder(dir)) throw new WalkError("missing_setup", `no setup folder ${SETUP_FOLDER}/${walk.setup}`, "setup");
	return Object.freeze({ ...walk, setup_dir: dir });
}

/** The folder of shared grader group `group` for walks in `walksDir`. */
export function sharedGraderDir(walksDir, group) {
	return path.join(walksDir, SHARED_GRADERS_FOLDER, group);
}

function assertSharedGradersExist(walk, walkDir) {
	for (const group of walk.shared_graders) {
		if (!isFolder(sharedGraderDir(walkDir, group))) throw new WalkError("missing_shared_graders", `no grader folder ${SHARED_GRADERS_FOLDER}/${group}`, "shared_graders");
	}
}

/** The walk with each note and inbox seed's fixture read from `<walk dir>/_seed/` into `content` (a picture: `content_base64`). */
function withSeedContent(walk, walkDir) {
	if (!walk.seed.some((entry) => entry.kind !== "dailies")) return walk;
	const seed = walk.seed.map((entry, index) => {
		if (entry.kind === "dailies") return entry;
		const field = entry.fixture.endsWith(".md") ? "content" : "content_base64";
		let content;
		try {
			content = readFileSync(path.join(walkDir, SEED_FOLDER, entry.fixture), field === "content" ? "utf8" : "base64");
		} catch (error) {
			throw new WalkError("missing_seed_fixture", `cannot read ${SEED_FOLDER}/${entry.fixture} (${error.code ?? error.message})`, `seed[${index}].fixture`);
		}
		return Object.freeze({ kind: entry.kind, path: entry.path, [field]: content });
	});
	return Object.freeze({ ...walk, seed: Object.freeze(seed) });
}

/** Validates an already parsed walk object; returns the normalised Walk. */
export function validateWalk(raw) {
	if (!isPlainObject(raw)) throw new WalkError("invalid_json", "a walk must be a JSON object");
	for (const key of Object.keys(raw)) {
		if (!TOP_LEVEL_FIELDS.has(key)) throw new WalkError("unknown_field", `unknown field "${key}"`, key);
	}
	if (!isNonEmptyString(raw.name)) throw new WalkError("missing_name", "a walk needs a non-empty name", "name");
	const kind = raw.kind ?? "review";
	if (!WALK_KINDS.includes(kind)) throw new WalkError("invalid_kind", `kind must be one of ${WALK_KINDS.join(", ")}`, "kind");
	if (raw.period === undefined && kind === "review") throw new WalkError("missing_period", "a review walk needs an explicit period", "period");
	const period = raw.period === undefined ? null : raw.period;
	const periodRange = period === null ? null : parsePeriod(period);
	const seed = validateSeed(raw.seed, periodRange, kind);
	const steps = validateSteps(raw.steps, seed);
	if (!isNonEmptyString(raw.end)) throw new WalkError("missing_end", "a walk needs the line that marks a finished run", "end");
	assertRegexCompiles(raw.end, "end");
	const limits = validateLimits(raw.limits);
	const disallowedTools = validateDisallowedTools(raw.disallowed_tools);
	const sharedGraders = validateSharedGraders(raw.shared_graders);
	const setCheck = validateSetCheck(raw.set_check, kind);
	return Object.freeze({
		name: raw.name, kind, period, periodRange, seed, steps, end: raw.end, limits, disallowed_tools: disallowedTools, shared_graders: sharedGraders, set_check: setCheck,
		setup: validateSetup(raw.setup, kind), link_updates: validateLinkUpdates(raw.link_updates), sets: validateSets(raw.sets, kind, setCheck),
	});
}

// ---- period ----------------------------------------------------------------

function isoDate(date) {
	return date.toISOString().slice(0, 10);
}

function utcDate(year, monthIndex, day) {
	return new Date(Date.UTC(year, monthIndex, day));
}

/** Monday of ISO week 1: the week that holds January 4. */
function isoWeekOneMonday(year) {
	const january4 = utcDate(year, 0, 4);
	const weekday = (january4.getUTCDay() + 6) % 7; // Monday = 0
	return utcDate(year, 0, 4 - weekday);
}

function isoWeeksInYear(year) {
	const days = (isoWeekOneMonday(year + 1) - isoWeekOneMonday(year)) / 86_400_000;
	return days / 7;
}

function parsePeriod(period) {
	const invalid = () => new WalkError("invalid_period", `"${period}" is not a period (YYYY-Www, YYYY-MM or YYYY-Qn)`, "period");
	if (typeof period !== "string") throw invalid();
	if (Number(period.slice(0, 4)) < MIN_YEAR) throw invalid();
	let match = /^(\d{4})-W(\d{2})$/.exec(period);
	if (match) {
		const year = Number(match[1]);
		const week = Number(match[2]);
		if (week < 1 || week > isoWeeksInYear(year)) throw invalid();
		const monday = isoWeekOneMonday(year);
		const from = utcDate(monday.getUTCFullYear(), monday.getUTCMonth(), monday.getUTCDate() + (week - 1) * 7);
		const to = utcDate(from.getUTCFullYear(), from.getUTCMonth(), from.getUTCDate() + 6);
		return { kind: "week", from: isoDate(from), to: isoDate(to) };
	}
	match = /^(\d{4})-(\d{2})$/.exec(period);
	if (match) {
		const year = Number(match[1]);
		const month = Number(match[2]);
		if (month < 1 || month > 12) throw invalid();
		return { kind: "month", from: isoDate(utcDate(year, month - 1, 1)), to: isoDate(utcDate(year, month, 0)) };
	}
	match = /^(\d{4})-Q([1-4])$/.exec(period);
	if (match) {
		const year = Number(match[1]);
		const firstMonth = (Number(match[2]) - 1) * 3;
		return { kind: "quarter", from: isoDate(utcDate(year, firstMonth, 1)), to: isoDate(utcDate(year, firstMonth + 3, 0)) };
	}
	throw invalid();
}

// ---- seed ------------------------------------------------------------------

function isRealDate(value) {
	if (typeof value !== "string") return false;
	const match = DATE_PATTERN.exec(value);
	if (!match) return false;
	const date = utcDate(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
	return isoDate(date) === value;
}

/** True for a vault-relative `.md` path outside the inbox, with no empty, "." or ".." segment and none starting with ".". */
export function isSeedNotePath(target) {
	if (!isNonEmptyString(target) || !target.endsWith(".md")) return false;
	if (target.includes("\\") || CONTROL_CHARACTER.test(target)) return false;
	const segments = target.split("/");
	if (segments.some((segment) => segment === "" || segment.startsWith("."))) return false;
	return segments[0] !== INBOX_FOLDER;
}

/** A source for an emptied inbox: a note, or a picture a note embeds. */
function validateInboxSeed(entry, field, seen) {
	for (const key of Object.keys(entry)) {
		if (!["kind", "path", "fixture"].includes(key)) throw new WalkError("invalid_seed", `unknown seed field "${key}"`, `${field}.${key}`);
	}
	const extension = isInboxPath(entry.path) && !entry.path.split("/").some((segment) => segment.startsWith(".")) ? path.extname(entry.path) : "";
	if (extension !== ".md" && extension !== ".png") throw new WalkError("seed_path_refused", `"${entry.path}" is not a .md or .png path below "${INBOX_FOLDER}/" without dot segments`, `${field}.path`);
	if (seen.has(entry.path)) throw new WalkError("invalid_seed", `"${entry.path}" is seeded twice`, `${field}.path`);
	seen.add(entry.path);
	if (typeof entry.fixture !== "string" || !INBOX_FIXTURE.test(entry.fixture) || path.extname(entry.fixture) !== extension) throw new WalkError("invalid_seed", `fixture must be a ${extension} file name in ${SEED_FOLDER}/`, `${field}.fixture`);
	return Object.freeze({ kind: "inbox", path: entry.path, fixture: entry.fixture });
}

function validateNoteSeed(entry, field, seen) {
	for (const key of Object.keys(entry)) {
		if (!["kind", "path", "fixture"].includes(key)) throw new WalkError("invalid_seed", `unknown seed field "${key}"`, `${field}.${key}`);
	}
	if (!isSeedNotePath(entry.path)) throw new WalkError("seed_path_refused", `"${entry.path}" is not a vault .md path outside "${INBOX_FOLDER}/" without dot segments`, `${field}.path`);
	if (seen.has(entry.path)) throw new WalkError("invalid_seed", `"${entry.path}" is seeded twice`, `${field}.path`);
	seen.add(entry.path);
	if (typeof entry.fixture !== "string" || !FIXTURE_NAME.test(entry.fixture)) throw new WalkError("invalid_seed", `fixture must be a .md file name in ${SEED_FOLDER}/`, `${field}.fixture`);
	return Object.freeze({ kind: "note", path: entry.path, fixture: entry.fixture });
}

function validateSeed(seed, periodRange, kind) {
	if (!Array.isArray(seed)) throw new WalkError("invalid_seed", "seed must be a list (it may be empty)", "seed");
	const seen = new Set();
	return seed.map((entry, index) => {
		const field = `seed[${index}]`;
		if (!isPlainObject(entry)) throw new WalkError("invalid_seed", "a seed entry must be an object", field);
		if (!SEED_KINDS.has(entry.kind)) throw new WalkError("invalid_seed", `unknown seed kind "${entry.kind}"`, `${field}.kind`);
		if (entry.kind === "note") return validateNoteSeed(entry, field, seen);
		if (entry.kind === "inbox") {
			// Any other walk keeps the golden copy's inbox, where a source could already lie.
			if (!INBOX_KINDS.includes(kind)) throw new WalkError("invalid_seed", `an inbox seed needs a walk of kind ${INBOX_KINDS.join(" or ")}`, `${field}.kind`);
			return validateInboxSeed(entry, field, seen);
		}
		for (const key of Object.keys(entry)) {
			if (!["kind", "from", "to"].includes(key)) throw new WalkError("invalid_seed", `unknown seed field "${key}"`, `${field}.${key}`);
		}
		for (const key of ["from", "to"]) {
			if (!isRealDate(entry[key])) throw new WalkError("invalid_seed", `"${entry[key]}" is not a YYYY-MM-DD date`, `${field}.${key}`);
		}
		if (entry.from > entry.to) throw new WalkError("invalid_seed", "from lies after to", field);
		if (periodRange === null) throw new WalkError("seed_needs_period", "a dailies seed needs the walk's period", field);
		for (const key of ["from", "to"]) {
			if (entry[key] < periodRange.from || entry[key] > periodRange.to) {
				throw new WalkError("seed_outside_period", `${entry[key]} lies outside the period ${periodRange.from}..${periodRange.to}`, `${field}.${key}`);
			}
		}
		return Object.freeze({ kind: entry.kind, from: entry.from, to: entry.to });
	});
}

// ---- steps -----------------------------------------------------------------

function assertRegexCompiles(source, field) {
	if (!isNonEmptyString(source)) throw new WalkError("invalid_regex", "a pattern must be a non-empty string", field);
	try {
		new RegExp(source);
	} catch (error) {
		throw new WalkError("invalid_regex", `pattern does not compile (${error.message})`, field);
	}
}

function validateSteps(steps, seed) {
	if (!Array.isArray(steps) || steps.length === 0) throw new WalkError("missing_steps", "a walk needs at least one step", "steps");
	const validated = steps.map((step, index) => validateStep(step, `steps[${index}]`, seed));
	if (validated[0].kind !== "send") throw new WalkError("first_step_not_send", "the first step must send the turn that starts the session", "steps[0]");
	return Object.freeze(validated);
}

function stepKind(step, field) {
	if (!isPlainObject(step)) throw new WalkError("unknown_step_kind", "a step must be an object", field);
	const keys = Object.keys(step);
	const unknown = keys.find((key) => !STEP_FIELDS.has(key));
	if (unknown !== undefined || keys.length === 0) {
		throw new WalkError("unknown_step_kind", `unknown step kind "${unknown ?? "(empty)"}"`, field);
	}
	if ("answer" in step && !("expect" in step)) throw new WalkError("answer_without_expect", "an answer needs the question it answers (expect)", field);
	if ("expect" in step && !("answer" in step)) throw new WalkError("expect_without_answer", "expect needs an answer; use expect_end_of_pass for a turn without a question", field);
	const kinds = new Set(keys.map((key) => (key === "expect" ? "answer" : key)));
	if (kinds.size > 1) throw new WalkError("mixed_step_kinds", `a step is exactly one kind, this one mixes ${[...kinds].join(" and ")}`, field);
	return [...kinds][0];
}

function validateStep(step, field, seed) {
	const kind = stepKind(step, field);
	if (kind === "send") {
		if (!isNonEmptyString(step.send)) throw new WalkError("invalid_step", "send needs non-empty text", `${field}.send`);
	} else if (kind === "expect_end_of_pass") {
		assertRegexCompiles(step.expect_end_of_pass, `${field}.expect_end_of_pass`);
	} else if (kind === "expect_in_reply") {
		assertRegexCompiles(step.expect_in_reply, `${field}.expect_in_reply`);
	} else if (kind === "answer") {
		assertRegexCompiles(step.expect, `${field}.expect`);
		validateAnswer(step.answer, `${field}.answer`);
	} else {
		validateVault(step.vault, `${field}.vault`, seed);
	}
	return Object.freeze({ kind, ...step });
}

function validateAnswer(answer, field) {
	if (!isPlainObject(answer)) throw new WalkError("answer_empty", "an answer needs option or free", field);
	for (const key of Object.keys(answer)) {
		if (key !== "option" && key !== "free") throw new WalkError("invalid_step", `unknown answer field "${key}"`, `${field}.${key}`);
	}
	const hasOption = "option" in answer;
	const hasFree = "free" in answer;
	if (hasOption && hasFree) throw new WalkError("answer_option_and_free", "an answer is either option or free, not both", field);
	if (!hasOption && !hasFree) throw new WalkError("answer_empty", "an answer needs option or free", field);
	if (hasOption) assertRegexCompiles(answer.option, `${field}.option`);
	else if (!isNonEmptyString(answer.free)) throw new WalkError("answer_empty", "a free answer needs non-empty text", `${field}.free`);
}

// ---- vault actions ---------------------------------------------------------

/** True when `target` lies strictly below the inbox folder (shared with the runtime tick check in dialogue.mjs). */
export function isInboxPath(target) {
	if (!isNonEmptyString(target)) return false;
	if (target.includes("\\") || CONTROL_CHARACTER.test(target)) return false;
	// An absolute path starts with an empty segment, refused below.
	const segments = target.split("/");
	if (segments.some((segment) => segment === ".." || segment === "." || segment === "")) return false;
	return segments.length > 1 && segments[0] === INBOX_FOLDER;
}

function rejectUnknownFields(action, allowed, field) {
	for (const key of Object.keys(action)) {
		if (!allowed.includes(key)) throw new WalkError("invalid_vault_action", `unknown field "${key}"`, `${field}.${key}`);
	}
}

const TEXT_FIELDS = Object.freeze({ create: ["path", "content"], replace: ["path", "find", "with"], tick_box: ["file", "label", "below"], replace_lines: ["file", "find", "with"], edit_seed: ["path", "find", "with"], occupy_destination: ["source"] });
/** `with` and `content` may be empty; `below` may be left out. */
const MAY_BE_EMPTY = new Set(["with", "content"]);

/** The actions of spec 052: a document by the pattern of its name, a seeded note, the destination of a seeded source. */
function validateNewVaultAction(name, action, field, seed) {
	for (const key of TEXT_FIELDS[name]) {
		if (key === "below" && !(key in action)) continue;
		if (typeof action[key] !== "string" || (action[key] === "" && !MAY_BE_EMPTY.has(key))) throw new WalkError("invalid_vault_action", `${key} must be ${MAY_BE_EMPTY.has(key) ? "text" : "non-empty text"}`, `${field}.${key}`);
	}
	if (name === "tick_box" || name === "replace_lines") assertRegexCompiles(action.file, `${field}.file`);
	if (name === "replace_lines") {
		assertRegexCompiles(action.find, `${field}.find`);
		if (!Number.isInteger(action.count) || action.count < 1) throw new WalkError("invalid_vault_action", "count must be a whole number of at least 1", `${field}.count`);
	}
	if (name === "edit_seed" && !seed.some((entry) => entry.kind !== "dailies" && entry.path === action.path && entry.path.endsWith(".md"))) {
		throw new WalkError("not_seeded", `"${action.path}" is not a note this walk seeds`, `${field}.path`);
	}
	if (name === "occupy_destination" && !seed.some((entry) => entry.kind === "inbox" && entry.path === action.source && entry.path.endsWith(".md"))) {
		throw new WalkError("not_seeded", `"${action.source}" is not an inbox note this walk seeds`, `${field}.source`);
	}
}

function validateVault(vault, field, seed) {
	const actions = isPlainObject(vault) ? Object.keys(vault) : [];
	if (actions.length !== 1 || !VAULT_ACTIONS.has(actions[0])) {
		throw new WalkError("unknown_vault_action", `a vault step holds exactly one of ${[...VAULT_ACTIONS].join(", ")}`, field);
	}
	const name = actions[0];
	const action = vault[name];
	const actionField = `${field}.${name}`;
	if (!isPlainObject(action)) throw new WalkError("invalid_vault_action", "a vault action must be an object", actionField);
	if (name === "tick") {
		validateTick(action, actionField);
		return;
	}
	rejectUnknownFields(action, name === "replace_lines" ? [...TEXT_FIELDS[name], "count"] : TEXT_FIELDS[name], actionField);
	if (name !== "create" && name !== "replace") {
		validateNewVaultAction(name, action, actionField, seed);
		return;
	}
	if (!isInboxPath(action.path)) {
		throw new WalkError("vault_path_outside_inbox", `"${action.path}" does not lie under "${INBOX_FOLDER}/"`, `${actionField}.path`);
	}
	const textFields = name === "create" ? ["content"] : ["find", "with"];
	for (const key of textFields) {
		if (typeof action[key] !== "string") throw new WalkError("invalid_vault_action", `${key} must be text`, `${actionField}.${key}`);
	}
	if (name === "replace" && action.find.length === 0) throw new WalkError("invalid_vault_action", "find must not be empty", `${actionField}.find`);
}

function validateTick(tick, field) {
	rejectUnknownFields(tick, ["path_from", "approve", "sections", "items"], field);
	if (tick.path_from !== "doc_path") throw new WalkError("invalid_vault_action", 'path_from must be "doc_path"', `${field}.path_from`);
	if ("approve" in tick && typeof tick.approve !== "boolean") throw new WalkError("invalid_vault_action", "approve must be true or false", `${field}.approve`);
	const sections = tick.sections;
	const sectionsValid = sections === "first-with-items" || (Array.isArray(sections) && sections.length > 0 && sections.every(isNonEmptyString));
	if (!sectionsValid) throw new WalkError("invalid_vault_action", 'sections must be "first-with-items" or a list of headings', `${field}.sections`);
	if (!Number.isInteger(tick.items) || tick.items < 1) throw new WalkError("tick_items_below_one", "a tick must name at least one item (items >= 1)", `${field}.items`);
}

// ---- disallowed tools -------------------------------------------------------

function validateDisallowedTools(tools) {
	if (tools === undefined) return Object.freeze([]);
	const invalid = (message) => new WalkError("invalid_disallowed_tools", message, "disallowed_tools");
	if (!Array.isArray(tools) || tools.length === 0) throw invalid("disallowed_tools must be a non-empty list of tool names");
	for (const tool of tools) {
		if (typeof tool !== "string" || !TOOL_NAME.test(tool)) throw invalid(`${JSON.stringify(tool)} is not a tool name`);
	}
	if (new Set(tools).size !== tools.length) throw invalid("a tool is named twice");
	return Object.freeze([...tools]);
}

function validateSetCheck(value, kind) {
	if (value === undefined) {
		if (kind === "review") return "required";
		throw new WalkError("missing_set_check", `a walk of kind ${kind} must say whether it delivers a set (set_check: ${SET_CHECKS.join(", ")})`, "set_check");
	}
	if (!SET_CHECKS.includes(value)) throw new WalkError("invalid_set_check", `set_check must be one of ${SET_CHECKS.join(", ")}`, "set_check");
	if (kind === "review" && value !== "required") throw new WalkError("invalid_set_check", "a review walk always delivers its set (set_check: required)", "set_check");
	return value;
}

// ---- setup, link updates, sets (spec 052) -----------------------------------

function validateSetup(setup, kind) {
	if (setup === undefined) {
		if (INBOX_KINDS.includes(kind)) throw new WalkError("missing_setup", `a walk of kind ${kind} needs a setup: a fresh instance has no trackers and no caches`, "setup");
		return null;
	}
	if (kind === "amend") throw new WalkError("invalid_setup", "an amend walk takes no setup", "setup");
	if (typeof setup !== "string" || !GROUP_NAME.test(setup)) throw new WalkError("invalid_setup", `setup must be a folder name in ${SETUP_FOLDER}/ (lowercase letters, digits, "-")`, "setup");
	return setup;
}

function validateLinkUpdates(value) {
	if (value === undefined) return null;
	if (!LINK_UPDATES.includes(value)) throw new WalkError("invalid_link_updates", `link_updates must be one of ${LINK_UPDATES.join(", ")}`, "link_updates");
	return value;
}

function validateSets(value, kind, setCheck) {
	if (value === undefined) return 1;
	if (!INBOX_KINDS.includes(kind) || setCheck !== "required") throw new WalkError("invalid_sets", `sets is for a walk of kind ${INBOX_KINDS.join(" or ")} with set_check required`, "sets");
	if (!Number.isInteger(value) || value < 1) throw new WalkError("invalid_sets", "sets must be a whole number of at least 1", "sets");
	return value;
}

function validateSharedGraders(groups) {
	if (groups === undefined) return Object.freeze([]);
	const invalid = (message) => new WalkError("invalid_shared_graders", message, "shared_graders");
	if (!Array.isArray(groups) || groups.length === 0) throw invalid("shared_graders must be a non-empty list of group names");
	for (const group of groups) {
		if (typeof group !== "string" || !GROUP_NAME.test(group)) throw invalid(`${JSON.stringify(group)} is not a group name (lowercase letters, digits, "-")`);
	}
	if (new Set(groups).size !== groups.length) throw invalid("a group is named twice");
	return Object.freeze([...groups]);
}

// ---- limits ----------------------------------------------------------------

function validateLimits(limits) {
	if (!isPlainObject(limits)) throw new WalkError("missing_limit", `a walk needs limits (${LIMIT_NAMES.join(", ")})`, "limits");
	for (const key of Object.keys(limits)) {
		if (!LIMIT_NAMES.includes(key)) throw new WalkError("unknown_field", `unknown limit "${key}"`, `limits.${key}`);
	}
	for (const name of LIMIT_NAMES) {
		const field = `limits.${name}`;
		const value = limits[name];
		if (value === undefined || value === null) throw new WalkError("missing_limit", `${name} is missing`, field);
		if (typeof value !== "number" || !Number.isFinite(value)) throw new WalkError("invalid_limit", `${name} must be a number`, field);
		if (value <= 0) throw new WalkError("non_positive_limit", `${name} must be greater than 0`, field);
		if (name === "max_turns" && !Number.isInteger(value)) throw new WalkError("invalid_limit", "max_turns must be a whole number", field);
	}
	return Object.freeze({ max_turns: limits.max_turns, max_cost_usd: limits.max_cost_usd, turn_timeout_s: limits.turn_timeout_s });
}
