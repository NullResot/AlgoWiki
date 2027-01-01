import assert from "node:assert/strict";
import test from "node:test";
import { collapseSameContest, publishedTeamLink } from "../src/utils/practiceFilters.js";

const entry = {
  id: 91, year: 2026, stage: "invitational", series: "icpc",
  event_date: "2026-05-17", short_name: "南昌邀请赛", displayNote: "待补充",
  safeLinks: [{ label: "QOJ", url: "https://qoj.ac/contest/1234" }],
};
const copy = { ...entry, id: 123 };
const other = { ...entry, id: 146, short_name: "武汉" };

test("same contest on this page can be folded while preserving order and original rows", () => {
  const source = Object.freeze([Object.freeze(entry), other, copy]);
  const folded = collapseSameContest(source, () => "");
  assert.deepEqual(folded, [entry, other]);
  assert.deepEqual(source, [entry, other, copy]);
});

test("keep the actual saved entry visible and never combine separately saved progress", () => {
  const source = [entry, other, copy];
  assert.deepEqual(collapseSameContest(source, row => row.id === copy.id), [copy, other]);
  assert.deepEqual(collapseSameContest(source, () => "planned"), source);
});

test("shared problem sets alone cannot identify a contest", () => {
  for (const difference of [
    { event_date: "2026-05-20" }, { stage: "regional" }, { year: 2025 },
    { series: "ccpc" }, { displayNote: "需要加入团队" }, { short_name: "江西" },
    { official_name: "不同学校的其他比赛" }, { organizer: "仅校内" },
    { safeLinks: [{ label: "QOJ", url: "https://qoj.ac/contest/1235" }] },
    { safeLinks: [{ label: "邀请赛入口", url: entry.safeLinks[0].url }] },
  ]) {
    const pair = [entry, { ...copy, ...difference }];
    assert.deepEqual(collapseSameContest(pair, () => ""), pair);
  }
});

test("show team access only when paired with this exact contest and keep saved progress", () => {
  const invite = "https://qoj.ac/group/join/demo";
  const contest = entry.safeLinks[0].url;
  const pair = "加入团队：" + invite + " 比赛链接：" + contest;
  assert.equal(publishedTeamLink(pair, entry.safeLinks), invite);
  for (const message of [pair + "0", pair + " 暂时关闭", pair.replace("qoj.ac", "example.org"),
    pair.replace("加入团队", "报名"), "加入团队：" + invite]) {
    assert.equal(publishedTeamLink(message, entry.safeLinks), "");
  }
  const complete = { ...entry, official_name: "The 2026 Nanchang Collegiate Programming Contest" };
  const team = { ...copy, teamLink: invite, organizer: pair, official_name: complete.official_name.slice(0, -1) };
  assert.deepEqual(collapseSameContest([complete, team], () => ""), [team]);
  assert.deepEqual(collapseSameContest([complete, team], row => row === complete), [complete, team]);
  assert.deepEqual(collapseSameContest([team, complete], row => row === complete), [team, complete]);
});

test("incomplete or non-judge records are always kept distinct", () => {
  for (const partial of [
    { event_date: null }, { short_name: "" }, { safeLinks: [] },
    { safeLinks: [{ label: "资料", url: "https://example.org/" }] },
    { safeLinks: [{ label: "QOJ 加入团队", url: "https://qoj.ac/group/join/sample" }] },
  ]) {
    const pair = [{ ...entry, ...partial }, { ...copy, ...partial }];
    assert.deepEqual(collapseSameContest(pair, () => ""), pair);
  }
});
