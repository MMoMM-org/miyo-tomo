// version: 0.1.0
// hold.mjs — the wait of `walk.mjs run <walk> --hold` (spec 051): after the
// grading the run's own Obsidian stays open until the owner presses Enter or
// Ctrl-C. It exists so that Ctrl-C ends the hold like Enter, with the normal
// teardown and the final report, instead of reaching the emergency cleanup
// (docs-shots/lib/emergency.mjs), which answers SIGINT by killing Obsidian
// and dropping the report. In raw mode the terminal sends Ctrl-C as the byte
// 0x03 and raises no SIGINT; the mode is given back on every path.

const ENTER = new Set([0x0d, 0x0a]);
const CTRL_C = 0x03;

/**
 * Resolves `"enter"` or `"ctrl-c"` once the owner presses one of them on
 * `stdin` (a TTY read stream: `isTTY`, `isRaw`, `setRawMode`, `resume`,
 * `pause`, `on`, `off`); other keys are ignored. Rejects when `stdin` is not
 * a terminal (nothing is changed then) or the stream errors. The raw mode
 * `stdin` had before, the paused state and the listeners are restored.
 */
export function waitForOwner(stdin) {
	if (stdin?.isTTY !== true || typeof stdin.setRawMode !== "function") {
		return Promise.reject(new Error("--hold needs a terminal: stdin is not a terminal"));
	}
	const wasRaw = stdin.isRaw === true;
	return new Promise((resolve, reject) => {
		const restore = () => {
			stdin.off("data", onData);
			stdin.off("error", onError);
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
			for (const byte of chunk) {
				if (byte === CTRL_C) return finish(resolve, "ctrl-c");
				if (ENTER.has(byte)) return finish(resolve, "enter");
			}
			return undefined;
		};
		const onError = (error) => finish(reject, error);
		stdin.on("data", onData);
		stdin.on("error", onError);
		try {
			stdin.setRawMode(true);
			stdin.resume();
		} catch (error) {
			finish(reject, error);
		}
	});
}
