// emergency.mjs — Ctrl-C / SIGTERM / exit cleanup of a docs-shots run: kill
// Obsidian, synchronously remove the session's temp dirs, then re-raise the
// signal. It exists so that an interrupted or crashed run leaves no separate
// Obsidian and no temp profile behind. Handlers are installed only while
// something is registered. Ported from Hakobi's test/obsidian/emergency.ts.

const SIGNALS = ["SIGINT", "SIGTERM"];

/**
 * `proc` is the part of `process` used here (`pid`, `on`, `off`, `kill`),
 * injectable for unit tests. An entry is `{ kill, dirs }`: `kill()` stops
 * Obsidian synchronously, `dirs` are the directories the session owns.
 * Returns `{ register(entry) -> unregister, listenerCount() }`.
 */
export function createEmergencyCleanup(proc, removeDirSync) {
	const entries = new Set();
	let installed = false;

	const cleanAll = () => {
		for (const entry of entries) {
			try {
				entry.kill();
			} catch {
				// already gone
			}
			for (const dir of entry.dirs) {
				try {
					removeDirSync(dir);
				} catch {
					// best effort while the process is going down
				}
			}
		}
		entries.clear();
	};

	// Also runs after an uncaught error, which ends the process through "exit".
	const onExit = () => {
		cleanAll();
		uninstall();
	};
	const onSignal = (signal) => {
		cleanAll();
		uninstall();
		// With the handlers gone the signal takes its default action again.
		proc.kill(proc.pid, String(signal));
	};

	function install() {
		if (installed) return;
		installed = true;
		proc.on("exit", onExit);
		for (const signal of SIGNALS) proc.on(signal, onSignal);
	}

	function uninstall() {
		if (!installed) return;
		installed = false;
		proc.off("exit", onExit);
		for (const signal of SIGNALS) proc.off(signal, onSignal);
	}

	return {
		register(entry) {
			entries.add(entry);
			install();
			return () => {
				entries.delete(entry);
				if (entries.size === 0) uninstall();
			};
		},
		listenerCount: () => (installed ? 1 + SIGNALS.length : 0),
	};
}
