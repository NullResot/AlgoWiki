from datetime import date

from rest_framework.test import APITestCase

from .models import CompetitionPracticeLink as Entry
from .models import CompetitionPracticeLinkProposal as Proposal
from .models import User, UserNotification


class ArchiveReviewTests(APITestCase):
    path = "/api/competition-practice-proposals/"
    history = "/api/me/competition-history/"

    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_user(username="catalog_manager", role=User.Role.ADMIN)
        cls.author = User.objects.create_user(username="catalog_student")
        cls.other = User.objects.create_user(username="catalog_other")
        cls.entry = Entry.objects.create(
            source_key="demo-contest", year=2026, series="icpc", stage="regional",
            short_name="甲站", official_name="区域赛", organizer="示例大学", event_date=date(2026, 5, 1),
            event_date_text="2026-05-01", practice_links_note="原始备注",
        )
        fields = dict(
            proposed_year=2026, proposed_short_name="乙站", proposed_official_name="区域赛",
            proposed_series="icpc", proposed_stage="regional", proposed_organizer="新承办方",
            proposed_event_date=date(2026, 5, 2), proposed_event_date_text="2026-05-02",
        )
        cls.change = Proposal.objects.create(target_entry=cls.entry, proposer=cls.author, **fields)
        cls.addition = Proposal.objects.create(proposer=cls.other, **fields)

    def review_list(self):
        return self.client.get(self.path, {"view": "review", "status": "pending"}).data["results"]

    def version(self, proposal):
        return next(r["review_version"] for r in self.review_list() if r["id"] == proposal.pk)

    def decide(self, proposal, version, action="approve"):
        return self.client.post(
            f"{self.path}{proposal.pk}/{action}/",
            {"review_version": version, "review_note": "已核对原始记录"}, format="json",
        )

    def test_comparison_is_opt_in_for_moderators_only_and_has_no_per_row_queries(self):
        self.client.force_authenticate(self.author)
        own = self.review_list()
        self.assertEqual([p["id"] for p in own], [self.change.pk])
        self.assertNotIn("current_entry", own[0])
        self.assertNotIn("review_version", own[0])
        self.client.force_authenticate(self.manager)
        basic = self.client.get(self.path).data["results"]
        self.assertNotIn("current_entry", basic[0])
        with self.assertNumQueries(2):
            rows = {p["id"]: p for p in self.review_list()}
        self.assertIsNone(rows[self.addition.pk]["current_entry"])
        current = rows[self.change.pk]["current_entry"]
        self.assertEqual(current["source_key"], self.entry.source_key)
        self.assertEqual(current["organizer"], "示例大学")
        self.assertEqual(current["event_date_text"], "2026-05-01")
        self.assertEqual(current["practice_links_text"], "原始备注")
        self.assertNotIn("contributors", current)
        self.assertNotEqual(rows[self.change.pk]["review_version"], rows[self.addition.pk]["review_version"])

    def test_modified_entry_and_edited_proposal_require_a_fresh_decision(self):
        self.client.force_authenticate(self.manager)
        original = self.version(self.change)
        self.entry.organizer = "另一位同学修订"
        self.entry.save()
        self.assertEqual(self.decide(self.change, original).status_code, 409)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.organizer, "另一位同学修订")
        updated = self.version(self.change)
        self.change.reason = "补充校方公告"
        self.change.save()
        self.assertEqual(self.decide(self.change, updated, "reject").status_code, 409)
        self.change.refresh_from_db()
        self.assertEqual(self.change.status, "pending")
        self.assertFalse(UserNotification.objects.filter(user=self.author).exists())
        self.assertEqual(self.decide(self.change, self.version(self.change)).status_code, 200)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.organizer, "新承办方")

    def test_deleted_target_is_not_recreated_by_an_open_review(self):
        self.client.force_authenticate(self.manager)
        version = self.version(self.change)
        self.entry.delete()
        self.assertEqual(self.decide(self.change, version).status_code, 409)
        self.assertFalse(Entry.objects.exists())
        self.change.refresh_from_db()
        self.assertEqual(self.change.status, "pending")

    def test_results_open_the_owners_submission_and_only_published_rows_link_back(self):
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.decide(self.change, self.version(self.change), "reject").status_code, 200)
        self.assertEqual(self.decide(self.addition, self.version(self.addition)).status_code, 200)
        self.addition.refresh_from_db()
        for item in (self.change, self.addition):
            notice = UserNotification.objects.get(user=item.proposer, target_id=item.pk)
            self.assertEqual(notice.link, f"/profile/learning?proposal={item.pk}")
            self.client.force_authenticate(item.proposer)
            with self.assertNumQueries(3):
                data = self.client.get(self.history).data["practice"]
            self.assertEqual([p["id"] for p in data], [item.pk])
            self.assertEqual(data[0]["review_note"], "已核对原始记录")
            if item == self.addition:
                self.assertEqual(data[0]["published_entry"], {
                    "id": item.target_entry_id, "source_key": item.target_entry.source_key,
                })
            else:
                self.assertIsNone(data[0]["published_entry"])
