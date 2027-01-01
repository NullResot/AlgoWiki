import test from "node:test";
import assert from "node:assert/strict";
import { starterCheck, starterTracks } from "../src/content/starterTasks.js";
import { lastWarmup, rememberWarmup, starterRoute } from "../src/utils/training.js";

test("the resume link stores only a track and task id per browser identity", () => {
  const old = globalThis.localStorage;
  const rows = new Map();
  try {
    globalThis.localStorage = {
      getItem: (key) => rows.get(key),
      setItem: (key, value) => rows.set(key, value),
      removeItem: (key) => rows.delete(key),
    };
    const task = starterTracks.basics.tasks[1];
    rememberWarmup(null, "basics", task);
    assert.deepEqual(lastWarmup(null), { level: "basics", id: task.id });
    assert.deepEqual(JSON.parse([...rows.values()][0]), { level: "basics", id: task.id });
    assert.equal(lastWarmup(10), null);
    rememberWarmup(10, "start", { id: "other" });
    assert.equal(lastWarmup(10), null);
    rememberWarmup(null, null, null);
    assert.equal(lastWarmup(null), null);
    globalThis.localStorage = null;
    assert.doesNotThrow(() => rememberWarmup(10, "basics", task));
    assert.equal(lastWarmup(10), null);
  } finally {
    if (old === undefined) delete globalThis.localStorage;
    else globalThis.localStorage = old;
  }
});

test("both tracks have distinct tasks with working question and hint data", () => {
  const ids = new Set();
  for (const [level, track] of Object.entries(starterTracks)) {
    assert.equal(track.tasks.length, 3);
    for (const task of track.tasks) {
      assert.match(task.id, /^P\d+$/);
      assert.equal(ids.has(task.id), false);
      ids.add(task.id);
      assert.ok(task.goal && task.question && task.explanation && task.boundary && task.hint);
      assert.deepEqual(starterRoute(level, task.id), { name: "training", params: { level }, query: { task: task.id } });
      assert.equal(starterCheck(task.answer, task), "correct");
      assert.equal(starterCheck(String(task.answer + 1), task), "retry");
    }
    assert.deepEqual(starterRoute(level).query, {});
  }
});

test("self-checks handle zero, phone keyboards, and invalid input without submitting code", () => {
  const [a, b] = starterTracks.start.tasks;
  assert.equal(starterCheck(" ５ ", a), "correct");
  assert.equal(starterCheck("0", b), "correct");
  for (const raw of ["", " ", null, "0x5", "5.0", "５ ６", "-5", "5e0", "console.log(5)"]) {
    assert.equal(starterCheck(raw, a), "invalid");
  }
});

test("the six warm-ups have the intended answers", () => {
  const expected = [
    7 - 2, Number(4 % 2 === 0 && 4 > 4 && 4 <= 12), Math.floor(Math.log2(9)) + 1,
    [136, 138, 142].filter((value) => value <= 138).length, 7 - Math.ceil(8 / 3), (70 + 300 - 156) % 100,
  ];
  const tasks = [...starterTracks.start.tasks, ...starterTracks.basics.tasks];
  assert.deepEqual(tasks.map((task) => task.answer), expected);
});
