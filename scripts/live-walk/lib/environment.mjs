// version: 0.1.0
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
import { createContainer, RUN_LABEL } from "./container.mjs";
import { installLoginArgs, removeCredentials, TOKEN_ENV } from "./login.mjs";
import { callHelper } from "./python.mjs";
import { LIVE_WALK_SESSION } from "./session-options.mjs";

/** The owner's Kado ports and Hashi's port: a run's Kado never listens on them. */
export const FORBIDDEN_KADO_PORTS = Object.freeze([23026, 23027, 23030]);
/** The owner's Kado ports the probe checks refuse the run's key. */
const OWNER_KADO_PORTS = "23026,23027";
const LOWEST_PORT = 1024;
const HIGHEST_PORT = 65535;
const PORT_TRIES = 8;
const RUN_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9_.-]*$/;
const EXIT_PRECONDITION = 2;
const SYNC_DOCKER_TIMEOUT_MS = 20_000;
/** As in container.mjs: from the driver's env, the docker CLI needs only these. */
const DOCKER_ENV_NAMES = ["PATH", "HOME", "DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG", "DOCKER_CERT_PATH", "DOCKER_TLS_VERIFY"];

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

function dockerEnv(env) {
	return Object.fromEntries(DOCKER_ENV_NAMES.filter((name) => typeof env[name] === "string" && env[name] !== "").map((name) => [name, env[name]]));
}

/** Inside a signal handler: stop every container with this run's exact label, synchronously. Best effort. */
function stopByLabelSync(deps, runId) {
	const env = dockerEnv(deps.env);
	const listed = deps.runProcessSync({ command: "docker", args: ["ps", "-q", "--filter", `label=${RUN_LABEL}=${runId}`], env, timeoutMs: SYNC_DOCKER_TIMEOUT_MS });
	const ids = listed.code === 0 ? listed.stdout.split("\n").map((id) => id.trim()).filter(Boolean) : [];
	if (ids.length > 0) deps.runProcessSync({ command: "docker", args: ["stop", ...ids], env, timeoutMs: SYNC_DOCKER_TIMEOUT_MS });
}

function describeProbe(answer) {
	const parts = [];
	if (!answer.ready) parts.push("Kado did not answer on the run port");
	else if (!answer.write_ok) parts.push("the test write in the inbox failed");
	for (const [port, refused] of Object.entries(answer.owner_refused ?? {})) {
		if (!refused) parts.push(`owner port ${port} accepted the run key (${answer.owner_status?.[port] ?? "no status"})`);
	}
	if (parts.length === 0) parts.push(answer.error ? `error ${JSON.stringify(answer.error)}` : "not ok");
	return parts.join("; ");
}

function checkOptions(opts) {
	const { runId, golden, reviewSetupFrom, login, tomoVersion } = opts ?? {};
	if (typeof runId !== "string" || !RUN_ID_PATTERN.test(runId)) throw new Error(`environment: run id ${JSON.stringify(runId)} is not [A-Za-z0-9][A-Za-z0-9_.-]*`);
	for (const [name, value] of [["golden", golden], ["reviewSetupFrom", reviewSetupFrom]]) {
		if (typeof value !== "string" || !path.isAbsolute(value)) throw new TypeError(`environment: ${name} must be an absolute path`);
	}
	if (login?.mode !== "token" && login?.mode !== "fallback") throw new TypeError("environment: login must be the result of unlockLogin");
	if (typeof tomoVersion !== "string" || tomoVersion === "") throw new TypeError("environment: tomoVersion must be a non-empty string");
}

