// version: 0.1.2
// hold.test.mjs — pins hold.mjs (spec 051, walk.mjs run --hold): the wait
// ends on Enter or on the Ctrl-C byte, ignores other keys, needs a TTY and
// gives the terminal its mode back on every path; type-ahead (keys pressed
// before the hold, delivered when the stream resumes) never ends it. The
// stream and the settle timer are fakes.
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { test } from "node:test";

import { waitForOwner } from "../../scripts/live-walk/lib/hold.mjs";

function fakeStdin({ isTTY = true, raw = false, typeAhead = null } = {}) {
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
		// What the terminal buffered while nobody read: it arrives as soon as the stream flows.
		if (typeAhead) stream.emit("data", Buffer.from(typeAhead));
		return stream;
	};
	stream.pause = () => {
		stream.paused = true;
		return stream;
	};
	return stream;
}

/** A settle timer the test fires by hand; `fire()` ends the type-ahead window. */
function fakeTimer() {
	const timer = { calls: [], cancelled: 0 };
	timer.schedule = (fn, ms) => {
		timer.calls.push(ms);
		timer.fire = fn;
		return () => (timer.cancelled += 1);
	};
	return timer;
}

/** The wait with its type-ahead window already over. */
function waitSettled(stdin) {
	const timer = fakeTimer();
	const wait = waitForOwner(stdin, { schedule: timer.schedule });
	timer.fire?.();
	return wait;
}

const settled = async (promise) => {
	let state = "pending";
	promise.then(() => (state = "resolved"), () => (state = "rejected"));
	await new Promise((resolve) => setImmediate(resolve));
	return state;
};

test("Enter ends the wait and gives the terminal its mode back", async () => {
	const stdin = fakeStdin();
	const wait = waitSettled(stdin);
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
	const wait = waitSettled(stdin);
	stdin.emit("data", Buffer.from("\n"));
	assert.equal(await wait, "enter");
});

test("the Ctrl-C byte ends the wait (raw mode: no SIGINT) and restores the mode", async () => {
	const stdin = fakeStdin();
	const wait = waitSettled(stdin);
	stdin.emit("data", Buffer.from([0x03]));
	assert.equal(await wait, "ctrl-c");
	assert.deepEqual(stdin.modes, [true, false]);
	assert.equal(stdin.listenerCount("data"), 0);
});

test("other keys do not end the wait", async () => {
	const stdin = fakeStdin();
	const wait = waitSettled(stdin);
	stdin.emit("data", Buffer.from("q"));
	stdin.emit("data", Buffer.from(" "));
	assert.equal(await settled(wait), "pending");
	stdin.emit("data", Buffer.from("\r"));
	assert.equal(await wait, "enter");
});

test("a stream error ends the wait with that error and restores the mode", async () => {
	const stdin = fakeStdin();
	const wait = waitSettled(stdin);
	stdin.emit("error", new Error("EIO"));
	await assert.rejects(wait, /EIO/);
	assert.deepEqual(stdin.modes, [true, false]);
	assert.equal(stdin.listenerCount("error"), 0);
});

test("a terminal that was already raw stays raw afterwards", async () => {
	const stdin = fakeStdin({ raw: true });
	const wait = waitSettled(stdin);
	stdin.emit("data", Buffer.from("\r"));
	await wait;
	assert.deepEqual(stdin.modes, [true, true]);
});

test("a stdin that is not a TTY is refused before anything waits", async () => {
	const stdin = fakeStdin({ isTTY: false });
	await assert.rejects(waitSettled(stdin), /not a terminal/);
	assert.deepEqual(stdin.modes, []);
});

test("type-ahead delivered when the wait starts never ends it, Enter or Ctrl-C byte alike", async () => {
	for (const typed of ["\r", "abc\n", "\u0003"]) {
		const stdin = fakeStdin({ typeAhead: typed });
		const timer = fakeTimer();
		const wait = waitForOwner(stdin, { schedule: timer.schedule });
		assert.deepEqual(timer.calls, [250], JSON.stringify(typed));
		stdin.emit("data", Buffer.from("\r"));                    // still inside the window
		assert.equal(await settled(wait), "pending", JSON.stringify(typed));
		timer.fire();
		stdin.emit("data", Buffer.from("\r"));
		assert.equal(await wait, "enter");
		assert.deepEqual(stdin.modes, [true, false]);
	}
});

test("the settle timer is cancelled when the wait ends on an error inside the window", async () => {
	const stdin = fakeStdin();
	const timer = fakeTimer();
	const wait = waitForOwner(stdin, { schedule: timer.schedule });
	stdin.emit("error", new Error("EIO"));
	await assert.rejects(wait, /EIO/);
	assert.equal(timer.cancelled, 1);
});

for (const event of ["end", "close"]) {
	test(`stdin '${event}' ends the wait like Enter, so the teardown and the report still run`, async () => {
		const stdin = fakeStdin();
		const wait = waitSettled(stdin);
		stdin.emit(event);
		assert.equal(await wait, "stdin closed");
		assert.deepEqual(stdin.modes, [true, false]);
		for (const name of ["data", "error", "end", "close"]) assert.equal(stdin.listenerCount(name), 0, name);
	});
}
