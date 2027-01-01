// version: 0.1.0
// vault-actions.mjs — what a walk's `vault` step may say (definition.mjs lists
// the actions). It exists so that the rules on what a walk may write, and
// where, stand in one small file: through Kado only below the inbox, on the
// vault copy's own files only notes the walk seeded. It runs nothing.

import { assertRegexCompiles, CONTROL_CHARACTER, isNonEmptyString, isPlainObject, WalkError } from "./walk-checks.mjs";

export const INBOX_FOLDER = "100 Inbox";
/** The vault actions the helper plays on the vault copy's files (`user-edit`); every other one goes through the run's Kado. */
export const USER_EDITS = Object.freeze(["edit_seed", "occupy_destination"]);
const VAULT_ACTIONS = new Set(["tick", "replace", "create", "tick_box", "replace_lines", ...USER_EDITS]);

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
		if ("count" in action && (!Number.isInteger(action.count) || action.count < 1)) throw new WalkError("invalid_vault_action", "count must be a whole number of at least 1", `${field}.count`);
	}
	if (name === "edit_seed" && !seed.some((entry) => entry.kind !== "dailies" && entry.path === action.path && entry.path.endsWith(".md"))) {
		throw new WalkError("not_seeded", `"${action.path}" is not a note this walk seeds`, `${field}.path`);
	}
	if (name === "occupy_destination" && !seed.some((entry) => entry.kind === "inbox" && entry.path === action.source && entry.path.endsWith(".md"))) {
		throw new WalkError("not_seeded", `"${action.source}" is not an inbox note this walk seeds`, `${field}.source`);
	}
}

/** One `vault` step's object, or a WalkError; `seed` is the walk's validated seed list. */
export function validateVault(vault, field, seed) {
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
