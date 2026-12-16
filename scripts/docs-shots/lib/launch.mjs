// launch.mjs — starts the separate Obsidian of a docs-shots run, always
// stops it again and then removes the session's temp dirs (the whole root,
// or only the profile with `keep`). It exists so that the owner's own
// Obsidian is never involved: the binary is spawned directly with the
// session's temp profile (`--user-data-dir`), whose registry lists only the
// demo vault, and a running Obsidian is unaffected (the single-instance lock
// is per profile). Never `open -a` or obsidian:// URLs: those reach the
// owner's Obsidian.
// Everything it reaches (spawn, port, CDP, remover, emergency cleanup) is
// injectable, so the unit tests never start an Obsidian and delete nothing.
// Ported from Hakobi's test/obsidian/launch.ts.

import { spawn } from "node:child_process";
import { rmSync } from "node:fs";
import { rm } from "node:fs/promises";
import { createServer } from "node:net";
import path from "node:path";

import { CdpClient, connectWebSocket, listTargets, pickWorkspaceTarget, showsVaultChooser } from "./cdp.mjs";
import { createEmergencyCleanup } from "./emergency.mjs";
import { DEFAULT_OBSIDIAN_BIN, versionProblem } from "./host.mjs";
import { removableDirs } from "./session.mjs";
import { waitFor } from "./wait.mjs";

/** Generous: a cold Electron start on a busy Mac can take a while. `quit` is SIGTERM → SIGKILL, `kill` the wait after SIGKILL. */
export const TIMEOUTS = { window: 45_000, layout: 45_000, plugins: 30_000, quit: 10_000, kill: 5_000 };

const LAYOUT_READY = `typeof app !== "undefined" && app.workspace?.layoutReady === true`;
const PLUGINS_ON = `(${LAYOUT_READY}) && app.plugins.isEnabled() === true`;

/** The whole command line after the binary: own profile, own debug port. Pure. */
export function obsidianArgs(session, port) {
	return [`--user-data-dir=${session.profile}`, `--remote-debugging-port=${port}`];
}

const defaultDeps = () => ({
	spawn,
	freePort,
	listTargets,
	connect: async (url) => new CdpClient(await connectWebSocket(url)),
	removeDir: (dir) => rm(dir, { recursive: true, force: true }),
	emergency: createEmergencyCleanup(process, (dir) => rmSync(dir, { recursive: true, force: true })),
});

/**
 * Starts Obsidian on `session` (profile already written), waits for the demo
 * vault's window, checks vault path and version, turns community plugins on,
 * runs `fn({ session, cdp, port, appVersion, exited })`, then stops Obsidian
 * and removes the session's dirs (the whole root; with `keep` only the
 * profile, so the vault stays) — also when a check or `fn` throws: that error
 * is passed on, a failing cleanup is then only warned about. After a normal
 * end a failing removal rejects. Ctrl-C meanwhile kills Obsidian and removes
 * the same dirs.
 *
 * @param {{ bin?: string, minAppVersion?: string | null, keep?: boolean, timeouts?: Partial<typeof TIMEOUTS>, deps?: object, session?: object }} [options]
 *   `minAppVersion`: the minimum the selected pictures need; null means none.
 *   `session`: the session options of session.mjs (default: docs-shots), used by the removal guard.
 */
export async function withObsidian(session, fn, options = {}) {
	const { bin = DEFAULT_OBSIDIAN_BIN, minAppVersion = null, keep = false } = options;
	const timeouts = { ...TIMEOUTS, ...options.timeouts };
	const deps = { ...defaultDeps(), ...options.deps };
	const dirs = removableDirs(session, keep, undefined, options.session);

	let child = null;
	let cdp = null;
	const unregister = deps.emergency.register({
		kill: () => {
			if (child && !hasExited(child)) child.kill("SIGKILL");
		},
		dirs,
	});
	const close = async () => {
		try {
			cdp?.close();
			if (child) await stopProcess(child, { quitMs: timeouts.quit, killMs: timeouts.kill });
		} finally {
			// Still registered while the dirs go, so Ctrl-C meanwhile removes them too.
			try {
				for (const dir of dirs) await deps.removeDir(dir);
			} finally {
				unregister();
			}
		}
	};

	let result;
	try {
		const port = await deps.freePort();
		const started = deps.spawn(bin, obsidianArgs(session, port), { stdio: "ignore" });
		child = started;
		const exited = new Promise((resolve) => started.once("exit", () => resolve()));
		const spawnError = new Promise((_, reject) => started.once("error", (e) => reject(new Error(`Cannot start ${bin}: ${e.message}`))));
		spawnError.catch(() => undefined); // only the race below reports it

		const target = await Promise.race([findWindow(port, started, deps.listTargets, timeouts.window), spawnError]);
		cdp = await deps.connect(target.webSocketDebuggerUrl);
		const client = cdp;
		await waitFor(() => tryEvaluate(client, LAYOUT_READY), { timeoutMs: timeouts.layout, what: "workspace layout ready" });

		const opened = await client.evaluate("app.vault.adapter.basePath");
		if (path.resolve(String(opened)) !== session.vault) throw new Error(`Obsidian opened ${opened}, not the demo vault ${session.vault}`);

		const userAgent = await client.evaluate("navigator.userAgent");
		const appVersion = /obsidian\/([\d.]+)/i.exec(String(userAgent))?.[1] ?? "unknown";
		const versionIssue = versionProblem({ appVersion, minAppVersion });
		if (versionIssue !== null) throw new Error(`${versionIssue} (binary: ${bin})`);

		await enableCommunityPlugins(client, timeouts);
		result = await fn({ session, cdp: client, port, appVersion, exited });
	} catch (error) {
		await close().catch((cleanupError) => console.warn("[docs-shots] cleaning up after Obsidian failed:", cleanupError));
		throw error;
	}
	await close();
	return result;
}

