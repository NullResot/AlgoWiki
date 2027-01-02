import test from "node:test";
import assert from "node:assert/strict";
import { absolutePublicLink, articlePath, contestPath, publicBody } from "../src/utils/publicLinks.js";
import { editorStages, filterNotices, noticeId, noticeSummary } from "../src/utils/noticeCatalog.js";

test("only the public record identity and a selected glossary term survive sharing", () => {
  assert.equal(articlePath(5), "/wiki/5");
  assert.equal(articlePath(5, "rp++"), "/wiki/5?term=rp%2B%2B");
  assert.equal(articlePath(5, "封榜"), "/wiki/5?term=" + encodeURIComponent("封榜"));
  assert.equal(articlePath(0), "");
  const row = { id: 41, source_key: "original-1", query: "personal", status: "saved" };
  assert.equal(contestPath("practice", row), "/competitions?tab=practice&practice=41&source=original-1");
  assert.equal(contestPath("schedule", row), "/competitions?tab=schedule&schedule=41");
  assert.equal(contestPath("calendar", row), "/competitions?tab=calendar&event=41");
  assert.equal(contestPath("practice", { id: 41 }), "");
  assert.equal(contestPath("unknown", row), "");
});

test("link targets stay on the origin of the open site", () => {
  for (const origin of ["https://www.algowiki.cn", "https://test.algowiki.cn", "http://127.0.0.1:8184"]) {
    assert.equal(absolutePublicLink(articlePath(11), origin), origin + "/wiki/11");
    for (const input of ["//other.example.org", "javascript:void(0)", "", "data:,other"]) {
      assert.equal(absolutePublicLink(input, origin), "");
    }
  }
});

test("the reader omits only a repeated title, keeping code and other headings intact", () => {
  const item = { title: "比赛邀请函", content_md: "# 比赛邀请函\r\n\r\n正文" };
  assert.equal(publicBody(item).trim(), "正文");
  assert.equal(item.content_md, "# 比赛邀请函\r\n\r\n正文");
  for (const body of ["# 另一场比赛\n正文", "    # 比赛邀请函\n代码", "### 比赛邀请函\n正文", "# 比赛邀请函\n"]) {
    assert.equal(publicBody({ title: item.title, content_md: body }), body);
  }
});

test("publication controls prevent sharing internal notices, revisions and pending tips", () => {
  const visible = { id: 6, status: "approved", is_visible: true };
  assert.equal(contestPath("notice", visible), "/competitions?tab=notice&notice=6");
  for (const patch of [{ is_visible: false }, { revision_of: 5 }, { status: "pending" }]) {
    assert.equal(contestPath("notice", { ...visible, ...patch }), "");
  }
  assert.equal(contestPath("tricks", visible), "/competitions?tab=tricks&trick=6");
  assert.equal(contestPath("tricks", { ...visible, status: "rejected" }), "");
  for (const value of ["0", -1, "", "1x", ["16"], "999999999999999999999"]) assert.equal(noticeId(value), null);
  assert.equal(noticeId("16"), 16);
});

test("notice filters match station names and normalized series, year and stage without needing bodies", () => {
  const a = { id: 11, title: "南昌站", series: "icpc", year: 2026, stage: "regional" };
  const b = { id: 12, title: "南昌站", series: "ccpc", year: 2025, stage: "invitational" };
  assert.equal(noticeSummary(a), "ICPC · 2026 · 区域赛");
  assert.deepEqual(filterNotices([b, a], { query: "南昌 ＩＣＰＣ" }), [a]);
  assert.deepEqual(filterNotices([b, a], { query: "南昌", year: "2025", stage: "invitational" }), [b]);
  assert.deepEqual(filterNotices([b, a], { query: "南昌", year: "2025", series: "icpc" }), []);
  assert.deepEqual(filterNotices([b, a], { query: "" }), [b, a]);
  assert.ok(editorStages("icpc", "general").includes("general"));
  assert.deepEqual(editorStages("lanqiao"), ["national", "provincial"]);
});
