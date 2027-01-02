from datetime import timedelta
from unittest.mock import patch

from django.db import IntegrityError
from rest_framework.test import APITestCase

from .models import Article, ArticleStar, Category, ContributionEvent, User


class ArticleBookmarkImportTests(APITestCase):
    url = "/api/articles/import-stars/"

    @classmethod
    def setUpTestData(cls):
        cls.reader = User.objects.create_user(username="reading-student")
        cls.manager = User.objects.create_user(username="reading-manager", role=User.Role.ADMIN)
        cls.section = Category.objects.create(name="入队")
        cls.first, cls.second, cls.third = [
            Article.objects.create(
                title=title, author=cls.manager, category=cls.section, status=Article.Status.PUBLISHED,
            )
            for title in ("组队", "赛程", "赛制")
        ]

    def setUp(self):
        self.client.force_authenticate(self.reader)

    def ref(self, item):
        return {"id": item.id, "created_at": item.created_at.isoformat()}

    def submit(self, entries, account=None):
        return self.client.post(self.url, {
            "account": account or self.reader.pk, "entries": entries,
        }, format="json")

    def test_import_is_idempotent_and_preserves_the_original_bookmark_date(self):
        current = ArticleStar.objects.create(user=self.reader, article=self.first)
        items = [self.ref(self.third), self.ref(self.second), self.ref(self.first)]
        for count in (2, 0):
            response = self.submit(items)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data, {
                "account": self.reader.pk, "created": count,
                "confirmed": [self.third.pk, self.second.pk, self.first.pk],
            })
        self.assertEqual(ArticleStar.objects.get(pk=current.pk).created_at, current.created_at)
        self.assertEqual(ArticleStar.objects.count(), 3)
        self.assertEqual(ContributionEvent.objects.filter(user=self.reader, event_type="star").count(), 2)
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.client.get("/api/articles/starred/?view=outline").data["count"], 0)

    def test_reader_timestamp_can_be_submitted_after_an_editor_updates_the_title(self):
        page = self.client.get(f"/api/articles/{self.first.pk}/").json()
        self.assertTrue(page["can_share"])
        Article.objects.filter(pk=self.first.pk).update(title="新的标题")
        response = self.submit([{"id": page["id"], "created_at": page["created_at"]}])
        self.assertEqual(response.data["confirmed"], [self.first.pk])
        row = self.client.get("/api/articles/starred/?view=outline").data["results"][0]
        self.assertEqual(row["title"], "新的标题")

    def test_inaccessible_or_replaced_references_are_never_imported_even_for_managers(self):
        self.client.force_authenticate(self.manager)
        Article.objects.filter(pk=self.first.pk).update(status=Article.Status.DRAFT)
        Article.objects.filter(pk=self.second.pk).update(status=Article.Status.HIDDEN)
        replaced = self.ref(self.third)
        replaced["created_at"] = (self.third.created_at - timedelta(days=7)).isoformat()
        response = self.submit([
            self.ref(self.first), self.ref(self.second), replaced,
            {**self.ref(self.second), "id": 999999},
        ], self.manager.pk)
        self.assertEqual(response.data["confirmed"], [])
        self.section.is_visible = False
        self.section.save()
        self.assertEqual(self.submit([self.ref(self.third)], self.manager.pk).data["confirmed"], [])
        self.assertFalse(ArticleStar.objects.exists())

    def test_only_the_confirmed_account_can_import_a_valid_selection(self):
        first = self.ref(self.first)
        self.assertEqual(self.submit([first], self.manager.pk).status_code, 409)
        for bad in ([], [first, first], [first] * 101, [{"id": self.first.pk}], [{"id": 0}]):
            self.assertEqual(self.submit(bad).status_code, 400)
        self.reader.is_banned = True
        self.assertEqual(self.submit([first]).status_code, 403)
        self.client.force_authenticate(None)
        self.assertIn(self.submit([first]).status_code, (401, 403))
        self.assertFalse(ArticleStar.objects.exists())

    def test_toggling_or_undoing_from_another_account_is_rejected(self):
        url = f"/api/articles/{self.first.pk}/"
        stale = {"account": self.manager.pk}
        self.assertEqual(self.client.post(url + "star/", stale, format="json").status_code, 409)
        self.assertFalse(ArticleStar.objects.exists())
        self.assertEqual(self.client.post(url + "star/", {"account": self.reader.pk}, format="json").status_code, 200)
        self.assertEqual(self.client.post(url + "unstar/", stale, format="json").status_code, 409)
        self.assertTrue(ArticleStar.objects.filter(user=self.reader, article=self.first).exists())
        self.assertEqual(self.client.post(url + "unstar/").status_code, 200)
        self.assertFalse(ArticleStar.objects.exists())

    def test_import_rolls_back_as_one_unit_on_a_conflict(self):
        with patch.object(ContributionEvent.objects, "bulk_create", side_effect=IntegrityError):
            result = self.submit([self.ref(self.first), self.ref(self.second)])
        self.assertEqual(result.status_code, 409)
        self.assertFalse(ArticleStar.objects.exists())
