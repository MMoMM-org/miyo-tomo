// hashi.test.mjs — pins the Hashi picture of the docs-shots run without an
// Obsidian or the network: the install of the latest Hashi release into the
// demo vault (lib/hashi.mjs), that a failing install or load costs only the
// Hashi picture, the steps of the preview picture (clipped to Hashi's own
// modal element, closed with Escape keys alone, never executed), and the check that the
// preview left the vault as it was. The download and the page are fakes
// (fakes.mjs); the vault is a real folder under the OS temp dir.
import assert from "node:assert/strict";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, utimesSync, writeFileSync } from "node:fs";
import path from "node:path";
import { after, describe, it } from "node:test";

import { closeOverlaysSnippet } from "../../scripts/docs-shots/lib/capture.mjs";
import {
	changedPaths,
	commandRegisteredSnippet,
	FETCH_TIMEOUT_MS,
	HASHI_ASSETS,
	HASHI_COMMAND,
	HASHI_ID,
	HASHI_RELEASE_URL,
	installHashi,
	previewShownSnippet,
	previewStateSnippet,
	runCommandSnippet,
	snapshotVault,
} from "../../scripts/docs-shots/lib/hashi.mjs";
import { loadShots, probeRegionSnippet } from "../../scripts/docs-shots/lib/shots.mjs";
import { run } from "../../scripts/docs-shots/shoot.mjs";
import { DOCUMENTS, existingImage, fakeHashiFetch, fakePage, HASHI_SHOT, MODAL_RECT, png, removeMadeDirs, setup, SHOTS, TMP } from "./fakes.mjs";

after(removeMadeDirs);

const ALL = [...SHOTS, HASHI_SHOT];
const INSTRUCTIONS = DOCUMENTS.instructions_md;
const made = [];
after(() => {
	for (const dir of made) rmSync(dir, { recursive: true, force: true });
});

/** An empty vault folder under the OS temp dir. */
function tempVault() {
	const vault = mkdtempSync(path.join(TMP, "tomo-hashi-test-vault-"));
	made.push(vault);
	return vault;
}
const pluginDir = (vault) => path.join(vault, ".obsidian", "plugins", HASHI_ID);
/** Changes a file so that its mtime differs for certain. */
function touch(file, text = "changed\n") {
	mkdirSync(path.dirname(file), { recursive: true });
	writeFileSync(file, text);
	utimesSync(file, new Date(2_000_000_000_000), new Date(2_000_000_000_000));
}

describe("the Hashi release", () => {
	it("is the latest release of MMoMM-org/miyo-tomo-hashi, three assets, 30 s each", () => {
		assert.equal(HASHI_RELEASE_URL, "https://github.com/MMoMM-org/miyo-tomo-hashi/releases/latest/download/");
		assert.deepEqual(HASHI_ASSETS, ["main.js", "manifest.json", "styles.css"]);
		assert.equal(FETCH_TIMEOUT_MS, 30_000);
		assert.equal(HASHI_ID, "miyo-tomo-hashi");
		assert.equal(HASHI_COMMAND, "miyo-tomo-hashi:execute-instructions-document");
	});
});

