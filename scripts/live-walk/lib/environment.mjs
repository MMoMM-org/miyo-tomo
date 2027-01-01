// version: 0.3.0
// environment.mjs — builds one live walk's throw-away world and always takes
// it down again (spec 049 T3.5, SDD Runtime View steps 4, 5 and 9). It exists
// so that every walk runs on its own vault copy, Kado, Obsidian profile, Tomo
// instance, home and container, and so that teardown touches only what this
// run made: the temp root is created here and checked by the shared removal
// guard before it is registered, the container is stopped by this run's
// exact label, and the credentials file goes in every outcome.
//
// Build order: temp root (+ profile) → prepare-vault → Obsidian → probe →
// install (its answer must lie in this run's root) → container → fn.
// Teardown order: container stop → Obsidian quit → credentials removal →
// removal of the registered folders (the root; with keep only the profile).

import path from "node:path";

import { assertRemovable, planSession, realTmpBase, writeProfile } from "../../docs-shots/lib/session.mjs";
import { errorText } from "./args.mjs";
import { createContainer, stopByLabelSync } from "./container.mjs";
import { INBOX_KINDS } from "./definition.mjs";
import { installLoginArgs, removeCredentials, TOKEN_ENV } from "./login.mjs";
import { callHelper } from "./python.mjs";
import { LIVE_WALK_SESSION } from "./session-options.mjs";

/** The owner's Kado ports; the probe checks that they refuse the run's key. */
export const OWNER_KADO_PORTS = Object.freeze([23026, 23027]);
/** Hashi's port on the owner's machine. */
const HASHI_PORT = 23030;
/** A run's Kado never listens on these. */
export const FORBIDDEN_KADO_PORTS = Object.freeze([...OWNER_KADO_PORTS, HASHI_PORT]);
const LOWEST_PORT = 1024;
const HIGHEST_PORT = 65535;
const PORT_TRIES = 8;
const RUN_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9_.-]*$/;
const EXIT_PRECONDITION = 2;

/** The teardown steps a `teardownErrors` entry names; report.mjs keys the verdict on them. */
export const TEARDOWN_STEPS = Object.freeze({ container: "container", obsidian: "obsidian", credentials: "credentials", folders: "folders", hold: "hold" });
const teardownError = (step, message) => ({ step, message });

/**
 * The rejection that carries the teardown failures to the caller: an
 * extensible object error gets `teardownErrors` set on it, unwrapped. A
 * primitive, or a frozen or sealed object, becomes a new Error with the same
 * text, the original as `cause` and its `exitCode` kept.
 */
function withTeardownErrors(error, teardownErrors) {
	const list = [...teardownErrors];
	if ((typeof error === "object" || typeof error === "function") && error !== null && Object.isExtensible(error)) {
		error.teardownErrors = list;
		return error;
	}
	const wrapped = Object.assign(new Error(errorText(error)), { teardownErrors: list, cause: error });
	if (error?.exitCode !== undefined) wrapped.exitCode = error.exitCode;
	return wrapped;
}

/** A setup step that failed: the run ends ABORTED(harness). */
class SetupAbort extends Error {
	constructor(stage, reason) {
		super(`${stage}: ${reason}`);
		this.stage = stage;
	}
}

const harness = (stage, reason) => ({ kind: "harness", stage, reason });

/** An error carrying exit code 2 is a host problem the caller exits on; anything else in setup is an abort. */
function setupOutcome(error, stage) {
	if (error?.exitCode === EXIT_PRECONDITION) return { hostError: error };
	if (error instanceof SetupAbort) return { abort: harness(error.stage, error.message) };
	return { abort: harness(stage, `${stage}: ${error?.message ?? String(error)}`) };
}

const usablePort = (port) => Number.isInteger(port) && port >= LOWEST_PORT && port <= HIGHEST_PORT && !FORBIDDEN_KADO_PORTS.includes(port);

async function pickKadoPort(deps) {
	for (let attempt = 0; attempt < PORT_TRIES; attempt += 1) {
		const port = await deps.freePort();
		if (usablePort(port)) return port;
	}
	throw new SetupAbort("port", `no usable Kado port after ${PORT_TRIES} tries (never below ${LOWEST_PORT} or ${FORBIDDEN_KADO_PORTS.join(", ")})`);
}

