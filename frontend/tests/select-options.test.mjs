import test from "node:test";
import assert from "node:assert/strict";
import { selectedKey, optionForKey } from "../src/lib/select-options.js";

test("select preserves typed filters and distinguishes a clear from the first option", () => {
  const items = ["", false, 0, true, "0", 20].map(value => ({ value }));
  for (const item of items) {
    const key = selectedKey(items, item.value);
    assert.notEqual(key, "");
    assert.equal(optionForKey(items, key), item);
  }
  assert.equal(optionForKey(items, ""), undefined);
  assert.equal(optionForKey(items, "9"), undefined);
  assert.equal(selectedKey(items, undefined), "");
  assert.equal(selectedKey(items, "20"), "5");
});
