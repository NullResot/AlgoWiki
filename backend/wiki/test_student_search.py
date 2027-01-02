from datetime import date
from urllib.parse import parse_qs, urlsplit

from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from .assistant import build_training_digest
from .glossary import lookup_definition
from .models import Article, Category, CompetitionPracticeLink, CompetitionScheduleEntry, User


class StudentSearchTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user(username="search_writer")
        cls.category = Category.objects.create(name="常见术语", slug="xcpc-common-terms")
        cls.article = Article.objects.create(
            title="常见术语",
            author=cls.author,
            category=cls.category,
            content_md=(
                "| 缩写 | 全称 | 中文 | 简要说明 |\n| - | - | - | - |\n"
                "| **ACM** | Association | 协会 | 专业组织 |\n"
                "| **AC** | Accepted | 接受 | 评测状态 |\n\n"
                "| 黑话 | 说明 |\n| -- | -- |\n"
                "| **vp** | Virtual participation，模拟参赛。 |\n"
                "| **封榜** | 暂停更新公开排名。 |\n"
                "| **rp++** | 祝福 |\n"
                "\n~~~text\n| 术语 | 说明 |\n| - | - |\n| FAKE | 示例 |\n~~~"
            ),
        )

    def setUp(self):
        cache.clear()

    def search(self, q, **params):
        response = self.client.get("/api/search/", {"q": q, **params})
        self.assertEqual(response.status_code, 200)
        return response.data

    def test_search_and_assistant_use_the_same_definition_and_current_article(self):
        for query, term, meaning in (
            ("VP", "vp", "模拟参赛"), ("ＶＰ 是什么意思？", "vp", "模拟参赛"),
            ("什么是封榜", "封榜", "排名"), ("rp++", "rp++", "祝福"),
            ("AC", "AC", "评测状态"),
        ):
            with self.subTest(query=query):
                hit = self.search(query, scope="wiki")["quick_answer"]
                self.assertEqual(hit["title"], term)
                self.assertIn(meaning, hit["text"])
                link = urlsplit(hit["url"])
                self.assertEqual(link.path, f"/wiki/{self.article.pk}")
                self.assertEqual(parse_qs(link.query), {"term": [term]})
                answer = build_training_digest(query)
                self.assertIn(meaning, answer["answer"])
                self.assertEqual(answer["usage"]["total_tokens"], 0)
        item = self.search("vp", scope="wiki")["groups"][0]["results"][0]
        self.assertIn("模拟参赛", item["summary"])
        self.assertNotIn("Association", item["summary"])
        self.assertNotIn("|", item["summary"])

    def test_excludes_examples_unpublished_and_invisible_rows(self):
        for q in ("VPS", "FAKE", "VP 和 AC 有什么区别", "VP 报名", "为什么会 AC"):
            self.assertIsNone(lookup_definition(q))
        for status in [Article.Status.DRAFT, Article.Status.HIDDEN]:
            Article.objects.filter(pk=self.article.pk).update(status=status)
            self.assertIsNone(self.search("vp", scope="wiki")["quick_answer"])
        Article.objects.filter(pk=self.article.pk).update(status=Article.Status.PUBLISHED)
        Category.objects.filter(pk=self.category.pk).update(is_visible=False)
        hidden = self.search("vp", scope="wiki")
        self.assertIsNone(hidden["quick_answer"])
        self.assertFalse(hidden["total"])

    def test_a_short_conversational_definition_keeps_its_source_in_search_and_chat(self):
        for question, term in (
            ("群友说的 vp 是什么", "vp"),
            ("人家说的 vp 是什么？", "vp"),
            ("社团群里提到的 VP 指什么？", "vp"),
            ("听说 VP 能模拟打比赛，VP 指什么", "vp"),
            ("学姐经常提到的「封榜」是啥意思呀？", "封榜"),
            ("请问，什么叫“ｒｐ＋＋”？", "rp++"),
            ("队里都在聊，能问下「ACM」全称是什么？", "ACM"),
        ):
            with self.subTest(question=question):
                row = self.search(question)["quick_answer"]
                self.assertEqual(row["title"], term)
                self.assertEqual(parse_qs(urlsplit(row["url"]).query), {"term": [term]})
                result = build_training_digest(question)
                self.assertIn(row["text"], result["answer"])
                self.assertEqual(result["usage"]["total_tokens"], 0)

    def test_a_definition_cannot_swallow_other_requests(self):
        for question in (
            "VP 和 AC 有什么区别？", "为什么提交之后总是 WA？", "ACM 赛制是什么",
            "给我写代码，VP 是什么", "VP 是什么？怎么报名？", "怎么报名，VP 是什么？",
            "VPS 是什么意思", "请问 abcxyz", "vp！发我代码",
        ):
            with self.subTest(question=question):
                self.assertIsNone(lookup_definition(question))
        self.assertEqual(self.client.get("/api/search/", {"q": "one two three four"}).status_code, 400)
        self.assertEqual(self.client.get("/api/search/", {"q": "one two three four，FAKE 是什么意思"}).status_code, 400)

    def test_site_help_is_shared_and_does_not_claim_to_enroll_students(self):
        for q, url in (("如何签到", "/pulse"), ("怎么加入校队", "/school-surveys"),
                       ("怎么进入学校集训队？", "/school-surveys"), ("怎样参加本校的 ICPC 校队", "/school-surveys"),
                       ("GitHub", "/#support-project")):
            with self.subTest(query=q):
                hit = self.search(q)["quick_answer"]
                self.assertEqual(hit["url"], url)
                self.assertEqual(hit["text"], build_training_digest(q)["answer"])
        self.assertIsNone(self.search("VP", scope="competitions")["quick_answer"])
        self.assertFalse(self.search("!!!")["groups"])

    def collect(self, query, scope, batch):
        items = []
        params = {}
        while True:
            group = self.search(query, scope=scope, limit=batch, **params)["groups"][0]
            self.assertLessEqual(len(group["results"]), min(batch, 12))
            items.extend((item["type"], item["id"]) for item in group["results"])
            self.assertEqual(group["count"], len(items) + int(group["count_is_lower_bound"]))
            if not group["next_cursor"]:
                break
            self.assertTrue(group["results"])
            self.assertLess(len(items), 70)
            params["cursor"] = group["next_cursor"]
        self.assertEqual(len(items), len(set(items)))
        return items

    def test_wiki_continues_after_the_old_twelve_item_boundary(self):
        Article.objects.bulk_create([
            Article(title=f"校队指南 {i}", category=self.category, author=self.author)
            for i in range(27)
        ])
        self.assertEqual(len(self.collect("校队指南", "wiki", 20)), 27)

    def test_public_summary_does_not_load_full_accounts_or_query_each_author(self):
        Article.objects.bulk_create([
            Article(title=f"入门笔记 {i}", category=self.category, author=self.author)
            for i in range(12)
        ])
        with CaptureQueriesContext(connection) as queries:
            result = self.search("入门笔记", scope="wiki", limit=8)
        self.assertEqual(len(result["groups"][0]["results"]), 8)
        self.assertLessEqual(len(queries), 2)
        for entry in queries:
            columns = entry["sql"].partition(" FROM ")[0].lower()
            self.assertNotIn("password", columns)
            self.assertNotIn("email", columns)
            self.assertNotIn("phone", columns)

    def test_mixed_groups_resume_each_source_without_skips(self):
        for i in range(15):
            CompetitionPracticeLink.objects.create(
                source_key=f"station-{i}", year=2026 - i, series="icpc", stage="regional",
                short_name=f"花城站 {i}", official_name="花城", display_order=i,
            )
            CompetitionScheduleEntry.objects.create(
                competition_type="花城", event_date=date(2025, 9, 16 - i), location="花城",
                status=CompetitionScheduleEntry.Status.APPROVED, created_by=self.author,
            )
        first = self.collect("花城", "competitions", 5)
        self.assertEqual(len(first), 30)
        self.assertEqual(first, self.collect("花城", "competitions", 12))

    def test_scoped_cursor_never_grants_a_new_scope(self):
        self.assertFalse(self.search("writer", scope="admin", cursor="user:7")["groups"])
        for scope, cursor in (("all", "article:1"), ("wiki", "user:1"), ("wiki", "article:-1"),
                              ("wiki", "article:1,article:2"), ("wiki", "article:99999999999999")):
            response = self.client.get("/api/search/", {"q": "writer", "scope": scope, "cursor": cursor})
            self.assertEqual(response.status_code, 400)
