from datetime import datetime, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from django.test import TestCase, override_settings

from .assistant import (
    build_recent_competition_digest,
    build_training_digest,
    extract_query_tokens,
    search_public_corpus,
)
from .assistant_guides import contest_window
from .models import (
    Article,
    Category,
    CompetitionCalendarEvent,
    CompetitionPracticeLink,
    CompetitionScheduleEntry,
    CompetitionZoneSection,
    User,
)


class StudyGuideTests(TestCase):
    def test_home_guides_recommend_wiki_and_community_without_a_solver(self):
        for message, target in (
            ("怎么在 GitHub 给项目点 Star？", "/#support-project"),
            ("刚进校队，从哪篇文章看起？", "/wiki?level=start"),
            ("如何开始每日挑战？", "/pulse"),
            ("怎么参与今日投票？", "/pulse"),
            ("怎么收藏赛事资料？", "/profile/stars"),
            ("在哪提交代码？", "/"),
        ):
            with self.subTest(message=message):
                answer = build_training_digest(message)
                self.assertEqual(answer["sources"][0]["url"], target)
                self.assertNotRegex(answer["answer"], r"核对答案|先练计数|去洛谷|抽题|入门题单")
                self.assertEqual(answer["usage"]["total_tokens"], 0)

    def test_student_navigation_does_not_require_private_account_data(self):
        for query, expected in (
            ("新人刚进集训队，先做什么合适？", "/wiki?level=start"),
            ("我刚学完语法，从哪练起", "/wiki?level=basics"),
            ("学校填错了，在哪编辑？", "/profile"),
            ("哪找我的收藏夹", "/bookmarks"),
            ("上次收藏的文章去哪了？", "/bookmarks"),
            ("怎么导入本机收藏？", "/bookmarks"),
            ("没登录能收藏吗？", "/bookmarks"),
            ("我的比赛收藏夹在哪儿", "/profile/stars"),
            ("上一学期收藏的帖子去哪看", "/moments?feed=favorites"),
            ("我想看点过赞的动态", "/moments"),
            ("账号邮箱在哪验证邮箱？", "/profile/security?focus=email"),
            ("密码忘了怎么重置", "/auth?mode=reset"),
            ("怎么查各高校的校队经费", "/school-surveys"),
            ("我的补题进度在哪找", "/profile/stars"),
        ):
            with self.subTest(query=query), self.assertNumQueries(0):
                answer = build_training_digest(query)
                self.assertEqual(answer["sources"][0]["url"], expected)
                self.assertEqual(answer["usage"]["total_tokens"], 0)
                self.assertNotIn("demo_", answer["answer"])

    def test_non_navigation_requests_can_reach_the_normal_assistant(self):
        for query in (
            "题解里这段代码为什么会 WA",
            "今天 CF 的 A 题怎么做？",
            "怎么补签？",
            "跟着题库找原题的工具是哪个",
            "我在补题时遇到一个最短路问题",
            "怎么修改 Codeforces 头像",
            "给我解释一下旅行商问题",
            "这场 ICPC 是什么赛制？",
            "二分图最大匹配，给一个提示",
            "每日挑战出了什么问题，怎么排查",
            "CF 密码忘了",
            "洛谷的收藏夹在哪里？",
            "浏览器收藏夹在哪儿",
        ):
            with self.subTest(query=query):
                self.assertIsNone(build_training_digest(query))
                self.assertIsNone(build_recent_competition_digest(query))

    def test_glossary_reads_only_published_rows_from_visible_categories(self):
        author = User.objects.create_user(username="glossary_editor")
        category = Category.objects.create(name="常见术语", slug="xcpc-common-terms")
        article = Article.objects.create(
            title="术语表",
            author=author,
            category=category,
            status=Article.Status.PUBLISHED,
            content_md="| 缩写 | 含义 |\n|---|---|\n| **VP** | Virtual Participation | 模拟参赛 |",
        )
        result = build_training_digest("队友说的 vp 是啥？")
        self.assertEqual(result["sources"][0]["url"], f"/wiki/{article.pk}?term=VP")
        self.assertIn("模拟参赛", result["answer"])
        self.assertIsNone(build_training_digest("VPS 是啥？"))
        article.status = Article.Status.DRAFT
        article.save()
        self.assertIsNone(build_training_digest("VP 是啥？"))
        article.status = Article.Status.PUBLISHED
        article.save()
        category.is_visible = False
        category.save()
        self.assertIsNone(build_training_digest("VP 是啥？"))

    def test_public_contest_lookup_handles_aliases_year_and_missing_dates(self):
        section, _ = CompetitionZoneSection.objects.update_or_create(
            builtin_view="practice", defaults={"key": "archive", "title": "补题", "is_visible": True}
        )
        entries = []
        for year in (2024, 2025):
            entries.append(
                CompetitionPracticeLink.objects.create(
                    source_key=f"regional-{year}",
                    year=year,
                    series="icpc",
                    stage="regional",
                    short_name="西安站",
                    official_name="ICPC 区域赛",
                )
            )
        direct = build_training_digest("西安 2024 年的 ICPC 区域赛去哪补")
        self.assertIn("还没有题库链接", direct["answer"])
        self.assertEqual(direct["sources"][0]["url"], f"/competitions?tab=archive&practice={entries[0].pk}")
        for query in ("我想找西安站的补题", "昨天西安站的题库怎么找", "2022 西安区域赛在哪里补题？"):
            result = build_training_digest(query)
            link = parse_qs(urlsplit(result["sources"][0]["url"]).query)
            self.assertEqual(link["search"], ["西安"])
            self.assertNotIn("practice", link)
        section.is_visible = False
        section.save()
        self.assertNotIn("/competitions", build_training_digest("怎么补题")["sources"][0]["url"])

    def test_conversation_fillers_do_not_supply_retrieval_evidence(self):
        # A useful topic near the end must not be lost in longer Chinese phrases.
        terms = extract_query_tokens("想请教一下有空的队友能不能帮忙解答我现在这个问题，二分")
        self.assertIn("二分", terms)
        self.assertNotIn("能不能", terms)
        with patch(
            "wiki.assistant.build_public_corpus",
            return_value=[
                {
                    "title_norm": "新手",
                    "search_text": "怎么应该如何可以",
                    "weight": 24,
                    "url": "/wiki/10",
                }
            ],
        ):
            self.assertEqual(search_public_corpus("如何修改学校？"), [])

    def test_search_demands_topical_evidence_or_a_specific_open_document(self):
        rows = [
            {
                "title_norm": title,
                "title": title,
                "source_type": "article",
                "source_id": key,
                "search_text": title + body,
                "text": body,
                "weight": 24,
                "url": f"/wiki/{key}",
            }
            for key, title, body in [
                (1, "算法练习", "如何在网站寻找适合练习的算法题"),
                (2, "训练笔记", "前缀和可以用来快速查询区间和。"),
            ]
        ]
        with patch("wiki.assistant.build_public_corpus", return_value=rows):
            matches = search_public_corpus("请问哪里有适合练习前缀和的算法题？")
            self.assertEqual([row["source_id"] for row in matches], [2])
            self.assertFalse(search_public_corpus("适合练习并查集的算法题有哪些？"))
            current = search_public_corpus("这篇文章有并查集吗？", current_path="/wiki/1")
            self.assertEqual(current[0]["source_id"], 1)

    def test_user_question_is_not_copied_into_a_shared_practice_url(self):
        CompetitionPracticeLink.objects.create(
            source_key="test-station",
            year=2024,
            series="icpc",
            stage="regional",
            short_name="厦门",
            official_name="厦门区域赛",
        )
        response = build_training_digest("我们队 private-team 想找厦门站的 ICPC 补题")
        self.assertNotIn("private-team", str(response))
        self.assertIn("practice=", response["sources"][0]["url"])
        self.assertIn("还没有题库链接", response["answer"])


