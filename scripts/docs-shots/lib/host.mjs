// host.mjs — what a machine needs before a docs-shots run may create
// anything: macOS, an Obsidian binary and Node 22 or newer, plus the check of
// the running Obsidian against a minimum version. It exists so that the Tomo
// container and CI stop at once with the missing item named. Pure: platform,
// Node version, env and the existence check are passed in, so nothing here
// can touch the disk. Ported from Hakobi's test/obsidian/config.ts and version.ts.

export const DEFAULT_OBSIDIAN_BIN = "/Applications/Obsidian.app/Contents/MacOS/Obsidian";
export const MIN_NODE_MAJOR = 22;
/** Exit code of a run stopped by {@link hostFailure}. */
export const EXIT_WRONG_HOST = 2;

/** The host facts: `OBSIDIAN_BIN` (default {@link DEFAULT_OBSIDIAN_BIN}) and whether it exists. */
export function resolveHost({ platform, nodeVersion, env, exists }) {
	const bin = env.OBSIDIAN_BIN || DEFAULT_OBSIDIAN_BIN;
	return { platform, nodeVersion, bin, binFound: exists(bin) };
}

function missingItems({ platform, nodeVersion, bin, binFound }) {
	const missing = [];
	if (platform !== "darwin") missing.push(`a macOS host (this is ${platform})`);
	if (!binFound) missing.push(`Obsidian at ${bin} (set OBSIDIAN_BIN for another path)`);
	const major = /^(\d+)\./.exec(nodeVersion);
	if (major === null || Number(major[1]) < MIN_NODE_MAJOR) missing.push(`Node ${MIN_NODE_MAJOR} or newer (this is ${nodeVersion || "unknown"})`);
	return missing;
}

/** Null when the run may start, else `{ exitCode: 2, missing, message }` naming every missing item. */
export function hostFailure(host) {
	const missing = missingItems(host);
	if (missing.length === 0) return null;
	return { exitCode: EXIT_WRONG_HOST, missing, message: `docs-shots cannot run here; missing: ${missing.join("; ")}.` };
}

/** Numeric comparison of dotted versions; missing parts count as 0. */
export function compareVersions(a, b) {
	const pa = a.split(".").map(Number);
	const pb = b.split(".").map(Number);
	for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
		const diff = (pa[i] ?? 0) - (pb[i] ?? 0);
		if (diff !== 0) return diff;
	}
	return 0;
}

/**
 * Null when the running Obsidian is usable, else the reason. `minAppVersion`
 * is the minimum the selected pictures need (Hashi's, when its picture is
 * selected); null means no minimum, and then any version passes.
 */
export function versionProblem({ appVersion, minAppVersion }) {
	if (minAppVersion === null) return null;
	if (!/^\d+(\.\d+)*$/.test(appVersion)) return `Could not read the Obsidian version (${appVersion}); ${minAppVersion} or newer is needed.`;
	if (compareVersions(appVersion, minAppVersion) < 0) return `Obsidian ${appVersion} is below the needed ${minAppVersion}; update Obsidian.`;
	return null;
}
