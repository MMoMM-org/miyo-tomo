// version: 0.1.0
// deps.test.mjs — pins the parts of deps.mjs the other test files do not
// reach (spec 049 T3.5): the synchronous spawner the emergency cleanup uses
// inside a signal handler, and that realDeps and testDeps hand out the same
// keys, so a module that needs a new part cannot get it in one and miss it
// in the other. Only `node -e` children run here.
import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { realDeps, spawnProcessSync, testDeps } from "../../scripts/live-walk/lib/deps.mjs";

const node = process.execPath;

describe("spawnProcessSync: the synchronous spawner", () => {
	it("answers exit 0 with stdout and stderr apart", () => {
		const result = spawnProcessSync({ command: node, args: ["-e", "process.stdout.write('out'); process.stderr.write('err')"], env: {}, timeoutMs: 10_000 });
		assert.deepEqual(result, { code: 0, stdout: "out", stderr: "err", timedOut: false });
	});

	it("answers a non-zero exit code", () => {
		const result = spawnProcessSync({ command: node, args: ["-e", "process.exit(3)"], env: {}, timeoutMs: 10_000 });
		assert.equal(result.code, 3);
		assert.equal(result.timedOut, false);
	});

	it("ends a child that outlives the timeout: timedOut true, code null", () => {
		const result = spawnProcessSync({ command: node, args: ["-e", "setTimeout(() => {}, 60000)"], env: {}, timeoutMs: 200 });
		assert.equal(result.timedOut, true);
		assert.equal(result.code, null);
	});

	it("does not throw for a command that cannot start", () => {
		const result = spawnProcessSync({ command: "/nonexistent/live-walk-docker", args: [], env: {}, timeoutMs: 10_000 });
		assert.equal(result.code, null);
		assert.equal(result.timedOut, false);
	});

	it("throws a TypeError for a missing, non-finite or non-positive timeout, before anything starts", () => {
		for (const timeoutMs of [undefined, 0, -1, Number.NaN, Number.POSITIVE_INFINITY, "1000"]) {
			assert.throws(() => spawnProcessSync({ command: "/nonexistent/live-walk-docker", env: {}, timeoutMs }), TypeError, String(timeoutMs));
		}
	});
});

describe("realDeps and testDeps", () => {
	it("expose the same key set", () => {
		assert.deepEqual(Object.keys(testDeps()).sort(), Object.keys(realDeps({ PATH: "/bin" })).sort());
	});
});
