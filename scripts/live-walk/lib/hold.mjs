// version: 0.1.2
// hold.mjs — the wait of `walk.mjs run <walk> --hold` (spec 051): after the
// grading the run's own Obsidian stays open until the owner presses Enter or
// Ctrl-C. It exists so that Ctrl-C ends the hold like Enter, with the normal
// teardown and the final report, instead of reaching the emergency cleanup
// (docs-shots/lib/emergency.mjs), which answers SIGINT by killing Obsidian
// and dropping the report. In raw mode the terminal sends Ctrl-C as the byte
// 0x03 and raises no SIGINT; the mode is given back on every path.
// Type-ahead (keys pressed during the turns) waits in the terminal's kernel
// buffer while stdin is paused and only arrives after resume(), so no
// synchronous drain can see it and Node has no tcflush: every byte of a short
// settle window after resume() is discarded instead.

const ENTER = new Set([0x0d, 0x0a]);
const CTRL_C = 0x03;
const SETTLE_MS = 250;
const realSchedule = (fn, ms) => {
	const timer = setTimeout(fn, ms);
	return () => clearTimeout(timer);
};

/**
 * Resolves `"enter"` or `"ctrl-c"` once the owner presses one of them on
 * `stdin` (a TTY read stream: `isTTY`, `isRaw`, `setRawMode`, `resume`,
 * `pause`, `on`, `off`); other keys are ignored. A stdin that ends or closes
 * can never deliver Enter: it resolves `"stdin closed"` at once (also inside
 * the settle window), so the normal teardown and the report still run. Rejects when `stdin` is not
 * a terminal (nothing is changed then) or the stream errors. The raw mode
 * `stdin` had before, the paused state and the listeners are restored. Bytes
 * that arrive within `settleMs` of the start are type-ahead and ignored;
 * `schedule(fn, ms)` (returns a cancel function) is the timer seam for tests.
 */
export function waitForOwner(stdin, { settleMs = SETTLE_MS, schedule = realSchedule } = {}) {
	if (stdin?.isTTY !== true || typeof stdin.setRawMode !== "function") {
		return Promise.reject(new Error("--hold needs a terminal: stdin is not a terminal"));
	}
	const wasRaw = stdin.isRaw === true;
	return new Promise((resolve, reject) => {
		let listening = false;
		let cancelSettle = () => {};
		const restore = () => {
			cancelSettle();
			stdin.off("data", onData);
			stdin.off("error", onError);
			stdin.off("end", onClosed);
			stdin.off("close", onClosed);
			try {
				stdin.setRawMode(wasRaw);
			} finally {
				stdin.pause();
			}
		};
		const finish = (settle, value) => {
			try {
				restore();
			} catch (error) {
				reject(error);
				return;
			}
			settle(value);
		};
		const onData = (chunk) => {
			if (!listening) return undefined;
			for (const byte of chunk) {
				if (byte === CTRL_C) return finish(resolve, "ctrl-c");
				if (ENTER.has(byte)) return finish(resolve, "enter");
			}
			return undefined;
		};
		const onError = (error) => finish(reject, error);
		const onClosed = () => finish(resolve, "stdin closed");
		stdin.on("data", onData);
		stdin.on("error", onError);
		stdin.on("end", onClosed);
		stdin.on("close", onClosed);
		cancelSettle = schedule(() => {
			listening = true;
		}, settleMs);
		try {
			stdin.setRawMode(true);
			stdin.resume();
		} catch (error) {
			finish(reject, error);
		}
	});
}
