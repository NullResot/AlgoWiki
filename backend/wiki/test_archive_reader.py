from urllib.parse import parse_qs, urlsplit

from rest_framework.test import APITestCase

from .models import CompetitionPracticeLink, PracticeProgress, User


class ArchiveReaderTests(APITestCase):
    path = "/api/competition-practice-links/"
    metadata = {
        "series_label", "stage_label", "display_order", "created_at", "updated_at",
        "created_by", "updated_by", "contributors",
    }

    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user(username="archive_author")
        cls.reader = User.objects.create_user(username="archive_reader")
        cls.entries = [
            CompetitionPracticeLink.objects.create(
                source_key=f"catalog-{index}", year=2023, series="ccpc", stage="provincial",
                short_name="河北", official_name="河北省大学生程序设计竞赛",
                official_url="https://board.xcpcio.com/provincial-contest/2023/hebei",
                practice_links_note="待补充", source_section="2023 赛季",
                display_order=index, created_by=cls.author, updated_by=cls.author,
            ) for index in range(4)
        ]

    def test_reader_uses_two_queries_without_fetching_the_author_or_proposals(self):
        for size in (1, 100):
            with self.assertNumQueries(2) as captured:
                response = self.client.get(self.path, {"view": "reader", "page_size": size})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(response.data["results"]), min(size, len(self.entries)))
            for query in captured.captured_queries:
                self.assertNotIn(User._meta.db_table, query["sql"])
            self.assertFalse(self.metadata.intersection(response.data["results"][0]))

    def test_paged_filters_keep_the_source_and_original_editable_fields(self):
        query = {"reference": "standings", "page_size": 1, "page": 2}
        original = self.client.get(self.path, query).data
        reader = self.client.get(self.path, {**query, "view": "reader"}).data
        self.assertEqual(reader["count"], original["count"])
        self.assertEqual(parse_qs(urlsplit(reader["next"]).query)["view"], ["reader"])
        row = reader["results"][0]
        full = original["results"][0]
        self.assertTrue(self.metadata.issubset(full))
        self.assertEqual(row, {k: v for k, v in full.items() if k not in self.metadata})
        self.assertEqual(row["source_key"], self.entries[1].source_key)
        self.assertEqual(row["practice_links_text"], "待补充")
        self.assertEqual(row["practice_display"]["note"], "")
        self.assertEqual(row["practice_display"]["reference"]["url"], row["official_url"])

    def test_default_list_detail_and_credits_keep_author_information(self):
        original = self.client.get(self.path).data["results"][0]
        self.assertEqual(original["created_by"]["id"], self.author.pk)
        self.assertTrue(original["contributors"])
        detail = self.client.get(f"{self.path}{original['id']}/", {"view": "reader"}).data
        self.assertEqual(detail, original)
        self.assertEqual(self.client.get(self.path, {"view": "unknown"}).data["results"][0], original)
        credits = self.client.get(f"{self.path}contributors/", {"view": "reader"}).data
        self.assertEqual(credits[0]["user"]["id"], self.author.pk)
        self.assertEqual(credits[0]["created_entry_count"], len(self.entries))

    def test_reader_preserves_saved_account_boundaries_and_guest_selection(self):
        for user, entry in zip((self.reader, self.author), self.entries):
            PracticeProgress.objects.create(user=user, entry=entry, status="planned")
        params = {"view": "reader", "progress": "saved"}
        self.assertEqual(self.client.get(self.path, params).data["count"], 0)
        selected = self.client.get(self.path, {"view": "reader", "ids": str(self.entries[2].id)})
        self.assertEqual([row["source_key"] for row in selected.data["results"]], ["catalog-2"])
        self.client.force_authenticate(self.reader)
        saved = self.client.get(self.path, params).data["results"]
        self.assertEqual([row["source_key"] for row in saved], ["catalog-0"])
