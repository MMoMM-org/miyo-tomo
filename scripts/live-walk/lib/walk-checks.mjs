// version: 0.1.0
// walk-checks.mjs — the refusal and the small checks that definition.mjs and
// vault-actions.mjs share, so neither has to import the other for them.

export const CONTROL_CHARACTER = /[\u0000-\u001f]/;

/** A walk definition that cannot be run; `reason` is the stable code. */
export class WalkError extends Error {
	constructor(reason, message, field = null) {
		super(field ? `${field}: ${message}` : message);
		this.name = "WalkError";
		this.reason = reason;
		this.field = field;
	}
}

export const isPlainObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);
export const isNonEmptyString = (value) => typeof value === "string" && value.length > 0;

/** Throws WalkError `invalid_regex` for a pattern that is no text or does not compile. */
export function assertRegexCompiles(source, field) {
	if (!isNonEmptyString(source)) throw new WalkError("invalid_regex", "a pattern must be a non-empty string", field);
	try {
		new RegExp(source);
	} catch (error) {
		throw new WalkError("invalid_regex", `pattern does not compile (${error.message})`, field);
	}
}