/**
 * Builds the run's world, calls `fn(env)` and tears it all down again.
 *
 * `opts`: `{runId, golden, reviewSetupFrom, login, tomoVersion, tz?, keep?}`.
 * `golden` is the golden folder (only read, by prepare-vault);
 * `reviewSetupFrom` the vault-config.yaml whose review setup install copies
 * (only read); `login` the result of login.mjs `unlockLogin`.
 *
 * `env` handed to fn: `{runId, container, kado: {port, keyFile}, paths:
 * {root, vault, instance, home}, login: 'token'|'fallback', obsidian:
 * {appVersion}}`. The token never appears in it.
 *
 * Resolves `{result, abort, kept, teardownErrors}`: `result` is fn's value;
 * `abort` is null or `{kind: 'harness', stage, reason}` for a failed setup
 * step (fn is then not called); `kept` is `{vault, instance, home}` with
 * `keep`, else null; `teardownErrors` lists teardown steps that failed (the
 * rest still ran). Rejects, after the teardown, with fn's own error or with
 * a setup error that carries `exitCode` 2 (a host problem). A bad `opts` is
 * a caller bug and throws before anything is made.
 */
export async function withRunEnvironment(walk, opts, fn, { deps }) {
	checkOptions(opts);
	const { runId, golden, reviewSetupFrom, login, tomoVersion, keep = false } = opts;
	const tz = opts.tz ?? Intl.DateTimeFormat().resolvedOptions().timeZone;
	const tmpBase = realTmpBase();
	const root = path.join(tmpBase, `${LIVE_WALK_SESSION.rootPrefix}${runId}`);
	const session = planSession(root, LIVE_WALK_SESSION);
	const name = `live-walk-${runId}`;
	const home = path.join(root, "home");
	const instance = path.join(root, "instance-root", name);
	const keyFile = path.join(root, "key");
	const credentials = path.join(home, ".claude", ".credentials.json");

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
	// The guard checks each folder when it is registered; teardown and the emergency handler remove only these.
	const registered = [];
	const register = (dir) => {
		assertRemovable(dir, session, tmpBase, LIVE_WALK_SESSION);
		registered.push(dir);
	};
	const unregister = deps.emergency.register({
		kill: () => {
			if (containerAttempted) stopByLabelSync(deps, runId);
			deps.removeFileSync(credentials);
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
			await removeCredentials(home, { deps });
		} catch (error) {
			teardownErrors.push(`credentials removal: ${error.message}`);
		}
		for (const dir of registered) {
			try {
				await deps.fs.rm(dir, { recursive: true, force: true });
			} catch (error) {
				teardownErrors.push(`removing ${dir}: ${error.message}`);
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
	if (outcome.fnError) throw outcome.fnError;
	if (outcome.hostError) throw outcome.hostError;
	return { result: outcome.result ?? null, abort: outcome.abort ?? null, kept, teardownErrors };

	async function build() {
		await deps.fs.mkdir(session.profile, { mode: 0o700 });
		await writeProfile(session, { tmpBase, session: LIVE_WALK_SESSION });
		if (keep) register(session.profile);

		let port;
		try {
			port = await pickKadoPort(deps);
			const prepared = await callHelper("prepare-vault", ["--golden", golden, "--dest", session.vault, "--port", String(port), "--seeds", JSON.stringify(walk.seed ?? [])], { deps });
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
				{ session: LIVE_WALK_SESSION, keep: true, minAppVersion: null, deps: { emergency: deps.emergency } },
			);
		} catch (error) {
			// After the inside ran, only Obsidian's quit or profile removal can fail here.
			if (inside !== null) teardownErrors.push(`Obsidian quit: ${error.message}`);
			else return setupOutcome(error, "obsidian");
		}
		return inside;
	}

	async function insideObsidian(port, obsidian) {
		let container = null;
		try {
			let stage = "probe";
			try {
				const probed = await callHelper("probe", ["--port", String(port), "--key-file", keyFile, "--owner-ports", OWNER_KADO_PORTS], { deps });
				if (probed.ok !== true) throw new SetupAbort("probe", describeProbe(probed));

				stage = "install";
				const installed = await callHelper("install", [
					"--root", root, "--name", name, "--vault", session.vault, "--port", String(port),
					"--key-file", keyFile, "--review-block-from", reviewSetupFrom, ...installLoginArgs(login),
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
					teardownErrors.push(`container stop: ${error.message}`);
				}
			}
		}
	}
}
