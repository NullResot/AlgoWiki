from django.test import SimpleTestCase
from rest_framework.test import APITestCase

from .assistant import build_training_digest
from .mcp.tools import McpContext, tool_list_practice_links
from .models import CompetitionPracticeLink
from .practice_display import practice_display


QOJ_NOTE = (
    "加入团队：https://qoj.ac/group/join/demo；"
    "热身赛链接：https://qoj.ac/contest/101；"
    "正式赛链接：https://qoj.ac/contest/102"
)


class PracticeDisplayTests(SimpleTestCase):
    def test_structured_links_name_the_platform_and_keep_custom_labels(self):
        original = [
            {"url": "https://codeforces.com/gym/123456", "label": "链接"},
            {"url": "https://codeforces.com/contestInvitation/demo", "label": "链接"},
            {"url": "https://qoj.ac/contest/111", "label": "链接"},
            {"url": "https://ac.nowcoder.com/acm/contest/1234", "label": "链接"},
            {"url": "https://qoj.ac/contest/112", "label": "C++17 题面修订版"},
        ]
        links, note = practice_display(original, "题目顺序可能不同")
        self.assertEqual(
            [entry["label"] for entry in links],
            ["Codeforces Gym", "Codeforces 邀请", "QOJ", "牛客", "C++17 题面修订版"],
        )
        self.assertEqual(note, "题目顺序可能不同")
        self.assertEqual(original[0]["label"], "链接")

    def test_join_warmup_and_contest_are_distinct_and_restrictions_remain(self):
        links, note = practice_display([], QOJ_NOTE + "；仅限队员参加")
        self.assertEqual(
            [entry["label"] for entry in links], ["QOJ 加入团队", "QOJ 热身赛", "QOJ 正式赛"]
        )
        self.assertEqual(note, "仅限队员参加")

    def test_unstructured_comments_and_invitation_alone_are_not_contests(self):
        for original in (
            "加入团队：https://qoj.ac/group/join/demo",
            "补题链接：https://example.invalid/contest/1",
            "补题链接：https://qoj.ac/contest/123（不可用）",
            "说明：暂不支持补题，请参考官网 https://qoj.ac/",
            "官网：https://qoj.ac/contest/99",
        ):
            with self.subTest(original=original):
                self.assertEqual(practice_display([], original), ([], original))

    def test_duplicate_note_link_is_not_repeated(self):
        url = "https://www.luogu.com.cn/contest/123456"
        links, note = practice_display([{"label": "洛谷镜像", "url": url}], f"补题链接：{url}")
        self.assertEqual(links, [{"label": "洛谷镜像", "url": url}])
        self.assertEqual(note, "")


class PracticeLinkSurfaceTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        rows = [
            ("武汉", [], QOJ_NOTE),
            (
                "南京",
                [{"label": "QOJ", "url": "https://qoj.ac/contest/103"}],
                "补题链接：https://www.luogu.com.cn/contest/104",
            ),
            ("待补", [], "加入团队：https://qoj.ac/group/join/demo"),
        ]
        for order, (location, links, note) in enumerate(rows):
            CompetitionPracticeLink.objects.create(
                source_key=f"demo-{order}",
                year=2026,
                series="icpc",
                stage="regional",
                short_name=location,
                official_name=f"练习赛 {location}",
                display_order=order,
                practice_links=links,
                practice_links_note=note,
            )

    def test_browser_filter_and_pagination_use_the_same_links_without_rewriting_notes(self):
        endpoint = "/api/competition-practice-links/"
        response = self.client.get(endpoint, {"has_links": "1", "page_size": 1})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(len(response.data["results"]), 1)
        row = response.data["results"][0]
        self.assertEqual(len(row["practice_display"]["links"]), 3)
        self.assertEqual(row["practice_links"], [])
        self.assertEqual(row["practice_links_note"], QOJ_NOTE)
        self.assertEqual(row["practice_links_text"], QOJ_NOTE)
        self.assertEqual(CompetitionPracticeLink.objects.get(pk=row["id"]).practice_links_note, QOJ_NOTE)
        match = self.client.get(endpoint, {"search": "南京", "has_links": "1"}).data
        self.assertEqual(match["count"], 1)
        self.assertEqual(match["results"][0]["practice_display"]["links"][1]["label"], "洛谷")

    def test_mcp_and_training_assistant_recognize_published_legacy_links(self):
        result = tool_list_practice_links({"has_links_only": True}, McpContext())
        self.assertEqual(result["total"], 2)
        self.assertEqual(len(result["items"][0]["practice_links"]), 3)
        answer = build_training_digest("2026 年武汉站怎么补题？")
        self.assertNotIn("还没有题库链接", answer["answer"])
        self.assertIn("practice=", answer["sources"][0]["url"])
