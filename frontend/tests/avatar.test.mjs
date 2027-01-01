import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import test from "node:test";
import { nextTick, ref, watch } from "vue";
import { useAvatar, defaultAvatar } from "../src/composables/useAvatar.js";

test("a broken remote avatar falls back once without altering the user record", async () => {
  const user = ref({ avatar_url: "https://example.invalid/old.png" });
  const avatar = useAvatar(() => user.value.avatar_url);
  const updates = [];
  const stop = watch(avatar.url, (src) => updates.push(src));
  assert.equal(avatar.url.value, "https://example.invalid/old.png");
  avatar.onError();
  await nextTick();
  avatar.onError();
  await nextTick();
  assert.deepEqual(updates, [defaultAvatar]);
  assert.equal(user.value.avatar_url, "https://example.invalid/old.png");
  user.value = { avatar_url: "/media/avatars/3/new.webp" };
  await nextTick();
  assert.equal(avatar.url.value, "/media/avatars/3/new.webp");
  stop();
});

test("empty and unsupported avatar URLs use the bundled default", () => {
  assert.ok(existsSync(new URL("../public" + defaultAvatar, import.meta.url)));
  for (const invalid of [null, "", " ", "//example.invalid/old.png", "broken"]) {
    const avatar = useAvatar(() => invalid);
    assert.equal(avatar.url.value, defaultAvatar);
    avatar.onError();
    assert.equal(avatar.url.value, defaultAvatar);
  }
});
