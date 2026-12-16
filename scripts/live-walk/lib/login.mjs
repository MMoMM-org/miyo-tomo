// version: 0.1.1
// login.mjs — gives a walk its Claude login without the owner's copied
// session (spec 049, F3). A present op:// reference is unlocked once at the
// start through `op read`. The token is then held only in the returned env
// map, which reaches `docker exec` by name. A missing reference selects the
// fallback, which `install` checks against the walk's maximum duration. The
// module also holds the credentials removal that teardown calls in every case.
import path from "node:path";

/** The reference file, relative to HOME: one op:// line, written by the owner. */
export const DEFAULT_REF_RELATIVE = path.join(".tomo", "live-walk", "claude-token.ref");

/** The variable the token travels in; `docker exec -e` passes it by name only. */
export const TOKEN_ENV = "CLAUDE_CODE_OAUTH_TOKEN";

/** `op read` may wait for Touch ID or a password prompt. */
export const OP_TIMEOUT_MS = 120_000;

const OP_ENV_NAMES = new Set(["PATH", "HOME", "USER", "TMPDIR", "LANG"]);
const OP_ENV_PREFIXES = ["LC_", "OP_"];

/** A login that cannot be had; the walk ends ABORTED(harness). Never carries the token or op's output. */
export class LoginAbort extends Error {
	constructor(reason, message, file = null) {
		super(message);
		this.name = "LoginAbort";
		this.kind = "harness";
		this.reason = reason;
		this.file = file;
	}
}

/** The part of `env` that `op` needs (PATH, HOME, USER, TMPDIR, LANG, LC_*, OP_*); nothing else. */
export function opEnv(env) {
	const picked = {};
	for (const [name, value] of Object.entries(env ?? {})) {
		if (typeof value !== "string") continue;
		if (OP_ENV_NAMES.has(name) || OP_ENV_PREFIXES.some((prefix) => name.startsWith(prefix))) picked[name] = value;
	}
	return picked;
}

/** The default reference under an absolute HOME; a missing HOME aborts rather than falling back. */
function defaultRefPath(env) {
	const home = env?.HOME;
	if (typeof home !== "string" || !path.isAbsolute(home)) {
		throw new LoginAbort("home_unset", "login: HOME is unset or not absolute, so the token reference cannot be found");
	}
	return path.join(home, DEFAULT_REF_RELATIVE);
}

/** max_turns × turn_timeout_s, both positive integers; aborts otherwise. */
function assertLimits(limits) {
	const turns = limits?.max_turns;
	const timeout = limits?.turn_timeout_s;
	if (!Number.isInteger(turns) || turns <= 0 || !Number.isInteger(timeout) || timeout <= 0) {
		throw new LoginAbort("bad_limits", "login: walk limits need positive integer max_turns and turn_timeout_s");
	}
	return turns * timeout;
}

/** The one op:// reference in `text`, or a ref_malformed abort that names the file, never its content. */
function parseReference(text, file) {
	const lines = text.split(/\r?\n/).map((line) => line.trim()).filter((line) => line.length > 0);
	const refuse = (problem) => {
		throw new LoginAbort("ref_malformed", `login: token reference ${file} ${problem}; it must hold exactly one op:// line`, file);
	};
	if (lines.length !== 1) refuse(lines.length === 0 ? "is empty" : `has ${lines.length} lines`);
	let ref = lines[0];
	if (ref.length >= 2 && ref.startsWith('"') && ref.endsWith('"')) ref = ref.slice(1, -1).trim();
	if (!ref.startsWith("op://") || ref.length === "op://".length) refuse("does not hold an op:// reference");
	if (/[<>]/.test(ref)) refuse("holds a placeholder in angle brackets");
	if (/[\u0000-\u001f]/.test(ref)) refuse("holds a control character");
	return ref;
}