/**
 * The folders a run may remove: `register(dir)` checks `dir` with the shared
 * removal guard (the run's root or a listed child, real paths) and adds it
 * to `dirs`, or throws and adds nothing. Teardown and the emergency cleanup
 * remove only `dirs`.
 */
export function createFolderRegistry(session, tmpBase) {
	const dirs = [];
	return {
		dirs,
		register(dir) {
			assertRemovable(dir, session, tmpBase, LIVE_WALK_SESSION);
			dirs.push(dir);
		},
	};
}

function describeProbe(answer) {
	const parts = [];
	if (!answer.ready) parts.push("Kado did not answer on the run port");
	else if (!answer.write_ok) parts.push("the test write in the inbox failed");
	for (const [port, refused] of Object.entries(answer.owner_refused ?? {})) {
		if (!refused) parts.push(`owner port ${port} accepted the run key (${answer.owner_status?.[port] ?? "no status"})`);
	}
	const unreadable = (answer.unreadable ?? []).map(({ path: note, error }) => `${note} (${error?.code ?? error?.kind ?? "no reason"})`);
	if (unreadable.length > 0) parts.push(`the run's Kado key cannot read seeded notes: ${unreadable.join(", ")}; the golden copy's Kado settings must allow their folder`);
	if (parts.length === 0) parts.push(answer.error ? `error ${JSON.stringify(answer.error)}` : "not ok");
	return parts.join("; ");
}

/**
 * The paths of run `name` under `root` that live_walk.py's helpers answer
 * with: `vault` (prepare-vault's vault), `keyFile` (its key_ref), `instance`
 * (install's instance_path), `home`, and `credentials` inside that home.
 */
export function runPaths(root, name) {
	const home = path.join(root, "home");
	return {
		vault: planSession(root, LIVE_WALK_SESSION).vault,
		keyFile: path.join(root, "key"),
		// install-tomo.sh puts the instance one level down: <instance location>/<name>/instance.
		instance: path.join(root, "instance-root", name, "instance"),
		home,
		credentials: path.join(home, ".claude", ".credentials.json"),
	};
}

/** prepare-vault's flags for a walk that runs /inbox or pins Obsidian's link setting (spec 052); none for the others. */
function vaultFlags(walk) {
	return [...(INBOX_KINDS.includes(walk.kind) ? ["--empty-inbox"] : []), ...(walk.link_updates ? ["--link-updates", walk.link_updates] : [])];
}

/** With a setup the walk rests on its seeded notes, so the probe reads each before a turn is paid for. */
function readFlags(walk) {
	if (!walk.setup_dir) return [];
	const notes = walk.seed.filter((entry) => entry.kind !== "dailies" && entry.path.endsWith(".md")).map((entry) => entry.path);
	return notes.length > 0 ? ["--read-paths", JSON.stringify(notes)] : [];
}

function checkOptions(opts) {
	const { runId, golden, reviewSetupFrom, login, tomoVersion, obsidianBin } = opts ?? {};
	if (typeof runId !== "string" || !RUN_ID_PATTERN.test(runId)) throw new Error(`environment: run id ${JSON.stringify(runId)} is not [A-Za-z0-9][A-Za-z0-9_.-]*`);
	for (const [name, value] of [["golden", golden], ["reviewSetupFrom", reviewSetupFrom], ["obsidianBin", obsidianBin]]) {
		if (typeof value !== "string" || !path.isAbsolute(value)) throw new TypeError(`environment: ${name} must be an absolute path`);
	}
	if (login?.mode !== "token" && login?.mode !== "fallback") throw new TypeError("environment: login must be the result of unlockLogin");
	if (typeof tomoVersion !== "string" || tomoVersion === "") throw new TypeError("environment: tomoVersion must be a non-empty string");
	if (opts.hold !== undefined && typeof opts.hold !== "function") throw new TypeError("environment: hold must be a function");
}

