// shots.test.mjs — pins the pure half of the docs-shots harness without an
// Obsidian: the picture registry as the harness loads it, the `--only`
// parser, the literal whitelists that keep page snippets free of injected
// text, the snippets' syntax, and the viewport growth cap.
import assert from "node:assert/strict";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, it } from "node:test";

import {
	CLEAN_CSS,
	cleanStateSnippet,
	grownHeight,
	lightThemeSnippet,
	loadShots,
	MAX_VIEWPORT_HEIGHT,
	noteShownSnippet,
	openNoteSnippet,
	parseShotArgs,
	pathLiteral,
	probeRegionSnippet,
	REGIONS,
	selectShots,
	UsageError,
	textLiteral,
} from "../../scripts/docs-shots/lib/shots.mjs";

const SHOTS = loadShots();
const NAMES = SHOTS.map((shot) => shot.name);
const ALL_NAMES = "inbox-suggestions, inbox-instructions, inbox-hashi-preview, review-document, garden-audit-report, moc-propose-proposal";
const NOTE = "100 Inbox/2026-03-09_0930_suggestions.md";

/** Parses a snippet as a JS expression without running it. */
function parses(snippet) {
	assert.doesNotThrow(() => new Function(`return (${snippet});`), snippet);
}

/** Loads a registry written to a temp file; the file is removed again. */
function loadText(text) {
	const dir = mkdtempSync(path.join(tmpdir(), "docs-shots-registry-test-"));
	try {
		const file = path.join(dir, "shots.json");
		writeFileSync(file, text);
		return loadShots(file);
	} finally {
		rmSync(dir, { recursive: true, force: true });
	}
}

function registryWith(change) {
	const shot = { name: "a", file: "docs/images/a.png", page: "docs/workflows/inbox.md", document: "suggestions", view: "note", region: "note-content" };
	return JSON.stringify({ version: 1, shots: [{ ...shot, ...change }] });
}

describe("loadShots", () => {
	it("reads the six pictures in registry order", () => {
		assert.equal(NAMES.join(", "), ALL_NAMES);
	});

	it("gives every picture its file, page, document, view and region", () => {
		assert.deepEqual(SHOTS[2], {
			name: "inbox-hashi-preview",
			file: "docs/images/inbox-hashi-preview.png",
			page: "docs/workflows/inbox.md",
			document: "instructions_md",
			view: "hashi-preview",
			region: "modal",
		});
		for (const shot of SHOTS) assert.deepEqual(Object.keys(shot).sort(), ["document", "file", "name", "page", "region", "view"]);
	});

	it("accepts a well-formed registry from another path", () => {
		assert.equal(loadText(registryWith({})).length, 1);
	});

	it("refuses another version, a missing field, an unknown view or region and a repeated name", () => {
		assert.throws(() => loadText(JSON.stringify({ version: 2, shots: [] })), /version 1/);
		assert.throws(() => loadText(JSON.stringify({ version: 1 })), /"shots" list/);
		assert.throws(() => loadText(registryWith({ page: undefined })), /"a": "page" is missing/);
		assert.throws(() => loadText(registryWith({ view: "editor" })), /"a": unknown view "editor"/);
		assert.throws(() => loadText(registryWith({ region: "window" })), /"a": unknown region "window"/);
		const twice = JSON.parse(registryWith({}));
		twice.shots.push(twice.shots[0]);
		assert.throws(() => loadText(JSON.stringify(twice)), /"a" is registered twice/);
	});
});

describe("parseShotArgs", () => {
	it("takes all pictures without arguments", () => {
		assert.deepEqual(parseShotArgs([], NAMES), { only: null, keep: false });
	});

	it("accepts every registered name", () => {
		for (const name of NAMES) assert.deepEqual(parseShotArgs(["--only", name], NAMES).only, [name]);
		assert.deepEqual(parseShotArgs(["--only", NAMES.join(",")], NAMES).only, NAMES);
	});

	it("accepts --only inline or separate, repeated and de-duplicated", () => {
		assert.deepEqual(parseShotArgs(["--only", "review-document, review-document"], NAMES).only, ["review-document"]);
		assert.deepEqual(parseShotArgs(["--only=inbox-suggestions", "--only", "review-document"], NAMES).only, ["inbox-suggestions", "review-document"]);
	});

	it("accepts --keep next to --only", () => {
		assert.deepEqual(parseShotArgs(["--keep"], NAMES), { only: null, keep: true });
		assert.deepEqual(parseShotArgs(["--only", "review-document", "--keep"], NAMES), { only: ["review-document"], keep: true });
	});

	it("rejects an unknown name with a usage error that lists every registered name", () => {
		assert.throws(
			() => parseShotArgs(["--only", "nope"], NAMES),
			(error) => {
				assert.ok(error instanceof UsageError);
				assert.equal(error.exitCode, 2);
				assert.equal(error.message, `Unknown picture "nope". Registered names: ${ALL_NAMES}`);
				return true;
			},
		);
		assert.throws(() => parseShotArgs(["--only", "review-document,Review-Document"], NAMES), /Unknown picture "Review-Document"\. Registered names: inbox-suggestions, /);
	});

	it("rejects an unknown argument and an empty --only as usage errors", () => {
		assert.throws(() => parseShotArgs(["--all"], NAMES), (error) => error instanceof UsageError && /Unknown argument "--all"\. Usage: node scripts\/docs-shots\/shoot\.mjs/.test(error.message));
		assert.throws(() => parseShotArgs(["--only"], NAMES), (error) => error instanceof UsageError && /--only needs picture names/.test(error.message));
		assert.throws(() => parseShotArgs(["--only", " , "], NAMES), UsageError);
		assert.throws(() => parseShotArgs(["--only", "--keep"], NAMES), /Unknown picture "--keep"/);
	});
});

