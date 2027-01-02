from datetime import timedelta

from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import AIModerationRecord as Record, Moment, MomentComment, MomentImage, MomentReport, User
from .moderation_reporting import community_totals, moderation_stats


@override_settings(QA_MODULE_ENABLED=False)
class ModerationReportTests(APITestCase):
    stats = "/api/ai-moderation-configs/stats/"
    entries = "/api/ai-moderation-records/"

    def setUp(self):
        self.manager = User.objects.create_user(username="reviewstats", role=User.Role.ADMIN)
        self.student = User.objects.create_user(username="reviewauthor", role=User.Role.NORMAL)
        self.client.force_authenticate(user=self.manager)

    def record(self, number, decision="approve", status="applied", **extra):
        extra.setdefault("target_type", "comment")
        return Record.objects.create(
            author=self.student, target_id=number, status=status, decision=decision,
            raw_response={"private": "excluded"}, content_fingerprint="not for display",
            **extra,
        )

    def test_suggestions_are_distinct_from_applied_outcomes(self):
        self.record(1, total_tokens=25)
        self.record(2, status="skipped")
        self.record(3, decision="reject")
        self.record(4, decision="reject", status="pending_review", target_type="moment")
        earlier = self.record(5, decision="manual", status="pending_review")
        Record.objects.filter(pk=earlier.pk).update(created_at=timezone.now() - timedelta(days=2))
        with self.assertNumQueries(2):
            summary = moderation_stats(Record.objects.all())
        day = summary["last_24h"]
        self.assertEqual((day["total"], day["approved"], day["rejected"]), (4, 2, 2))
        self.assertEqual(day["tokens"], 25)
        self.assertEqual((day["applied_approved"], day["applied_rejected"]), (1, 1))
        self.assertEqual((day["referred"], day["skipped"]), (1, 1))
        self.assertEqual(summary["last_7d"]["referred"], 2)
        self.assertEqual(summary["by_type"], [
            {"target_type": "comment", "total": 4}, {"target_type": "moment", "total": 1},
        ])
        self.assertNotIn("reviewauthor", str(summary))

    def test_old_tasks_remain_visible_in_the_current_queue_without_exposing_disabled_modules(self):
        past = timezone.now() - timedelta(minutes=30)
        old = self.record(11, "error", "error", retry_state="queued", next_retry_at=past, attempt_count=2)
        Record.objects.filter(pk=old.pk).update(created_at=past - timedelta(days=9))
        self.record(12, "error", "error", retry_state="queued", next_retry_at=past + timedelta(hours=1))
        self.record(13, "error", "error", retry_state="processing", last_attempt_at=past)
        self.record(14, "error", "error", retry_state="queued", next_retry_at=past, target_type="question")
        self.record(15, "error", "error", retry_state="processing", target_type="answer")
        report = self.client.get(self.stats)
        self.assertEqual(report.status_code, 200)
        self.assertEqual(report.data["queue"], {"queued": 2, "due": 1, "processing": 1})
        self.assertEqual(report.data["last_7d"]["total"], 2)
        for query, expected in [
            ({"due": "1"}, [11]),
            ({"retry_state": "queued"}, [12, 11]),
            ({"retry_state": "processing"}, [13]),
            ({"target_type": "question"}, []),
            ({"retry_state": "queued", "author": "unknown"}, []),
        ]:
            result = self.client.get(self.entries, query)
            self.assertEqual(result.status_code, 200)
            rows = result.data["results"]
            self.assertEqual([row["target_id"] for row in rows], expected)
            for row in rows:
                for key in ("retry_state", "next_retry_at", "attempt_count", "last_attempt_at"):
                    self.assertIn(key, row)
                self.assertNotIn("raw_response", row)
                self.assertNotIn("content_fingerprint", row)

    def test_permission_checks_and_pagination_on_equal_timestamps(self):
        for index in range(22):
            self.record(index + 1)
        Record.objects.all().update(created_at=timezone.now())
        page = self.client.get(self.entries, {"page": 2, "page_size": 20})
        self.assertEqual([row["target_id"] for row in page.data["results"]], [2, 1])
        self.client.force_authenticate(self.student)
        for url in (self.stats, self.entries):
            self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_authenticate(None)
        for url in (self.stats, self.entries):
            self.assertIn(self.client.get(url).status_code, (401, 403))

    def test_community_overview_keeps_existing_counts_and_does_not_multiply_images_by_comments(self):
        now = timezone.now()
        older = now - timedelta(days=4)
        post = Moment.objects.create(author=self.student, content="之前的动态", status="pending")
        Moment.objects.filter(pk=post.pk).update(created_at=older)
        Moment.objects.create(author=self.student, content="新动态", status="published")
        image = MomentImage.objects.create(moment=post, status="pending", size_bytes=41, thumbnail_size_bytes=20)
        MomentImage.objects.filter(pk=image.pk).update(created_at=older)
        MomentImage.objects.create(moment=post, status="rejected", size_bytes=17, thumbnail_size_bytes=6)
        MomentComment.objects.create(moment=post, author=self.manager, content="模拟内容", status="pending")
        MomentComment.objects.create(moment=post, author=self.student, content="模拟内容", status="hidden")
        report = MomentReport.objects.create(moment=post, target_type="moment", reporter=self.manager)
        MomentReport.objects.filter(pk=report.pk).update(created_at=older)
        with self.assertNumQueries(6):
            result = community_totals(now=now)
        self.assertEqual(result["last_24h"], {
            "moments": 1, "published": 1, "pending": 1, "images": 1, "images_pending": 1,
            "comments": 2, "reports": 0,
        })
        totals = result["totals"]
        self.assertEqual((totals["image_bytes"], totals["thumbnail_bytes"]), (58, 26))
        self.assertEqual((totals["images"], totals["images_rejected"]), (2, 1))
        self.assertEqual((totals["comments_pending"], totals["comments_hidden"]), (1, 1))
        self.assertEqual((totals["moments"], totals["reports_pending"]), (2, 1))
