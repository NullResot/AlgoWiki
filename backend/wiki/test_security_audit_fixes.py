import io
import json
import socket
import tempfile
import urllib.error
import urllib.request
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.conf import settings
from django.contrib.sessions.models import Session
from django.core import mail
from django.core.cache import cache
from django.core.signals import request_finished
from django.db import close_old_connections
from django.test import override_settings
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient, APIRequestFactory, APITestCase

from .ai_moderation import AIModerationProviderError, invoke_ai_moderation_completion
from .assistant import (
    AssistantProviderError,
    build_public_corpus,
    clear_public_corpus_cache,
    invoke_assistant_completion,
)
from .captcha import CaptchaError, CaptchaFailureLimiter, captcha_target
from .models import (
    AIModerationConfig,
    AIModerationRecord,
    Announcement,
    Article,
    ArticleComment,
    AssistantProviderConfig,
    CaptchaAuditLog,
    Category,
    Moment,
    MomentComment,
    MomentImage,
    MomentSettings,
    MomentUserRestriction,
    RealNameVerification,
    SecurityAuditLog,
    User,
)
from .security import (
    MAX_AI_PROVIDER_RESPONSE_BYTES,
    NoRedirectHandler,
    OutboundAIRequestError,
    validate_outbound_ai_base_url,
)
from .serializers import _avatar_media_name_from_url, _delete_local_avatar
from .throttles import RealNameCallbackRateThrottle
from .views import apply_moment_ai_review


