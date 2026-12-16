// version: 0.1.0
// fakes.mjs — the stand-ins the live-walk tests share, so no test starts a
// real docker, op, Python, claude or Obsidian. Not a test file itself (the
// runner picks up `*.test.mjs` only). Add new fakes as new exports; never
// change the shape of an existing one another test relies on.

/**
 * A fake for `deps.runProcess`: answers each call with the next entry of
 * `answers` (`{code, signal?, stdout?, stderr?, timedOut?, spawnError?}`)
 * and records every call (`{command, args, env, timeoutMs}`) in `calls`.
 * A call past the last answer throws, so an unexpected process is loud.
 */
export function fakeProcess(answers) {
	const queue = [...answers];
	const calls = [];
	async function run({ command, args, env, timeoutMs }) {
		calls.push({ command, args, env, timeoutMs });
		if (queue.length === 0) throw new Error(`fakeProcess: no answer left for ${command} ${(args ?? []).join(" ")}`);
		const answer = queue.shift();
		return { code: null, signal: null, stdout: "", stderr: "", timedOut: false, spawnError: null, ...answer };
	}
	return { run, calls };
}

/**
 * A fake for the container's `turn(text, options)` (dialogue.mjs): answers
 * each call with the next entry of `turns` (`{events, timedOut}`); an Error
 * entry is thrown instead. Records every call (`{text, options}`) in `calls`.
 * A call past the last entry throws, so an unexpected turn is loud.
 */
export function fakeContainer(turns) {
	const queue = [...turns];
	const calls = [];
	async function turn(text, options) {
		calls.push({ text, options });
		if (queue.length === 0) throw new Error(`fakeContainer: no turn left for ${JSON.stringify(text)}`);
		const next = queue.shift();
		if (next instanceof Error) throw next;
		return next;
	}
	return { turn, calls };
}