@override_settings(TIME_ZONE="Asia/Shanghai")
class ContestBriefTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.friday = datetime(2027, 1, 1, 14, tzinfo=ZoneInfo("Asia/Shanghai"))
        cls.editor = User.objects.create_user(username="calendar_editor")

    def event(self, label, offset, *, hours=2, site="atcoder"):
        start = self.friday + timedelta(hours=offset)
        return CompetitionCalendarEvent.objects.create(
            source_site=site,
            source_id=label,
            title=label,
            start_time=start,
            end_time=start + timedelta(hours=hours),
            duration_seconds=hours * 3600,
            url="https://example.invalid/contest",
        )

    def brief(self, query):
        with patch("wiki.assistant.timezone.now", return_value=self.friday):
            return build_recent_competition_digest(query)

    def test_weekend_keeps_overlaps_and_excludes_exact_endpoints(self):
        self.event("Past", -2)
        self.event("Friday", 8)
        self.event("Overnight", 9)
        self.event("Sunday", 54)
        self.event("Monday", 58)
        self.event("NextSat", 197)
        result = self.brief("这个周末能打什么？")
        self.assertIn("Overnight", result["answer"])
        self.assertIn("Sunday", result["answer"])
        for name in ("Past", "Friday", "Monday", "NextSat"):
            self.assertNotIn(name, result["answer"])
        upcoming = self.brief("下周末有啥线上赛？")
        self.assertIn("NextSat", upcoming["answer"])
        self.assertNotIn("Sunday", upcoming["answer"])

    def test_acronym_and_platform_do_not_include_other_contests(self):
        self.event("AtCoder Beginner Contest 909", 32)
        self.event("AtCoder Regular Contest 707", 29)
        self.event("Codeforces Round 808", 33, site="codeforces")
        abc = self.brief("这周有 ABC 吗？")
        self.assertIn("Beginner", abc["answer"])
        self.assertNotIn("Regular", abc["answer"])
        self.assertNotIn("Codeforces", abc["answer"])
        self.assertNotIn("线下", abc["answer"])
        cf = self.brief("明晚有 CF 吗？")
        self.assertIn("Codeforces", cf["answer"])
        self.assertNotIn("Beginner", cf["answer"])

    def test_no_events_does_not_borrow_next_week(self):
        self.event("NextWeek", 82)
        empty = self.brief("今晚有什么比赛")
        self.assertNotIn("NextWeek", empty["answer"])
        self.assertIn("暂未收录", empty["answer"])
        self.assertTrue(empty["sources"])
        self.assertEqual(empty["usage"]["total_tokens"], 0)

    def test_multi_day_offline_contests_obey_publication_and_overlap(self):
        for label, status in (("校际邀请赛", "approved"), ("待审赛事", "pending")):
            CompetitionScheduleEntry.objects.create(
                created_by=self.editor,
                competition_type=label,
                location="示例城",
                event_date=self.friday.date(),
                end_date=(self.friday + timedelta(days=1)).date(),
                status=status,
            )
        response = self.brief("周末有哪些线下比赛？")
        self.assertIn("校际邀请赛", response["answer"])
        self.assertNotIn("待审赛事", response["answer"])
        self.assertNotIn("线上", response["answer"])

    def test_periods_follow_beijing_dates_during_week_and_month_rollover(self):
        sunday = self.friday + timedelta(days=2, hours=9)
        period = contest_window("周末", sunday)
        self.assertEqual(period.start, sunday)
        self.assertEqual(period.until.day, 4)
        self.assertEqual(period.until.hour, 0)
        year_end = datetime(2026, 12, 31, 23, tzinfo=ZoneInfo("Asia/Shanghai"))
        self.assertEqual(contest_window("本月", year_end).until.year, 2027)
        self.assertEqual(contest_window("明天", year_end).start.date(), self.friday.date())