describe("installHashi", () => {
	it("puts the three downloaded assets into .obsidian/plugins/miyo-tomo-hashi/", async () => {
		const vault = tempVault();
		const fetch = fakeHashiFetch();
		await installHashi(vault, { fetch });
		assert.equal(pluginDir(vault), path.join(vault, ".obsidian/plugins/miyo-tomo-hashi"));
		for (const asset of HASHI_ASSETS) assert.equal(readFileSync(path.join(pluginDir(vault), asset), "utf8"), fetch.bodies[asset], asset);
		assert.deepEqual(readdirSync(pluginDir(vault)).sort(), ["data.json", "main.js", "manifest.json", "styles.css"]);
	});

	it("asks GitHub for each asset once, following redirects, with an abort signal", async () => {
		const fetch = fakeHashiFetch();
		await installHashi(tempVault(), { fetch });
		assert.deepEqual(fetch.calls.map((call) => call.url).sort(), HASHI_ASSETS.map((asset) => `https://github.com/MMoMM-org/miyo-tomo-hashi/releases/latest/download/${asset}`));
		for (const call of fetch.calls) {
			assert.equal(call.init.redirect, "follow");
			assert.ok(call.init.signal instanceof AbortSignal);
		}
	});

	it("lists the plugin in community-plugins.json", async () => {
		const vault = tempVault();
		await installHashi(vault, { fetch: fakeHashiFetch() });
		assert.deepEqual(JSON.parse(readFileSync(path.join(vault, ".obsidian", "community-plugins.json"), "utf8")), ["miyo-tomo-hashi"]);
	});

	it("keeps what the vault's .obsidian already holds", async () => {
		const vault = tempVault();
		touch(path.join(vault, ".obsidian", "appearance.json"), "{}\n");
		await installHashi(vault, { fetch: fakeHashiFetch() });
		assert.equal(readFileSync(path.join(vault, ".obsidian", "appearance.json"), "utf8"), "{}\n");
	});

	it("seeds data.json: no instance, no IDE bridge, confirm before executing, the demo inbox folder", async () => {
		const vault = tempVault();
		await installHashi(vault, { fetch: fakeHashiFetch() });
		assert.deepEqual(JSON.parse(readFileSync(path.join(pluginDir(vault), "data.json"), "utf8")), { chosenInstanceName: null, ideBridgeEnabled: false, executionMode: "confirm", tomoInboxFolder: "100 Inbox" });
	});

	it("reports version and minAppVersion of the downloaded manifest.json", async () => {
		const installed = await installHashi(tempVault(), { fetch: fakeHashiFetch({ manifest: { version: "9.8.7", minAppVersion: "1.20.0" } }) });
		assert.deepEqual(installed, { version: "9.8.7", minAppVersion: "1.20.0" });
	});

	it("fails with the asset and the HTTP status, and installs nothing", async () => {
		const vault = tempVault();
		await assert.rejects(installHashi(vault, { fetch: fakeHashiFetch({ status: { "styles.css": 404 } }) }), { message: "styles.css: HTTP 404" });
		assert.equal(existsSync(path.join(vault, ".obsidian")), false);
	});

	it("fails with the asset and the reason when the request itself fails", async () => {
		await assert.rejects(installHashi(tempVault(), { fetch: fakeHashiFetch({ reject: { "main.js": "fetch failed" } }) }), { message: "main.js: fetch failed" });
	});

	it("gives up on an asset that takes longer than the timeout, and installs nothing", async () => {
		const vault = tempVault();
		await assert.rejects(installHashi(vault, { fetch: fakeHashiFetch({ hang: ["manifest.json"] }), timeoutMs: 20 }), { message: "manifest.json: no answer within 20 ms" });
		assert.equal(existsSync(path.join(vault, ".obsidian")), false);
	});

	it("gives up at once, naming the asset, when the run's signal aborts during a download, and installs nothing", async () => {
		const vault = tempVault();
		const run = new AbortController();
		const fetch = fakeHashiFetch({ hang: ["main.js"] });
		const installing = installHashi(vault, { fetch, signal: run.signal });
		setImmediate(() => run.abort());
		await assert.rejects(installing, { message: "main.js: the run was interrupted" });
		assert.deepEqual(fetch.calls.map((call) => call.init.signal.aborted), [true, true, true]);
		assert.equal(existsSync(path.join(vault, ".obsidian")), false);
	});

	it("writes nothing into the vault when the run's signal aborted after the assets arrived", async () => {
		const vault = tempVault();
		const run = new AbortController();
		const download = fakeHashiFetch();
		const fetch = async (url, init) => {
			const response = await download(url, init);
			if (download.calls.length === HASHI_ASSETS.length) run.abort();
			return response;
		};
		await assert.rejects(installHashi(vault, { fetch, signal: run.signal }), { message: "not installed: the run was interrupted" });
		assert.equal(existsSync(path.join(vault, ".obsidian")), false);
	});

	it("still times an asset out when the run's signal is given", async () => {
		await assert.rejects(installHashi(tempVault(), { fetch: fakeHashiFetch({ hang: ["manifest.json"] }), timeoutMs: 20, signal: new AbortController().signal }), { message: "manifest.json: no answer within 20 ms" });
	});

	it("refuses a manifest.json that is no JSON or belongs to another plugin", async () => {
		const notJson = fakeHashiFetch();
		const broken = async (url, init) => (url.endsWith("manifest.json") ? { ok: true, status: 200, arrayBuffer: async () => new TextEncoder().encode("<html>").buffer } : notJson(url, init));
		await assert.rejects(installHashi(tempVault(), { fetch: broken }), /^Error: manifest\.json: not a JSON document/);
		await assert.rejects(installHashi(tempVault(), { fetch: fakeHashiFetch({ manifest: { id: "another-plugin" } }) }), { message: 'manifest.json: the plugin id is "another-plugin", not "miyo-tomo-hashi"' });
		await assert.rejects(installHashi(tempVault(), { fetch: fakeHashiFetch({ manifest: { version: "" } }) }), { message: 'manifest.json: no usable "version" ("")' });
	});

	it("refuses a minAppVersion that is no dotted number, and installs nothing", async () => {
		for (const bad of ["1.x", "", "v1.14.4", "1.14.", 1.14, undefined]) {
			const vault = tempVault();
			const manifest = bad === undefined ? { minAppVersion: undefined } : { minAppVersion: bad };
			await assert.rejects(installHashi(vault, { fetch: fakeHashiFetch({ manifest }) }), { message: `manifest.json: no usable "minAppVersion" (${JSON.stringify(bad)})` }, JSON.stringify(bad));
			assert.equal(existsSync(path.join(vault, ".obsidian")), false);
		}
	});
});

