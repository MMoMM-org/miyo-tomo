// version: 0.1.0
// walk_probe.mjs — test helper for tests/test_049_walk_review_weekly_cold.py:
// loads a walk file through the real loader (definition.mjs), runs the real
// `list` command over a walks folder, and plays question/answer probes through
// the real dialogue rules (answerFor, the end-of-pass and end patterns), so the
// Python test proves the walk with the JS semantics the runner uses.
//
// Usage: node walk_probe.mjs <walk.json> <walks dir> '<probes JSON>'
// Probes: [{kind: "answer", step, text} | {kind: "end_of_pass", step, text} | {kind: "end", text}]
// Prints one JSON object: {walk, list, probes} or {error, reason}.
import { promises as fs } from "node:fs";

import { commandList } from "../../scripts/live-walk/lib/commands.mjs";
import { loadWalk } from "../../scripts/live-walk/lib/definition.mjs";
import { answerFor } from "../../scripts/live-walk/lib/dialogue.mjs";

const [walkPath, walksDir, probesJson = "[]"] = process.argv.slice(2);

const lastLine = (text) => text.trim().split("\n").at(-1) ?? "";

function probe(walk, { kind, step, text }) {
	if (kind === "answer") return answerFor(walk.steps[step], text);
	if (kind === "end_of_pass") return { matched: new RegExp(walk.steps[step].expect_end_of_pass).test(lastLine(text)) };
	if (kind === "end") return { matched: text.split("\n").some((line) => new RegExp(walk.end).test(line)) };
	throw new Error(`unknown probe kind ${kind}`);
}

try {
	const walk = loadWalk(walkPath);
	const list = [];
	await commandList({ walksDir }, { fs, stdout: (line) => list.push(line) });
	const probes = JSON.parse(probesJson).map((p) => probe(walk, p));
	process.stdout.write(`${JSON.stringify({ walk, list, probes })}\n`);
} catch (error) {
	process.stdout.write(`${JSON.stringify({ error: error.message, reason: error.reason ?? null })}\n`);
}
