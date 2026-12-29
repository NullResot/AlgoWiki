"""Competition calendar sync scope and partial-failure regression tests."""
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from .competition_calendar import (
    NormalizedCompetitionEvent,
    normalize_source_sites,
    sync_competition_calendar,
)
from .models import CompetitionCalendarEvent


class CompetitionCalendarCommandScopeTests(SimpleTestCase):
    def test_zero_day_windows_are_not_replaced_by_defaults(self):
        summary = {
            "sites": {},
            "created": 0,
            "updated": 0,
            "deleted": 0,
            "skipped": 0,
            "failed_sites": [],
        }
        with patch(
            "wiki.management.commands.sync_competition_calendar.sync_competition_calendar",
            return_value=summary,
        ) as sync:
            call_command(
                "sync_competition_calendar",
                sites=" Codeforces,codeforces ",
                past_days=0,
                future_days=0,
                stdout=StringIO(),
            )
        sync.assert_called_once_with(
            source_sites=["codeforces"], past_days=0, future_days=0
        )

    def test_invalid_sites_do_not_trigger_a_wider_sync(self):
        for sites in ("codeforcess", "codeforces,typo", ", ,"):
            with self.subTest(sites=sites), patch(
                "wiki.management.commands.sync_competition_calendar.sync_competition_calendar"
            ) as sync:
                with self.assertRaises(CommandError):
                    call_command("sync_competition_calendar", sites=sites, stdout=StringIO())
                sync.assert_not_called()

    def test_default_all_sources_and_deduplication_are_preserved(self):
        self.assertEqual(
            normalize_source_sites(),
            [value for value, _ in CompetitionCalendarEvent.SourceSite.choices],
        )
        self.assertEqual(
            normalize_source_sites([" Codeforces ", "ATCODER", "codeforces"]),
            ["codeforces", "atcoder"],
        )


class CompetitionCalendarAtomicSyncTests(TestCase):
    def test_failed_site_rolls_back_partial_updates_and_other_site_continues(self):
        now = timezone.now()

        def row(site, source_id, title):
            return NormalizedCompetitionEvent(
                source_site=site,
                source_id=source_id,
                title=title,
                url=f"https://example.test/{source_id}",
                start_time=now + timedelta(days=1),
                end_time=now + timedelta(days=1, hours=2),
                duration_seconds=7200,
            )

        existing = row("codeforces", "existing", "old title")
        saved = CompetitionCalendarEvent.objects.create(
            source_site=existing.source_site,
            source_id=existing.source_id,
            title=existing.title,
            url=existing.url,
            start_time=existing.start_time,
            end_time=existing.end_time,
            duration_seconds=existing.duration_seconds,
            last_synced_at=now - timedelta(days=1),
        )
        other = row("atcoder", "other", "another site")
        update_or_create = CompetitionCalendarEvent.objects.update_or_create

        def fail_mid_batch(**kwargs):
            if kwargs["source_id"] == "broken":
                raise DatabaseError("simulated write failure")
            return update_or_create(**kwargs)

        with patch.dict(
            "wiki.competition_calendar.SOURCE_FETCHERS",
            {
                "codeforces": lambda: [
                    row("codeforces", "existing", "partial update"),
                    row("codeforces", "new", "partial create"),
                    row("codeforces", "broken", "cannot write"),
                ],
                "atcoder": lambda: [other],
            },
            clear=True,
        ), patch.object(
            CompetitionCalendarEvent.objects,
            "update_or_create",
            side_effect=fail_mid_batch,
        ):
            summary = sync_competition_calendar(source_sites=["codeforces", "atcoder"])

        saved.refresh_from_db()
        self.assertEqual(saved.title, "old title")
        self.assertEqual(saved.last_synced_at, now - timedelta(days=1))
        self.assertFalse(
            CompetitionCalendarEvent.objects.filter(
                source_site="codeforces", source_id="new"
            ).exists()
        )
        self.assertTrue(
            CompetitionCalendarEvent.objects.filter(
                source_site="atcoder", source_id="other"
            ).exists()
        )
        self.assertEqual(summary["failed_sites"], ["codeforces"])
        self.assertEqual(summary["sites"]["codeforces"]["updated"], 0)
        self.assertEqual(summary["sites"]["codeforces"]["created"], 0)
        self.assertEqual(summary["created"], 1)
        self.assertEqual(summary["updated"], 0)
