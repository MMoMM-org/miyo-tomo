// wait.mjs — Obsidian gives the docs-shots harness no "ready" event to await
// (debug port up, workspace laid out, view rendered), so it polls a probe
// until it holds or a deadline passes.
// Ported from Hakobi's test/obsidian/wait.ts.

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * Calls `probe` until it returns a truthy value and resolves that value.
 * A probe that throws stops the wait at once (a fatal condition, such as
 * Obsidian exiting); probes that may fail transiently catch and return null.
 *
 * @template T
 * @param {() => Promise<T | null | undefined | false>} probe
 * @param {{ timeoutMs: number, intervalMs?: number, what: string }} options `what` is named in the timeout error.
 * @returns {Promise<T>}
 */
export async function waitFor(probe, options) {
	const { timeoutMs, intervalMs = 250, what } = options;
	const deadline = Date.now() + timeoutMs;
	for (;;) {
		const value = await probe();
		if (value) return value;
		if (Date.now() >= deadline) throw new Error(`Timed out after ${timeoutMs} ms waiting for ${what}`);
		await sleep(Math.min(intervalMs, Math.max(0, deadline - Date.now())));
	}
}