def _fake_public_dns(host, port, *args, **kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", int(port or 443)))]


def _fake_private_dns(ip_str):
    def _resolver(host, port, *args, **kwargs):
        family = socket.AF_INET6 if ":" in ip_str else socket.AF_INET
        return [(family, socket.SOCK_STREAM, 6, "", (ip_str, int(port or 443)))]

    return _resolver


class BackendSecurityAuditFixTests(APITestCase):
    def setUp(self):
        cache.clear()
        clear_public_corpus_cache()
        mail.outbox = []
        self.superadmin = User.objects.create_user(
            username="sec_superadmin",
            email="sec_superadmin@example.com",
            password="StrongPassword123!",
            role=User.Role.SUPERADMIN,
            email_verified_at=timezone.now(),
        )
        self.admin = User.objects.create_user(
            username="sec_admin",
            email="sec_admin@example.com",
            password="StrongPassword123!",
            role=User.Role.ADMIN,
            email_verified_at=timezone.now(),
        )
        self.school = User.objects.create_user(
            username="sec_school",
            email="sec_school@example.com",
            password="StrongPassword123!",
            role=User.Role.SCHOOL,
            email_verified_at=timezone.now(),
        )
        self.user = User.objects.create_user(
            username="sec_user",
            email="sec_user@example.com",
            password="StrongPassword123!",
            role=User.Role.NORMAL,
            email_verified_at=timezone.now(),
        )
        self.other = User.objects.create_user(
            username="sec_other",
            email="sec_other@example.com",
            password="StrongPassword123!",
            role=User.Role.NORMAL,
            email_verified_at=timezone.now(),
        )
        self.superadmin_token = Token.objects.create(user=self.superadmin)
        self.admin_token = Token.objects.create(user=self.admin)
        self.school_token = Token.objects.create(user=self.school)
        self.user_token = Token.objects.create(user=self.user)
        self.other_token = Token.objects.create(user=self.other)
        self.category = Category.objects.create(name="Security Cat", slug="security-cat")

        moment_settings = MomentSettings.get_solo()
        moment_settings.is_enabled = True
        moment_settings.publishing_enabled = True
        moment_settings.commenting_enabled = True
        moment_settings.require_real_name = False
        moment_settings.require_manual_review_for_new_users = False
        moment_settings.save()

    def authenticate(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    # [P0-1] & [P0-2]
    def test_requirements_upgrades_pillow_and_settings_uses_json_serializer(self):
        requirements_path = Path(settings.BASE_DIR) / "requirements.txt"
        requirements_text = requirements_path.read_text(encoding="utf-8")
        self.assertIn("Pillow>=13.0.0", requirements_text)
        self.assertNotIn("Pillow>=11.0.0", requirements_text)

        settings_path = Path(settings.BASE_DIR) / "config" / "settings.py"
        settings_text = settings_path.read_text(encoding="utf-8")
        self.assertIn(
            '"SERIALIZER": "django_redis.serializers.json.JSONSerializer"',
            settings_text,
        )

        # Ensure cached public corpus is strictly JSON-serializable.
        corpus = build_public_corpus()
        serialized = json.dumps(corpus, ensure_ascii=False)
        self.assertEqual(json.loads(serialized), corpus)

    # [P0-3]
    def test_moment_comments_reject_patch_and_put_updates(self):
        moment = Moment.objects.create(
            author=self.user,
            content="published moment",
            status=Moment.Status.PUBLISHED,
            published_at=timezone.now(),
        )
        comment = MomentComment.objects.create(
            moment=moment,
            author=self.user,
            content="original comment",
            status=MomentComment.Status.VISIBLE,
        )

        # Other user cannot tamper via PATCH/PUT
        self.authenticate(self.other_token)
        other_patch = self.client.patch(
            f"/api/moment-comments/{comment.id}/",
            {"content": "tampered by other"},
            format="json",
        )
        other_put = self.client.put(
            f"/api/moment-comments/{comment.id}/",
            {"content": "tampered put"},
            format="json",
        )
        self.assertEqual(other_patch.status_code, 405)
        self.assertEqual(other_put.status_code, 405)

        # Author also cannot bypass moderation/throttle by editing comment
        self.authenticate(self.user_token)
        author_patch = self.client.patch(
            f"/api/moment-comments/{comment.id}/",
            {"content": "edited by author"},
            format="json",
        )
        self.assertEqual(author_patch.status_code, 405)
        comment.refresh_from_db()
        self.assertEqual(comment.content, "original comment")

        # Author can still delete own comment
        delete_resp = self.client.delete(f"/api/moment-comments/{comment.id}/")
        self.assertEqual(delete_resp.status_code, 204)

    # [P0-4]
    def test_avatar_url_idor_deletion_and_external_url_bypass_are_blocked(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with override_settings(MEDIA_ROOT=temp_dir, MEDIA_URL="/media/"):
                other_dir = Path(temp_dir) / "avatars" / str(self.other.pk) / "2026" / "11"
                other_dir.mkdir(parents=True, exist_ok=True)
                other_file = other_dir / "victim.webp"
                other_file.write_bytes(b"victim-avatar")
                other_url = f"/media/avatars/{self.other.pk}/2026/11/victim.webp"
                self.other.avatar_url = other_url
                self.other.save(update_fields=["avatar_url"])

                own_dir = Path(temp_dir) / "avatars" / str(self.user.pk) / "2026" / "11"
                own_dir.mkdir(parents=True, exist_ok=True)
                own_file = own_dir / "mine.webp"
                own_file.write_bytes(b"my-avatar")
                own_url = f"/media/avatars/{self.user.pk}/2026/11/mine.webp"

                # Helper rejects missing/mismatched owner_id and path traversal
                self.assertEqual(_avatar_media_name_from_url(other_url, owner_id=None), "")
                self.assertEqual(_avatar_media_name_from_url(other_url, owner_id=self.user.pk), "")
                self.assertEqual(
                    _avatar_media_name_from_url(
                        f"/media/avatars/{self.user.pk}/../{self.other.pk}/2026/11/victim.webp",
                        owner_id=self.user.pk,
                    ),
                    "",
                )
                self.assertEqual(
                    _avatar_media_name_from_url(
                        f"/media/avatars\\{self.user.pk}\\..\\{self.other.pk}\\2026\\11\\victim.webp",
                        owner_id=self.user.pk,
                    ),
                    "",
                )
                self.assertEqual(
                    _avatar_media_name_from_url(own_url, owner_id=self.user.pk),
                    f"avatars/{self.user.pk}/2026/11/mine.webp",
                )

                # _delete_local_avatar refuses to unlink another user's avatar
                _delete_local_avatar(other_url, owner_id=self.user.pk)
                self.assertTrue(other_file.exists())

                # _delete_local_avatar refuses to unlink if another user still references it
                self.other.avatar_url = own_url
                self.other.save(update_fields=["avatar_url"])
                _delete_local_avatar(own_url, owner_id=self.user.pk)
                self.assertTrue(own_file.exists())

                # Once unreferenced, owner deletion works cleanly
                self.other.avatar_url = ""
                self.other.save(update_fields=["avatar_url"])
                _delete_local_avatar(own_url, owner_id=self.user.pk)
                self.assertFalse(own_file.exists())

        # Non-manager PATCH /api/me/ rejects external URLs, other users' avatar paths, and traversal
        self.authenticate(self.user_token)
        for bad_url in (
            "https://evil.example/tracker.png",
            f"/media/avatars/{self.other.pk}/2026/11/victim.webp",
            f"https://evil.example/media/avatars/{self.user.pk}/2026/11/mine.webp",
            "/wiki-assets/../secret.svg",
            "javascript:alert(1)",
        ):
            with self.subTest(bad_url=bad_url):
                cache.clear()
                resp = self.client.patch(
                    "/api/me/",
                    {"avatar_url": bad_url},
                    format="json",
                )
                self.assertEqual(resp.status_code, 400)
                self.assertIn("avatar_url", resp.data)

        # Allowed: empty string, built-in /wiki-assets/, and own avatar path
        for good_url in (
            "/wiki-assets/default-avatar.svg",
            f"/media/avatars/{self.user.pk}/2026/11/mine.webp",
            "",
        ):
            with self.subTest(good_url=good_url):
                cache.clear()
                resp = self.client.patch(
                    "/api/me/",
                    {"avatar_url": good_url},
                    format="json",
                )
                self.assertEqual(resp.status_code, 200)
                self.user.refresh_from_db()
                self.assertEqual(self.user.avatar_url, good_url)

    # [P0-5]
    def test_moment_update_enforces_restrictions_hidden_state_and_image_review(self):
        moment = Moment.objects.create(
            author=self.user,
            content="initial moment",
            status=Moment.Status.PUBLISHED,
            published_at=timezone.now(),
        )
        self.authenticate(self.user_token)

        # Muted / restricted user cannot edit moment
        restriction = MomentUserRestriction.objects.create(
            user=self.user,
            can_post=False,
            reason="posting disabled",
        )
        restricted_resp = self.client.patch(
            f"/api/moments/{moment.id}/",
            {"content": "bypass restriction"},
            format="json",
        )
        self.assertEqual(restricted_resp.status_code, 403)
        restriction.delete()

        # Hidden moment cannot be edited by non-manager
        moment.status = Moment.Status.HIDDEN
        moment.save(update_fields=["status", "updated_at"])
        hidden_resp = self.client.patch(
            f"/api/moments/{moment.id}/",
            {"content": "unhide via edit"},
            format="json",
        )
        self.assertEqual(hidden_resp.status_code, 403)

        # Force manual review for new users (even when limit == 1) blocks AI auto-publish on edit
        moment.status = Moment.Status.PENDING
        moment.save(update_fields=["status", "updated_at"])
        settings_obj = MomentSettings.get_solo()
        settings_obj.require_manual_review_for_new_users = True
        settings_obj.new_user_manual_review_count = 1
        settings_obj.save()
        with patch("wiki.views.apply_moment_ai_review") as mocked_ai:
            new_user_resp = self.client.patch(
                f"/api/moments/{moment.id}/",
                {"content": "edited as new user"},
                format="json",
            )
        self.assertEqual(new_user_resp.status_code, 200)
        mocked_ai.assert_not_called()
        moment.refresh_from_db()
        self.assertEqual(moment.status, Moment.Status.PENDING)

        # Pending/rejected image blocks AI auto-publish and never auto-approves image
        settings_obj.require_manual_review_for_new_users = False
        settings_obj.save()
        pending_image = MomentImage.objects.create(
            moment=moment,
            image="moments/test/pending.png",
            uploaded_by=self.user,
            status=MomentImage.Status.PENDING,
        )
        cache.clear()
        with patch("wiki.views.apply_moment_ai_review") as mocked_ai:
            edit_with_img = self.client.patch(
                f"/api/moments/{moment.id}/",
                {"content": "edit text to approve pending image"},
                format="json",
            )
        self.assertEqual(edit_with_img.status_code, 200)
        mocked_ai.assert_not_called()
        pending_image.refresh_from_db()
        self.assertEqual(pending_image.status, MomentImage.Status.PENDING)

        # Direct apply_moment_ai_review also refuses to auto-publish or approve pending images
        ai_cfg = AIModerationConfig.get_solo()
        ai_cfg.is_enabled = True
        ai_cfg.moment_enabled = True
        ai_cfg.set_api_key("test-key")
        ai_cfg.save()
        with patch(
            "wiki.ai_moderation.invoke_ai_moderation_completion",
            return_value={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "risk_level": "safe",
                                    "suggested_action": "approve",
                                    "categories": [],
                                    "summary": "safe",
                                    "user_notice": "",
                                }
                            )
                        }
                    }
                ],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            },
        ) as mocked_completion:
            result = apply_moment_ai_review(moment, AIModerationRecord.TargetType.MOMENT)
        self.assertIsNone(result)
        mocked_completion.assert_not_called()
        moment.refresh_from_db()
        pending_image.refresh_from_db()
        self.assertEqual(moment.status, Moment.Status.PENDING)
        self.assertEqual(pending_image.status, MomentImage.Status.PENDING)

    # [P0-6]
    def test_moment_serializer_blocks_mass_assignment_of_manager_flags(self):
        self.authenticate(self.user_token)
        with patch("wiki.views.apply_moment_ai_review"):
            create_resp = self.client.post(
                "/api/moments/",
                {
                    "content": "normal user post",
                    "allow_hot": False,
                    "is_featured": True,
                    "comments_locked": True,
                },
                format="json",
            )
        self.assertEqual(create_resp.status_code, 201)
        moment = Moment.objects.get(pk=create_resp.data["id"])
        self.assertTrue(moment.allow_hot)
        self.assertFalse(moment.is_featured)
        self.assertFalse(moment.comments_locked)

        with patch("wiki.views.apply_moment_ai_review"):
            patch_resp = self.client.patch(
                f"/api/moments/{moment.id}/",
                {
                    "content": "edited post",
                    "allow_hot": False,
                    "is_featured": True,
                    "comments_locked": True,
                },
                format="json",
            )
        self.assertEqual(patch_resp.status_code, 200)
        moment.refresh_from_db()
        self.assertTrue(moment.allow_hot)
        self.assertFalse(moment.is_featured)
        self.assertFalse(moment.comments_locked)

        # Manager actions still control these flags
        self.authenticate(self.admin_token)
        hot_resp = self.client.post(
            f"/api/moments/{moment.id}/set-hot/",
            {"allow_hot": False, "is_featured": True},
            format="json",
        )
        lock_resp = self.client.post(
            f"/api/moments/{moment.id}/lock-comments/",
            {"locked": True},
            format="json",
        )
        self.assertEqual(hot_resp.status_code, 200)
        self.assertEqual(lock_resp.status_code, 200)
        moment.refresh_from_db()
        self.assertFalse(moment.allow_hot)
        self.assertTrue(moment.is_featured)
        self.assertTrue(moment.comments_locked)

    # [P0-7]
    @override_settings(TRUST_X_FORWARDED_FOR=False)
    def test_anon_throttle_ignores_spoofed_x_forwarded_for_when_untrusted(self):
        statuses = []
        for idx in range(4):
            resp = self.client.post(
                "/api/auth/login/",
                {"username": "sec_user", "password": "StrongPassword123!"},
                format="json",
                REMOTE_ADDR="198.51.100.20",
                HTTP_X_FORWARDED_FOR=f"203.0.113.{idx + 1}",
            )
            statuses.append(resp.status_code)
        self.assertEqual(statuses[:3], [200, 200, 200])
        self.assertEqual(statuses[3], 429)

    @override_settings(TRUST_X_FORWARDED_FOR=True)
    def test_anon_throttle_uses_single_trusted_forwarded_ip_and_rejects_chains(self):
        for idx in range(3):
            resp = self.client.post(
                "/api/auth/login/",
                {"username": "sec_user", "password": "StrongPassword123!"},
                format="json",
                REMOTE_ADDR="127.0.0.1",
                HTTP_X_FORWARDED_FOR="203.0.113.50",
            )
            self.assertEqual(resp.status_code, 200)

        throttled = self.client.post(
            "/api/auth/login/",
            {"username": "sec_user", "password": "StrongPassword123!"},
            format="json",
            REMOTE_ADDR="127.0.0.1",
            HTTP_X_FORWARDED_FOR="203.0.113.50",
        )
        self.assertEqual(throttled.status_code, 429)

        # Different client IP behind trusted proxy gets its own bucket
        other_ip = self.client.post(
            "/api/auth/login/",
            {"username": "sec_user", "password": "StrongPassword123!"},
            format="json",
            REMOTE_ADDR="127.0.0.1",
            HTTP_X_FORWARDED_FOR="203.0.113.51",
        )
        self.assertEqual(other_ip.status_code, 200)

    # [P1-1]
    def test_real_name_callback_requires_certify_id_token_and_throttles(self):
        blank_record = RealNameVerification.objects.create(
            user=self.other,
            provider="aliyun",
            provider_certify_id="",
            provider_callback_token="",
            status=RealNameVerification.Status.PENDING,
        )
        no_token_record = RealNameVerification.objects.create(
            user=self.school,
            provider="aliyun",
            provider_certify_id="cert-no-token",
            provider_callback_token="",
            status=RealNameVerification.Status.PENDING,
        )
        valid_record = RealNameVerification.objects.create(
            user=self.user,
            provider="aliyun",
            provider_certify_id="cert-valid-1",
            provider_callback_token="secret-callback-token-xyz",
            status=RealNameVerification.Status.PENDING,
        )

        # Blank certify_id -> 400 (never matches blank_record)
        with patch("wiki.views.sync_aliyun_real_name_verification") as sync_mock:
            blank_resp = self.client.post(
                "/api/real-name-verifications/aliyun-callback/",
                {"certifyId": "   ", "callbackToken": ""},
                format="json",
            )
            self.assertEqual(blank_resp.status_code, 400)
            sync_mock.assert_not_called()

            # Missing DB callback token -> fail closed 403
            missing_db_token = self.client.post(
                "/api/real-name-verifications/aliyun-callback/",
                {"certifyId": no_token_record.provider_certify_id, "callbackToken": ""},
                format="json",
            )
            self.assertEqual(missing_db_token.status_code, 403)
            sync_mock.assert_not_called()

            # Wrong callback token -> 403
            wrong_token = self.client.post(
                "/api/real-name-verifications/aliyun-callback/",
                {"certifyId": valid_record.provider_certify_id, "callbackToken": "wrong"},
                format="json",
            )
            self.assertEqual(wrong_token.status_code, 403)
            sync_mock.assert_not_called()

            # Valid certify_id + valid token -> 200
            sync_mock.return_value = valid_record
            ok_resp = self.client.post(
                "/api/real-name-verifications/aliyun-callback/",
                {
                    "certifyId": valid_record.provider_certify_id,
                    "callbackToken": "secret-callback-token-xyz",
                },
                format="json",
            )
            self.assertEqual(ok_resp.status_code, 200)
            sync_mock.assert_called_once()

        self.assertEqual(blank_record.status, RealNameVerification.Status.PENDING)

        # Throttle applies even when caller sends Authorization header
        cache.clear()
        self.assertEqual(RealNameCallbackRateThrottle().get_rate(), "30/min")
        self.authenticate(self.user_token)
        with patch.object(
            RealNameCallbackRateThrottle,
            "THROTTLE_RATES",
            {**RealNameCallbackRateThrottle.THROTTLE_RATES, "real_name_callback": "2/min"},
        ):
            r1 = self.client.post("/api/real-name-verifications/aliyun-callback/", {}, format="json")
            r2 = self.client.post("/api/real-name-verifications/aliyun-callback/", {}, format="json")
            r3 = self.client.post("/api/real-name-verifications/aliyun-callback/", {}, format="json")
        self.assertEqual(r1.status_code, 400)
        self.assertEqual(r2.status_code, 400)
        self.assertEqual(r3.status_code, 429)

    # [P1-2]
    def test_outbound_ai_ssrf_validation_redirects_and_response_size_cap(self):
        for bad_url in (
            "http://api.deepseek.com",
            "https://user:pass@api.deepseek.com",
            "https://localhost/v1",
            "https://127.0.0.1/v1",
            "https://10.0.0.5/v1",
            "https://172.16.0.5/v1",
            "https://192.168.1.5/v1",
            "https://169.254.169.254/latest/meta-data",
            "https://100.100.100.200/latest/meta-data",
            "https://[::1]/v1",
            "https://[::ffff:100.100.100.200]/v1",
            "https://api.deepseek.com?foo=bar",
            "https://api.deepseek.com#frag",
        ):
            with self.subTest(bad_url=bad_url):
                with self.assertRaises(OutboundAIRequestError):
                    validate_outbound_ai_base_url(bad_url)

        # Hostname resolving to Aliyun metadata / private IP is rejected
        for resolved_ip in ("100.100.100.200", "169.254.169.254", "127.0.0.1", "10.0.0.1"):
            with self.subTest(resolved_ip=resolved_ip):
                with patch("wiki.security.socket.getaddrinfo", side_effect=_fake_private_dns(resolved_ip)):
                    with self.assertRaises(OutboundAIRequestError):
                        validate_outbound_ai_base_url("https://rebind.example.com")

        # Public DNS resolution passes
        with patch("wiki.security.socket.getaddrinfo", side_effect=_fake_public_dns):
            self.assertEqual(
                validate_outbound_ai_base_url("https://api.deepseek.com/"),
                "https://api.deepseek.com",
            )

        # NoRedirectHandler blocks 3xx redirects without following Location
        handler = NoRedirectHandler()
        req = urllib.request.Request("https://api.deepseek.com/chat/completions", method="POST")
        with self.assertRaises(urllib.error.HTTPError) as exc_ctx:
            handler.http_error_302(
                req,
                io.BytesIO(b""),
                302,
                "Found",
                {"Location": "http://100.100.100.200/latest/meta-data"},
            )
        self.assertEqual(exc_ctx.exception.code, 302)

        # Oversized responses are rejected
        cfg = AssistantProviderConfig.objects.create(
            label="Oversized response config",
            base_url="https://api.deepseek.com",
            model_name="deepseek-chat",
        )
        cfg.set_api_key("sk-secret")
        cfg.save(update_fields=["api_key_encrypted", "updated_at"])
        oversized_bytes = b"a" * (MAX_AI_PROVIDER_RESPONSE_BYTES + 1)
        with (
            patch("wiki.security.socket.getaddrinfo", side_effect=_fake_public_dns),
            patch("wiki.assistant.build_no_redirect_opener") as opener_factory,
        ):
            opener_factory.return_value.open.return_value.__enter__.return_value.read.return_value = oversized_bytes
            with self.assertRaises(AssistantProviderError):
                invoke_assistant_completion(config=cfg, message="hi", history=[], sources=[])

        mod_cfg = AIModerationConfig.get_solo()
        mod_cfg.base_url = "https://api.deepseek.com"
        mod_cfg.set_api_key("sk-mod-secret")
        mod_cfg.save()
        with (
            patch("wiki.security.socket.getaddrinfo", side_effect=_fake_public_dns),
            patch("wiki.ai_moderation.build_no_redirect_opener") as mod_opener_factory,
        ):
            mod_opener_factory.return_value.open.return_value.__enter__.return_value.read.return_value = oversized_bytes
            with self.assertRaises(AIModerationProviderError):
                invoke_ai_moderation_completion(config=mod_cfg, messages=[])

        # Pre-call validation blocks test-connection if DB record resolves to metadata IP
        self.authenticate(self.superadmin_token)
        with patch("wiki.security.socket.getaddrinfo", side_effect=_fake_private_dns("100.100.100.200")):
            test_conn_resp = self.client.post(f"/api/assistant-configs/{cfg.id}/test-connection/", {}, format="json")
        self.assertEqual(test_conn_resp.status_code, 400)

    def test_ai_config_base_url_origin_change_requires_new_api_key(self):
        self.authenticate(self.superadmin_token)
        assistant_cfg = AssistantProviderConfig.objects.create(
            label="Assistant Key Guard",
            base_url="https://api.deepseek.com",
            model_name="deepseek-chat",
        )
        assistant_cfg.set_api_key("sk-original-assistant")
        assistant_cfg.save(update_fields=["api_key_encrypted", "updated_at"])

        mod_cfg = AIModerationConfig.get_solo()
        mod_cfg.base_url = "https://api.deepseek.com"
        mod_cfg.set_api_key("sk-original-mod")
        mod_cfg.save()

        with patch("wiki.security.socket.getaddrinfo", side_effect=_fake_public_dns):
            # Changing origin without api_key_input is rejected for both configs
            blocked_assistant = self.client.patch(
                f"/api/assistant-configs/{assistant_cfg.id}/",
                {"base_url": "https://attacker.example.com"},
                format="json",
            )
            self.assertEqual(blocked_assistant.status_code, 400)
            self.assertIn("api_key_input", blocked_assistant.data)

            blocked_mod = self.client.patch(
                "/api/ai-moderation-configs/current/",
                {"base_url": "https://attacker.example.com"},
                format="json",
            )
            self.assertEqual(blocked_mod.status_code, 400)
            self.assertIn("api_key_input", blocked_mod.data)

            # Same origin path change succeeds without re-entering api_key_input
            same_origin_resp = self.client.patch(
                f"/api/assistant-configs/{assistant_cfg.id}/",
                {"base_url": "https://api.deepseek.com/v1"},
                format="json",
            )
            self.assertEqual(same_origin_resp.status_code, 200)

            # Changing origin WITH a new api_key_input succeeds
            rotated_assistant = self.client.patch(
                f"/api/assistant-configs/{assistant_cfg.id}/",
                {
                    "base_url": "https://new-provider.example.com",
                    "api_key_input": "sk-new-assistant-key",
                },
                format="json",
            )
            self.assertEqual(rotated_assistant.status_code, 200)
            assistant_cfg.refresh_from_db()
            self.assertEqual(assistant_cfg.get_api_key(), "sk-new-assistant-key")

            rotated_mod = self.client.patch(
                "/api/ai-moderation-configs/current/",
                {
                    "base_url": "https://new-provider.example.com",
                    "api_key_input": "sk-new-mod-key",
                },
                format="json",
            )
            self.assertEqual(rotated_mod.status_code, 200)
            mod_cfg.refresh_from_db()
            self.assertEqual(mod_cfg.get_api_key(), "sk-new-mod-key")

    # [P2-1] Password reset requires verified email
    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_ignores_unverified_email_users(self):
        unverified = User.objects.create_user(
            username="unverified_reset_user",
            email="unverified_reset@example.com",
            password="StrongPassword123!",
            role=User.Role.NORMAL,
            email_verified_at=None,
        )
        mail.outbox = []
        resp = self.client.post(
            "/api/auth/password-reset-code/",
            {"email": unverified.email},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    # [P2-2] HomeSummaryView filters Announcement by audience
    def test_home_summary_filters_announcements_by_user_audience(self):
        ann_all = Announcement.objects.create(
            title="Public Announcement",
            content_md="all",
            created_by=self.admin,
            target_audience=Announcement.TargetAudience.ALL,
        )
        ann_logged = Announcement.objects.create(
            title="Logged-in Announcement",
            content_md="logged",
            created_by=self.admin,
            target_audience=Announcement.TargetAudience.LOGGED_IN,
        )
        ann_school = Announcement.objects.create(
            title="School Announcement",
            content_md="school",
            created_by=self.admin,
            target_audience=Announcement.TargetAudience.SCHOOL,
        )
        ann_admin = Announcement.objects.create(
            title="Admin Announcement",
            content_md="admin",
            created_by=self.admin,
            target_audience=Announcement.TargetAudience.ADMIN,
        )

        # Anonymous sees only ALL
        self.client.credentials()
        anon_resp = self.client.get("/api/home/summary/")
        self.assertEqual(anon_resp.status_code, 200)
        anon_ids = {item["id"] for item in anon_resp.data["announcements"]}
        self.assertEqual(anon_ids, {ann_all.id})

        # Normal user sees ALL + LOGGED_IN
        self.authenticate(self.user_token)
        user_resp = self.client.get("/api/home/summary/")
        user_ids = {item["id"] for item in user_resp.data["announcements"]}
        self.assertEqual(user_ids, {ann_all.id, ann_logged.id})

        # School user sees ALL + LOGGED_IN + SCHOOL
        self.authenticate(self.school_token)
        school_resp = self.client.get("/api/home/summary/")
        school_ids = {item["id"] for item in school_resp.data["announcements"]}
        self.assertEqual(school_ids, {ann_all.id, ann_logged.id, ann_school.id})

        # Admin sees all four
        self.authenticate(self.admin_token)
        admin_resp = self.client.get("/api/home/summary/")
        admin_ids = {item["id"] for item in admin_resp.data["announcements"]}
        self.assertEqual(admin_ids, {ann_all.id, ann_logged.id, ann_school.id, ann_admin.id})

    # [P2-3] MediaFileView hotlink path normalization
    def test_media_hotlink_protection_normalizes_dot_segments_before_check(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            moments_dir = Path(temp_dir) / "moments" / "1"
            moments_dir.mkdir(parents=True, exist_ok=True)
            (moments_dir / "sample.png").write_bytes(b"png-bytes")
            with override_settings(
                MEDIA_ROOT=temp_dir,
                MEDIA_URL="/media/",
                MEDIA_HOTLINK_PROTECTION=True,
                MEDIA_HOTLINK_PROTECTED_PREFIXES=["moments", "moments-thumbs", "avatars"],
                ALLOWED_HOSTS=["testserver", "127.0.0.1", "localhost"],
            ):
                bypass_attempt = self.client.get(
                    "/media/./moments/1/sample.png",
                    HTTP_REFERER="https://evil.example/page",
                )
                self.assertEqual(bypass_attempt.status_code, 403)

                traversal_attempt = self.client.get(
                    "/media/public/../moments/1/sample.png",
                    HTTP_REFERER="https://evil.example/page",
                )
                self.assertEqual(traversal_attempt.status_code, 403)

                same_origin = self.client.get(
                    "/media/./moments/1/sample.png",
                    HTTP_REFERER="http://testserver/moments",
                )
                self.assertEqual(same_origin.status_code, 200)
                # Closing a streaming FileResponse fires request_finished ->
                # close_old_connections(), which drops a MySQL TestCase atomic
                # connection because autocommit is False. Mirror ClientHandler.
                request_finished.disconnect(close_old_connections)
                try:
                    same_origin.close()
                finally:
                    request_finished.connect(close_old_connections)

    # [P2-4] LogoutView clears Django session as well as DRF Token
    def test_logout_clears_django_session_and_drf_token(self):
        session_client = APIClient()
        session_client.force_login(self.user)
        session_key = session_client.session.session_key
        self.assertTrue(Session.objects.filter(session_key=session_key).exists())
        token = Token.objects.get(user=self.user)
        session_client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

        resp = session_client.post("/api/auth/logout/", {}, format="json", secure=True)
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(Token.objects.filter(user=self.user).exists())
        self.assertFalse(Session.objects.filter(session_key=session_key).exists())
        self.assertTrue(
            SecurityAuditLog.objects.filter(
                event_type=SecurityAuditLog.EventType.LOGOUT,
                user=self.user,
                success=True,
            ).exists()
        )

    # [P2-5] MeSecurityEventListView & Summary drop username-only matches
    def test_me_security_events_and_summary_ignore_username_only_logs(self):
        SecurityAuditLog.objects.create(
            event_type=SecurityAuditLog.EventType.LOGIN_FAILED,
            user=None,
            username=self.user.username,
            ip_address="203.0.113.99",
            success=False,
            detail="previous owner username log",
        )
        own_log = SecurityAuditLog.objects.create(
            event_type=SecurityAuditLog.EventType.LOGIN_SUCCESS,
            user=self.user,
            username=self.user.username,
            ip_address="203.0.113.10",
            success=True,
            detail="current user log",
        )
        self.authenticate(self.user_token)
        list_resp = self.client.get("/api/me/security-events/")
        self.assertEqual(list_resp.status_code, 200)
        ids = {item["id"] for item in list_resp.data.get("results", list_resp.data)}
        self.assertEqual(ids, {own_log.id})

        summary_resp = self.client.get("/api/me/security-summary/", {"window_hours": 24})
        self.assertEqual(summary_resp.status_code, 200)
        self.assertEqual(summary_resp.data["totals"]["events"], 1)
        self.assertEqual(summary_resp.data["totals"]["login_failed"], 0)

    # [P2-6] ArticleCommentViewSet hides unpublished article comments and prevents cross-article moves
    def test_article_comments_filter_unpublished_articles_and_block_article_move(self):
        published_a = Article.objects.create(
            title="Published A",
            summary="a",
            content_md="a",
            category=self.category,
            author=self.admin,
            status=Article.Status.PUBLISHED,
        )
        published_b = Article.objects.create(
            title="Published B",
            summary="b",
            content_md="b",
            category=self.category,
            author=self.admin,
            status=Article.Status.PUBLISHED,
        )
        hidden_article = Article.objects.create(
            title="Hidden Article",
            summary="h",
            content_md="secret",
            category=self.category,
            author=self.admin,
            status=Article.Status.HIDDEN,
        )
        visible_comment = ArticleComment.objects.create(
            article=published_a,
            author=self.user,
            content="public comment",
            status=ArticleComment.Status.VISIBLE,
        )
        hidden_article_comment = ArticleComment.objects.create(
            article=hidden_article,
            author=self.user,
            content="comment on hidden article",
            status=ArticleComment.Status.VISIBLE,
        )

        # Anonymous & normal user cannot see comment belonging to hidden article
        self.client.credentials()
        anon_list = self.client.get("/api/comments/")
        anon_ids = {item["id"] for item in anon_list.data.get("results", anon_list.data)}
        self.assertIn(visible_comment.id, anon_ids)
        self.assertNotIn(hidden_article_comment.id, anon_ids)

        self.authenticate(self.user_token)
        user_detail = self.client.get(f"/api/comments/{hidden_article_comment.id}/")
        self.assertEqual(user_detail.status_code, 404)

        # Updating comment cannot move it to another article
        move_resp = self.client.patch(
            f"/api/comments/{visible_comment.id}/",
            {"article": published_b.id, "content": "moved comment"},
            format="json",
        )
        self.assertEqual(move_resp.status_code, 400)
        self.assertIn("article", move_resp.data)
        visible_comment.refresh_from_db()
        self.assertEqual(visible_comment.article_id, published_a.id)

        # Manager still sees comments on unpublished articles
        self.authenticate(self.admin_token)
        admin_list = self.client.get("/api/comments/")
        admin_ids = {item["id"] for item in admin_list.data.get("results", admin_list.data)}
        self.assertIn(hidden_article_comment.id, admin_ids)

    # [P2-7] CaptchaFailureLimiter does not allow cross-IP global lockout DoS
    def test_captcha_failure_limiter_scopes_email_and_phone_targets_by_client_ip(self):
        limiter = CaptchaFailureLimiter()
        factory = APIRequestFactory()

        attacker_req = factory.post("/api/auth/password-reset-code/")
        attacker_req.user = SimpleNamespace(is_authenticated=False)
        attacker_req.META["REMOTE_ADDR"] = "198.51.100.77"

        victim_req = factory.post("/api/auth/password-reset-code/")
        victim_req.user = SimpleNamespace(is_authenticated=False)
        victim_req.META["REMOTE_ADDR"] = "203.0.113.88"

        for target in (
            captcha_target("email", "victim@example.com"),
            captcha_target("phone", "86:13800138000"),
        ):
            cache.clear()
            for _ in range(5):
                limiter.record_failure(request=attacker_req, target=target)

            # Attacker IP is locked
            with self.assertRaises(CaptchaError):
                limiter.check_or_raise(request=attacker_req, target=target)

            # Victim from another IP is NOT locked out
            limiter.check_or_raise(request=victim_req, target=target)
