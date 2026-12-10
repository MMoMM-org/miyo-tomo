// host.test.mjs — pins the docs-shots host checks without an Obsidian: a
// wrong host (not macOS, no Obsidian binary, Node below 22) stops with exit
// code 2 and names what is missing before any file exists, and the Obsidian
// version check applies only the minimum it is given.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { describe, it } from "node:test";
import { fileURLToPath } from "node:url";

import { compareVersions, DEFAULT_OBSIDIAN_BIN, EXIT_WRONG_HOST, hostFailure, resolveHost, versionProblem } from "../../scripts/docs-shots/lib/host.mjs";

const HOST_SOURCE = fileURLToPath(new URL("../../scripts/docs-shots/lib/host.mjs", import.meta.url));

/** A good host; each test breaks one fact. `asked` records every path looked up. */
function facts(overrides = {}) {
	const asked = [];
	const host = resolveHost({
		platform: "darwin",
		nodeVersion: "22.22.1",
		env: {},
		exists: (file) => {
			asked.push(file);
			return true;
		},
		...overrides,
	});
	return { host, asked };
}

describe("resolveHost", () => {
	it("looks for Obsidian at the default path", () => {
		const { host, asked } = facts();
		assert.equal(DEFAULT_OBSIDIAN_BIN, "/Applications/Obsidian.app/Contents/MacOS/Obsidian");
		assert.deepEqual(host, { platform: "darwin", nodeVersion: "22.22.1", bin: DEFAULT_OBSIDIAN_BIN, binFound: true });
		assert.deepEqual(asked, [DEFAULT_OBSIDIAN_BIN]);
	});

	it("takes OBSIDIAN_BIN over the default, ignoring an empty value", () => {
		assert.equal(facts({ env: { OBSIDIAN_BIN: "/opt/Obsidian" } }).host.bin, "/opt/Obsidian");
		assert.equal(facts({ env: { OBSIDIAN_BIN: "" } }).host.bin, DEFAULT_OBSIDIAN_BIN);
	});
});

describe("hostFailure", () => {
	it("is null on a macOS host with Obsidian and Node 22 or newer", () => {
		assert.equal(EXIT_WRONG_HOST, 2);
		assert.equal(hostFailure(facts().host), null);
		assert.equal(hostFailure(facts({ nodeVersion: "22.0.0" }).host), null);
		assert.equal(hostFailure(facts({ nodeVersion: "24.1.0" }).host), null);
	});

	it("stops with exit code 2 naming macOS when the host is not macOS", () => {
		const failure = hostFailure(facts({ platform: "linux" }).host);
		assert.equal(failure.exitCode, 2);
		assert.deepEqual(failure.missing, ["a macOS host (this is linux)"]);
		assert.match(failure.message, /a macOS host \(this is linux\)/);
	});

	it("stops with exit code 2 naming the binary path when Obsidian is missing", () => {
		const failure = hostFailure(facts({ exists: () => false }).host);
		assert.equal(failure.exitCode, 2);
		assert.deepEqual(failure.missing, [`Obsidian at ${DEFAULT_OBSIDIAN_BIN} (set OBSIDIAN_BIN for another path)`]);
		assert.match(failure.message, /Obsidian at \/Applications\/Obsidian\.app\/Contents\/MacOS\/Obsidian/);
	});

	it("names the OBSIDIAN_BIN path when that one is missing", () => {
		const failure = hostFailure(facts({ env: { OBSIDIAN_BIN: "/opt/Obsidian" }, exists: () => false }).host);
		assert.match(failure.message, /Obsidian at \/opt\/Obsidian/);
	});

	it("stops with exit code 2 naming Node 22 when Node is older or unreadable", () => {
		for (const nodeVersion of ["21.7.3", "20.11.0", "9.0.0", "", "garbage"]) {
			const failure = hostFailure(facts({ nodeVersion }).host);
			assert.equal(failure.exitCode, 2, nodeVersion);
			assert.deepEqual(failure.missing, [`Node 22 or newer (this is ${nodeVersion || "unknown"})`], nodeVersion);
		}
	});

	it("names every missing item at once (the Tomo container, CI)", () => {
		const failure = hostFailure(facts({ platform: "linux", nodeVersion: "20.11.0", exists: () => false }).host);
		assert.equal(failure.exitCode, 2);
		assert.equal(failure.missing.length, 3);
		for (const item of failure.missing) assert.ok(failure.message.includes(item), item);
	});

	it("cannot write a file: the module reaches the disk only through the injected check", () => {
		const imports = [...readFileSync(HOST_SOURCE, "utf8").matchAll(/^\s*import\b.*$/gm)].map((match) => match[0]);
		assert.deepEqual(imports, []);
		const { host, asked } = facts({ platform: "linux", nodeVersion: "20.11.0" });
		hostFailure(host);
		assert.deepEqual(asked, [DEFAULT_OBSIDIAN_BIN]);
	});
});

describe("compareVersions", () => {
	it("compares dotted versions numerically, missing parts as 0", () => {
		assert.ok(compareVersions("1.13.9", "1.14.4") < 0);
		assert.equal(compareVersions("1.14.4", "1.14.4"), 0);
		assert.ok(compareVersions("1.15.0", "1.14.4") > 0);
		assert.ok(compareVersions("1.9.0", "1.14.4") < 0);
		assert.equal(compareVersions("1.14", "1.14.0"), 0);
	});
});

describe("versionProblem", () => {
	it("refuses an Obsidian below the given minimum with the found and needed version", () => {
		const problem = versionProblem({ appVersion: "1.13.9", minAppVersion: "1.14.4" });
		assert.match(problem, /1\.13\.9/);
		assert.match(problem, /1\.14\.4/);
	});

	it("accepts the minimum itself and anything newer", () => {
		assert.equal(versionProblem({ appVersion: "1.14.4", minAppVersion: "1.14.4" }), null);
		assert.equal(versionProblem({ appVersion: "1.15.0", minAppVersion: "1.14.4" }), null);
	});

	it("has no minimum of its own when none is given", () => {
		for (const appVersion of ["1.13.9", "1.14.4", "1.15.0", "0.1.0", "unknown"]) {
			assert.equal(versionProblem({ appVersion, minAppVersion: null }), null, appVersion);
		}
	});

	it("refuses a version it cannot read when a minimum is given", () => {
		assert.match(versionProblem({ appVersion: "unknown", minAppVersion: "1.14.4" }), /Could not read the Obsidian version \(unknown\)/);
	});
});
