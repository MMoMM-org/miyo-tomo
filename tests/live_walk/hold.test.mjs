// version: 0.1.0
// hold.test.mjs — pins hold.mjs (spec 051, walk.mjs run --hold): the wait
// ends on Enter or on the Ctrl-C byte, ignores other keys, needs a TTY and
// gives the terminal its mode back on every path. The stream is a fake.
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { test } from "node:test";

import { waitForOwner } from "../../scripts/live-walk/lib/hold.mjs";

function fakeStdin({ isTTY = true, raw = false } = {}) {
	const stream = new EventEmitter();
	stream.isTTY = isTTY;
	stream.isRaw = raw;
	stream.modes = [];
	stream.paused = true;
	stream.setRawMode = (mode) => {
		stream.modes.push(mode);
		stream.isRaw = mode;
		return stream;
	};
	stream.resume = () => {
		stream.paused = false;
		return stream;
	};
	stream.pause = () => {
		stream.paused = true;
		return stream;
	};
	return stream;
}

const settled = async (promise) => {
	let state = "pending";
	promise.then(() => (state = "resolved"), () => (state = "rejected"));
	await new Promise((resolve) => setImmediate(resolve));
	return state;
};

test("Enter ends the wait and gives the terminal its mode back", async () => {
	const stdin = fakeStdin();
	const wait = waitForOwner(stdin);
	assert.deepEqual(stdin.modes, [true]);
	assert.equal(stdin.paused, false);
	stdin.emit("data", Buffer.from("\r"));
	assert.equal(await wait, "enter");
	assert.deepEqual(stdin.modes, [true, false]);
	assert.equal(stdin.paused, true);
	assert.equal(stdin.listenerCount("data"), 0);
});

test("a line feed ends the wait like Enter", async () => {
	const stdin = fakeStdin();
	const wait = waitForOwner(stdin);
	stdin.emit("data", Buffer.from("\n"));
	assert.equal(await wait, "enter");
});

test("the Ctrl-C byte ends the wait (raw mode: no SIGINT) and restores the mode", async () => {
	const stdin = fakeStdin();
	const wait = waitForOwner(stdin);
	stdin.emit("data", Buffer.from([0x03]));
	assert.equal(await wait, "ctrl-c");
	assert.deepEqual(stdin.modes, [true, false]);
	assert.equal(stdin.listenerCount("data"), 0);
});

test("other keys do not end the wait", async () => {
	const stdin = fakeStdin();
	const wait = waitForOwner(stdin);
	stdin.emit("data", Buffer.from("q"));
	stdin.emit("data", Buffer.from(" "));
	assert.equal(await settled(wait), "pending");
	stdin.emit("data", Buffer.from("\r"));
	assert.equal(await wait, "enter");
});

test("a stream error ends the wait with that error and restores the mode", async () => {
	const stdin = fakeStdin();
	const wait = waitForOwner(stdin);
	stdin.emit("error", new Error("EIO"));
	await assert.rejects(wait, /EIO/);
	assert.deepEqual(stdin.modes, [true, false]);
	assert.equal(stdin.listenerCount("error"), 0);
});

test("a terminal that was already raw stays raw afterwards", async () => {
	const stdin = fakeStdin({ raw: true });
	const wait = waitForOwner(stdin);
	stdin.emit("data", Buffer.from("\r"));
	await wait;
	assert.deepEqual(stdin.modes, [true, true]);
});

test("a stdin that is not a TTY is refused before anything waits", async () => {
	const stdin = fakeStdin({ isTTY: false });
	await assert.rejects(waitForOwner(stdin), /not a terminal/);
	assert.deepEqual(stdin.modes, []);
});
