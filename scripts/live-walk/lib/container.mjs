// version: 0.3.0
// container.mjs — the live walk's one door to Docker (spec 049, ADR-2). It
// keeps its own `docker run` argument list instead of calling begin-tomo.sh,
// so a walk never triggers the launcher's prompt, notify bridge or image
// rebuild; a parity test holds the list in step with the template. It only
// inspects the existing image, runs one detached container per run under the
// exact label `tomo.live-walk=<runid>`, plays one `claude -p` turn per call
// with the token passed by name, and kills the run container on a turn timeout.
// stopByLabelSync is the same label stop, synchronous, for a signal handler.

import { TOOL_NAME } from "./definition.mjs";

/** The image begin-tomo.sh builds; the walk uses it as it is. */
export const IMAGE_NAME = "miyo-tomo:latest";
/** The label every walk container carries; `stop` filters on `<label>=<runid>` only. */
export const RUN_LABEL = "tomo.live-walk";
/** Labels the launcher stamps on a current image; an image without them is stale. */
export const REQUIRED_IMAGE_LABELS = Object.freeze(["tomo.voice_enabled", "tomo.has_socat"]);

const TOKEN_ENV = "CLAUDE_CODE_OAUTH_TOKEN";
const CONTAINER_HOME = "/home/coder";
const EXIT_PRECONDITION = 2;
const DOCKER_CALL_TIMEOUT_MS = 60_000;
const KILL_TIMEOUT_MS = 30_000;
/** Per call inside a signal handler: bounded so a hung daemon cannot hold the exit long. */
const SYNC_CALL_TIMEOUT_MS = 20_000;
const RUN_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9_.-]*$/;
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
/** From the driver's env, the docker CLI needs only these to find its daemon. */
export const DOCKER_ENV_NAMES = Object.freeze(["PATH", "HOME", "DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG", "DOCKER_CERT_PATH", "DOCKER_TLS_VERIFY"]);

/** The image is missing or stale: the walk exits 2 before anything is created. */
export class ImageCheckError extends Error {
	constructor(message) {
		super(message);
		this.name = "ImageCheckError";
		this.exitCode = EXIT_PRECONDITION;
	}
}

/** A docker call the run cannot go on without failed: an abort of the harness kind. */
export class ContainerError extends Error {
	constructor(message, stderr = "") {
		super(message);
		this.name = "ContainerError";
		this.stderr = stderr;
	}
}

function assertRunId(runId) {
	if (typeof runId !== "string" || !RUN_ID_PATTERN.test(runId)) {
		throw new Error(`container: run id ${JSON.stringify(runId)} is not [A-Za-z0-9_.-]+`);
	}
}

const containerName = (runId) => `tomo-live-walk-${runId}`;

/**
 * The walk's `docker run` arguments (without `docker`): detached, removed on
 * exit, the launcher's required parts (ADR-2), the run label, `sleep infinity`.
 */
export function runArgs({ runId, instancePath, instanceName, homeDir, tomoVersion, tz }) {
	assertRunId(runId);
	return [
		"run", "-d", "--rm",
		"--name", containerName(runId),
		"--label", `${RUN_LABEL}=${runId}`,
		"--add-host", "host.docker.internal:host-gateway",
		"-w", instancePath,
		"-e", `TZ=${tz}`,
		"-e", "CLAUDE_CODE_DISABLE_TERMINAL_TITLE=1",
		"-e", `TOMO_INSTANCE_DIR=${instancePath}`,
		"-e", `TOMO_INSTANCE_NAME=${instanceName}`,
		"-e", `TOMO_VERSION=${tomoVersion}`,
		"-v", `${instancePath}:${instancePath}`,
		"-v", `${homeDir}:${CONTAINER_HOME}`,
		IMAGE_NAME,
		"sleep", "infinity",
	];
}

/** stream-json stdout → its JSON objects, one per line; a trailing partial line and non-objects are skipped. */
export function parseStreamJson(stdout) {
	const events = [];
	for (const line of stdout.split("\n")) {
		const text = line.trim();
		if (text === "") continue;
		try {
			const value = JSON.parse(text);
			if (value !== null && typeof value === "object" && !Array.isArray(value)) events.push(value);
		} catch {
			// A partial line: the process was killed mid-write.
		}
	}
	return events;
}

/** The part of `env` the docker CLI needs (DOCKER_ENV_NAMES, set and non-empty); nothing else. */
export function dockerEnv(env) {
	const picked = {};
	for (const name of DOCKER_ENV_NAMES) {
		if (typeof env[name] === "string" && env[name] !== "") picked[name] = env[name];
	}
	return picked;
}

const labelFilter = (runId) => ["--filter", `label=${RUN_LABEL}=${runId}`];

/**
 * Stops every container with this run's exact label, synchronously through
 * `deps.runProcessSync`, for the emergency cleanup in a signal handler.
 * Best effort: a failed or timed-out listing stops nothing. Throws only on
 * a bad run id or when runProcessSync itself throws.
 */
export function stopByLabelSync(deps, runId) {
	assertRunId(runId);
	const env = dockerEnv(deps.env);
	const listed = deps.runProcessSync({ command: "docker", args: ["ps", "-q", ...labelFilter(runId)], env, timeoutMs: SYNC_CALL_TIMEOUT_MS });
	if (listed.code !== 0) return;
	const ids = listed.stdout.split("\n").map((id) => id.trim()).filter(Boolean);
	if (ids.length > 0) deps.runProcessSync({ command: "docker", args: ["stop", ...ids], env, timeoutMs: SYNC_CALL_TIMEOUT_MS });
}

/**
 * One run's container. `config`: `{runId, instancePath, instanceName,
 * homeDir, tomoVersion, tz, token}`; `token` is null in fallback login mode.
 * Every docker call goes through `deps.runProcess`.
 */
