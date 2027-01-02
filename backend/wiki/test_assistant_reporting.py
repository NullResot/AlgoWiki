from datetime import datetime, timedelta

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APITestCase

from .assistant_reporting import assistant_stats
from .models import (
    AssistantDailyUsage,
    AssistantInteractionLog,
    AssistantProviderConfig,
    User,
)


class AssistantReportingTests(APITestCase):
    url = "/api/assistant-configs/stats/"

    @classmethod
    def setUpTestData(cls):
        cls.config = AssistantProviderConfig.objects.create(label="资料助手", is_default=True)
        cls.disabled = AssistantProviderConfig.objects.create(label="备用配置", is_enabled=False)
        cls.admin = User.objects.create_user(username="usageadmin", role=User.Role.ADMIN)
        cls.now = timezone.make_aware(datetime(2027, 1, 2, 0, 1))

    def record(self, age, **fields):
        fields.setdefault("config", self.config)
        entry = AssistantInteractionLog.objects.create(**fields)
        AssistantInteractionLog.objects.filter(pk=entry.pk).update(created_at=self.now - age)

    def overview(self):
        return assistant_stats(AssistantProviderConfig.objects.all(), now=self.now)

    def test_grouping_preserves_totals_and_does_not_guess_legacy_zero_token_origin(self):
        self.record(timedelta(hours=1), provider="builtin", model_name="builtin-competition-brief", response_ms=8)
        self.record(timedelta(hours=2), provider="builtin", model_name="builtin-no-source", response_ms=14)
        self.record(timedelta(hours=3), provider="deepseek", total_tokens=0, source_count=2)
        self.record(timedelta(hours=24), provider="deepseek", total_tokens=221, response_ms=908)
        self.record(timedelta(hours=4), success=False, error_message="private failure", user=self.admin)
        self.record(timedelta(hours=25), total_tokens=177, response_ms=1600)
        self.record(timedelta(days=7), config=self.disabled, success=False)
        self.record(timedelta(days=7, seconds=1), total_tokens=1000)
        self.record(timedelta(hours=1), config=None, total_tokens=1000)
        data = self.overview()
        self.assertNotIn("private failure", str(data))
        self.assertNotIn(self.admin.username, str(data))
        self.assertEqual([row["id"] for row in data["per_config"]], [self.config.pk, self.disabled.pk])
        totals = data["totals"]
        for category in ("direct", "clarifications", "unknown", "model_with_usage", "failures"):
            self.assertEqual(totals[f"last_24h_{category}"], 1)
        self.assertEqual(totals["last_24h_requests"], 5)
        self.assertEqual(totals["last_24h_success"], 4)
        self.assertEqual(totals["last_24h_tokens"], 221)
        self.assertEqual(totals["last_24h_model_with_usage_ms"], 908)
        self.assertEqual(totals["last_7d_requests"], 7)
        self.assertEqual(totals["last_7d_success"], 5)
        self.assertEqual(totals["last_7d_tokens"], 398)
        self.assertEqual(totals["last_7d_model_with_usage_ms"], 2508)
        self.assertEqual(totals["last_7d_direct_ms"], 8)
        self.assertEqual(data["per_config"][1]["last_7d_failures"], 1)
        for name, value in totals.items():
            self.assertEqual(value, sum(row[name] for row in data["per_config"]))

    def test_budget_uses_calendar_day_instead_of_rolling_request_window(self):
        self.record(timedelta(minutes=3), total_tokens=41)
        today = timezone.localdate(self.now)
        for day, count in [(today - timedelta(days=1), 41), (today, 901)]:
            AssistantDailyUsage.objects.create(
                config=self.config, day=day, request_count=1, token_count=count
            )
        data = self.overview()
        self.assertEqual(data["budget_day"], "2027-01-02")
        self.assertEqual(data["totals"]["last_24h_tokens"], 41)
        primary, backup = data["per_config"]
        self.assertEqual((primary["day_requests"], primary["day_tokens"]), (1, 901))
        self.assertEqual((backup["day_requests"], backup["day_tokens"]), (0, 0))

    def test_report_does_not_load_keys_or_individual_sessions_for_multiple_configs(self):
        AssistantProviderConfig.objects.bulk_create([
            AssistantProviderConfig(label=f"配置-{i}") for i in range(25)
        ])
        self.client.force_authenticate(self.admin)
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["per_config"]), 27)
        self.assertFalse(any(response.data["totals"].values()))
        reports = [q["sql"].lower() for q in queries if "assistant" in q["sql"].lower()]
        self.assertEqual(len(reports), 2)
        for column in ("api_key_encrypted", "session_id", "ip_address", "user_agent", "error_message"):
            self.assertNotIn(column, " ".join(reports))

    def test_only_managers_can_view_the_report_and_admin_cannot_edit(self):
        self.assertIn(self.client.get(self.url).status_code, (401, 403))
        student = User.objects.create_user(username="reportuser", role=User.Role.NORMAL)
        self.client.force_authenticate(student)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.post("/api/assistant-configs/", {}).status_code, 403)

    def test_no_config_returns_empty_counters(self):
        AssistantProviderConfig.objects.all().delete()
        data = self.overview()
        self.assertFalse(data["per_config"])
        self.assertFalse(any(data["totals"].values()))
