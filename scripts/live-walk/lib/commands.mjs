// version: 0.1.1
// commands.mjs — the walk command's `list` and `snapshot` (spec 049 T3.6):
// `list` names the walks and their periods, `snapshot` makes the golden copy
// through live_walk.py. Kept apart from walk.mjs, whose job is the run.
import path from "node:path";

import { errorText, EXIT_PASS, HostError } from "./args.mjs";
import { loadWalk } from "./definition.mjs";
import { callHelper, HarnessError, HelperRefusal } from "./python.mjs";

export async function commandList(layout, deps) {
	let names;
	try {
		names = (await deps.fs.readdir(layout.walksDir)).filter((name) => name.endsWith(".json")).map((name) => name.slice(0, -".json".length)).sort();
	} catch (error) {
		if (error.code !== "ENOENT") throw error;
		names = [];
	}
	if (names.length === 0) deps.stdout(`no walks in ${layout.walksDir}`);
	for (const name of names) {
		try {
			const walk = loadWalk(path.join(layout.walksDir, `${name}.json`));
			deps.stdout(`${name}  ${walk.period ?? "-"}  ${walk.steps.length} steps`);
		} catch (error) {
			deps.stdout(`${name}  invalid: ${errorText(error)}`);
		}
	}
	return EXIT_PASS;
}

export async function commandSnapshot(args, layout, deps) {
	const source = args.source ?? layout.testVault;
	let answer;
	try {
		answer = await callHelper("snapshot", ["--source", source, "--dest", layout.golden], { deps });
	} catch (error) {
		if (error instanceof HelperRefusal || error instanceof HarnessError) throw new HostError(errorText(error));
		throw error;
	}
	deps.stdout(`golden: ${answer.dest}  ${answer.files} files  ${answer.bytes} bytes`);
	deps.stdout(`plugins: ${(answer.plugins ?? []).join(", ")}`);
	deps.stdout(`excluded: ${(answer.excluded ?? []).join(", ")}`);
	deps.stdout(`manifest: ${answer.manifest}`);
	return EXIT_PASS;
}
