import test from "node:test";
import assert from "node:assert/strict";
import { prepareAssetRecovery } from "../src/utils/assetRecovery.js";

function harness(path = "/", online = true) {
  const callbacks = {}, visits = [], warnings = [];
  const current = new URL(path, "https://example.test");
  const location = {
    origin: current.origin, href: current.href,
    assign: url => visits.push(["assign", url]),
    replace: url => visits.push(["replace", url]),
    reload: () => visits.push(["reload"]),
  };
  const history = {
    state: { position: 5 },
    replaceState(state, _, url) {
      assert.equal(state, history.state);
      location.href = url;
    },
  };
  const register = prepareAssetRecovery({
    location, history, navigator: { onLine: online },
    addEventListener(name, cb) { callbacks[name] = cb; },
  }, issue => warnings.push(issue));
  register({
    beforeEach(cb) { callbacks.start = cb; },
    afterEach(cb) { callbacks.finish = cb; },
    onError(cb) { callbacks.error = cb; },
  });
  function fail(error) {
    const event = new Event("vite:preloadError", { cancelable: true });
    event.payload = error;
    callbacks[event.type](event);
    return event.defaultPrevented;
  }
  return { location, visits, warnings, fail, ...callbacks };
}

const destination = { name: "competitions", fullPath: "/competitions?tab=practice&year=2025#archive" };
const message = new TypeError("Failed to fetch dynamically imported module: sample.js");

test("router retries the requested path once, preserving filters, anchor and original history", () => {
  const old = harness();
  old.start(destination);
  const failure = new Error("cannot resolve module");
  assert.equal(old.fail(failure), false);
  old.error(failure, destination);
  old.error(message, destination);
  assert.deepEqual(old.visits, [
    ["assign", "https://example.test/competitions?tab=practice&year=2025&__route_reload__=1#archive"],
  ]);
  const fresh = harness(old.visits[0][1]);
  assert.equal(fresh.location.href, "https://example.test" + destination.fullPath);
  fresh.start(destination);
  fresh.error(message, destination);
  assert.equal(fresh.visits.length, 0);
  fresh.warnings[0].retry();
  assert.equal(fresh.visits[0][0], "replace");
});

test("optional component failure does not interrupt edits and can be retried manually", () => {
  const page = harness("/profile/feedback?__asset_reload__=1#open");
  assert.equal(page.location.href, "https://example.test/profile/feedback#open");
  assert.equal(page.fail(message), true);
  assert.equal(page.visits.length, 0);
  assert.equal(page.warnings[0].partial, true);
  page.warnings[0].retry();
  assert.deepEqual(page.visits, [["reload"]]);
});

test("offline, canceled, superseded and unrelated failures cannot start reload loops", () => {
  const offline = harness("/", false);
  offline.start(destination);
  offline.error(message, destination);
  assert.equal(offline.visits.length, 0);
  assert.equal(offline.warnings.length, 1);
  const page = harness();
  const replacement = { name: "wiki", fullPath: "/wiki" };
  page.start(destination);
  page.start(replacement);
  page.error(message, destination);
  page.error(new Error("unrelated"), replacement);
  page.start(destination);
  page.finish(destination, null, new Error("canceled"));
  page.error(message, destination);
  assert.equal(page.visits.length, 0);
  assert.equal(page.warnings.length, 0);
});

test("only same-origin named page routes are candidates for automatic recovery", () => {
  for (const target of [
    { name: "wiki", fullPath: "//example.invalid" },
    { name: "wiki", fullPath: "https://example.invalid/" },
    { name: "not-found", fullPath: "/unregistered" },
    { fullPath: "/unregistered" },
  ]) {
    const page = harness();
    page.start(target);
    page.error(message, target);
    assert.equal(page.visits.length, 0);
  }
  const page = harness("/wiki");
  const wiki = { name: "wiki", fullPath: "/wiki" };
  page.start(wiki);
  page.error(new Error("Unable to preload CSS for /assets/sample.css"), wiki);
  assert.deepEqual(page.visits, [["replace", "https://example.test/wiki?__route_reload__=1"]]);
});
