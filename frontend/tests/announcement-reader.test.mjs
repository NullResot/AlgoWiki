import assert from "node:assert/strict";
import test from "node:test";
import api from "../src/services/api.js";
import { readAnnouncements } from "../src/services/announcementReader.js";

test("the home and banner share only a pending read for the same viewer", async t => {
  const requests = [];
  t.mock.method(api, "get", () => new Promise((resolve, reject) => requests.push({ resolve, reject })));
  const guest = { isAuthenticated: false };
  const member = id => ({ isAuthenticated: true, user: { id } });
  const a = readAnnouncements(guest, true);
  assert.equal(a, readAnnouncements(guest, true));
  const b = readAnnouncements(member(1), true);
  assert.notEqual(b, a);
  const c = readAnnouncements(member(2), true);
  assert.notEqual(b, c);
  requests[0].resolve({ data: {} });
  await a;
  assert.equal(c, readAnnouncements(member(2), false));
  requests[1].resolve({ data: { news: ["one"] } });
  requests[2].resolve({ data: { news: ["two"] } });
  assert.deepEqual((await b).news, ["one"]);
  assert.deepEqual((await c).news, ["two"]);
  const next = readAnnouncements(member(2), true);
  assert.notEqual(next, c);
  requests[3].reject(new Error("offline"));
  await assert.rejects(next, /offline/);
  const retry = readAnnouncements(member(2), true);
  requests[4].resolve({ data: { news: [] } });
  assert.deepEqual((await retry).news, []);
});

test("a missing reader endpoint falls back to existing reads, permissions and throttling do not", async t => {
  const calls = [];
  let status = 404;
  t.mock.method(api, "get", async path => {
    calls.push(path);
    if (path.endsWith("/reader/")) throw Object.assign(new Error("reader"), { response: { status } });
    return { data: path };
  });
  const data = await readAnnouncements({}, false);
  assert.equal(data.candidate, "/announcements/popup-candidate/");
  assert.equal(data.banner, "/announcements/banner/");
  assert.equal(calls.length, 3);
  for (status of [403, 429, 503]) await assert.rejects(readAnnouncements({}, true), /reader/);
  assert.equal(calls.length, 6);
});