export function createContainer(deps, config) {
	assertRunId(config.runId);
	const name = containerName(config.runId);
	const baseEnv = dockerEnv(deps.env);
	const docker = (args, { env = baseEnv, timeoutMs = DOCKER_CALL_TIMEOUT_MS } = {}) =>
		deps.runProcess({ command: "docker", args, env, timeoutMs });

	/** Exits 2 (ImageCheckError) when the image or one of its labels is missing. Never builds. */
	async function checkImage() {
		const result = await docker(["image", "inspect", "--format", "{{json .Config.Labels}}", IMAGE_NAME]);
		if (result.spawnError) throw new ImageCheckError(`docker could not start (${result.spawnError}); image ${IMAGE_NAME} not checked`);
		if (result.code !== 0) throw new ImageCheckError(`docker image inspect ${IMAGE_NAME} failed (exit ${result.code}): the image is missing or Docker is not running; start Docker, then start Tomo once with begin-tomo.sh to build the image`);
		let labels;
		try {
			labels = JSON.parse(result.stdout);
		} catch {
			throw new ImageCheckError(`image ${IMAGE_NAME}: docker image inspect answered no label map`);
		}
		const missing = REQUIRED_IMAGE_LABELS.filter((label) => typeof labels?.[label] !== "string" || labels[label] === "");
		if (missing.length > 0) {
			throw new ImageCheckError(`image ${IMAGE_NAME} lacks the label(s) ${missing.join(", ")}; start Tomo once with begin-tomo.sh to rebuild it`);
		}
	}

	/** Starts the detached container; resolves its id. */
	async function start() {
		const result = await docker(runArgs(config));
		if (result.code !== 0) {
			const how = result.spawnError ?? (result.timedOut ? "timed out" : `exit ${result.code}`);
			throw new ContainerError(`docker run failed (${how})`, result.stderr);
		}
		return result.stdout.trim();
	}

	/**
	 * One `claude -p` turn. Resolves `{events, timedOut, stdout, code,
	 * spawnError, stderr, killError}` and never throws on a docker failure.
	 * `stdout` is the raw stream, which the caller stores as `turn-<n>.jsonl`.
	 * `code` and `spawnError` come from the `docker exec`, so a caller can name
	 * the cause when no result event came. `stderr` is raw and may hold
	 * secrets: callers must not log or report it unredacted; no message here
	 * includes it. A turn that ran past `timeoutS` has the run container
	 * killed; `killError` is a ContainerError when that kill failed, else null.
	 * Rejects with ContainerError before spawning when `text` starts with "-".
	 * `disallowedTools` (spec 051), when non-empty, ends argv with
	 * `--disallowedTools <names>`: the option takes a list, so nothing may
	 * follow it; a name that is not a plain tool name is refused before spawning.
	 */
	async function turn(text, { sessionId, resume, timeoutS, disallowedTools = [] } = {}) {
		if (typeof sessionId !== "string" || !UUID_PATTERN.test(sessionId)) throw new Error(`container: session id ${JSON.stringify(sessionId)} is not a uuid`);
		if (!Number.isFinite(timeoutS) || timeoutS <= 0) throw new Error("container: turn needs a positive timeoutS");
		// After `-p`, claude would read such a text as a flag.
		if (typeof text !== "string" || text.startsWith("-")) throw new ContainerError("container: turn text starts with '-' or is not a string");
		if (!Array.isArray(disallowedTools) || !disallowedTools.every((tool) => typeof tool === "string" && TOOL_NAME.test(tool))) {
			throw new ContainerError("container: a disallowed tool is not a plain tool name");
		}
		const hasToken = typeof config.token === "string" && config.token !== "";
		const args = [
			"exec",
			...(hasToken ? ["-e", TOKEN_ENV] : []),
			"-w", config.instancePath,
			name,
			"claude", "-p", text,
			resume ? "--resume" : "--session-id", sessionId,
			"--output-format", "stream-json", "--verbose", "--dangerously-skip-permissions",
			...(disallowedTools.length > 0 ? ["--disallowedTools", ...disallowedTools] : []),
		];
		const env = hasToken ? { ...baseEnv, [TOKEN_ENV]: config.token } : baseEnv;
		const result = await docker(args, { env, timeoutMs: timeoutS * 1000 });
		let killError = null;
		if (result.timedOut) {
			// Ending `docker exec` leaves claude running, and the image has no procps (no pkill), so the whole run container is killed.
			const kill = await docker(["kill", name], { timeoutMs: KILL_TIMEOUT_MS });
			if (kill.code !== 0) {
				const how = kill.spawnError ?? (kill.timedOut ? "timed out" : `exit ${kill.code}`);
				killError = new ContainerError(`docker kill ${name} failed (${how}) after the turn timed out`, kill.stderr);
			}
		}
		return {
			events: parseStreamJson(result.stdout),
			timedOut: result.timedOut,
			stdout: result.stdout,
			code: result.code,
			spawnError: result.spawnError,
			stderr: result.stderr,
			killError,
		};
	}

	/** Stops every container carrying this run's exact label, and no other. */
	async function stop() {
		const listed = await docker(["ps", "-q", ...labelFilter(config.runId)]);
		if (listed.code !== 0) throw new ContainerError(`docker ps failed (${listed.spawnError ?? listed.code})`, listed.stderr);
		const ids = listed.stdout.split("\n").map((id) => id.trim()).filter(Boolean);
		if (ids.length === 0) return;
		const stopped = await docker(["stop", ...ids]);
		if (stopped.code !== 0) throw new ContainerError(`docker stop failed (${stopped.spawnError ?? stopped.code})`, stopped.stderr);
	}

	return { name, checkImage, start, turn, stop };
}
