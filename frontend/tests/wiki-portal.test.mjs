import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

import { bookmarkKey, contestReference, stageRoute, updateGuestProgress, validProgress, wikiSectionRoute } from "../src/utils/training.js";
import { matchesProgress, readPracticeFilters } from "../src/utils/practiceFilters.js";

const source = file => readFile(new URL("../src/" + file, import.meta.url), "utf8");

test("the homepage has a visible independent project support link and starts with reading", async () => {
  const desk = await source("components/KnowledgeDesk.vue");
  assert.match(desk, /<h1 [^>]*>算法竞赛知识库<\/h1>/);
  assert.match(desk, /id="wiki-query"/);
  assert.match(desk, /<section id="support-project"[^>]*aria-labelledby="support-title"/);
  assert.match(desk, /class="star-link" href="https:\/\/github\.com\/NullResot\/AlgoWiki" target="_blank" rel="noopener noreferrer"/);
  assert.match(desk, /去 GitHub 点 Star/);
  assert.match(desk, /aria-label="去 GitHub 点 Star（在新标签页打开 AlgoWiki 官方仓库）"/);
  assert.ok(desk.indexOf('id="support-project"') < desk.indexOf('class="task-list"'));
  assert.doesNotMatch(desk, /warmup|\/training\/(?:start|basics)|核对答案|今日挑战|去做题|做 Codeforces/);
});

test("old warm-up links lead to a Wiki chapter, never a task or answer form", async () => {
  const router = await source("router/index.js");
  assert.match(router, /path: "\/training\/:level\(start\|basics\)",\s+redirect: to => \(\{ name: "wiki"/);
  assert.doesNotMatch(router, /TrainingPage/);
  for (const level of ["start", "basics"]) {
    assert.deepEqual(stageRoute([], level), { name: "wiki", query: { level } });
  }
  for (const page of ["pages/ArticlePage.vue", "pages/SearchPage.vue", "components/ChatAssistantLauncher.vue"]) {
    assert.doesNotMatch(await source(page), /\/training\/(?:start|basics)|starter-entry|入门题单|核对答案|去洛谷做/);
  }
});

test("contest bookmarks include all earlier saved records without changing progress", async () => {
  for (const status of ["planned", "reviewing", "reviewed", "active", "saved"]) {
    assert.equal(readPracticeFilters({ progress: status }).progress, "saved");
    assert.equal(matchesProgress({ status }, "saved"), true);
  }
  const page = await source("components/CompetitionPracticePanel.vue");
  assert.match(page, /我的收藏/);
  assert.doesNotMatch(page, /<select[^>]*progress-select|加入待补|已复盘/);
});

test("the current frontend cannot start a Codeforces verification or issue programming tasks", async () => {
  const service = await source("services/pulse.js");
  assert.doesNotMatch(service, /challenges\/(?:choose|reroll)|bind\/start/);
  assert.match(service, /\/pulse\/check-in\//);
  assert.match(service, /\/codeforces\/bind\/verify\//);
  assert.match(service, /\/pulse\/challenges\/check\//);
  const profile = await source("pages/ProfilePage.vue");
  assert.doesNotMatch(profile, /去绑定|必须.*4A|提交代码/);
  assert.match(profile, /解除 Codeforces 绑定/);
});

test("a reused contest number cannot replace an older guest bookmark", () => {
  const a = { id: 7, source_key: "source-a", short_name: "上海", year: 2025, status: "reviewing" };
  const b = { ...a, source_key: "source-b", short_name: "重庆", status: "planned" };
  const both = updateGuestProgress([a], b, "planned");
  assert.deepEqual(validProgress(both), [b, a]);
  assert.deepEqual(updateGuestProgress(both, b, ""), [a]);
  assert.notEqual(bookmarkKey(a), bookmarkKey(b));
  assert.deepEqual(contestReference(b), { practice: 7, source: "source-b" });
  assert.equal(wikiSectionRoute([], "术语"), null);
  assert.deepEqual(wikiSectionRoute([{ label: "2. 常见术语", slug: "glossary" }], "术语"),
    { name: "wiki", query: { category: "glossary" } });
});
