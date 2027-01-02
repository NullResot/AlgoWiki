from datetime import timedelta

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import (
    Article, ArticleComment, ArticleStar, Category, CompetitionCalendarEvent, CompetitionNotice,
    CompetitionPracticeLink, CompetitionPracticeLinkProposal, CompetitionScheduleEntry, ContributionEvent,
    Moment, MomentFavorite, MomentLike, MomentSettings,
    PracticeProgress, TrickEntry, TrickEntryMastery, User,
)


class TrainingTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user(username="student")
        cls.teammate = User.objects.create_user(username="teammate")
        cls.category = Category.objects.create(name="阶段任务", slug="xcpc-stages")
        cls.guide = Article.objects.create(
            title="阶段任务｜有语法基础", category=cls.category, author=cls.student, content_md="第一步"
        )
        cls.entry = CompetitionPracticeLink.objects.create(
            source_key="regional-2026", year=2026, series="icpc", stage="regional",
            short_name="西安站", official_name="区域赛", created_by=cls.student,
            practice_links=[{"label": "OJ", "url": "https://example.com/round"}],
        )
        cls.empty = CompetitionPracticeLink.objects.create(
            source_key="other-2025", year=2025, series="ccpc", stage="network",
            short_name="网络赛", official_name="网络预选赛", created_by=cls.student,
        )

    def test_public_home_returns_only_published_visible_guides_and_next_three_contests(self):
        for status in (Article.Status.DRAFT, Article.Status.HIDDEN):
            Article.objects.create(
                title=status, status=status, category=self.category, author=self.student
            )
        hidden = Category.objects.create(name="不可见", slug="xcpc-training", is_visible=False)
        Article.objects.create(title="不可见", category=hidden, author=self.student)
        now = timezone.now()
        for day in (4, 2, -1, 3, 1):
            CompetitionCalendarEvent.objects.create(
                source_site="atcoder", source_id=f"abc{day}", title=str(day),
                url="https://example.com", start_time=now + timedelta(days=day),
                end_time=now + timedelta(days=day, hours=2), duration_seconds=7200,
            )
        for user in (None, self.student):
            self.client.force_authenticate(user)
            with self.assertNumQueries(2):
                response = self.client.get("/api/training/overview/")
            self.assertEqual(response.status_code, 200)
            self.assertEqual([x["id"] for x in response.data["guides"]], [self.guide.pk])
            self.assertEqual([x["title"] for x in response.data["upcoming"]], ["1", "2", "3"])

    def test_overview_includes_live_events_before_upcoming(self):
        now = timezone.now()
        CompetitionCalendarEvent.objects.create(
            source_site="atcoder", source_id="live", title="正在比赛", url="https://example.com",
            start_time=now - timedelta(minutes=5), end_time=now + timedelta(minutes=25), duration_seconds=1800,
        )
        data = self.client.get("/api/training/overview/").data
        self.assertEqual(data["upcoming"][0]["status"], "ongoing")

    def test_progress_foreign_keys_support_older_application_versions(self):
        with connection.cursor() as cursor:
            if connection.vendor == "sqlite":
                cursor.execute("PRAGMA foreign_key_list(wiki_practiceprogress)")
                rules = {row[3]: row[6] for row in cursor.fetchall()}
                self.assertEqual(rules, {"user_id": "CASCADE", "entry_id": "CASCADE"})
            elif connection.vendor == "mysql":
                cursor.execute(
                    "SELECT DELETE_RULE FROM information_schema.REFERENTIAL_CONSTRAINTS "
                    "WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = %s",
                    [PracticeProgress._meta.db_table],
                )
                self.assertEqual([row[0] for row in cursor.fetchall()], ["CASCADE", "CASCADE"])

    def test_pre_progress_models_can_remove_parents_after_rollback(self):
        # Rehearse the previous ORM's delete collector only in the disposable test database.
        apps = MigrationExecutor(connection).loader.project_state(
            [("wiki", "0080_track_replay_page_views")]
        ).apps
        temporary_owner = User.objects.create_user(username="rollback_fixture")
        PracticeProgress.objects.create(user=temporary_owner, entry=self.entry, status="planned")
        PracticeProgress.objects.create(user=self.student, entry=self.empty, status="reviewed")
        apps.get_model("wiki", "User").objects.get(pk=temporary_owner.pk).delete()
        self.assertEqual(PracticeProgress.objects.count(), 1)
        apps.get_model("wiki", "CompetitionPracticeLink").objects.get(pk=self.empty.pk).delete()
        self.assertEqual(PracticeProgress.objects.count(), 0)

    def test_progress_is_private_reversible_and_does_not_change_contest_or_score(self):
        endpoint = "/api/training/progress/"
        detail = f"{endpoint}{self.entry.pk}/"
        self.assertIn(self.client.post(detail, {"status": "planned"}).status_code, (401, 403))
        self.assertIn(self.client.get(endpoint).status_code, (401, 403))
        self.client.force_authenticate(self.student)
        for choice in ("planned", "planned", "reviewing", "reviewed"):
            response = self.client.post(detail, {"status": choice, "user": self.teammate.pk})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data["status"], choice)
            self.assertEqual(response.data["id"], self.entry.pk)
        self.assertEqual(PracticeProgress.objects.count(), 1)
        self.assertEqual(self.client.post(detail, {"status": "accepted"}).status_code, 400)
        self.assertEqual(self.client.post(f"{endpoint}9999/", {"status": "planned"}).status_code, 404)
        with self.assertNumQueries(1):
            listing = self.client.get(endpoint)
        self.assertEqual(listing.data[0]["short_name"], "西安站")
        self.assertIn("no-store", listing["Cache-Control"])
        self.client.force_authenticate(self.teammate)
        self.assertEqual(self.client.get(endpoint).data, [])
        self.assertEqual(self.client.delete(detail).status_code, 204)
        other = self.client.get("/api/competition-practice-links/", {"progress": "reviewed"})
        self.assertEqual(other.data["count"], 0)
        self.assertEqual(self.client.get("/api/competition-practice-links/?progress=saved").data["count"], 0)
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.get("/api/competition-practice-links/?progress=saved").data["count"], 1)
        self.assertEqual(self.client.get("/api/competition-practice-links/?progress=reviewed").data["count"], 1)
        self.assertEqual(self.client.delete(detail).status_code, 204)
        self.assertFalse(PracticeProgress.objects.exists())
        self.student.refresh_from_db()
        self.assertEqual(self.student.competition_contribution_score, 0)
        self.assertEqual(CompetitionPracticeLink.objects.count(), 2)

    def test_practice_search_filters_and_global_credits(self):
        url = "/api/competition-practice-links/"
        for params in ({"search": "2026 ICPC 西安"}, {"has_links": "1"}, {"ids": str(self.entry.pk)}):
            data = self.client.get(url, params).data
            self.assertEqual([row["id"] for row in data["results"]], [self.entry.pk])
        for params in ({"ids": ""}, {"ids": "xx"}, {"progress": "planned"}, {"practice": "9" * 100}):
            self.assertEqual(self.client.get(url, params).data["count"], 0)
        with self.assertNumQueries(3):
            taxonomy = self.client.get(url + "taxonomy/").data
        self.assertEqual(taxonomy["years"], [2026, 2025])
        self.assertEqual([row["count"] for row in taxonomy["series"]], [1, 1])
        CompetitionPracticeLinkProposal.objects.create(
            target_entry=self.entry, proposer=self.teammate, proposed_year=2026,
            proposed_series="icpc", proposed_stage="regional", proposed_short_name="西安站",
            proposed_official_name="区域赛", status="approved"
        )
        with self.assertNumQueries(2):
            contributors = self.client.get(url + "contributors/").data
        by_id = {item["user"]["id"]: item for item in contributors}
        self.assertEqual(by_id[self.student.pk]["created_entry_count"], 2)
        self.assertEqual(by_id[self.teammate.pk]["approved_revision_count"], 1)

    def test_guest_transfer_is_explicit_bounded_and_keeps_existing_status(self):
        url = "/api/training/progress/"
        rows = [
            {"id": self.entry.pk, "source_key": self.entry.source_key, "status": "reviewing", "user": self.teammate.pk},
            {"id": self.empty.pk, "source_key": self.empty.source_key, "status": "planned"},
            {"id": self.empty.pk, "source_key": self.empty.source_key, "status": "reviewed"},
            {"id": 9999, "source_key": "stale", "status": "planned"},
        ]
        self.assertIn(self.client.post(url, rows, format="json").status_code, (401, 403))
        self.client.force_authenticate(self.student)
        PracticeProgress.objects.create(user=self.student, entry=self.entry, status="reviewed")
        mismatch = self.client.post(url, [
            {"id": self.empty.pk, "status": "planned", "source_key": "old-event"}
        ], format="json")
        self.assertEqual(mismatch.data["confirmed"], [])
        for _ in range(2):
            response = self.client.post(url, rows, format="json")
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(set(response.data["confirmed"]), {self.entry.pk, self.empty.pk})
        self.assertEqual(self.client.post(url, rows * 26, format="json").status_code, 400)
        self.assertEqual(self.client.post(url, [{"id": 1, "status": "accepted"}], format="json").status_code, 400)
        progress = PracticeProgress.objects.filter(user=self.student)
        self.assertEqual(dict(progress.values_list("entry_id", "status")), {
            self.entry.pk: "reviewed", self.empty.pk: "planned",
        })
        self.assertFalse(PracticeProgress.objects.filter(user=self.teammate).exists())

    def test_checked_selection_cannot_be_imported_or_changed_as_the_next_user(self):
        self.client.force_authenticate(self.student)
        url = "/api/training/progress/"
        entry = {"id": self.entry.pk, "source_key": self.entry.source_key, "status": "planned"}
        stale = {"account": self.teammate.pk, "entries": [entry]}
        self.assertEqual(self.client.post(url, stale, format="json").status_code, 409)
        self.assertEqual(self.client.post(url, {"entries": [entry]}, format="json").status_code, 409)
        self.assertFalse(PracticeProgress.objects.exists())
        current = {**stale, "account": self.student.pk}
        data = self.client.post(url, current, format="json").data
        self.assertEqual(data["account"], self.student.pk)
        self.assertEqual(data["confirmed_items"], [{"id": self.entry.pk, "source_key": self.entry.source_key}])
        target = f"{url}{self.entry.pk}/"
        self.assertEqual(self.client.post(target, {"account": self.teammate.pk, "status": "reviewed"}).status_code, 409)
        self.assertEqual(self.client.delete(f"{target}?account={self.teammate.pk}").status_code, 409)
        self.assertTrue(PracticeProgress.objects.filter(user=self.student, status="planned").exists())
        self.assertEqual(self.client.delete(f"{target}?account={self.student.pk}").status_code, 204)
        self.assertFalse(PracticeProgress.objects.exists())

    def test_reused_id_only_confirms_and_removes_matching_source(self):
        self.client.force_authenticate(self.student)
        current = {"id": self.entry.pk, "source_key": self.entry.source_key, "status": "planned"}
        old = {**current, "source_key": "obsolete", "status": "reviewed"}
        url = "/api/training/progress/"
        data = self.client.post(url, [old, current], format="json").data
        self.assertEqual(data["confirmed"], [self.entry.pk])
        self.assertEqual(data["confirmed_items"], [{"id": self.entry.pk, "source_key": self.entry.source_key}])
        self.client.delete(f"{url}{self.entry.pk}/?source_key=obsolete")
        self.assertTrue(PracticeProgress.objects.filter(user=self.student, entry=self.entry, status="planned").exists())
        self.client.delete(f"{url}{self.entry.pk}/?source_key={self.entry.source_key}")
        self.assertFalse(PracticeProgress.objects.filter(user=self.student, entry=self.entry).exists())

    def test_mastery_is_reversible_without_changing_public_credits(self):
        entry = TrickEntry.objects.create(
            title="贪心", author=self.student, content_md="先排序", status="approved",
        )
        TrickEntry.objects.create(title="未公开", author=self.student, content_md="待审")
        ContributionEvent.objects.create(
            user=self.teammate, event_type="revision", target_type="TrickEntry", target_id=entry.pk,
            payload={"action": "update_trick_entry", "status": "approved"},
        )
        endpoint = f"/api/tricks/{entry.pk}/master/"
        self.assertIn(self.client.delete(endpoint).status_code, (401, 403))
        self.client.force_authenticate(self.student)
        self.assertTrue(self.client.post(endpoint).data["is_mastered"])
        TrickEntryMastery.objects.create(user=self.teammate, trick_entry=entry)
        self.assertFalse(self.client.delete(endpoint).data["is_mastered"])
        self.assertFalse(self.client.delete(endpoint).data["is_mastered"])
        self.assertEqual(TrickEntryMastery.objects.get().user_id, self.teammate.pk)
        self.client.force_authenticate(None)
        with self.assertNumQueries(3):
            credits = self.client.get("/api/tricks/contributors/").data
        by_id = {item["user"]["id"]: item for item in credits}
        self.assertEqual(by_id[self.student.pk]["created_entry_count"], 1)
        self.assertEqual(by_id[self.teammate.pk]["approved_revision_count"], 1)

    def test_competition_history_shows_only_own_submissions_across_all_three_channels(self):
        for owner in (self.student, self.teammate):
            CompetitionPracticeLinkProposal.objects.create(
                proposer=owner, proposed_year=2026, proposed_series="icpc", proposed_stage="regional",
                proposed_short_name=owner.username, proposed_official_name="区域赛",
            )
            CompetitionScheduleEntry.objects.create(
                created_by=owner, competition_type=owner.username, location="示例大学",
                event_date=timezone.localdate(), status="pending",
            )
            CompetitionNotice.objects.create(
                title=owner.username, content_md="不需要传输公告全文", created_by=owner,
                series="icpc", stage="regional", year=2026, status="pending",
            )
        path = "/api/me/competition-history/"
        self.assertIn(self.client.get(path).status_code, (401, 403))
        self.client.force_authenticate(self.student)
        with self.assertNumQueries(3):
            response = self.client.get(path)
        for key, label in (("practice", "proposed_short_name"), ("schedules", "competition_type"), ("notices", "title")):
            self.assertEqual([item[label] for item in response.data[key]], [self.student.username])
            self.assertNotIn("content_md", response.data[key][0])
        todo = self.client.get("/api/me/?view=profile").data["todo_summary"]["items"]
        self.assertEqual(next(item["count"] for item in todo if item["key"] == "pending_competition"), 3)

    def test_session_check_is_lightweight_and_bookmark_lists_are_scoped(self):
        self.client.force_authenticate(self.student)
        with self.assertNumQueries(0):
            session = self.client.get("/api/me/?view=session")
        self.assertEqual(set(session.data), {"user"})
        self.assertEqual(session.data["user"]["id"], self.student.id)
        self.assertIn("no-store", session["Cache-Control"])
        private = Article.objects.create(title="草稿", category=self.category, author=self.teammate, status="draft")
        for entry in (self.guide, private):
            ArticleStar.objects.create(article=entry, user=self.student)
        self.assertEqual([row["id"] for row in self.client.get("/api/me/").data["starred_articles"]], [self.guide.pk])
        profile = self.client.get("/api/me/?view=profile").data
        self.assertIn("todo_summary", profile)
        self.assertNotIn("starred_articles", profile)
        self.assertNotIn("recent_events", profile)
        self.assertNotIn("stats", profile)
        starred = self.client.get("/api/articles/starred/?view=outline").data
        self.assertEqual(starred["results"], [{"id": self.guide.pk, "title": self.guide.title}])
        mine = self.client.get("/api/articles/mine/?view=outline").data
        self.assertEqual([row["id"] for row in mine["results"]], [self.guide.pk])
        self.assertNotIn("content_md", mine["results"][0])

    def test_favorite_moments_are_private_searchable_and_respect_visibility(self):
        settings = MomentSettings.get_solo()
        settings.is_enabled = True
        settings.save()
        for n in range(20):
            post = Moment.objects.create(
                author=self.teammate, content=f"题单 {n}", status="published" if n < 19 else "hidden"
            )
            MomentFavorite.objects.create(moment=post, user=self.student)
            if n == 0:
                MomentLike.objects.create(moment=post, user=self.student)
        endpoint = "/api/moments/?feed=favorites"
        self.assertIn(self.client.get(endpoint).status_code, (401, 403))
        self.client.force_authenticate(self.teammate)
        self.assertEqual(self.client.get(endpoint).data["count"], 0)
        self.client.force_authenticate(self.student)
        with CaptureQueriesContext(connection) as captured:
            favorites = self.client.get(endpoint).data
        self.assertLessEqual(len(captured), 5)
        self.assertEqual(favorites["count"], 19)
        self.assertTrue(all(post["favorited"] for post in favorites["results"]))
        self.assertEqual(sum(bool(post["liked"]) for post in favorites["results"]), 1)
        self.assertEqual(self.client.get("/api/moments/", {"feed": "favorites", "search": "题单 17"}).data["count"], 1)
        settings.is_enabled = False
        settings.save()
        self.assertEqual(self.client.get(endpoint).data["count"], 0)

    def test_article_counts_include_all_stars_without_extra_queries(self):
        for author in (self.student, self.teammate):
            ArticleStar.objects.create(article=self.guide, user=author)
            for idx in range(2):
                ArticleComment.objects.create(article=self.guide, author=author, content=str(idx))
        for i in range(22):
            Article.objects.create(title=str(i), category=self.category, author=self.student)
        Article.objects.create(
            title="private", category=self.category, author=self.teammate, status=Article.Status.DRAFT
        )
        for user in (None, self.student):
            self.client.force_authenticate(user)
            with CaptureQueriesContext(connection) as captured:
                result = self.client.get("/api/articles/").data
            self.assertLessEqual(len(captured), 2)
            self.assertEqual(result["count"], 23)
            item = result["results"][0]
            self.assertEqual(item["star_count"], 2)
            self.assertEqual(item["comment_count"], 4)
            self.assertEqual(item["is_starred"], bool(user))
            outline = self.client.get("/api/articles/?view=outline&page_size=100").data
            self.assertEqual(len(outline["results"]), 23)
            self.assertEqual(set(outline["results"][0]), {"id", "title", "category", "display_order"})
        self.assertEqual(self.client.get("/api/articles/starred/").data["results"][0]["star_count"], 2)
        for expected in (1, 2):
            self.assertEqual(self.client.get(f"/api/articles/{self.guide.pk}/").data["view_count"], expected)
