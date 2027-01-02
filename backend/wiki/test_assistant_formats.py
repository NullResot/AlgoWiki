from unittest.mock import patch

from django.test import SimpleTestCase

from .assistant import build_competition_format_digest, search_public_corpus


def section(pk, title, body, anchor=""):
    return {
        "source_id": pk,
        "source_type": "article",
        "url": f"/wiki/{pk}{anchor}",
        "title": title,
        "text": body,
        "title_norm": title.casefold(),
        "search_text": f"{title} {body}".casefold(),
        "weight": 24,
    }


class FormatEvidenceTests(SimpleTestCase):
    def setUp(self):
        self.reference = [
            section(1, "其他比赛 / 赛制", "某校赛与 ICPC 不同，采用 OI 赛制。"),
            section(2, "竞赛概念｜赛制 / OI 赛制", "OI 赛制，NOI 和 NOIP 通常采用这个赛制。", "#oi"),
            section(2, "竞赛概念｜赛制 / ICPC 赛制（ACM 赛制）", "不存在部分分，没通过不计罚时。", "#icpc"),
            section(2, "竞赛概念｜赛制 / IOI 赛制", "IOI 赛制与 OI 赛制都可以获得部分分。", "#ioi"),
            section(3, "比赛介绍｜团体程序设计天梯赛 / 团体程序设计天梯赛", "天梯赛采用 IOI 赛制。"),
            section(4, "比赛介绍｜蓝桥杯 / 比赛介绍", "蓝桥杯采用 OI 赛制，按最后一次提交判分。"),
            section(5, "比赛介绍｜百度之星 / 规则", "本届不采用 ACM 赛制。"),
        ]
        mock = patch("wiki.assistant.build_public_corpus", return_value=self.reference)
        mock.start()
        self.addCleanup(mock.stop)

    def test_acm_response_does_not_invert_negations_or_reuse_an_open_article(self):
        for name in ("ICPC", "CCPC", "XCPC", "ｉｃｐｃ"):
            with self.subTest(name=name):
                result = build_competition_format_digest(
                    f"{name} 是什么赛制？", current_path="/wiki/1", current_title="蓝桥杯"
                )
                self.assertIn("ACM 赛制", result["answer"])
                self.assertIn("未通过的题不计罚时", result["answer"])
                self.assertNotIn("支持部分分", result["answer"])
                self.assertEqual(result["sources"][0]["url"], "/wiki/2#icpc")
                self.assertTrue(result["sources"][1]["url"].startswith("https://"))

    def test_oi_ioi_and_noi_match_separate_terms_and_can_be_compared(self):
        for name, anchor in [("OI", "oi"), ("IOI", "ioi"), ("NOI", "oi"), ("NOIP", "oi")]:
            with self.subTest(name=name):
                result = build_competition_format_digest(f"{name} 是什么赛制")
                self.assertEqual(result["sources"][0]["url"], f"/wiki/2#{anchor}")
        result = build_competition_format_digest("OI 和 IOI 赛制有何区别？")
        self.assertEqual([r["url"] for r in result["sources"]], ["/wiki/2#oi", "/wiki/2#ioi"])
        result = build_competition_format_digest("天梯赛赛制是什么")
        self.assertIn("采用 IOI 赛制", result["answer"])
        self.assertNotIn("最后一次提交", result["answer"])
        self.assertEqual(result["sources"][0]["url"], "/wiki/3")

    def test_context_requires_a_matching_published_event_document(self):
        result = build_competition_format_digest("这场比赛是什么赛制？", current_path="/wiki/4")
        self.assertIn("蓝桥杯采用 OI 赛制", result["answer"])
        self.assertEqual(result["sources"][0]["url"], "/wiki/4")
        for q in (
            "虚构杯是什么赛制", "这项比赛是什么赛制", "今年校赛是 OI 还是 ACM？",
            "百度之星是什么赛制", "ICPC 封榜时间", "CF是什么赛制？",
        ):
            with self.subTest(q=q):
                result = build_competition_format_digest(q, current_path="/wiki/999", current_title="蓝桥杯")
                self.assertEqual(result["model"], "builtin-no-source")
                self.assertFalse(result["sources"])
        self.assertIsNone(build_competition_format_digest("比赛日历在哪里"))

    def test_missing_format_heading_cannot_be_replaced_by_an_unrelated_reference(self):
        self.reference.pop(2)
        self.assertFalse(build_competition_format_digest("ICPC 是什么赛制")["sources"])

    def test_general_penalty_question_explicitly_labels_the_example(self):
        rule = build_competition_format_digest("帮我解释一下罚时的规则")
        self.assertIn("以 ICPC 为例", rule["answer"])
        self.assertEqual(rule["sources"][0]["url"], "/wiki/2#icpc")
        self.assertNotEqual(rule["sources"][0]["url"], "/wiki/3")


class SearchEvidenceTests(SimpleTestCase):
    def setUp(self):
        mock = patch("wiki.assistant.build_public_corpus", return_value=[
            section(1, "校队指南 / 学习方法", "这篇文章说明有时候会在学校学习。UNIQUE VISION 比赛。菜单。"),
            section(2, "算法 / 二分查找", "二分查找的用法，lower_bound 是一个函数。"),
            section(3, "常见术语 / 排名", "Award 和 penalty，2026 年比赛。"),
            section(4, "编辑器 / 菜单", "打开设置。"),
            section(5, "队伍 / 报名", "报名参加多校集训。"),
            section(6, "Codeforces / 比赛", "可以查看 Codeforces 比赛规则。"),
        ])
        mock.start()
        self.addCleanup(mock.stop)

    def test_explicit_article_context_is_required_for_a_context_only_match(self):
        for path in ("", "/wiki/999", "/competitions?tab=practice"):
            self.assertFalse(search_public_corpus("这篇文章的重点是什么？", current_path=path))
        results = search_public_corpus("这篇文章的重点是什么？", current_path="/wiki/2?term=abc")
        self.assertEqual([r["source_id"] for r in results], [2])
        results = search_public_corpus("二分查找需要注意什么？", current_path="/wiki/1", current_title="校队指南")
        self.assertEqual([r["source_id"] for r in results], [2])

    def test_open_page_and_weak_matches_do_not_supply_missing_evidence(self):
        for message in (
            "今天天气怎样", "下节课什么时候上", "zz_unique_word_14", "WA", "2034 年的比赛",
        ):
            with self.subTest(message=message):
                self.assertFalse(search_public_corpus(message, current_path="/wiki/1"))
        self.assertEqual(search_public_corpus("lower_bound")[0]["source_id"], 2)

    def test_distinct_algorithm_names_and_calendar_numbers_are_not_evidence(self):
        for message in (
            "二分图最大匹配", "怎么实现二分搜索树", "2026 年的电影票可以改签吗",
            "请帮我核对奖学金报名材料",
        ):
            with self.subTest(message=message):
                self.assertFalse(search_public_corpus(message))
        results = search_public_corpus("学校集训队想打下一场 CF 比赛，几个人一队？")
        self.assertTrue(results)
        self.assertEqual({item["source_id"] for item in results}, {6})
