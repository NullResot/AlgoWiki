from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from django.test import RequestFactory, SimpleTestCase
from django.utils import timezone

from .image_security import ImageUploadRateLimitError, enforce_image_upload_rate_limit


class ImageUploadFeedbackTests(SimpleTestCase):
    def setUp(self):
        self.start = timezone.now().replace(minute=1, second=0, microsecond=0)
        self.request = RequestFactory().post("/api/me/")
        self.actor = SimpleNamespace(pk=uuid4().hex)
        self.purpose = "feedback-" + uuid4().hex

    def upload(self, offset, **overrides):
        limits = {
            "burst_limit": 0, "min_interval_seconds": 30, "hourly_limit": 0, "daily_limit": 0,
            "ip_hourly_limit": 0, "ip_daily_limit": 0, "ip_hourly_bytes": 0, "ip_daily_bytes": 0,
        }
        now = self.start + timedelta(seconds=offset)
        with patch("wiki.image_security.timezone.now", return_value=now):
            enforce_image_upload_rate_limit(
                request=self.request, user=self.actor, purpose=self.purpose,
                upload_count=1, **(limits | overrides),
            )

    def test_failed_retry_reports_the_remaining_interval_without_extending_it(self):
        self.upload(0)
        with self.assertRaisesMessage(ImageUploadRateLimitError, "等待 24 秒"):
            self.upload(6.5)
        with self.assertRaisesMessage(ImageUploadRateLimitError, "等待 1 秒"):
            self.upload(29.6)

    def test_hourly_limit_reports_minutes_rounded_up(self):
        self.upload(0, hourly_limit=1, min_interval_seconds=0)
        with self.assertRaisesMessage(ImageUploadRateLimitError, "此账号一小时内上传图片次数已达上限，请等待 59 分钟"):
            self.upload(55, hourly_limit=1, min_interval_seconds=0)