describe("selectShots", () => {
	it("returns every picture when nothing is named", () => {
		assert.deepEqual(selectShots(SHOTS, null), SHOTS);
	});

	it("returns only the named pictures, in registry order", () => {
		const picked = selectShots(SHOTS, ["review-document", "inbox-suggestions"]);
		assert.deepEqual(picked.map((shot) => shot.name), ["inbox-suggestions", "review-document"]);
	});
});

describe("textLiteral", () => {
	it("quotes plain text", () => {
		assert.equal(textLiteral("data-tomo-shot_1"), '"data-tomo-shot_1"');
	});

	it("rejects every character outside the whitelist", () => {
		for (const bad of ['a"b', "a\\b", "a\nb", "a`b", "a'b", "${x}", "a/b", "a.b", "a;b", "a(b)", "ä", ""]) {
			assert.throws(() => textLiteral(bad), /Not a plain text/, JSON.stringify(bad));
		}
	});
});

describe("pathLiteral", () => {
	it("quotes a vault path", () => {
		assert.equal(pathLiteral("100 Inbox/2026-W10 Review.md"), '"100 Inbox/2026-W10 Review.md"');
	});

	it("rejects characters that would need escaping, and paths that leave the vault", () => {
		for (const bad of ['a".md', "a\\b.md", "a\nb.md", "a`b.md", "a'b.md", "${x}.md", "a;b.md", "", "../a.md", "a/../b.md", "/a.md"]) {
			assert.throws(() => pathLiteral(bad), /Not a plain vault path/, JSON.stringify(bad));
		}
	});
});

describe("snippets", () => {
	it("are valid JS expressions", () => {
		const snippets = [lightThemeSnippet(), cleanStateSnippet(), openNoteSnippet(NOTE), noteShownSnippet(NOTE), ...REGIONS.map((region) => probeRegionSnippet(region))];
		assert.equal(snippets.length, 6);
		for (const snippet of snippets) parses(snippet);
	});

	it("probe one region per region a registered picture uses", () => {
		assert.deepEqual([...REGIONS].sort(), [...new Set(SHOTS.map((shot) => shot.region))].sort());
		assert.throws(() => probeRegionSnippet("window"), /Unknown region "window"/);
	});

	it("open the note in reading view by its exact vault path", () => {
		const open = openNoteSnippet(NOTE);
		assert.ok(open.includes(`getAbstractFileByPath("${NOTE}")`));
		assert.ok(open.includes('mode: "preview"'));
		assert.ok(noteShownSnippet(NOTE).includes(`=== "${NOTE}"`));
	});

	it("refuse a note path that is not plain", () => {
		assert.throws(() => openNoteSnippet('x"); evil(); ("'), /Not a plain vault path/);
		assert.throws(() => noteShownSnippet("a`b.md"), /Not a plain vault path/);
	});

	it("switch to the light theme", () => {
		assert.ok(lightThemeSnippet().includes('"moonstone"'));
		assert.ok(lightThemeSnippet().includes('classList.add("theme-light")'));
	});

	it("hide caret, tooltips, notices and the status bar with a CSS that needs no escaping", () => {
		for (const part of ["caret-color: transparent", ".tooltip", ".notice-container", ".notice", ".status-bar"]) assert.ok(CLEAN_CSS.includes(part), part);
		assert.doesNotMatch(CLEAN_CSS, /["\\\n]/);
		assert.ok(cleanStateSnippet().includes(`"${CLEAN_CSS}"`));
		assert.ok(cleanStateSnippet().includes(".blur()"));
	});

	it("hide scrollbars", () => {
		assert.match(CLEAN_CSS, /[,}] ?::-webkit-scrollbar(,[^{}]*)? \{ display: none !important; \}/);
	});
});

describe("grownHeight", () => {
	it("keeps the base height when nothing overflows", () => {
		assert.equal(grownHeight(800, 0), 800);
		assert.equal(grownHeight(800, -5), 800);
	});

	it("grows by the overflow plus a margin", () => {
		assert.equal(grownHeight(800, 100), 924);
	});

	it("caps at 2000", () => {
		assert.equal(MAX_VIEWPORT_HEIGHT, 2000);
		assert.equal(grownHeight(800, 1176), 2000);
		assert.equal(grownHeight(800, 1177), 2000);
		assert.equal(grownHeight(800, 50000), 2000);
		assert.equal(grownHeight(800, 1175), 1999);
	});
});
