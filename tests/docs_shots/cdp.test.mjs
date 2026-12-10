// cdp.test.mjs — pins the docs-shots CDP layer without an Obsidian: the
// client's request/response matching over a fake transport, target discovery
// and picking, and the waitFor polling helper.
import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { CdpClient, listTargets, pickWorkspaceTarget, showsVaultChooser } from "../../scripts/docs-shots/lib/cdp.mjs";
import { waitFor } from "../../scripts/docs-shots/lib/wait.mjs";

function fakeTransport() {
	let onMessage = () => undefined;
	let onClose = () => undefined;
	const transport = {
		sent: [],
		closed: false,
		send: (text) => void transport.sent.push(JSON.parse(text)),
		onMessage: (callback) => void (onMessage = callback),
		onClose: (callback) => void (onClose = callback),
		close: () => void (transport.closed = true),
		reply: (message) => onMessage(JSON.stringify(message)),
		raw: (text) => onMessage(text),
		drop: (reason) => onClose(reason),
	};
	return transport;
}

describe("CdpClient", () => {
	it("resolves the call whose id the reply carries", async () => {
		const t = fakeTransport();
		const client = new CdpClient(t);
		const first = client.send("A.one");
		const second = client.send("B.two", { x: 1 });
		assert.deepEqual(t.sent, [
			{ id: 1, method: "A.one" },
			{ id: 2, method: "B.two", params: { x: 1 } },
		]);
		t.reply({ method: "Some.event", params: {} });
		t.raw("not json");
		t.reply({ id: 99, result: "nobody asked" });
		t.reply({ id: 2, result: "two" });
		t.reply({ id: 1, result: "one" });
		assert.equal(await second, "two");
		assert.equal(await first, "one");
	});

	it("rejects on an error reply", async () => {
		const t = fakeTransport();
		const call = new CdpClient(t).send("A.fail");
		t.reply({ id: 1, error: { message: "nope" } });
		await assert.rejects(call, { message: "A.fail failed: nope" });
	});

	it("rejects a call that gets no reply in time, and ignores its late reply", async (context) => {
		context.mock.timers.enable({ apis: ["setTimeout"] });
		const t = fakeTransport();
		const call = new CdpClient(t).send("A.slow", undefined, 1_000);
		const assertion = assert.rejects(call, { message: "A.slow timed out after 1000 ms" });
		context.mock.timers.tick(999);
		context.mock.timers.tick(1);
		await assertion;
		t.reply({ id: 1, result: "too late" });
	});

	it("rejects when the transport cannot send", async () => {
		const t = fakeTransport();
		t.send = () => {
			throw new Error("socket gone");
		};
		await assert.rejects(new CdpClient(t).send("A.unsent"), { message: "A.unsent: send failed: socket gone" });
	});

	it("rejects pending calls on close() and refuses new ones", async () => {
		const t = fakeTransport();
		const client = new CdpClient(t);
		const pending = client.send("A.pending");
		client.close();
		assert.equal(t.closed, true);
		await assert.rejects(pending, { message: "A.pending: CDP client closed" });
		await assert.rejects(client.send("A.later"), { message: "A.later: CDP client closed" });
		assert.equal(t.sent.length, 1);
	});

	it("rejects pending calls when the socket closes", async () => {
		const t = fakeTransport();
		const client = new CdpClient(t);
		const pending = client.send("A.pending");
		t.drop("code 1006");
		await assert.rejects(pending, { message: "A.pending: CDP socket closed: code 1006" });
		await assert.rejects(client.send("A.later"), { message: "A.later: CDP socket closed: code 1006" });
	});

	it("evaluate returns the value and throws on exceptionDetails", async () => {
		const t = fakeTransport();
		const client = new CdpClient(t);
		const ok = client.evaluate("1 + 1");
		assert.deepEqual(t.sent[0], {
			id: 1,
			method: "Runtime.evaluate",
			params: { expression: "1 + 1", awaitPromise: true, returnByValue: true },
		});
		t.reply({ id: 1, result: { result: { type: "number", value: 2 } } });
		assert.equal(await ok, 2);
		const bad = client.evaluate("app.nope()");
		t.reply({
			id: 2,
			result: { result: { type: "object" }, exceptionDetails: { exception: { description: "TypeError: app.nope is not a function" } } },
		});
		await assert.rejects(bad, { message: "Evaluation failed: TypeError: app.nope is not a function" });
	});
});

describe("CDP targets", () => {
	const target = (url, type = "page", ws = true) => ({
		id: url,
		type,
		title: "",
		url,
		...(ws ? { webSocketDebuggerUrl: `ws://127.0.0.1/${url}` } : {}),
	});
	const starter = target("app://obsidian.md/starter.html");
	const devtools = target("devtools://devtools/bundled/inspector.html");
	const worker = target("app://obsidian.md/worker.js", "service_worker");
	const workspace = target("app://obsidian.md/index.html");

	it("picks the vault window, skipping the vault chooser, devtools, workers and targets without a socket", () => {
		const socketless = target("app://obsidian.md/index.html", "page", false);
		assert.equal(pickWorkspaceTarget([starter, devtools, worker, socketless, workspace]), workspace);
		assert.equal(pickWorkspaceTarget([starter, devtools, worker]), null);
	});

	it("detects the vault chooser", () => {
		assert.equal(showsVaultChooser([devtools, starter]), true);
		assert.equal(showsVaultChooser([workspace, devtools]), false);
	});

	it("lists the targets of the local debug port", async (context) => {
		const fetched = context.mock.method(globalThis, "fetch", async () => new Response(JSON.stringify([workspace]), { status: 200 }));
		assert.deepEqual(await listTargets(9333), [workspace]);
		assert.equal(String(fetched.mock.calls[0].arguments[0]), "http://127.0.0.1:9333/json/list");
		assert.ok(fetched.mock.calls[0].arguments[1].signal instanceof AbortSignal);
	});

	it("rejects when the debug port does not answer 200", async (context) => {
		context.mock.method(globalThis, "fetch", async () => new Response("", { status: 500 }));
		await assert.rejects(listTargets(9333), { message: "/json/list answered HTTP 500" });
	});
});

describe("waitFor", () => {
	it("returns the first truthy value", async () => {
		const values = [null, false, undefined, "ready", "later"];
		let calls = 0;
		const probe = async () => {
			calls += 1;
			return values.shift();
		};
		assert.equal(await waitFor(probe, { timeoutMs: 1_000, intervalMs: 1, what: "x" }), "ready");
		assert.equal(calls, 4);
	});

	it("times out naming what it waited for", async () => {
		await assert.rejects(waitFor(async () => null, { timeoutMs: 20, intervalMs: 5, what: "workspace layout ready" }), {
			message: "Timed out after 20 ms waiting for workspace layout ready",
		});
	});

	it("stops at once when the probe throws", async () => {
		let calls = 0;
		const probe = async () => {
			calls += 1;
			throw new Error("Obsidian exited during start");
		};
		await assert.rejects(waitFor(probe, { timeoutMs: 1_000, what: "x" }), { message: "Obsidian exited during start" });
		assert.equal(calls, 1);
	});
});
