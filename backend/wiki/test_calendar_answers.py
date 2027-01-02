from datetime import datetime, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase

from .assistant import build_recent_competition_digest, build_training_digest
from .models import CompetitionCalendarEvent as Event, CompetitionZoneSection as Section, User


@override_settings(TIME_ZONE="Asia/Shanghai")
class CalendarAnswerTests(APITestCase):
    now = datetime(2027, 1, 2, 13, tzinfo=ZoneInfo("Asia/Shanghai"))

    @classmethod
    def add(cls, site, code, title, day, hour=20, minutes=100):
        start = cls.now.replace(hour=hour) + timedelta(days=day)
        return Event.objects.create(
            source_site=site, source_id=code, title=title, start_time=start,
            end_time=start + timedelta(minutes=minutes), duration_seconds=minutes * 60,
            url="https://example.org/contest",
        )

    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user(username="calendar_reader")
        cls.abc = cls.add("atcoder", "abc491", "AtCoder Beginner Contest 491 (Team Cup)", 0)
        cls.earlier = cls.add("atcoder", "abc490", "Sponsor (AtCoder Beginner Contest 490)", -7)
        cls.later = cls.add("atcoder", "abc492", "AtCoder Beginner Contest 492", 7)
        cls.grand = cls.add("atcoder", "agc082", "AtCoder Grand Contest 082", 15)
        cls.cf = cls.add("codeforces", "2307", "Codeforces Round 1145 (Div. 2)", 5, 23, 120)
        cls.edu = cls.add("codeforces", "2308", "Educational Codeforces Round 198 (Div. 2)", 10)
        cls.week = cls.add("nowcoder", "146194", "牛客周赛 Round 177", 1, 19)
        cls.add("nowcoder", "146195", "牛客周赛 Round 1770", 8)
        cls.add("atcoder", "abc4900", "AtCoder Beginner Contest 4900", 0, 18)
        cls.add("atcoder", "abc001", "AtCoder Beginner Contest 001", -32)

    def setUp(self):
        cache.clear()
        self.client.force_authenticate(self.student)
        current = patch("django.utils.timezone.now", return_value=self.now)
        current.start()
        self.addCleanup(current.stop)

    def search(self, query, **params):
        r = self.client.get("/api/search/", {"q": query, **params})
        self.assertEqual(r.status_code, 200, query)
        return r.data

    def test_exact_round_links_match_even_at_midnight(self):
        for query, event in (
            ("ＡＢＣ　４９１ 几点开打？", self.abc),
            ("abc490", self.earlier),
            ("下周的 ABC 什么时间打", self.later),
            ("下场 AGC 什么时候", self.grand),
            ("牛客周赛 177", self.week),
            ("明晚的牛客周赛几点", self.week),
            ("CF 1145 几点开始", self.cf),
            ("CF2307", self.cf),
            ("Codeforces Round #1145", self.cf),
            ("Educational Codeforces Round 198", self.edu),
        ):
            with self.subTest(query=query):
                actual = self.search(query)["quick_answer"]
                self.assertEqual(actual["kind"], "calendar")
                self.assertEqual([item["id"] for item in actual["events"]], [event.id])
                link = actual["url"]
                self.assertEqual(parse_qs(urlsplit(link).query)["event"], [str(event.pk)])
                result = build_recent_competition_digest(query)
                self.assertIn("北京时间", result["answer"])
                self.assertEqual(result["sources"][0]["url"], link)
                self.assertEqual(result["usage"]["total_tokens"], 0)
        self.assertIn("01-08 01:00", build_recent_competition_digest("CF 1145 几点结束")["answer"])

    def test_explicit_number_is_never_replaced_by_todays_or_a_similar_round(self):
        answer = self.search("今晚 ABC490 还有吗")["quick_answer"]
        self.assertEqual(answer["events"][0]["id"], self.earlier.pk)
        self.assertIn("不在", answer["notice"])
        self.assertIn("已结束", answer["text"])
        self.assertNotIn("491", answer["text"])
        for query in ("ABC49 几点开始", "ABC001 什么时候打", "牛客周赛 17 几点", "CF Round 2307 几点", "CF 198 几点"):
            with self.subTest(query=query):
                brief = build_recent_competition_digest(query)
                self.assertIn("未收录", brief["answer"])
                self.assertNotIn("event=", brief["sources"][0]["url"])

    def test_series_limits_and_public_links(self):
        answer = self.search("今晚 ABC 几点开始")["quick_answer"]
        self.assertEqual([row["id"] for row in answer["events"]], [
            Event.objects.get(source_id="abc4900").id, self.abc.id,
        ])
        brief = build_recent_competition_digest("今晚 ABC 几点开始")
        self.assertEqual(len(brief["sources"]), 2)
        self.assertEqual([row["url"] for row in brief["sources"]], [row["url"] for row in answer["events"]])
        self.assertIn("20:00", brief["answer"])
        self.assertIn("21:40", brief["answer"])
        self.assertIsNone(self.search("ABC491", scope="wiki")["quick_answer"])
        self.assertEqual(self.search("ABC491", scope="competitions")["quick_answer"]["kind"], "calendar")
        group = next(g for g in self.search("Team Cup")["groups"] if g["key"] == "competitions")
        self.assertEqual(datetime.fromisoformat(group["results"][0]["meta"]["end_time"]), self.abc.end_time)

    def test_named_days_and_weekends_do_not_extend_to_the_surrounding_week(self):
        for text, expected in (
            ("上周的 ABC 是哪场", [self.earlier]),
            ("1 月 9 号的 ABC 几点", [self.later]),
            ("2026 年 12 月 26 日的 ABC", [self.earlier]),
            ("下周六 ABC 几点", [self.later]),
            ("这个周末有牛客周赛吗", [self.week]),
            ("本星期牛客周赛时间", [self.week]),
            ("第 177 场牛客周赛什么时候开打", [self.week]),
            ("下周三 ABC 几点开始", []),
            ("2 月 31 日 ABC 几点", []),
        ):
            with self.subTest(text=text):
                row = self.search(text)["quick_answer"]
                self.assertEqual([e["id"] for e in row["events"]], [e.pk for e in expected])

    def test_clear_time_questions_skip_full_text_groups_and_partial_numbers(self):
        self.client.force_authenticate(None)
        with self.assertNumQueries(2):
            answer = self.search("CF 1145 几点开始")
        self.assertEqual(answer["groups"], [])
        self.assertEqual(self.search("ABC49")["groups"], [])
        self.assertEqual(self.search("ABC49")["quick_answer"]["events"], [])
        self.assertEqual(answer["quick_answer"]["events"][0]["official_url"], self.cf.url)
        self.assertEqual(self.search("ABC491")["quick_answer"]["events"][0]["id"], self.abc.pk)

    def test_id_and_round_number_are_distinct_and_can_be_disambiguated(self):
        numeric = self.add("codeforces", "1145", "Codeforces Round 650", 6)
        rows = self.search("CF1145")["quick_answer"]
        self.assertEqual([event["id"] for event in rows["events"]], [self.cf.id, numeric.id])
        self.assertNotIn("event=", rows["url"])
        by_id = self.search("CF 编号1145 时间")["quick_answer"]
        self.assertEqual([event["id"] for event in by_id["events"]], [numeric.id])
        by_round = self.search("CF Round 1145 几点")["quick_answer"]
        self.assertEqual([event["id"] for event in by_round["events"]], [self.cf.id])

    def test_exact_end_is_finished_and_unknown_context_is_not_echoed(self):
        with patch("django.utils.timezone.now", return_value=self.abc.end_time):
            self.assertIn("已结束", build_recent_competition_digest("ABC491")["answer"])
        current = f"/competitions?tab=calendar&event={self.cf.pk}"
        brief = build_recent_competition_digest("这场比赛几点结束？", current_path=current)
        self.assertIn("01-08 01:00", brief["answer"])
        for context in ("/profile/learning?event=123", "https://example.com" + current, "/competitions?tab=calendar&event=demo", ""):
            self.assertIsNone(build_recent_competition_digest("这场比赛几点开始", current_path=context))

    def test_current_catalog_key_and_hidden_calendar(self):
        section = Section.objects.create(
            key="observatory", title="线上赛程", target_type="builtin", builtin_view="calendar", is_visible=True,
        )
        self.assertIn("tab=observatory", self.search("ABC491")["quick_answer"]["url"])
        section.is_visible = False
        section.save()
        answer = self.search("ABC491")
        self.assertNotIn("Team Cup", str(answer))
        self.assertNotIn("Team Cup", str(build_recent_competition_digest("今晚 ABC 几点")))

    def test_comparisons_problems_accounts_and_unrelated_numbers_stay_out(self):
        for q in (
            "CF1145A", "ABC 和 ARC 有什么区别", "今晚 ABC 的 A 题怎么做", "ABC491 题解",
            "CF 1145 怎么报名", "我报名的比赛几点开始", "ABC491 和 ABC492 哪个难",
            "谁帮我改 CF 头像", "Codeforces 2307A", "下周 CF 密码怎么改", "ABCD491",
            "下周比赛需要带什么", "这周的区域赛需要什么证件",
        ):
            with self.subTest(query=q):
                self.assertIsNone(build_recent_competition_digest(q))

    def test_actions_link_to_real_pages_without_disclosing_submissions(self):
        for q, link in (
            ("我提交的赛事资料在哪看审核结果", "/profile/learning"),
            ("我投的赛事资料在哪里看", "/profile/learning"),
            ("上次收藏的比赛在哪里找", "/profile/stars"),
            ("AlgoWiki 可以提交代码吗", "/"),
            ("这里能不能交代码", "/"),
        ):
            with self.subTest(query=q):
                row = self.search(q)["quick_answer"]
                self.assertEqual(row["url"], link)
                self.assertEqual(row["text"], build_training_digest(q)["answer"])
                self.assertNotIn(self.student.username, row["text"])
        for q in ("帮我查一下队友的投稿状态", "我提交的代码为什么 WA", "CF 代码在哪里提交"):
            self.assertIsNone(self.search(q)["quick_answer"])
            self.assertIsNone(build_training_digest(q))
