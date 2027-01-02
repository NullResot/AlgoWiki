from django.utils import timezone
from rest_framework.test import APITestCase

from .models import MomentAuditLog, MomentUserRestriction as Restriction, User


class RestrictionTargetTests(APITestCase):
    url = "/api/moment-restrictions/for-user/"

    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(username="moderator1", role=User.Role.ADMIN)
        cls.other = User.objects.create_user(username="moderator2", role=User.Role.ADMIN)
        cls.alice = User.objects.create_user(username="team_alice", email="private@example.invalid")
        cls.bob = User.objects.create_user(username="team_bob")

    def setUp(self):
        self.client.force_authenticate(self.admin)

    def submit(self, **fields):
        return self.client.post(self.url, fields, format="json")

    def test_prefix_wrong_user_and_malformed_requests_cannot_write(self):
        self.assertEqual(self.client.get(self.url, {"username": "team_"}).status_code, 404)
        self.assertEqual(self.submit(username="team_", can_post=False).status_code, 404)
        self.assertEqual(self.submit(user=self.alice.pk, username=self.bob.username, can_post=False).status_code, 409)
        self.assertEqual(self.submit(user=999999, username=self.bob.username, can_post=False).status_code, 404)
        for payload in (
            {"user": -1}, {"user": "non-numeric"}, {"username": "   "},
            {"user": self.alice.pk, "reason": "x" * 301},
            {"user": self.alice.pk, "base_updated_at": "invalid"},
        ):
            with self.subTest(fields=list(payload)):
                self.assertEqual(self.submit(**payload).status_code, 400)
        self.assertFalse(Restriction.objects.exists())
        self.assertFalse(MomentAuditLog.objects.exists())

    def test_read_requires_manager_and_returns_minimal_identity_and_no_placeholder(self):
        for query in ({"username": self.alice.username}, {"user": self.alice.pk}):
            response = self.client.get(self.url, query)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data, {
                "user": {"id": self.alice.pk, "username": self.alice.username}, "restriction": None,
            })
        self.client.force_authenticate(self.bob)
        self.assertEqual(self.client.get(self.url, {"user": self.alice.pk}).status_code, 403)
        self.assertEqual(self.submit(username=self.alice.username, can_post=False).status_code, 403)
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(self.url, {"user": self.alice.pk}).status_code, (401, 403))
        self.assertFalse(Restriction.objects.exists())

    def test_concurrent_first_and_subsequent_changes_require_the_version_the_editor_loaded(self):
        identity = {"user": self.alice.pk, "username": self.alice.username}
        saved = self.submit(**identity, base_updated_at=None, can_post=False, reason="暂停发帖")
        self.assertEqual(saved.status_code, 200)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.submit(**identity, base_updated_at=None, can_post=True).status_code, 409)
        actual = self.client.get(self.url, identity)
        self.assertNotIn(self.alice.email, str(actual.data))
        version = actual.json()["restriction"]["updated_at"]
        self.assertEqual(self.submit(**identity, base_updated_at=version, can_comment=False).status_code, 200)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.submit(**identity, base_updated_at=version, reason="旧表单").status_code, 409)
        current = Restriction.objects.get()
        self.assertFalse(current.can_post)
        self.assertFalse(current.can_comment)
        self.assertEqual(current.reason, "暂停发帖")
        self.assertEqual(current.updated_by, self.other)
        current.delete()
        self.assertEqual(self.submit(**identity, base_updated_at=version, can_post=False).status_code, 409)
        self.assertFalse(Restriction.objects.exists())

    def test_legacy_exact_id_or_username_still_works_without_a_version(self):
        self.assertEqual(self.submit(username=self.alice.username, can_react=False).status_code, 200)
        self.assertEqual(self.submit(user=self.bob.pk, username="", muted_until=timezone.now().isoformat()).status_code, 200)
        self.assertEqual(Restriction.objects.count(), 2)
        self.assertFalse(Restriction.objects.get(user=self.alice).can_react)
        self.assertTrue(Restriction.objects.get(user=self.bob).can_react)
        self.assertEqual(MomentAuditLog.objects.filter(actor=self.admin).count(), 2)