/** The class of a failed `op read`, from its result; op's text is matched, never repeated. */
function classifyOpFailure(result) {
	if (result.spawnError === "ENOENT") return ["op_missing", "the 1Password CLI (op) is not installed or not on PATH"];
	if (result.spawnError) return ["op_failed", `op could not start (${result.spawnError})`];
	if (result.timedOut) return ["op_timeout", `op read did not answer within ${OP_TIMEOUT_MS / 1000} s`];
	if (result.signal) return ["op_cancelled", `op read was stopped (${result.signal})`];
	const stderr = result.stderr ?? "";
	if (/cancel|dismiss|denied|declined/i.test(stderr)) return ["op_cancelled", "the 1Password unlock was cancelled or denied"];
	if (/isn't an item|is not an item|not found|could not find|no item/i.test(stderr)) return ["op_item_not_found", "the reference names no 1Password item or field"];
	if (/not (currently )?signed in|sign in|no accounts/i.test(stderr)) return ["op_not_signed_in", "the 1Password CLI is not signed in"];
	return ["op_failed", `op read failed (exit ${result.code})`];
}

/** The token from op's stdout with one trailing newline stripped; aborts on an empty or multi-line answer. */
function tokenFrom(stdout) {
	const value = (stdout ?? "").replace(/\r?\n$/, "");
	if (value.trim().length === 0) throw new LoginAbort("empty_token", "login: op read answered an empty value");
	if (/[\r\n]/.test(value)) throw new LoginAbort("malformed_token", "login: op read answered more than one line");
	return value;
}

/** A token-mode result whose env map is not enumerable, so JSON and inspect never print it. */
function tokenLogin(token) {
	const login = { mode: "token" };
	Object.defineProperty(login, "env", { value: Object.freeze({ [TOKEN_ENV]: token }), enumerable: false });
	return Object.freeze(login);
}

/**
 * Decides the walk's login once, at the start. With the reference file
 * present: `op read <ref>` and `{mode: 'token', env: {CLAUDE_CODE_OAUTH_TOKEN}}`.
 * With it missing: `{mode: 'fallback', maxDurationS}` = max_turns × turn_timeout_s.
 * Anything else throws LoginAbort (kind 'harness') with a reason code.
 */
export async function unlockLogin({ limits, deps, refPath = null }) {
	const file = refPath ?? defaultRefPath(deps.env);
	let text;
	try {
		text = await deps.fs.readFile(file, "utf8");
	} catch (error) {
		if (error.code === "ENOENT") {
			const duration = assertLimits(limits);
			deps.stdout(`login: no token reference at ${file}; fallback with the copied login, which must outlive ${duration} s`);
			return Object.freeze({ mode: "fallback", maxDurationS: duration });
		}
		throw new LoginAbort("ref_unreadable", `login: cannot read token reference ${file} (${error.code ?? "error"})`, file);
	}
	// Token mode does not use the duration, but a walk with bad limits must not unlock.
	assertLimits(limits);
	const ref = parseReference(text, file);
	const result = await deps.runProcess({ command: "op", args: ["read", ref], env: opEnv(deps.env), timeoutMs: OP_TIMEOUT_MS });
	if (result.spawnError || result.timedOut || result.signal || result.code !== 0) {
		const [reason, problem] = classifyOpFailure(result);
		throw new LoginAbort(reason, `login: ${problem} (reference ${file})`, file);
	}
	const login = tokenLogin(tokenFrom(result.stdout));
	deps.stdout(`login: token unlocked from the reference at ${file}`);
	return login;
}

/** The `install` arguments for a decided login. */
export function installLoginArgs(login) {
	if (login?.mode === "token") return ["--login", "token"];
	if (login?.mode === "fallback") return ["--login", "fallback", "--max-duration-s", String(login.maxDurationS)];
	throw new Error(`installLoginArgs: unknown login mode ${login?.mode}`);
}

/**
 * Removes `<home>/.claude/.credentials.json`; quiet when it is absent.
 * Teardown calls it in every case (F3-AC4). Returns the path it removed.
 */
export async function removeCredentials(home, { deps }) {
	if (typeof home !== "string" || !path.isAbsolute(home)) {
		throw new Error("removeCredentials: home must be an absolute path");
	}
	const file = path.join(home, ".claude", ".credentials.json");
	await deps.fs.rm(file, { force: true });
	return file;
}