describe("snapshotVault / changedPaths", () => {
	it("names changed, added and removed files outside .obsidian/, sorted", async () => {
		const vault = tempVault();
		for (const file of ["a.md", "deep/er/b.md", "c.md", ".obsidian/workspace.json", ".docs-demo.json"]) touch(path.join(vault, file), "before\n");
		const before = await snapshotVault(vault);
		assert.deepEqual([...before.keys()].sort(), [".docs-demo.json", "a.md", "c.md", "deep/er/b.md"]);
		assert.deepEqual(changedPaths(before, await snapshotVault(vault)), []);
		writeFileSync(path.join(vault, "deep/er/b.md"), "after\n");
		touch(path.join(vault, ".obsidian/workspace.json"), "after\n");
		touch(path.join(vault, "new.md"));
		rmSync(path.join(vault, "a.md"));
		assert.deepEqual(changedPaths(before, await snapshotVault(vault)), ["a.md", "deep/er/b.md", "new.md"]);
	});

	it("sees a file whose content changed while its size stayed", async () => {
		const vault = tempVault();
		touch(path.join(vault, "a.md"), "one\n");
		const before = await snapshotVault(vault);
		writeFileSync(path.join(vault, "a.md"), "two\n");
		assert.deepEqual(changedPaths(before, await snapshotVault(vault)), ["a.md"]);
	});
});

