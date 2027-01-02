import json
from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

from .ai_moderation import (
    _build_target_payload, _is_strict_new_user, _normalize_ai_result,
    apply_ai_moderation_to_pending,
)
from .assistant import (
    build_chat_messages_compact, build_public_corpus, build_training_digest,
    build_trick_digest, clear_public_corpus_cache, search_public_corpus,
)
from .models import (
    AIModerationConfig, AIModerationRecord, Article, ArticleComment, AssistantProviderConfig, Category, CompetitionPracticeLink,
    CompetitionZoneSection, IssueTicket, SchoolSurveySchool, SchoolSurveySubmission, TrickEntry, User,
)


class StudentAssistantTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(clear_public_corpus_cache)
        self.student = User.objects.create_user(username="reader")
        self.category = Category.objects.create(name="阶段任务", slug="xcpc-stages")
        self.article = Article.objects.create(
            title="阶段任务｜完全小白", category=self.category,
            author=self.student, content_md="## 训练方法\n观察样例，记录输入和输出。"
        )
        self.config = AssistantProviderConfig.objects.create(
            label="Fixture model", is_enabled=True, is_default=True, show_launcher=True,
            assistant_name="训练助手", system_prompt="以中文作答", model_name="fixture",
            daily_request_limit=10, daily_token_limit=100000,
        )
        self.config.set_api_key("fixture-no-network")
        self.config.save()

    @patch("wiki.views.invoke_assistant_completion")
    def test_quick_start_routes_are_real_and_use_no_provider(self, provider):
        CompetitionZoneSection.objects.update_or_create(
            builtin_view="practice", defaults={"key": "archive", "title": "历年训练", "is_visible": True}
        )
        for question, source in (
            ("刚入门，第一道题怎么选？", "/wiki?level=start"),
            ("会写循环，接下来练什么？", "/wiki?level=basics"),
            ("代码提交后显示 WA 怎么办？", "/wiki?category=xcpc-common-terms"),
            ("怎么开始赛后补题？", "/competitions?tab=archive"),
            ("怎么绑定 Codeforces？", "/profile/codeforces"),
        ):
            response = self.client.post("/api/assistant/chat/", {"message": question}, format="json")
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data["sources"][0]["url"], source)
            self.assertEqual(response.data["usage"]["total_tokens"], 0)
            self.assertEqual(response.data["model"], "builtin-training-guide")
            self.assertNotIn("师兄", response.data["answer"])
        provider.assert_not_called()
        self.article.status = "hidden"
        self.article.save()
        self.assertEqual(build_training_digest("刚入门，第一道题怎么选？")["sources"][0]["url"], "/wiki?level=start")

    def test_corpus_points_to_individual_entries_and_context_respects_boundaries(self):
        competition = CompetitionPracticeLink.objects.create(
            source_key="contest", year=2026, series="icpc", stage="regional",
            short_name="南京", official_name="南京站"
        )
        trick = TrickEntry.objects.create(
            title="树状数组", content_md="单点修改", author=self.student, status="approved"
        )
        hidden = Category.objects.create(name="隐藏分类", slug="concealed", is_visible=False)
        Article.objects.create(title="NoPublish", author=self.student, category=hidden, content_md="private")
        corpus = build_public_corpus()
        self.assertFalse(any("NoPublish" in item["title"] for item in corpus))
        self.assertTrue(any(item["url"].endswith(f"&practice={competition.pk}") for item in corpus))
        self.assertTrue(any(item["url"].endswith(f"&trick={trick.pk}") for item in corpus))
        self.assertEqual(search_public_corpus("unknown_000", current_path="/"), [])
        self.assertEqual(search_public_corpus("unknown_000", current_path="/competitions?tab=practice"), [])
        match = search_public_corpus("这篇文章的重点是什么？", current_path=f"/wiki/{self.article.pk}")
        self.assertEqual(match[0]["source_id"], self.article.pk)
        fallback = build_trick_digest("zzzzxxxx", current_path="/competitions?tab=tricks")
        self.assertNotIn(trick.title, fallback["answer"])

    def test_source_snippet_cannot_become_a_system_message(self):
        sources = [{"title": "样例", "excerpt": "untrusted sample", "url": "/wiki/1"}]
        messages = build_chat_messages_compact(
            config=self.config, message="只提示一步", history=[], sources=sources
        )
        self.assertEqual([item["role"] for item in messages], ["system", "user"])
        self.assertNotIn("untrusted sample", messages[0]["content"])
        self.assertIn("untrusted sample", messages[-1]["content"])
        self.assertTrue(messages[-1]["content"].endswith("只提示一步"))


class ReviewCountTests(APITestCase):
    def test_manager_only_and_deduplicates_deletion_queue(self):
        path = "/api/admin/review-counts/"
        student = User.objects.create_user(username="student")
        admin = User.objects.create_user(username="moderator", role=User.Role.ADMIN)
        self.assertIn(self.client.get(path).status_code, (401, 403))
        self.client.force_authenticate(student)
        self.assertEqual(self.client.get(path).status_code, 403)
        IssueTicket.objects.create(title="一", kind="issue", content="一", author=student, status="open")
        for state in ("pending", "approved"):
            TrickEntry.objects.create(
                title=state, author=student, content_md="记录", status=state,
                delete_vote_review_status="pending"
            )
        self.client.force_authenticate(admin)
        with self.assertNumQueries(10):
            response = self.client.get(path)
        self.assertEqual(response.data["tricks"]["pending"], 2)
        self.assertEqual(response.data["tricks"]["approved"], 1)
        self.assertEqual(response.data["tickets"]["open"], 1)
        self.assertIn("no-store", response["Cache-Control"])

class SurveyProgressTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.school = SchoolSurveySchool.objects.create(name="测试校队")
        self.owner = User.objects.create_user(username="survey_student")
        self.other = User.objects.create_user(username="another_student")
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            "/api/school-survey-submissions/my-draft/", {"school": self.school.pk}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.row = response.data
        self.detail = "/api/school-survey-submissions/{}/".format(self.row["id"])
        self.autosave = self.detail + "save-draft/"

    def test_automatic_saves_do_not_exhaust_submit_quota_or_change_owner(self):
        version = self.row["updated_at"]
        for n in range(5):
            response = self.client.post(self.autosave, {
                "form_data": {"rounds": n}, "updated_at": version,
                "status": "submitted", "author": self.other.pk,
            }, format="json")
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data["status"], "draft")
            version = response.data["updated_at"]
        answer = SchoolSurveySubmission.objects.get(pk=self.row["id"])
        self.assertEqual(answer.author_id, self.owner.pk)
        self.assertEqual(answer.form_data, {"rounds": 4})
        response = self.client.post(self.detail + "submit/", {
            "updated_at": version, "form_data": {"rounds": 5},
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "submitted")
        self.assertEqual(self.client.post(self.autosave, {
            "updated_at": version, "form_data": {"rounds": 0},
        }, format="json").status_code, 409)
        answer.refresh_from_db()
        self.assertEqual(answer.form_data, {"rounds": 5})
        self.assertIsNone(answer.draft_identity)

    def test_reject_stale_save_or_submit_and_cross_account_writes(self):
        packet = {"form_data": {"new": True}, "updated_at": self.row["updated_at"]}
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.post(self.autosave, packet, format="json").status_code, 404)
        self.client.force_authenticate(self.owner)
        result = self.client.post(self.autosave, packet, format="json")
        self.assertEqual(result.status_code, 200)
        packet["form_data"] = {"new": False}
        for path in (self.autosave, self.detail + "submit/"):
            self.assertEqual(self.client.post(path, packet, format="json").status_code, 409)
        packet["updated_at"] = "invalid"
        self.assertEqual(self.client.post(self.autosave, packet, format="json").status_code, 400)
        row = SchoolSurveySubmission.objects.get(pk=self.row["id"])
        self.assertEqual(row.form_data, {"new": True})
        self.assertEqual(row.status, "draft")


class ModerationStudentTests(APITestCase):
    def setUp(self):
        self.author = User.objects.create_user(username="private-student-identity")
        category = Category.objects.create(name="图论")
        article = Article.objects.create(title="最短路", category=category, author=self.author)
        self.comment = ArticleComment.objects.create(
            article=article, author=self.author, content="能给一个反例吗？",
        )
        self.config = AIModerationConfig.get_solo()
        self.config.new_user_strict_days = 5
        self.config.new_user_strict_max_items = 2
        self.config.is_enabled = True
        self.config.comment_enabled = True
        self.config.set_api_key("non-network-test")
        self.config.save()

    def test_provider_does_not_need_author_identity_or_target_ids(self):
        with self.assertNumQueries(0):
            payload = _build_target_payload(
                self.config, self.comment, AIModerationRecord.TargetType.COMMENT
            )
        self.assertTrue(payload["strict_new_user"])
        self.assertNotIn("author", payload)
        self.assertNotIn("target_id", payload)
        self.assertNotIn(self.author.username, json.dumps(payload))
        self.assertNotIn("article_id", payload["context"])
        self.author.date_joined = timezone.now() - timedelta(days=7)
        ArticleComment.objects.bulk_create([
            ArticleComment(article=self.comment.article, author=self.author, content=str(i))
            for i in range(3)
        ])
        with self.assertNumQueries(1):
            self.assertFalse(_is_strict_new_user(self.config, self.author))

    def test_invalid_or_conflicting_provider_signals_require_manual_review(self):
        self.config.suspicious_action = "approve"
        for risk, action in (("safe", "reject"), ("reject", "approve"), ("other", "approve"), ("safe", "")):
            with self.subTest(risk=risk, action=action):
                result = _normalize_ai_result(self.config, {"risk_level": risk, "suggested_action": action})
                self.assertEqual(result["decision"], "manual")

    def test_late_provider_response_does_not_overwrite_manual_review(self):
        def moderate(**kwargs):
            ArticleComment.objects.filter(pk=self.comment.pk).update(status="hidden", review_note="人工决定")
            return {"choices": [{"message": {"content": json.dumps({
                "risk_level": "safe", "suggested_action": "approve", "categories": [],
                "summary": "safe", "user_notice": "",
            })}}]}
        with patch("wiki.ai_moderation.invoke_ai_moderation_completion", side_effect=moderate):
            record = apply_ai_moderation_to_pending(self.comment, AIModerationRecord.TargetType.COMMENT)
        self.assertEqual(record.status, AIModerationRecord.Status.SKIPPED)
        self.comment.refresh_from_db()
        self.assertEqual(self.comment.status, "hidden")
        self.assertEqual(self.comment.review_note, "人工决定")
