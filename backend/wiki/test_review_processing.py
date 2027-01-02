from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from .ai_moderation import (
    AIModerationProviderError,
    REVIEW_CLAIM_TIMEOUT,
    content_fingerprint,
    process_due_ai_moderation_records,
    retry_ai_moderation_record,
)
from .models import (
    AIModerationConfig,
    AIModerationRecord as Record,
    Article,
    ArticleComment,
    Category,
    User,
    UserNotification,
)


class ReviewProcessingTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(username="student-review")
        self.article = Article.objects.create(
            title="队员笔记", category=Category.objects.create(name="组队"), author=self.author,
        )
        self.config = AIModerationConfig.get_solo()
        self.config.is_enabled = self.config.comment_enabled = True
        self.config.auto_approve_safe = True
        self.config.set_api_key("test-only-disabled-provider")
        self.config.save()
        provider = patch("wiki.ai_moderation.invoke_ai_moderation_completion")
        self.invoke = provider.start()
        self.addCleanup(provider.stop)
        self.safe = {"choices": [{"message": {"content": (
            '{"risk_level":"safe","suggested_action":"approve","summary":"可发布"}'
        )}}], "usage": {}}
        self.invoke.return_value = self.safe

    def enqueue(self):
        item = ArticleComment.objects.create(
            article=self.article, author=self.author, content="请分享选拔赛的报名通知。",
        )
        record = Record.objects.create(
            config=self.config, author=self.author, target_type=Record.TargetType.COMMENT,
            target_id=item.pk, content_fingerprint=content_fingerprint(item, Record.TargetType.COMMENT),
            retry_state=Record.RetryState.QUEUED, status=Record.Status.ERROR,
            decision=Record.Decision.ERROR, next_retry_at=timezone.now() - timedelta(seconds=1),
        )
        return item, record

    def test_abrupt_stop_only_claims_one_item_and_uncertain_outcome_goes_to_review(self):
        items = [self.enqueue() for _ in range(4)]
        with patch("wiki.ai_moderation.retry_ai_moderation_record", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                process_due_ai_moderation_records(limit=4)
        self.assertEqual(Record.objects.filter(retry_state="processing").count(), 1)
        self.assertEqual(Record.objects.filter(retry_state="queued").count(), 3)
        self.assertEqual(process_due_ai_moderation_records(limit=4), 3)
        self.assertEqual(process_due_ai_moderation_records(limit=4), 0)
        item, first = items[0]
        first.refresh_from_db()
        self.assertIsNotNone(first.last_attempt_at)
        future = first.last_attempt_at + REVIEW_CLAIM_TIMEOUT + timedelta(seconds=1)
        with patch("wiki.ai_moderation.timezone.now", return_value=future):
            self.assertEqual(process_due_ai_moderation_records(limit=4), 1)
            self.assertEqual(process_due_ai_moderation_records(limit=4), 0)
        first.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(item.status, ArticleComment.Status.PENDING)
        self.assertEqual(first.retry_state, "finished")
        self.assertEqual(first.status, "pending_review")
        self.assertIn("人工复核", first.summary)
        self.assertEqual(ArticleComment.objects.filter(status="visible").count(), 3)
        self.assertEqual(self.invoke.call_count, 3)
        self.assertEqual(UserNotification.objects.filter(user=self.author).count(), 3)

    def test_expired_work_is_not_dispatched_a_second_time(self):
        item, record = self.enqueue()
        old = timezone.now() - REVIEW_CLAIM_TIMEOUT - timedelta(seconds=1)
        Record.objects.filter(pk=record.pk).update(
            retry_state="processing", last_attempt_at=old, next_retry_at=None,
        )
        record.refresh_from_db()
        retry_ai_moderation_record(record)
        self.invoke.assert_not_called()
        item.refresh_from_db()
        record.refresh_from_db()
        self.assertEqual(record.status, "pending_review")
        self.assertEqual(item.status, ArticleComment.Status.PENDING)
        self.assertFalse(UserNotification.objects.exists())

    def test_slow_result_exceeding_the_deadline_cannot_approve(self):
        item, old = self.enqueue()
        now = timezone.now()
        def clock():
            return now + REVIEW_CLAIM_TIMEOUT + timedelta(seconds=1) if self.invoke.called else now
        with patch("wiki.ai_moderation.timezone.now", side_effect=clock):
            self.assertEqual(process_due_ai_moderation_records(), 1)
        self.invoke.assert_called_once()
        item.refresh_from_db()
        old.refresh_from_db()
        self.assertEqual(item.status, ArticleComment.Status.PENDING)
        self.assertEqual(old.status, "pending_review")
        self.assertEqual(Record.objects.exclude(pk=old.pk).get().status, "skipped")
        self.assertFalse(UserNotification.objects.exists())

    def test_a_second_worker_can_expire_a_claim_while_a_late_call_is_in_flight(self):
        item, record = self.enqueue()
        def slow_response(**kwargs):
            self.assertEqual(process_due_ai_moderation_records(), 0)
            future = timezone.now() + REVIEW_CLAIM_TIMEOUT + timedelta(seconds=1)
            with patch("wiki.ai_moderation.timezone.now", return_value=future):
                self.assertEqual(process_due_ai_moderation_records(), 1)
            return self.safe
        self.invoke.side_effect = slow_response
        self.assertEqual(process_due_ai_moderation_records(), 1)
        self.invoke.assert_called_once()
        item.refresh_from_db()
        record.refresh_from_db()
        self.assertEqual(item.status, ArticleComment.Status.PENDING)
        self.assertEqual(record.status, "pending_review")
        self.assertEqual(Record.objects.exclude(pk=record.pk).get().status, "skipped")
        self.assertFalse(UserNotification.objects.exists())

    def test_retry_skips_an_earlier_human_decision_and_never_notifies_twice(self):
        item, record = self.enqueue()
        def human_review(**kwargs):
            ArticleComment.objects.filter(pk=item.pk).update(status="hidden", review_note="人工决定")
            return self.safe
        self.invoke.side_effect = human_review
        self.assertEqual(process_due_ai_moderation_records(), 1)
        self.assertEqual(process_due_ai_moderation_records(), 0)
        item.refresh_from_db()
        self.assertEqual((item.status, item.review_note), ("hidden", "人工决定"))
        self.assertEqual(Record.objects.exclude(pk=record.pk).get().status, "skipped")
        self.assertFalse(UserNotification.objects.exists())
        self.invoke.assert_called_once()

    def test_legacy_interrupted_claim_with_no_start_time_is_handed_off(self):
        item, record = self.enqueue()
        Record.objects.filter(pk=record.pk).update(
            retry_state="processing", last_attempt_at=None,
            created_at=timezone.now() - timedelta(days=1),
        )
        self.assertEqual(process_due_ai_moderation_records(), 1)
        self.invoke.assert_not_called()
        record.refresh_from_db()
        self.assertEqual(record.status, "pending_review")
        self.assertIsNone(record.next_retry_at)

    def test_processing_error_does_not_strand_other_candidates(self):
        item, first = self.enqueue()
        other, _ = self.enqueue()
        def one_interruption(record):
            if record.pk == first.pk:
                raise ValueError("private data")
            return retry_ai_moderation_record(record)
        with patch("wiki.ai_moderation.retry_ai_moderation_record", side_effect=one_interruption):
            with self.assertLogs("algowiki.api", level="ERROR") as logs:
                self.assertEqual(process_due_ai_moderation_records(), 2)
        self.assertNotIn("private data", str(logs.output))
        item.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(item.status, ArticleComment.Status.PENDING)
        self.assertEqual(other.status, ArticleComment.Status.VISIBLE)
        self.assertFalse(Record.objects.exclude(retry_state="finished").exists())

    def test_provider_error_keeps_existing_backoff_and_content_pending(self):
        item, record = self.enqueue()
        self.invoke.side_effect = AIModerationProviderError("provider offline")
        self.assertEqual(process_due_ai_moderation_records(), 1)
        retry = Record.objects.exclude(pk=record.pk).get()
        self.assertEqual(retry.retry_state, "queued")
        self.assertEqual(retry.next_retry_at - retry.last_attempt_at, timedelta(minutes=1))
        self.assertEqual(process_due_ai_moderation_records(), 0)
        item.refresh_from_db()
        self.assertEqual(item.status, ArticleComment.Status.PENDING)
        self.assertFalse(UserNotification.objects.exists())
