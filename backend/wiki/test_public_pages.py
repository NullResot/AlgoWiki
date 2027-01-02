import tempfile
from datetime import timedelta
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

from django.test import TestCase, override_settings
from django.utils import timezone

from .models import Article, Category, CompetitionCalendarEvent, CompetitionPracticeLink, CompetitionZoneSection, User
from .models import CompetitionNotice, CompetitionScheduleEntry, TrickEntry


class PreviewHead(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.meta = {}
        self.title = ""
        self.in_title = False
        self.canonical = ""
        self.scripts = []
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag == "title":
            self.in_title = True
        if tag == "script":
            self.scripts.append(data.get("src"))
        if tag == "meta":
            self.meta[data.get("name") or data.get("property")] = data.get("content")
        if tag == "link" and data.get("rel") == "canonical":
            self.canonical = data["href"]

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data


@override_settings(SERVE_FRONTEND=True, PUBLIC_SITE_URL="https://wiki.example.org", DEBUG=False)
class PublicPageTests(TestCase):
    origin = "https://wiki.example.org"

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(username="sample_author", role=User.Role.ADMIN)
        cls.category = Category.objects.create(name="术语", slug="xcpc-common-terms")
        cls.article = Article.objects.create(
            author=cls.owner, title="竞赛术语", category=cls.category,
            status=Article.Status.PUBLISHED, summary="阅读比赛公告时常见的缩写。",
            content_md="| 缩写 | 说明 |\n| --- | --- |\n| VP | 模拟参赛 |\n| rp++ | 祝福 |",
        )
        cls.path = f"/wiki/{cls.article.pk}"
        cls.draft = Article.objects.create(
            author=cls.owner, title="未公布的稿件", summary="尚未公开内容",
            category=cls.category, status=Article.Status.DRAFT,
        )
        cls.contest = CompetitionPracticeLink.objects.create(
            source_key="different-record", short_name="沈阳", official_name="沈阳区域赛", year=2025,
            series="icpc", stage="regional",
        )
        start = timezone.now().replace(minute=0, second=0, microsecond=0) + timedelta(hours=3)
        cls.event = CompetitionCalendarEvent.objects.create(
            source_site="atcoder", source_id="abc910", title="AtCoder Beginner Contest 910",
            start_time=start, end_time=start + timedelta(minutes=100), url="https://example.org/contest",
        )

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(self.settings(FRONTEND_DIST_DIR=directory))
        Path(directory, "index.html").write_text(
            '<html><head><title>AlgoWiki</title><script src="/assets/site.js"></script></head>'
            '<body><div id="app"></div></body></html>', encoding="utf-8",
        )

    def head(self, path):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        content = b"".join(response.streaming_content) if response.streaming else response.content
        page = PreviewHead(content.decode())
        self.assertEqual(page.scripts, ["/assets/site.js"])
        return page

    def test_home_needs_no_queries_and_keeps_tracking_values_out_of_preview(self):
        with self.assertNumQueries(0):
            page = self.head("/?invite=demo-public-ignore")
        self.assertEqual(page.canonical, self.origin + "/")
        self.assertEqual(page.meta["og:url"], page.canonical)
        self.assertIn("算法竞赛知识库", page.title)
        self.assertIn("ICPC", page.meta["description"])
        self.assertTrue(page.meta["og:image"].startswith(self.origin + "/"))
        self.assertNotIn("demo-public-ignore", str(page.meta))

    def test_same_article_uses_one_canonical_address_and_only_a_real_term_can_be_shared(self):
        for path in (self.path, f"/wiki?article={self.article.id}&category=xcpc-common-terms"):
            with self.assertNumQueries(1):
                page = self.head(path)
            self.assertEqual(page.canonical, self.origin + self.path)
            self.assertEqual(page.meta["og:title"], page.title)
            self.assertEqual(page.meta["og:type"], "article")
            self.assertIn(self.article.title, page.title)
        self.assertEqual(self.head(self.path + "?term=rp%2B%2B").meta["og:url"], self.origin + self.path + "?term=rp%2B%2B")
        vp = self.head(self.path + "?term=VP&note=demo-private-note")
        self.assertIn("模拟参赛", vp.meta["description"])
        self.assertEqual(self.head(self.path + "?term=ｖＰ").meta["og:url"], vp.meta["og:url"])
        self.assertNotIn("demo-private-note", str(vp.meta))
        self.assertEqual(vp.canonical, self.origin + self.path)
        self.assertNotIn("unknown-words", str(self.head(self.path + "?term=unknown-words").meta))

    def test_unpublished_private_and_missing_content_cannot_supply_public_metadata(self):
        self.client.force_login(self.owner)
        for path in (f"/wiki/{self.draft.id}", "/wiki/9999999", "/auth?invite=secret", "/profile/learning",
                     "/bookmarks?title=secret", "/profile/stars",
                     "/search?q=secret", "/review", "/manage", "/moments", "/wiki/999999999999999999999999"):
            page = self.head(path)
            self.assertIn("noindex", page.meta["robots"])
            self.assertFalse(page.canonical)
            self.assertNotIn("og:url", page.meta)
            self.assertNotIn("secret", str(page.meta))
            self.assertNotIn(self.draft.title, page.title)
        self.category.is_visible = False
        self.category.save()
        hidden = self.head(self.path)
        self.assertNotIn(self.article.title, hidden.title)
        self.assertNotIn(self.article.summary, str(hidden.meta))
        self.assertIn("noindex", hidden.meta["robots"])

    def test_escaped_public_title_and_summary_are_plain_text(self):
        self.article.title = '队员 "A" </title><script>unexpected()</script> & Wiki'
        self.article.summary = '报名须知 " /><meta name="unwanted" content="x">'
        self.article.save()
        page = self.head(self.path)
        self.assertIn("队员", page.title)
        self.assertNotIn("unwanted", page.meta)
        self.assertIn("报名须知", page.meta["description"])

    def test_contest_ids_must_agree_with_the_source_and_open_calendar_section(self):
        base = f"/competitions?tab=practice&practice={self.contest.pk}"
        page = self.head(base + "&search=secret&progress=saved")
        self.assertIn("沈阳", page.title)
        self.assertIn("2025", page.title)
        self.assertEqual(page.meta["og:url"], self.origin + base + "&source=different-record")
        self.assertFalse(self.head(base + "&source=old").canonical)
        self.assertFalse(self.head(base + "&source=").canonical)
        self.assertFalse(self.head(base + "&practice=22").canonical)
        self.assertNotIn("secret", str(page.meta))
        tab = CompetitionZoneSection.objects.create(
            key="dates", title="赛事", target_type="builtin", builtin_view="calendar", is_visible=True,
        )
        path = f"/competitions?tab=calendar&event={self.event.pk}"
        event = self.head(path)
        self.assertIn("910", event.title)
        self.assertIn("北京时间", event.meta["description"])
        self.assertIn(timezone.localtime(self.event.start_time).strftime("%H:%M"), event.meta["description"])
        self.assertEqual(event.meta["og:url"], self.origin + f"/competitions?tab=dates&event={self.event.pk}")
        tab.is_visible = False
        tab.save()
        self.assertNotIn(self.event.title, self.head(path).title)
        self.assertFalse(self.head(path).canonical)

    def test_crawlers_get_only_visible_canonical_pages(self):
        approved = TrickEntry.objects.create(title="公开技巧", author=self.owner, status="approved")
        pending = TrickEntry.objects.create(title="未公开技巧", author=self.owner, status="pending")
        visible = CompetitionNotice.objects.create(created_by=self.owner, title="赛事公告", series="icpc")
        hidden = CompetitionNotice.objects.create(created_by=self.owner, title="未公开", series="icpc", is_visible=False)
        robots = self.client.get("/robots.txt")
        self.assertEqual(robots.status_code, 200)
        self.assertIn("Sitemap: " + self.origin + "/sitemap.xml", robots.content.decode())
        sitemap = self.client.get("/sitemap.xml")
        self.assertEqual(sitemap.status_code, 200)
        pages = [tag.text for tag in ElementTree.fromstring(sitemap.content).findall(".//{*}loc")]
        self.assertEqual(len(pages), len(set(pages)))
        self.assertIn(self.origin + self.path, pages)
        self.assertIn(self.origin + f"/competitions?tab=tricks&trick={approved.pk}", pages)
        self.assertNotIn(self.origin + f"/competitions?tab=tricks&trick={pending.pk}", pages)
        self.assertIn(self.origin + f"/competitions?tab=notice&notice={visible.pk}", pages)
        self.assertNotIn(self.origin + f"/competitions?tab=notice&notice={hidden.pk}", pages)
        self.assertNotIn(self.origin + f"/wiki/{self.draft.pk}", pages)
        self.assertFalse(any("/profile" in p or "/auth" in p or "/search" in p for p in pages))
        self.article.status = Article.Status.HIDDEN
        self.article.save()
        self.assertNotIn(self.origin + self.path, self.client.get("/sitemap.xml").content.decode())

    def test_only_the_published_notice_and_public_schedule_get_previews(self):
        notice = CompetitionNotice.objects.create(
            created_by=self.owner, title="区域赛通知", series="icpc", year=2026,
            content_md="竞赛公告正文", review_note="演示批注",
        )
        schedule = CompetitionScheduleEntry.objects.create(
            competition_type="校际赛", event_date=timezone.localdate(), location="测试校区",
            announcement=notice, created_by=self.owner, qq_group="111222333",
        )
        revision = CompetitionNotice.objects.create(
            created_by=self.owner, title="非正式修订", revision_of=notice, series="icpc", year=2026,
        )
        link = f"/competitions?tab=notice&notice={notice.pk}"
        other = f"/competitions?tab=schedule&schedule={schedule.pk}"
        self.assertEqual(self.head(link).canonical, self.origin + link)
        self.assertNotIn("演示批注", str(self.head(link).meta))
        self.assertNotIn("111222333", str(self.head(other).meta))
        self.assertIn("校际赛", self.head(other).title)
        self.assertFalse(self.head(f"/competitions?tab=notice&notice={revision.id}").canonical)
        notice.is_visible = False
        notice.save()
        self.assertFalse(self.head(link).canonical)
        self.assertFalse(self.head(other).canonical)
        self.assertFalse(self.head(f"/competitions?tab=notice&notice={notice.id}abc").canonical)

    def test_unapproved_tricks_and_expired_events_do_not_get_previews(self):
        trick = TrickEntry.objects.create(title="树上技巧", author=self.owner, status="approved")
        link = f"/competitions?tab=tricks&trick={trick.id}"
        self.assertEqual(self.head(link).meta["og:url"], self.origin + link)
        trick.status = TrickEntry.Status.PENDING
        trick.save()
        self.assertFalse(self.head(link).canonical)
        self.event.start_time -= timedelta(days=35)
        self.event.end_time -= timedelta(days=35)
        self.event.save()
        self.assertFalse(self.head(f"/competitions?tab=calendar&event={self.event.id}").canonical)

    def test_notice_outline_avoids_body_and_review_history_without_changing_access_or_detail(self):
        common = dict(created_by=self.owner, series="icpc", year=2026, content_md="正文" * 1200, review_note="内部批注")
        item = CompetitionNotice.objects.create(title="区域赛", **common)
        CompetitionNotice.objects.create(title="未发布", is_visible=False, **common)
        CompetitionNotice.objects.create(title="待审核", status="pending", **common)
        CompetitionNotice.objects.create(title="修订中", revision_of=item, **common)
        path = "/api/competition-notices/"
        with self.assertNumQueries(2) as logged:
            outline = self.client.get(path, {"view": "outline", "include_hidden": "1"}).data["results"]
        self.assertEqual([row["id"] for row in outline], [item.id])
        self.assertEqual(outline[0]["created_by"]["id"], self.owner.id)
        for field in ("content_md", "review_note", "reviewer", "contributors"):
            self.assertNotIn(field, outline[0])
        self.assertNotIn("content_md", logged.captured_queries[-1]["sql"])
        self.assertEqual(self.client.get(f"{path}{item.pk}/?view=outline").data["content_md"], item.content_md)
        self.assertIn("content_md", self.client.get(path).data["results"][0])
        self.client.force_login(self.owner)
        staff = self.client.get(path, {"view": "outline", "include_hidden": "1"}).data
        self.assertEqual(staff["count"], 3)
        self.assertEqual(self.client.get(f"/api/articles/{self.draft.id}/").data["can_share"], False)
        self.assertEqual(self.client.get(f"/api/articles/{self.article.id}/").data["can_share"], True)

    @override_settings(PUBLIC_SITE_URL="https://test.algowiki.cn")
    def test_test_domain_is_not_indexable(self):
        self.assertIn("noindex", self.head("/").meta["robots"])
        self.assertIn("Disallow: /\n", self.client.get("/robots.txt").content.decode())
        self.assertEqual(self.client.get("/sitemap.xml").status_code, 404)
