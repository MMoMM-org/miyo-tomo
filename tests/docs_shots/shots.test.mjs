// shots.test.mjs — pins the pure half of the docs-shots harness without an
// Obsidian: the picture registry as the harness loads it, the `--only`
// parser, the literal whitelists that keep page snippets free of injected
// text, the snippets' syntax, and the viewport growth cap.
import assert from "node:assert/strict";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, it } from "node:test";
import { runInNewContext } from "node:vm";

import {
	CLEAN_CSS,
	cleanStateSnippet,
	CONTENT_MARGIN,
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

	it("hide scrollbars with rules that win against Obsidian's own scrollbar styles", () => {
		const rules = [...CLEAN_CSS.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map(([, selectors, body]) => ({ selectors: selectors.split(",").map((selector) => selector.trim()), body }));
		const bodyFor = (selector) => rules.filter((rule) => rule.selectors.includes(selector)).map((rule) => rule.body).join(" ");
		// Obsidian styles them as `body:not(.native-scrollbars) ::-webkit-scrollbar` (and -thumb); native ones are covered by `body ::-webkit-scrollbar`.
		for (const part of ["", "-thumb", "-track", "-corner"]) {
			for (const scope of ["body", "body:not(.native-scrollbars)"]) {
				const declarations = bodyFor(`${scope} ::-webkit-scrollbar${part}`);
				for (const declaration of ["display: none !important;", "width: 0 !important;", "height: 0 !important;", "background: transparent !important;"]) {
					assert.ok(declarations.includes(declaration), `${scope} ::-webkit-scrollbar${part} { ${declaration} }`);
				}
			}
		}
		assert.ok(bodyFor("*").includes("scrollbar-width: none !important;"), "* { scrollbar-width: none }");
	});
});

/** Runs a probe snippet against a fake page; the result as plain data. */
function probe(region, globals) {
	return JSON.parse(JSON.stringify(runInNewContext(probeRegionSnippet(region), globals)));
}

const box = (y, height, x = 300, width = 700) => ({ x, y, width, height, top: y, bottom: y + height, left: x, right: x + width });

/**
 * A note in Obsidian's reading view, scrolled to the top, in a window
 * `viewport` px high: `.view-content` (from y 80 to the window's bottom) >
 * `.markdown-preview-view` (the scroller, 32 px padding) >
 * `.markdown-preview-sizer`, which ends in `past` px of scroll-past-end
 * padding below `content` px of blocks. Blocks below `renderedTo` px are not
 * in the DOM (the reading view renders only what is near the window).
 * `scrolled` px of the note are scrolled out above the region. `sizer: false`
 * leaves the sizer out, `scroller: false` the `.markdown-preview-view`, so
 * that the region itself scrolls and holds the sizer.
 */
function notePage({ viewport, content, past = 450, renderedTo = Infinity, scrolled = 0, sizer: hasSizer = true, scroller: hasScroller = true }) {
	const regionRect = box(80, viewport - 80);
	const top = 80 + 32 - scrolled;
	const blocks = [];
	for (let y = 0; y < Math.min(content, renderedTo); y += 100) blocks.push({ getBoundingClientRect: () => box(top + y, Math.min(100, content - y)) });
	const pusher = { getBoundingClientRect: () => box(top, 0) };
	const footer = { getBoundingClientRect: () => box(top + content, 0) };
	const sizer = { children: [pusher, ...blocks, footer], getBoundingClientRect: () => box(top, content + past) };
	const scroller = {
		clientHeight: regionRect.height,
		scrollHeight: Math.max(regionRect.height, 32 + content + past + 32),
		getBoundingClientRect: () => regionRect,
		querySelector: (selector) => (selector === ".markdown-preview-sizer" && hasSizer ? sizer : null),
	};
	const region = hasScroller ? { getBoundingClientRect: () => regionRect, querySelector: (selector) => (selector === ".markdown-preview-view" ? scroller : null) } : scroller;
	const view = { containerEl: { querySelector: (selector) => (selector === ".view-content" ? region : null) } };
	return {
		app: { workspace: { getMostRecentLeaf: () => ({ view }) } },
		getComputedStyle: (element) => ({ paddingBottom: element === sizer ? `${past}px` : "32px" }),
	};
}