/** Set on the page that is about to reload; the page that comes back does not have it. */
const STALE_PAGE = "__docsShotsStalePage";
const RELOADED_LAYOUT_READY = `window.${STALE_PAGE} !== true && (${LAYOUT_READY})`;

/**
 * Turns community plugins on for the demo vault. A fresh profile starts in
 * restricted mode (and may show the trust prompt): set Obsidian's per-vault
 * flag and reload, so the vault starts like a trusted one. If the flag name
 * differs in this version, fall back to the plugin API on the reloaded page.
 * `isEnabled()` reads the flag, so it answers true on the old page already:
 * the reload is over only when the page without the stale mark is laid out.
 * Returning earlier hands the caller a page that reloads under it.
 */
async function enableCommunityPlugins(cdp, timeouts) {
	const pluginsOn = () => tryEvaluate(cdp, PLUGINS_ON);
	if (await pluginsOn()) return;
	await cdp.evaluate(`window.${STALE_PAGE} = true; localStorage.setItem("enable-plugin-" + app.appId, "true"); setTimeout(() => location.reload(), 50); true`);
	await waitFor(() => tryEvaluate(cdp, RELOADED_LAYOUT_READY), { timeoutMs: timeouts.layout, what: "the workspace to come back after the reload" });
	if (await pluginsOn()) return;
	await cdp.evaluate(`app.plugins.setEnable(true)`);
	await waitFor(pluginsOn, { timeoutMs: timeouts.plugins, what: "community plugins to turn on" });
}

/** `evaluate` that answers null while the page reloads or has no `app` yet. */
export async function tryEvaluate(cdp, expression) {
	try {
		return await cdp.evaluate(expression, 5_000);
	} catch {
		return null;
	}
}

async function findWindow(port, child, list, timeoutMs) {
	let lastTargets = [];
	return waitFor(
		async () => {
			if (hasExited(child)) throw new Error(`Obsidian exited during start (code ${child.exitCode}, signal ${child.signalCode})`);
			lastTargets = await list(port).catch(() => []);
			return pickWorkspaceTarget(lastTargets);
		},
		{ timeoutMs, what: "the vault window's CDP target" },
	).catch((error) => {
		const chooser = showsVaultChooser(lastTargets) ? " Obsidian shows its vault chooser: the temp profile's vault registry was not used." : "";
		throw new Error(`${error instanceof Error ? error.message : String(error)}.${chooser}\nTargets: ${JSON.stringify(lastTargets)}`);
	});
}

/** A port nothing listens on (asked from the OS, then released). */
export function freePort() {
	return new Promise((resolve, reject) => {
		const server = createServer();
		server.once("error", reject);
		server.listen(0, "127.0.0.1", () => {
			const address = server.address();
			const port = typeof address === "object" && address !== null ? address.port : 0;
			server.close(() => (port > 0 ? resolve(port) : reject(new Error("No free port"))));
		});
	});
}

/** Also true for a binary that never started: Node then sets a negative `exitCode`. */
function hasExited(child) {
	return child.exitCode !== null || child.signalCode !== null;
}

function waitForExit(child, timeoutMs) {
	if (hasExited(child)) return Promise.resolve(true);
	return new Promise((resolve) => {
		const onExit = () => {
			clearTimeout(timer);
			resolve(true);
		};
		const timer = setTimeout(() => {
			child.off("exit", onExit);
			resolve(false);
		}, timeoutMs);
		child.once("exit", onExit);
	});
}

/** SIGTERM, and SIGKILL when the process has not exited `quitMs` later; then waits at most `killMs` more. */
export async function stopProcess(child, { quitMs = TIMEOUTS.quit, killMs = TIMEOUTS.kill } = {}) {
	if (hasExited(child)) return;
	child.kill("SIGTERM");
	if (await waitForExit(child, quitMs)) return;
	child.kill("SIGKILL");
	await waitForExit(child, killMs);
}
