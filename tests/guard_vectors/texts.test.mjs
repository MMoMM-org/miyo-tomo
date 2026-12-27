// version: 0.1.0
// texts.test.mjs — runs the shared canonical-text vectors (spec 052 T1.1) in JavaScript.
// Hashi compares in TypeScript what Tomo hashed in Python. This is a second implementation, written from
// the rule in the SDD ("Canonical texts") and not from guard_text.py, so a vector that holds here and in
// tests/test_052_guard_text.py is one both languages can meet.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { describe, it } from "node:test";

const VECTORS = JSON.parse(
	readFileSync(new URL("../fixtures/052-guard-vectors/texts.json", import.meta.url), "utf8"),
);

const sha256 = (text) => createHash("sha256").update(text, "utf8").digest("hex");

const canonicalBlock = (lines) => lines.map((line) => line.replace(/\r$/, "")).join("\n");

function canonicalBody(content) {
	const text = content.replace(/^\uFEFF/, "").replace(/\r\n/g, "\n");
	let lines = text.split("\n");
	if (lines[0] === "---") {
		const close = lines.indexOf("---", 1);
		if (close !== -1) lines = lines.slice(close + 1);
	}
	lines = lines.map((line) => line.replace(/[ \t\r]+$/, ""));
	const first = lines.findIndex((line) => line !== "");
	if (first === -1) return "";
	const last = lines.findLastIndex((line) => line !== "");
	return lines.slice(first, last + 1).join("\n");
}

describe("blocks", () => {
	assert.ok(VECTORS.blocks.length > 0);
	for (const { name, lines, canonical, sha256: expected } of VECTORS.blocks) {
		it(name, () => {
			assert.equal(canonicalBlock(lines), canonical);
			assert.equal(sha256(canonicalBlock(lines)), expected);
		});
	}
});

describe("bodies", () => {
	assert.ok(VECTORS.bodies.length > 0);
	for (const { name, content, canonical, sha256: expected } of VECTORS.bodies) {
		it(name, () => {
			assert.equal(canonicalBody(content), canonical);
			assert.equal(sha256(canonicalBody(content)), expected);
		});
	}
});