/**
 * Builds the run's world, calls `fn(env)` and tears it all down again.
 *
 * `opts`: `{runId, golden, reviewSetupFrom, login, tomoVersion, obsidianBin, tz?, keep?, hold?}`.
 * `hold({vault, result})`, when given, runs after fn returned, the container
 * stopped and the credentials file was removed, while Obsidian is still open;
 * it is skipped after a setup abort, an fn error, a failed container stop or
 * a failed credentials removal, and a throw from it is a teardown error `hold`.
 * `golden` is the golden folder (only read, by prepare-vault);
 * `reviewSetupFrom` the vault-config.yaml whose review setup install copies
 * (only read); `login` the result of login.mjs `unlockLogin`; `obsidianBin`
 * the Obsidian binary the host check resolved (`OBSIDIAN_BIN` or the default).
 *
 * `env` handed to fn: `{runId, container, kado: {port, keyFile}, paths:
 * {root, vault, instance, home}, login: 'token'|'fallback', obsidian:
 * {appVersion}}`. The token never appears in it.
 *
 * Resolves `{result, abort, kept, teardownErrors}`: `result` is fn's value;
 * `abort` is null or `{kind: 'harness', stage, reason}` for a failed setup
 * step (fn is then not called); `kept` is `{vault, instance, home}` with
 * `keep`, else null; `teardownErrors` lists the teardown steps that failed
 * as `{step, message}` with `step` one of TEARDOWN_STEPS (the rest still
 * ran). Rejects, after the teardown, with fn's own error or with a setup
 * error that carries `exitCode` 2 (a host problem); either carries the same
 * list as `error.teardownErrors` (a primitive or a non-extensible error comes
 * back as a new Error with it as `cause`). A bad `opts` is
 * a caller bug and throws before anything is made.
 */