describe("probeRegionSnippet on a note", () => {
	it("ends the picture a margin below the last line of a short document, and asks for no growth", () => {
		assert.equal(CONTENT_MARGIN, 24);
		// 400 px of content end at y 512; the scroller's scrollHeight (914) exceeds its clientHeight (820) by the scroll-past-end padding alone.
		assert.deepEqual(probe("note-content", notePage({ viewport: 900, content: 400 })), { found: true, rect: { x: 300, y: 80, width: 700, height: 456 }, overflow: 0 });
	});

	it("does not depend on how much scroll-past-end padding the reading view adds", () => {
		for (const past of [0, 200, 450, 900]) assert.equal(probe("note-content", notePage({ viewport: 900, content: 400, past })).rect.height, 456, `past ${past}`);
	});

	it("asks for the growth that shows a medium document, then ends the picture below its last line", () => {
		// 1000 px of content end at y 1112, 212 px below the window.
		const first = probe("note-content", notePage({ viewport: 900, content: 1000 }));
		assert.deepEqual(first, { found: true, rect: { x: 300, y: 80, width: 700, height: 820 }, overflow: 236 });
		const viewport = grownHeight(900, first.overflow);
		assert.equal(viewport, 1160);
		assert.deepEqual(probe("note-content", notePage({ viewport, content: 1000 })), { found: true, rect: { x: 300, y: 80, width: 700, height: 1056 }, overflow: 0 });
	});

	it("still grows a long document to the cap and fills the region, also when only its first blocks are rendered", () => {
		const first = probe("note-content", notePage({ viewport: 900, content: 3000, renderedTo: 1500 }));
		assert.equal(first.rect.height, 820);
		assert.equal(grownHeight(900, first.overflow), MAX_VIEWPORT_HEIGHT);
		assert.deepEqual(probe("note-content", notePage({ viewport: MAX_VIEWPORT_HEIGHT, content: 3000, renderedTo: 2600 })).rect, { x: 300, y: 80, width: 700, height: 1920 });
	});

	it("ends the picture below the last rendered block, not below the laid-out end, when little of a long document is rendered", () => {
		// Three blocks are rendered and end at y 412, above the region's bottom (900); the sizer's box says the content ends at y 3112.
		const page = notePage({ viewport: 900, content: 3000, renderedTo: 300 });
		const region = page.app.workspace.getMostRecentLeaf().view.containerEl.querySelector(".view-content").getBoundingClientRect();
		const renderedEnd = region.y + 32 + 300;
		assert.ok(renderedEnd + CONTENT_MARGIN < region.bottom);
		const result = probe("note-content", page);
		assert.equal(result.rect.height, renderedEnd + CONTENT_MARGIN - result.rect.y);
		assert.equal(result.rect.height, 356);
		assert.equal(result.overflow, 3112 + CONTENT_MARGIN - region.bottom);
		assert.ok(result.overflow > 0);
	});

	it("never clips to less than one pixel when every rendered block lies above the region", () => {
		// Scrolled 600 px down, the 400 px of content end at y -88, above the region's top (80).
		assert.deepEqual(probe("note-content", notePage({ viewport: 900, content: 400, scrolled: 600 })), { found: true, rect: { x: 300, y: 80, width: 700, height: 1 }, overflow: 0 });
	});

	it("takes the region whole and reports what its scroller hides when the note has no sizer", () => {
		// scrollHeight 32 + 1000 + 450 + 32 = 1514 against a clientHeight of 820.
		assert.deepEqual(probe("note-content", notePage({ viewport: 900, content: 1000, sizer: false })), { found: true, rect: { x: 300, y: 80, width: 700, height: 820 }, overflow: 694 });
	});

	it("measures the region itself when it holds no separate scroller", () => {
		assert.deepEqual(probe("note-content", notePage({ viewport: 900, content: 400, scroller: false })), { found: true, rect: { x: 300, y: 80, width: 700, height: 456 }, overflow: 0 });
		assert.deepEqual(probe("note-content", notePage({ viewport: 900, content: 1000, scroller: false, sizer: false })), { found: true, rect: { x: 300, y: 80, width: 700, height: 820 }, overflow: 694 });
	});

	it("keeps the whole region while no block has rendered", () => {
		assert.deepEqual(probe("note-content", notePage({ viewport: 900, content: 0 })), { found: true, rect: { x: 300, y: 80, width: 700, height: 820 }, overflow: 0 });
	});
});

describe("probeRegionSnippet on Hashi's modal", () => {
	/** The modal with a body that hides `hidden` px; any look at the note's content or at computed styles throws. */
	function modalPage(hidden) {
		const body = { clientHeight: 500, scrollHeight: 500 + hidden };
		const modal = { getBoundingClientRect: () => box(150.4, 600.2, 250.6, 700.5), querySelector: (selector) => (selector === ".hashi-execution-modal-body" ? body : assert.fail(selector)) };
		return { document: { querySelectorAll: (selector) => (selector === ".modal-container .hashi-execution-modal" ? [{}, modal] : []) } };
	}

	it("clips to the whole modal and reports what its body hides, as before", () => {
		assert.deepEqual(probe("modal", modalPage(0)), { found: true, rect: { x: 250, y: 150, width: 701, height: 601 }, overflow: 0 });
		assert.deepEqual(probe("modal", modalPage(300)), { found: true, rect: { x: 250, y: 150, width: 701, height: 601 }, overflow: 300 });
	});

	it("never measures the note's content", () => {
		assert.ok(probeRegionSnippet("note-content").includes(".markdown-preview-sizer"));
		assert.ok(!probeRegionSnippet("modal").includes(".markdown-preview-sizer"));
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
