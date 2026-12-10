// cdp.mjs — the docs-shots harness talks to a running Obsidian through the
// Chrome DevTools Protocol. This is the whole client: target discovery over
// `/json/list` and request/response calls over Node's built-in WebSocket
// (Node 22+), so the harness needs no dependency.
// Ported from Hakobi's test/obsidian/cdp.ts.

/**
 * @typedef {object} CdpTransport
 * @property {(text: string) => void} send
 * @property {(callback: (text: string) => void) => void} onMessage
 * @property {(callback: (reason: string) => void) => void} onClose
 * @property {() => void} close
 */

/**
 * @typedef {object} CdpTarget
 * @property {string} id
 * @property {string} type
 * @property {string} title
 * @property {string} url
 * @property {string} [webSocketDebuggerUrl]
 */

const errorText = (error) => (error instanceof Error ? error.message : String(error));

export class CdpClient {
	#nextId = 1;
	#pending = new Map();
	#closedReason = null;
	#transport;

	/** @param {CdpTransport} transport */
	constructor(transport) {
		this.#transport = transport;
		transport.onMessage((text) => this.#receive(text));
		transport.onClose((reason) => this.#fail(`CDP socket closed: ${reason}`));
	}

	/** One protocol call; resolves with the reply's `result`, rejects on an error reply, a timeout or a closed socket. */
	send(method, params, timeoutMs = 30_000) {
		if (this.#closedReason !== null) return Promise.reject(new Error(`${method}: ${this.#closedReason}`));
		const id = this.#nextId++;
		return new Promise((resolve, reject) => {
			const timer = setTimeout(() => {
				this.#pending.delete(id);
				reject(new Error(`${method} timed out after ${timeoutMs} ms`));
			}, timeoutMs);
			this.#pending.set(id, { method, resolve, reject, timer });
			try {
				this.#transport.send(JSON.stringify(params === undefined ? { id, method } : { id, method, params }));
			} catch (error) {
				clearTimeout(timer);
				this.#pending.delete(id);
				reject(new Error(`${method}: send failed: ${errorText(error)}`));
			}
		});
	}

	/** `Runtime.evaluate` in the page: awaits a returned promise, returns the value as JSON; rejects on an exception. */
	async evaluate(expression, timeoutMs) {
		const reply = await this.send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true }, timeoutMs);
		if (reply.exceptionDetails) {
			const details = reply.exceptionDetails;
			throw new Error(`Evaluation failed: ${details.exception?.description ?? details.text ?? "unknown exception"}`);
		}
		return reply.result.value;
	}

	close() {
		this.#fail("CDP client closed");
		this.#transport.close();
	}

	#receive(text) {
		let message;
		try {
			message = JSON.parse(text);
		} catch {
			return;
		}
		if (message.id === undefined) return; // an event; none subscribed
		const call = this.#pending.get(message.id);
		if (!call) return;
		this.#pending.delete(message.id);
		clearTimeout(call.timer);
		if (message.error) call.reject(new Error(`${call.method} failed: ${message.error.message ?? JSON.stringify(message.error)}`));
		else call.resolve(message.result);
	}

	#fail(reason) {
		this.#closedReason ??= reason;
		for (const call of this.#pending.values()) {
			clearTimeout(call.timer);
			call.reject(new Error(`${call.method}: ${reason}`));
		}
		this.#pending.clear();
	}
}

/**
 * The targets of a running Electron (`GET http://127.0.0.1:port/json/list`).
 * @returns {Promise<CdpTarget[]>}
 */
export async function listTargets(port, timeoutMs = 2_000) {
	let response;
	try {
		response = await fetch(`http://127.0.0.1:${port}/json/list`, { signal: AbortSignal.timeout(timeoutMs) });
	} catch (error) {
		if (error?.name === "TimeoutError") throw new Error(`/json/list timed out after ${timeoutMs} ms`);
		throw error;
	}
	if (response.status !== 200) throw new Error(`/json/list answered HTTP ${response.status}`);
	return response.json();
}

/**
 * The vault window: a page with a debugger URL, not the vault chooser (starter.html) or devtools.
 * @param {CdpTarget[]} targets
 * @returns {CdpTarget | null}
 */
export function pickWorkspaceTarget(targets) {
	return (
		targets.find((t) => t.type === "page" && t.webSocketDebuggerUrl !== undefined && t.url.startsWith("app://") && !t.url.includes("starter")) ??
		null
	);
}

/**
 * True when Obsidian shows its vault chooser: the profile's vault registry was not used.
 * @param {CdpTarget[]} targets
 */
export function showsVaultChooser(targets) {
	return targets.some((t) => t.type === "page" && t.url.includes("starter"));
}

/**
 * A {@link CdpTransport} over Node's global WebSocket (Node 22+).
 * @returns {Promise<CdpTransport>}
 */
export function connectWebSocket(url, timeoutMs = 10_000) {
	const Socket = globalThis.WebSocket;
	if (!Socket) return Promise.reject(new Error("No global WebSocket: docs-shots needs Node 22 or newer"));
	return new Promise((resolve, reject) => {
		const socket = new Socket(url);
		const timer = setTimeout(() => {
			socket.close();
			reject(new Error(`Connecting to ${url} timed out after ${timeoutMs} ms`));
		}, timeoutMs);
		const closeListeners = [];
		socket.addEventListener("close", (event) => {
			for (const listener of closeListeners) listener(`code ${event.code}${event.reason ? ` (${event.reason})` : ""}`);
		});
		socket.addEventListener("error", () => {
			clearTimeout(timer);
			reject(new Error(`WebSocket error on ${url}`));
		});
		socket.addEventListener("open", () => {
			clearTimeout(timer);
			resolve({
				send: (text) => socket.send(text),
				onMessage: (callback) =>
					socket.addEventListener("message", (event) => {
						if (typeof event.data === "string") callback(event.data);
					}),
				onClose: (callback) => closeListeners.push(callback),
				close: () => socket.close(),
			});
		});
	});
}
