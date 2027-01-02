from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from .models import Announcement, AnnouncementRead, User


class AnnouncementReaderTests(APITestCase):
    path = "/api/announcements/reader/"

    @classmethod
    def setUpTestData(cls):
        cls.editor = User.objects.create_user(username="reader_editor", role=User.Role.ADMIN)
        cls.student = User.objects.create_user(username="reader_student")
        cls.school = User.objects.create_user(username="reader_school", role=User.Role.SCHOOL)
        for i in range(5):
            Announcement.objects.create(
                title=f"新闻{i}", content_md=f"正文{i}", priority=i, created_by=cls.editor,
                is_published=True, show_on_home=True, show_as_popup=False,
            )
        cls.notice = Announcement.objects.create(
            title="公共公告", content_md="公共内容", priority=7, created_by=cls.editor,
            is_published=True, show_as_banner=True, show_on_home=False, show_as_popup=True,
        )
        for priority, audience in enumerate((
            Announcement.TargetAudience.LOGGED_IN, Announcement.TargetAudience.SCHOOL,
            Announcement.TargetAudience.ADMIN,
        ), start=8):
            Announcement.objects.create(
                title=f"限定{priority}", content_md=f"专属{priority}", priority=priority,
                target_audience=audience, created_by=cls.editor, is_published=True,
                show_as_banner=True, show_on_home=True, show_as_popup=True,
            )

    def test_header_never_fetches_an_authors_profile_or_reader_counts(self):
        with self.assertNumQueries(2):
            response = self.client.get(self.path)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(set(response.data), {"banner", "candidate"})
        self.assertEqual(response.data["candidate"]["content_md"], "公共内容")
        self.assertEqual(set(response.data["banner"]), {"id", "title", "summary", "level"})
        self.assertNotIn("created_by", response.data["candidate"])
        self.assertNotIn("read_count", response.data["candidate"])

    def test_home_history_is_bounded_and_matches_the_current_audience(self):
        for user, expected in [(self.editor, "限定10"), (self.school, "限定9"),
                               (self.student, "限定8"), (None, "公共公告")]:
            self.client.force_authenticate(user)
            with self.subTest(user=user), self.assertNumQueries(3):
                response = self.client.get(self.path, {"home": 1})
                self.assertEqual(response.data["candidate"]["title"], expected)
                self.assertEqual(response.data["banner"]["title"], expected)
                news = response.data["news"]
                self.assertEqual(len(news), 3)
                self.assertEqual(set(news[0]), {"id", "title", "level", "created_at"})
                self.assertEqual(news[0]["title"], expected if user else "新闻4")
        self.assertNotIn("限定", str(response.data))
        self.assertNotIn("专属", str(response.data))

    def test_read_status_does_not_hide_an_independently_scheduled_banner(self):
        self.client.force_authenticate(self.student)
        AnnouncementRead.objects.create(user=self.student, announcement=self.notice)
        Announcement.objects.exclude(pk=self.notice.pk).update(archived_at=timezone.now())
        data = self.client.get(self.path, {"home": 1}).data
        self.assertIsNone(data["candidate"])
        self.assertEqual(data["banner"]["id"], self.notice.pk)
        self.assertFalse(data["news"])
        for bounds in [
            {"end_at": timezone.now() - timedelta(days=1)},
            {"end_at": None, "start_at": timezone.now() + timedelta(days=1)},
        ]:
            Announcement.objects.filter(pk=self.notice.pk).update(**bounds)
            self.assertEqual(self.client.get(self.path).data, {"candidate": None, "banner": None})