export async function withRunEnvironment(walk, opts, fn, { deps }) {
	checkOptions(opts);
	const { runId, golden, reviewSetupFrom, login, tomoVersion, obsidianBin, keep = false, hold } = opts;
	const tz = opts.tz ?? Intl.DateTimeFormat().resolvedOptions().timeZone;
	const tmpBase = realTmpBase();
	const root = path.join(tmpBase, `${LIVE_WALK_SESSION.rootPrefix}${runId}`);
	const session = planSession(root, LIVE_WALK_SESSION);
	const name = `live-walk-${runId}`;
	const { instance, home, keyFile, credentials } = runPaths(root, name);

	try {
		await deps.fs.mkdir(root, { mode: 0o700 });
	} catch (error) {
		// Never remove a root this call did not create: it may be another run's.
		return { result: null, abort: harness("root", `root: temp root ${root} could not be created (${error.code ?? error.message})`), kept: null, teardownErrors: [] };
	}
	try {
		// keep included: nothing below (credentials removal either) may act through a root that is not this run's.
		assertRemovable(root, session, tmpBase, LIVE_WALK_SESSION);
	} catch (error) {
		return { result: null, abort: harness("root", `root: ${error.message}`), kept: null, teardownErrors: [] };
	}

	const teardownErrors = [];
	let containerAttempted = false;
	const { dirs: registered, register } = createFolderRegistry(session, tmpBase);
	const unregister = deps.emergency.register({
		// Credentials first: with keep this removal is their only protection, and a hung docker must not skip it.
		kill: () => {
			try {
				deps.removeFileSync(credentials);
			} finally {
				if (containerAttempted) stopByLabelSync(deps, runId);
			}
		},
		dirs: registered,
	});

	let outcome = {};
	try {
		if (!keep) register(root);
		outcome = await build();
	} catch (error) {
		outcome = setupOutcome(error, "root");
	} finally {
		try {
			// Also after a hold, which removed the file early: rm with force is idempotent, and this is the safety net for every path.
			await removeCredentials(home, { deps });
		} catch (error) {
			teardownErrors.push(teardownError(TEARDOWN_STEPS.credentials, `credentials removal: ${errorText(error)}`));
		}
		for (const dir of registered) {
			try {
				await deps.fs.rm(dir, { recursive: true, force: true });
			} catch (error) {
				teardownErrors.push(teardownError(TEARDOWN_STEPS.folders, `removing ${dir}: ${errorText(error)}`));
			}
		}
		unregister();
	}

	let kept = null;
	if (keep) {
		kept = { vault: session.vault, instance, home };
		deps.stdout(`kept for inspection: vault ${kept.vault}`);
		deps.stdout(`kept for inspection: instance ${kept.instance}`);
		deps.stdout(`kept for inspection: home ${kept.home}`);
	}
	if ("fnError" in outcome) throw withTeardownErrors(outcome.fnError, teardownErrors);
	if (outcome.hostError) throw withTeardownErrors(outcome.hostError, teardownErrors);
	return { result: outcome.result ?? null, abort: outcome.abort ?? null, kept, teardownErrors };

	async function build() {
		await deps.fs.mkdir(session.profile, { mode: 0o700 });
		await writeProfile(session, { tmpBase, session: LIVE_WALK_SESSION });
		if (keep) register(session.profile);

		let port;
		try {
			port = await pickKadoPort(deps);
			const prepared = await callHelper("prepare-vault", ["--golden", golden, "--dest", session.vault, "--port", String(port), "--seeds", JSON.stringify(walk.seed ?? []), ...vaultFlags(walk)], { deps });
			if (prepared.ok !== true || prepared.key_ref !== keyFile || prepared.port !== port) {
				throw new SetupAbort("prepare-vault", "the answer does not match this run's vault, key file or port");
			}
		} catch (error) {
			return setupOutcome(error, "prepare-vault");
		}

		let inside = null;
		try {
			await deps.withObsidian(
				session,
				async (obsidian) => {
					inside = await insideObsidian(port, obsidian);
				},
				{ session: LIVE_WALK_SESSION, bin: obsidianBin, keep: true, minAppVersion: null, deps: { emergency: deps.emergency } },
			);
		} catch (error) {
			// After the inside ran, only Obsidian's quit or profile removal can fail here.
			if (inside !== null) teardownErrors.push(teardownError(TEARDOWN_STEPS.obsidian, errorText(error)));
			else return setupOutcome(error, "obsidian");
		}
		return inside;
	}

	async function insideObsidian(port, obsidian) {
		const outcome = await runInside(port, obsidian);
		if (hold && outcome && "result" in outcome) await holdForOwner(outcome.result);
		return outcome;
	}

	/** The owner's hold: never while the container may run or the credentials file may exist. */
	async function holdForOwner(result) {
		if (teardownErrors.some((error) => error.step === TEARDOWN_STEPS.container)) return;
		try {
			await removeCredentials(home, { deps });
		} catch (error) {
			teardownErrors.push(teardownError(TEARDOWN_STEPS.credentials, `credentials removal: ${errorText(error)}`));
			return;
		}
		try {
			await hold({ vault: session.vault, result });
		} catch (error) {
			teardownErrors.push(teardownError(TEARDOWN_STEPS.hold, `hold: ${errorText(error)}`));
		}
	}

	async function runInside(port, obsidian) {
		let container = null;
		try {
			let stage = "probe";
			try {
				const probed = await callHelper("probe", ["--port", String(port), "--key-file", keyFile, "--owner-ports", OWNER_KADO_PORTS.join(","), ...readFlags(walk)], { deps });
				if (probed.ok !== true) throw new SetupAbort("probe", describeProbe(probed));

				stage = "install";
				const installed = await callHelper("install", [
					"--root", root, "--name", name, "--vault", session.vault, "--port", String(port),
					"--key-file", keyFile, ...(walk.setup_dir ? ["--setup", walk.setup_dir] : ["--review-block-from", reviewSetupFrom]), ...installLoginArgs(login),
				], { deps });
				// install checked .mcp.json itself (F8-AC4); here only: what gets mounted lies in this run's root.
				const mismatch = [["ok", true], ["port", port], ["name", name], ["instance_path", instance], ["home", home]]
					.filter(([key, expected]) => installed[key] !== expected)
					.map(([key]) => key);
				if (mismatch.length > 0) throw new SetupAbort("install", `the answer does not match this run (${mismatch.join(", ")})`);

				stage = "container";
				container = createContainer(deps, {
					runId, instancePath: instance, instanceName: name, homeDir: home, tomoVersion, tz,
					token: login.mode === "token" ? login.env[TOKEN_ENV] : null,
				});
				containerAttempted = true;
				await container.start();
			} catch (error) {
				return setupOutcome(error, stage);
			}

			const env = {
				runId,
				container,
				kado: { port, keyFile },
				paths: { root, vault: session.vault, instance, home },
				login: login.mode,
				obsidian: { appVersion: obsidian?.appVersion ?? "unknown" },
			};
			try {
				return { result: await fn(env) };
			} catch (error) {
				return { fnError: error };
			}
		} finally {
			if (containerAttempted) {
				try {
					await container.stop();
				} catch (error) {
					teardownErrors.push(teardownError(TEARDOWN_STEPS.container, `container stop: ${errorText(error)}`));
				}
			}
		}
	}
}