describe("the modal region", () => {
	// Hashi puts the class on the modal's contentEl (previewView.ts:43, ExecutionModal.ts:151),
	// and the action list in .hashi-execution-modal-body scrolls (previewView.ts:66, styles.css).
	it("clips to Hashi's .hashi-execution-modal element and measures its scrolling body", () => {
		const probe = probeRegionSnippet("modal");
		assert.ok(probe.includes('const el = [...document.querySelectorAll(".modal-container .hashi-execution-modal")].pop();'), probe);
		assert.ok(probe.includes('const scroller = el.querySelector(".hashi-execution-modal-body") || el;'), probe);
		assert.doesNotMatch(probe, /\.modal-content|\.modal"\)/);
	});

	it("is the region of the registered Hashi picture", () => {
		const shot = loadShots().find((candidate) => candidate.view === "hashi-preview");
		assert.equal(shot.name, "inbox-hashi-preview");
		assert.equal(shot.region, "modal");
		assert.equal(shot.document, "instructions_md");
	});
});

describe("the Hashi snippets", () => {
	it("are valid JS expressions", () => {
		for (const snippet of [commandRegisteredSnippet(), runCommandSnippet(), previewShownSnippet(), previewStateSnippet()]) assert.doesNotThrow(() => new Function(`return (${snippet});`), snippet);
	});

	it("look the command up and run it by its id", () => {
		assert.ok(commandRegisteredSnippet().includes('app.commands?.commands?.["miyo-tomo-hashi:execute-instructions-document"]'));
		assert.ok(runCommandSnippet().includes('app.commands.executeCommandById("miyo-tomo-hashi:execute-instructions-document")'));
	});

	it("wait for the rendered preview inside .hashi-execution-modal", () => {
		assert.ok(previewShownSnippet().includes('".modal-container .hashi-execution-modal .hashi-execution-modal-body"'));
	});

	// Hashi keeps the class on the modal through every view; only its summary has the stats line (summaryView.ts:59-60).
	it("tell Hashi's summary (its stats line) from the preview and from no Hashi modal", () => {
		const stateIn = (modals) => {
			const asked = [];
			const document = { querySelectorAll: (selector) => (asked.push(selector), modals) };
			return [new Function("document", `return (${previewStateSnippet()});`)(document), asked];
		};
		const modal = (children) => ({ querySelector: (selector) => (children.includes(selector) ? {} : null) });
		assert.deepEqual(stateIn([]), ["closed", [".modal-container .hashi-execution-modal"]]);
		assert.equal(stateIn([modal([".hashi-execution-modal-body"])])[0], "open");
		assert.equal(stateIn([modal([])])[0], "open");
		assert.equal(stateIn([modal([".hashi-execution-modal-stats"])])[0], "summary");
		assert.equal(stateIn([modal([".hashi-execution-modal-stats"]), modal([".hashi-execution-modal-body"])])[0], "open");
	});
});

describe("run: the Hashi install", () => {
	it("installs Hashi after the builder and before Obsidian starts, and needs its minAppVersion", async () => {
		const t = setup({ shots: ALL, overrides: { fetch: fakeHashiFetch({ manifest: { minAppVersion: "1.14.4" } }) } });
		assert.equal(await run(["--only", "hashi"], t.deps), 0);
		assert.deepEqual(t.calls.withObsidian[0].hashiFiles, ["data.json", "main.js", "manifest.json", "styles.css"]);
		assert.equal(t.calls.withObsidian[0].options.minAppVersion, "1.14.4");
		assert.equal(t.calls.withObsidian[0].profileWritten, true);
	});

	it("prints the version of the downloaded manifest.json between the pictures and the summary", async () => {
		const t = setup({ shots: ALL, overrides: { fetch: fakeHashiFetch({ manifest: { version: "0.99.1" } }) } });
		assert.equal(await run(["--only", "alpha,hashi"], t.deps), 0);
		assert.deepEqual(t.out, ["✓ alpha → docs/images/alpha.png", "vault unchanged", "✓ hashi → docs/images/hashi.png", "Hashi 0.99.1", "2 written, 0 failed in 12.3 s"]);
	});

	it("never calls fetch, installs nothing and needs no minimum when no selected picture needs Hashi", async () => {
		const fetch = fakeHashiFetch();
		const t = setup({ shots: ALL, overrides: { fetch } });
		assert.equal(await run(["--only", "alpha,gamma"], t.deps), 0);
		assert.equal(fetch.calls.length, 0);
		assert.equal(t.calls.withObsidian[0].hashiFiles, null);
		assert.equal(t.calls.withObsidian[0].options.minAppVersion, null);
		assert.equal(t.out.some((line) => line.startsWith("Hashi")), false);
	});

	it("fails only the Hashi picture when an asset fetch fails; the others are taken", async () => {
		const t = setup({ shots: ALL, overrides: { fetch: fakeHashiFetch({ reject: { "styles.css": "getaddrinfo ENOTFOUND github.com" } }) } });
		const before = existingImage(t, "hashi");
		assert.equal(await run([], t.deps), 1);
		assert.deepEqual(t.out, [
			"✓ alpha → docs/images/alpha.png",
			"✓ beta → docs/images/beta.png",
			"✓ gamma → docs/images/gamma.png",
			"✗ hashi: Hashi could not be installed: styles.css: getaddrinfo ENOTFOUND github.com",
			"3 written, 1 failed in 12.3 s",
		]);
		assert.equal(readFileSync(t.image("hashi"), "utf8"), before);
		assert.equal(t.calls.withObsidian[0].options.minAppVersion, null);
		assert.equal(t.calls.withObsidian[0].hashiFiles, null);
		assert.deepEqual(t.err, []);
		assert.equal(t.page.log.includes("run-command"), false);
	});

	it("fails only the Hashi picture when an asset takes longer than the timeout", async () => {
		const t = setup({ shots: ALL, overrides: { fetch: fakeHashiFetch({ hang: ["main.js"] }), hashiFetchTimeoutMs: 20 } });
		assert.equal(await run([], t.deps), 1);
		assert.equal(t.out[3], "✗ hashi: Hashi could not be installed: main.js: no answer within 20 ms");
		assert.equal(t.out.at(-1), "3 written, 1 failed in 12.3 s");
	});

	it("gives every asset 30 s unless told otherwise", async () => {
		const seen = [];
		const realTimeout = AbortSignal.timeout;
		AbortSignal.timeout = (ms) => (seen.push(ms), realTimeout.call(AbortSignal, ms));
		try {
			const t = setup({ shots: ALL, overrides: { fetch: fakeHashiFetch() } });
			await run(["--only", "hashi"], t.deps);
		} finally {
			AbortSignal.timeout = realTimeout;
		}
		assert.deepEqual(seen, [30_000, 30_000, 30_000]);
	});

	it("fails only the Hashi picture, clearly, on a malformed minAppVersion, and asks Obsidian for no minimum", async () => {
		const t = setup({ shots: ALL, overrides: { fetch: fakeHashiFetch({ manifest: { minAppVersion: "1.x" } }) } });
		assert.equal(await run([], t.deps), 1);
		assert.equal(t.out[3], '✗ hashi: Hashi could not be installed: manifest.json: no usable "minAppVersion" ("1.x")');
		assert.equal(t.out.at(-1), "3 written, 1 failed in 12.3 s");
		assert.equal(t.calls.withObsidian[0].options.minAppVersion, null);
	});

	it("fails only the Hashi picture when the command is not registered within the step timeout", async () => {
		const t = setup({ shots: ALL, page: fakePage({ hashi: { registered: false } }), overrides: { fetch: fakeHashiFetch(), stepTimeoutMs: 30 } });
		assert.equal(await run([], t.deps), 1);
		assert.equal(t.out[3], "✗ hashi: Timed out after 30 ms waiting for the command miyo-tomo-hashi:execute-instructions-document (Hashi did not load)");
		assert.deepEqual(t.out.slice(0, 3), ["✓ alpha → docs/images/alpha.png", "✓ beta → docs/images/beta.png", "✓ gamma → docs/images/gamma.png"]);
		assert.equal(t.out.at(-1), "3 written, 1 failed in 12.3 s");
		assert.equal(t.page.log.includes("run-command"), false);
		assert.equal(t.page.log.includes(`open:${INSTRUCTIONS}`), false);
	});

	it("stops the downloads and writes nothing more on an interrupt during the download", async () => {
		const download = fakeHashiFetch({ hang: ["styles.css"] });
		const t = setup({
			shots: ALL,
			overrides: {
				fetch: async (url, init) => {
					if (url.endsWith("styles.css")) setImmediate(() => t.proc.emit("SIGINT", "SIGINT"));
					return download(url, init);
				},
			},
		});
		assert.equal(await run(["--only", "hashi"], t.deps), 1);
		assert.deepEqual(download.calls.map((call) => call.init.signal.aborted), [true, true, true]);
		assert.deepEqual(t.err, ["styles.css: the run was interrupted"]);
		assert.equal(existsSync(t.root()), false);
		assert.deepEqual(t.calls.withObsidian, []);
		assert.deepEqual(t.out, []);
	});

	it("does not bring the removed root back when the interrupt comes after the last asset arrived", async () => {
		const download = fakeHashiFetch();
		const t = setup({
			shots: ALL,
			overrides: {
				fetch: async (url, init) => {
					const response = await download(url, init);
					if (download.calls.length === HASHI_ASSETS.length) t.proc.emit("SIGINT", "SIGINT");
					return response;
				},
			},
		});
		assert.equal(await run(["--only", "hashi"], t.deps), 1);
		assert.deepEqual(t.err, ["not installed: the run was interrupted"]);
		assert.equal(existsSync(t.root()), false);
		assert.deepEqual(t.calls.withObsidian, []);
	});

	it("removes the whole root on an interrupt during the download", async () => {
		const seen = {};
		const download = fakeHashiFetch();
		const t = setup({
			shots: ALL,
			overrides: {
				fetch: async (url, init) => {
					if (seen.rootAfter === undefined) {
						t.proc.emit("SIGINT", "SIGINT");
						seen.rootAfter = existsSync(t.root());
					}
					return download(url, init);
				},
			},
		});
		await run(["--only", "hashi"], t.deps).catch(() => undefined);
		assert.deepEqual(seen, { rootAfter: false });
		assert.deepEqual(t.calls.syncRemoved, [t.root()]);
	});
});

describe("run: the Hashi preview picture", () => {
	const hashiRun = (page, overrides = {}) => setup({ shots: ALL, page, overrides: { fetch: fakeHashiFetch(), ...overrides } });

	it("takes it as command registered → open the instructions → run the command → wait for the preview → normalise → probe → capture → Escape (summary) → Escape (closed)", async () => {
		const t = hashiRun(fakePage());
		assert.equal(await run(["--only", "hashi"], t.deps), 0);
		assert.deepEqual(t.page.log, [
			"close",
			"command?",
			`open:${INSTRUCTIONS}`,
			`shown?:${INSTRUCTIONS}`,
			"run-command",
			"preview?",
			"viewport:1200x900@1",
			"light",
			"clean",
			"mouse:mouseMoved:1,1",
			"probe:modal",
			`capture:png:${JSON.stringify({ ...MODAL_RECT, scale: 1 })}`,
			"key:keyDown:Escape",
			"key:keyUp:Escape",
			"state?",
			"key:keyDown:Escape",
			"key:keyUp:Escape",
			"state?",
			"clear",
		]);
		assert.deepEqual(readFileSync(t.image("hashi")), png("the hashi preview"));
	});

	it("says vault unchanged when no file outside .obsidian/ changed, also when Obsidian wrote inside it", async () => {
		const t = hashiRun(fakePage({ hashi: { onCommand: () => touch(path.join(t.vault(), ".obsidian", "workspace.json")) } }));
		assert.equal(await run(["--only", "hashi"], t.deps), 0);
		assert.deepEqual(t.out.slice(0, 2), ["vault unchanged", "✓ hashi → docs/images/hashi.png"]);
	});

	// One test per moment a write could happen: each fails if the snapshot were taken later or the compare earlier.
	for (const [moment, hook] of [
		["while the instructions open", "onOpen"],
		["when the command runs", "onCommand"],
		["when Escape closes the preview", "onEscape"],
	]) {
		it(`fails the picture with the path of a note that changed ${moment}, and leaves its file alone`, async () => {
			const t = hashiRun(fakePage({ hashi: { [hook]: (opened = INSTRUCTIONS) => opened === INSTRUCTIONS && touch(path.join(t.vault(), DOCUMENTS.doc_b)) } }));
			const before = existingImage(t, "hashi");
			assert.equal(await run(["--only", "hashi,gamma"], t.deps), 1);
			assert.deepEqual(t.out, ["✓ gamma → docs/images/gamma.png", "✗ hashi: The Hashi preview changed the demo vault: 100 Inbox/b.md", "Hashi 0.33.4", "1 written, 1 failed in 12.3 s"]);
			assert.equal(readFileSync(t.image("hashi"), "utf8"), before);
			assert.deepEqual(t.imageFiles(), ["gamma.png", "hashi.png"]);
		});
	}

	it("names every changed path, also a file Hashi added", async () => {
		const t = hashiRun(
			fakePage({
				hashi: {
					onCommand: () => {
						touch(path.join(t.vault(), DOCUMENTS.doc_c));
						touch(path.join(t.vault(), "100 Inbox/run.log"));
					},
				},
			}),
		);
		assert.equal(await run(["--only", "hashi"], t.deps), 1);
		assert.equal(t.out[0], "✗ hashi: The Hashi preview changed the demo vault: 100 Inbox/c.md, 100 Inbox/run.log");
		assert.equal(t.out.includes("vault unchanged"), false);
	});

	it("clicks nothing but the close buttons of leftover dialogs, and presses no key but Escape", async () => {
		const t = hashiRun(fakePage());
		assert.equal(await run([], t.deps), 0);
		assert.ok(t.page.evaluated.includes(runCommandSnippet()));
		const clicking = [...new Set(t.page.evaluated.filter((snippet) => /click|dispatchEvent|\.submit\(|requestSubmit/i.test(snippet)))];
		assert.deepEqual(clicking, [closeOverlaysSnippet()]);
		assert.ok(closeOverlaysSnippet().includes('".modal-container .modal-close-button"'));
		for (const snippet of new Set(t.page.evaluated)) {
			const rest = snippet.replaceAll("executeCommandById", "").replaceAll(HASHI_COMMAND, "");
			assert.doesNotMatch(rest, /execute|proceed|mod-cta|apply/i, snippet);
		}
		// Escape on the preview cancels it into the summary, Escape there closes it: two presses, never a third.
		assert.deepEqual(t.page.keys.map((key) => `${key.type}:${key.key}`), ["keyDown:Escape", "keyUp:Escape", "keyDown:Escape", "keyUp:Escape"]);
		assert.deepEqual([...new Set(t.page.log.filter((entry) => /^(key|mouse):/.test(entry)))], ["mouse:mouseMoved:1,1", "key:keyDown:Escape", "key:keyUp:Escape"]);
	});

	it("presses Escape once when that alone leaves no Hashi modal", async () => {
		const t = hashiRun(fakePage({ hashi: { preview: false } }), { stepTimeoutMs: 30 });
		assert.equal(await run(["--only", "hashi"], t.deps), 1);
		assert.deepEqual(t.page.keys.map((key) => `${key.type}:${key.key}`), ["keyDown:Escape", "keyUp:Escape"]);
	});

	it("fails the picture after two Escapes when Hashi's summary does not close, and writes no file", async () => {
		const t = hashiRun(fakePage({ hashi: { summaryCloses: false } }), { stepTimeoutMs: 30 });
		assert.equal(await run(["--only", "hashi"], t.deps), 1);
		assert.equal(t.out[0], "✗ hashi: Timed out after 30 ms waiting for the Hashi preview to close on Escape");
		assert.deepEqual(t.page.keys.map((key) => `${key.type}:${key.key}`), ["keyDown:Escape", "keyUp:Escape", "keyDown:Escape", "keyUp:Escape"]);
		assert.deepEqual(t.imageFiles(), []);
	});

	it("still compares the vault when the preview does not close, and reports a change next to that", async () => {
		for (const stuck of [{ escapeCloses: false }, { summaryCloses: false }]) {
			const t = hashiRun(fakePage({ hashi: { ...stuck, onCommand: () => touch(path.join(t.vault(), DOCUMENTS.doc_a)) } }), { stepTimeoutMs: 30 });
			assert.equal(await run(["--only", "hashi"], t.deps), 1);
			assert.equal(t.out[0], "✗ hashi: Timed out after 30 ms waiting for the Hashi preview to close on Escape; The Hashi preview changed the demo vault: 100 Inbox/a.md");
			assert.equal(t.out.includes("vault unchanged"), false);
			assert.deepEqual(t.imageFiles(), []);
		}
	});

	it("fails the picture when the preview does not come up, and still presses Escape", async () => {
		const t = hashiRun(fakePage({ hashi: { preview: false } }), { stepTimeoutMs: 30 });
		assert.equal(await run(["--only", "hashi,gamma"], t.deps), 1);
		assert.deepEqual(t.out.slice(0, 3), ["✓ gamma → docs/images/gamma.png", "vault unchanged", "✗ hashi: Timed out after 30 ms waiting for the Hashi preview (.hashi-execution-modal)"]);
		assert.equal(t.page.log.filter((entry) => entry.startsWith("capture")).length, 1);
		assert.ok(t.page.log.indexOf("key:keyDown:Escape") > t.page.log.indexOf("run-command"));
	});

	it("closes the preview with Escape when the capture fails, and reports the capture's reason", async () => {
		const t = hashiRun(fakePage({ captureError: { modal: "Page.captureScreenshot timed out after 20000 ms" } }));
		const before = existingImage(t, "hashi");
		assert.equal(await run(["--only", "hashi,gamma"], t.deps), 1);
		assert.deepEqual(t.out.slice(0, 3), ["✓ gamma → docs/images/gamma.png", "vault unchanged", "✗ hashi: Page.captureScreenshot timed out after 20000 ms"]);
		assert.equal(readFileSync(t.image("hashi"), "utf8"), before);
		assert.deepEqual(t.page.log.slice(t.page.log.indexOf("probe:modal") + 1), [
			`capture:png:${JSON.stringify({ ...MODAL_RECT, scale: 1 })}`,
			"key:keyDown:Escape",
			"key:keyUp:Escape",
			"state?",
			"key:keyDown:Escape",
			"key:keyUp:Escape",
			"state?",
			"clear",
		]);
		assert.deepEqual(readFileSync(t.image("gamma")), png("gamma"));
	});

	it("reports a changed vault next to the reason of a capture that failed", async () => {
		const t = hashiRun(fakePage({ captureError: { modal: "no screenshot" }, hashi: { onCommand: () => touch(path.join(t.vault(), DOCUMENTS.doc_a)) } }));
		assert.equal(await run(["--only", "hashi"], t.deps), 1);
		assert.equal(t.out[0], "✗ hashi: no screenshot; The Hashi preview changed the demo vault: 100 Inbox/a.md");
	});

	it("fails the picture when Escape does not close the preview, and writes no file", async () => {
		const t = hashiRun(fakePage({ hashi: { escapeCloses: false } }), { stepTimeoutMs: 30 });
		assert.equal(await run(["--only", "hashi"], t.deps), 1);
		assert.equal(t.out[0], "✗ hashi: Timed out after 30 ms waiting for the Hashi preview to close on Escape");
		assert.deepEqual(t.imageFiles(), []);
	});

	it("fails the picture when the preview's region is missing", async () => {
		const t = hashiRun(fakePage({ hashi: { probe: { found: false, rect: { x: 0, y: 0, width: 0, height: 0 }, overflow: 0 } } }));
		assert.equal(await run(["--only", "hashi"], t.deps), 1);
		assert.deepEqual(t.out.slice(0, 2), ["vault unchanged", '✗ hashi: Region "modal" not found']);
		assert.ok(t.page.log.includes("key:keyDown:Escape"));
	});

	it("fails the picture when the vault has no instructions document", async () => {
		const t = hashiRun(fakePage({ absent: [INSTRUCTIONS] }));
		assert.equal(await run(["--only", "hashi"], t.deps), 1);
		assert.deepEqual(t.out.slice(0, 2), ["vault unchanged", `✗ hashi: No note at ${INSTRUCTIONS} in the demo vault`]);
		assert.equal(t.page.log.includes("run-command"), false);
	});
});
