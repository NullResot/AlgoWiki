from __future__ import annotations

import json
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.authtoken.models import Token

from .mcp.tools import TOOL_SPECS
from .models import (
    Article,
    ArticleComment,
    ArticleStar,
    Category,
    CompetitionNotice,
    CompetitionPracticeLink,
    CompetitionScheduleEntry,
    DocumentPageSection,
    ExtensionPage,
    TrickEntry,
    TrickEntryLike,
    TrickTerm,
)
from .throttles import McpRateThrottle
from .user_identity import DELETED_USER_PLACEHOLDER_USERNAME

User = get_user_model()


class AlgoWikiMcpTests(TestCase):
    def setUp(self):
        cache.clear()
        self.today = timezone.localdate()

        self.author = User.objects.create_user(
            username="alice_cp",
            password="StrongPassword123!",
            email="alice@example.com",
            role=User.Role.NORMAL,
        )
        self.admin = User.objects.create_user(
            username="admin_cp",
            password="StrongPassword123!",
            email="admin@example.com",
            role=User.Role.ADMIN,
            is_staff=True,
        )
        self.deleted_placeholder = User.objects.create_user(
            username=DELETED_USER_PLACEHOLDER_USERNAME,
            password="StrongPassword123!",
            role=User.Role.NORMAL,
            is_active=False,
        )

        # Categories
        self.root_cat = Category.objects.create(
            name="动态规划",
            slug="dp",
            description="DP 专题知识",
            order=1,
            is_visible=True,
        )
        self.child_cat = Category.objects.create(
            name="树形 DP",
            slug="tree-dp",
            description="树上动态规划",
            parent=self.root_cat,
            order=2,
            is_visible=True,
        )
        self.graph_cat = Category.objects.create(
            name="图论",
            slug="graph",
            description="图论基础与进阶",
            order=3,
            is_visible=True,
        )
        self.hidden_cat = Category.objects.create(
            name="内部草稿箱",
            slug="internal-secret",
            description="不可见分类",
            order=99,
            is_visible=False,
        )

        # Articles
        self.art_root = Article.objects.create(
            title="背包 DP 入门",
            slug="knapsack-dp",
            summary="01 背包与完全背包总结",
            content_md="# 背包 DP\n详细讲解状态转移方程与空间优化。",
            category=self.root_cat,
            author=self.author,
            status=Article.Status.PUBLISHED,
            is_featured=True,
            display_order=1,
            view_count=42,
        )
        self.art_child = Article.objects.create(
            title="换根 DP 模板",
            slug="rerooting-dp",
            summary="",
            content_md="# 换根 DP\n两次 DFS 求解树上所有节点的答案。",
            category=self.child_cat,
            author=self.author,
            status=Article.Status.PUBLISHED,
            is_featured=False,
            display_order=2,
            view_count=100,
        )
        self.art_graph = Article.objects.create(
            title="Dijkstra 最短路",
            slug="dijkstra",
            summary="非负权图单源最短路",
            content_md="# Dijkstra\n使用优先队列实现 O((n+m) log n)。",
            category=self.graph_cat,
            author=self.deleted_placeholder,
            status=Article.Status.PUBLISHED,
            is_featured=False,
            display_order=3,
            view_count=10,
        )
        self.art_draft = Article.objects.create(
            title="未发布草稿文章",
            slug="secret-draft",
            summary="绝密草稿",
            content_md="不应该通过 MCP 暴露",
            category=self.root_cat,
            author=self.admin,
            status=Article.Status.DRAFT,
            display_order=4,
        )
        self.art_hidden = Article.objects.create(
            title="已隐藏文章",
            slug="secret-hidden",
            summary="隐藏内容",
            content_md="隐藏正文",
            category=self.root_cat,
            author=self.admin,
            status=Article.Status.HIDDEN,
            display_order=5,
        )
        ArticleStar.objects.create(user=self.admin, article=self.art_root)
        ArticleComment.objects.create(
            article=self.art_root,
            author=self.author,
            content="公开可见评论",
            status=ArticleComment.Status.VISIBLE,
        )
        ArticleComment.objects.create(
            article=self.art_root,
            author=self.author,
            content="待审评论不应返回",
            status=ArticleComment.Status.PENDING,
        )

        # Trick terms & tricks
        self.term_dp, _ = TrickTerm.objects.update_or_create(
            slug="dynamic-programming",
            defaults={
                "name": "动态规划",
                "description": "DP 技巧",
                "is_active": True,
                "is_builtin": True,
            },
        )
        self.term_graph, _ = TrickTerm.objects.update_or_create(
            slug="graph-theory",
            defaults={
                "name": "图论",
                "description": "图论技巧",
                "is_active": True,
                "is_builtin": True,
            },
        )
        self.term_custom = TrickTerm.objects.create(
            name="非内置标签",
            slug="custom-unlisted",
            is_active=True,
            is_builtin=False,
        )

        self.trick_dp_1 = TrickEntry.objects.create(
            title="斜率优化维护凸壳",
            content_md="单调队列或李超线段树维护决策直线。",
            keywords_text="斜率优化, 凸壳, CHT",
            author=self.author,
            status=TrickEntry.Status.APPROVED,
        )
        self.trick_dp_1.terms.add(self.term_dp)
        TrickEntryLike.objects.create(user=self.admin, trick_entry=self.trick_dp_1)

        self.trick_dp_2 = TrickEntry.objects.create(
            title="WQS 二分消去维度限制",
            content_md="对凸函数施加惩罚斜率，将恰好 k 段的限制去掉。",
            keywords_text="WQS二分, 带权二分",
            author=self.admin,
            status=TrickEntry.Status.APPROVED,
        )
        self.trick_dp_2.terms.add(self.term_dp)

        self.trick_graph = TrickEntry.objects.create(
            title="虚树压缩关键点",
            content_md="按 DFS 序排序并求相邻 LCA，节点数降至 2k。",
            keywords_text="虚树, LCA",
            author=self.author,
            status=TrickEntry.Status.APPROVED,
        )
        self.trick_graph.terms.add(self.term_graph)

        self.trick_pending = TrickEntry.objects.create(
            title="待审核 Trick 绝密",
            content_md="未通过审核不应出现",
            keywords_text="pending",
            author=self.author,
            status=TrickEntry.Status.PENDING,
        )
        self.trick_pending.terms.add(self.term_dp)

        self.trick_rejected = TrickEntry.objects.create(
            title="已驳回 Trick",
            content_md="被驳回不应出现",
            keywords_text="rejected",
            author=self.author,
            status=TrickEntry.Status.REJECTED,
        )
        self.trick_rejected.terms.add(self.term_dp)

        # Practice links
        self.practice_2025_icpc = CompetitionPracticeLink.objects.create(
            source_key="icpc-2025-nanjing",
            year=2025,
            series=CompetitionPracticeLink.Series.ICPC,
            stage=CompetitionPracticeLink.Stage.REGIONAL,
            short_name="ICPC 南京站",
            official_name="2025 ICPC Asia Nanjing Regional Contest",
            official_url="https://icpc.example.com/nanjing",
            event_date=self.today - timedelta(days=30),
            event_date_text="2025-11-02",
            organizer="南京航空航天大学",
            practice_links=[
                {"label": "QOJ", "url": "https://qoj.ac/contest/2025"},
                {"label": "Codeforces Gym", "url": "https://codeforces.com/gym/105000"},
            ],
            practice_links_note="",
            source_section="2025 区域赛",
            display_order=1,
        )
        self.practice_2024_ccpc_empty = CompetitionPracticeLink.objects.create(
            source_key="ccpc-2024-harbin",
            year=2024,
            series=CompetitionPracticeLink.Series.CCPC,
            stage=CompetitionPracticeLink.Stage.REGIONAL,
            short_name="CCPC 哈尔滨站",
            official_name="2024 CCPC Harbin Site",
            organizer="东北林业大学",
            practice_links=[],
            practice_links_note="待补充",
            source_section="2024 区域赛",
            display_order=2,
        )

        # Competition notices
        self.notice_public = CompetitionNotice.objects.create(
            title="2026 ICPC 西安区域赛参赛指南",
            content_md="# 西安站\n包含报到时间、热身赛与正式赛说明。",
            series=CompetitionNotice.Series.ICPC,
            year=2026,
            stage=CompetitionNotice.Stage.REGIONAL,
            created_by=self.admin,
            is_visible=True,
            status=CompetitionNotice.Status.APPROVED,
        )
        self.notice_hidden = CompetitionNotice.objects.create(
            title="隐藏赛事公告",
            content_md="不应该泄露",
            series=CompetitionNotice.Series.CCPC,
            year=2026,
            stage=CompetitionNotice.Stage.REGIONAL,
            created_by=self.admin,
            is_visible=False,
            status=CompetitionNotice.Status.APPROVED,
        )
        self.notice_pending = CompetitionNotice.objects.create(
            title="待审赛事公告",
            content_md="尚未通过",
            series=CompetitionNotice.Series.ICPC,
            year=2026,
            stage=CompetitionNotice.Stage.PROVINCIAL,
            created_by=self.author,
            is_visible=True,
            status=CompetitionNotice.Status.PENDING,
        )
        self.notice_revision = CompetitionNotice.objects.create(
            title="西安站修订稿",
            content_md="修订草稿不应公开",
            series=CompetitionNotice.Series.ICPC,
            year=2026,
            stage=CompetitionNotice.Stage.REGIONAL,
            created_by=self.author,
            revision_of=self.notice_public,
            is_visible=True,
            status=CompetitionNotice.Status.APPROVED,
        )

        # Offline schedules (CompetitionScheduleEntry)
        self.schedule_past_single = CompetitionScheduleEntry.objects.create(
            event_date=self.today - timedelta(days=5),
            end_date=None,
            competition_time_range="09:00-14:00",
            competition_type="已结束单日省赛",
            location="上海",
            qq_group="10001",
            created_by=self.admin,
            status=CompetitionScheduleEntry.Status.APPROVED,
        )
        self.schedule_past_multi = CompetitionScheduleEntry.objects.create(
            event_date=self.today - timedelta(days=10),
            end_date=self.today - timedelta(days=1),
            competition_time_range="全天",
            competition_type="已结束跨日邀请赛",
            location="武汉",
            qq_group="10002",
            created_by=self.admin,
            status=CompetitionScheduleEntry.Status.APPROVED,
        )
        self.schedule_ongoing_multi = CompetitionScheduleEntry.objects.create(
            event_date=self.today - timedelta(days=1),
            end_date=self.today + timedelta(days=1),
            competition_time_range="09:00-14:00",
            competition_type="进行中 ICPC 西安区域赛",
            location="西安电子科技大学",
            qq_group="123456789",
            announcement=self.notice_public,
            created_by=self.admin,
            status=CompetitionScheduleEntry.Status.APPROVED,
        )
        self.schedule_upcoming_soon = CompetitionScheduleEntry.objects.create(
            event_date=self.today + timedelta(days=7),
            end_date=self.today + timedelta(days=8),
            competition_time_range="09:00-14:00",
            competition_type="CCPC 深圳区域赛",
            location="深圳",
            qq_group="987654321",
            created_by=self.admin,
            status=CompetitionScheduleEntry.Status.APPROVED,
        )
        self.schedule_upcoming_far = CompetitionScheduleEntry.objects.create(
            event_date=self.today + timedelta(days=60),
            end_date=None,
            competition_time_range="09:00-14:00",
            competition_type="蓝桥杯国赛",
            location="北京",
            qq_group="555555",
            created_by=self.admin,
            status=CompetitionScheduleEntry.Status.APPROVED,
        )
        self.schedule_pending = CompetitionScheduleEntry.objects.create(
            event_date=self.today + timedelta(days=3),
            competition_type="待审比赛不应出现",
            location="杭州",
            created_by=self.author,
            status=CompetitionScheduleEntry.Status.PENDING,
        )
        self.schedule_hidden_notice = CompetitionScheduleEntry.objects.create(
            event_date=self.today + timedelta(days=4),
            competition_type="关联隐藏公告的比赛不应出现",
            location="成都",
            announcement=self.notice_hidden,
            created_by=self.admin,
            status=CompetitionScheduleEntry.Status.APPROVED,
        )

    def _post_mcp(self, payload, *, path="/api/mcp", headers=None):
        extra = {
            "HTTP_ACCEPT": "application/json, text/event-stream",
            "HTTP_MCP_PROTOCOL_VERSION": "2025-06-18",
        }
        if headers:
            extra.update(headers)
        return self.client.post(
            path,
            data=json.dumps(payload),
            content_type="application/json",
            **extra,
        )

    def _call_tool(self, name: str, arguments: dict | None = None, *, msg_id=1, headers=None):
        resp = self._post_mcp(
            {
                "jsonrpc": "2.0",
                "id": msg_id,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments or {}},
            },
            headers=headers,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Cache-Control"], "no-store")
        return resp.json()

    def test_protocol_handshake_methods_and_http_semantics(self):
        # Both /api/mcp and /api/mcp/ work without redirect
        for path in ("/api/mcp", "/api/mcp/"):
            resp = self._post_mcp(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-11-25",
                        "capabilities": {},
                        "clientInfo": {"name": "test-client", "version": "1.0"},
                    },
                },
                path=path,
                headers={"HTTP_MCP_PROTOCOL_VERSION": ""},
            )
            self.assertEqual(resp.status_code, 200, path)
            self.assertEqual(resp["MCP-Protocol-Version"], "2025-11-25")
            self.assertEqual(resp["Cache-Control"], "no-store")
            body = resp.json()
            self.assertEqual(body["result"]["protocolVersion"], "2025-11-25")
            self.assertEqual(body["result"]["serverInfo"]["name"], "algowiki-mcp")
            self.assertIn("tools", body["result"]["capabilities"])

        # Unknown requested protocol version negotiates to default
        resp_fallback = self._post_mcp(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "initialize",
                "params": {"protocolVersion": "2099-01-01"},
            },
            headers={"HTTP_MCP_PROTOCOL_VERSION": ""},
        )
        self.assertEqual(resp_fallback.status_code, 200)
        self.assertEqual(resp_fallback.json()["result"]["protocolVersion"], "2025-06-18")

        # Notification returns 202 with empty body
        notif = self._post_mcp({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.assertEqual(notif.status_code, 202)
        self.assertEqual(notif.content, b"")

        # Ping & empty capability probes
        for method in ("ping", "resources/list", "resources/templates/list", "prompts/list"):
            probe = self._post_mcp({"jsonrpc": "2.0", "id": method, "method": method})
            self.assertEqual(probe.status_code, 200)
            self.assertIn("result", probe.json())

        # GET with Accept: text/event-stream must return 405 (NOT 406)
        get_resp = self.client.get("/api/mcp", HTTP_ACCEPT="text/event-stream")
        self.assertEqual(get_resp.status_code, 405)
        self.assertIn("POST", get_resp["Allow"])

        # DELETE returns 405
        del_resp = self.client.delete("/api/mcp")
        self.assertEqual(del_resp.status_code, 405)

        # OPTIONS returns 204
        opt_resp = self.client.options("/api/mcp")
        self.assertEqual(opt_resp.status_code, 204)

    def test_stateless_2026_07_28_discover_and_per_request_meta(self):
        # Modern stateless MCP 2026-07-28 server/discover without initialize
        discover = self._post_mcp(
            {
                "jsonrpc": "2.0",
                "id": "discover-1",
                "method": "server/discover",
                "params": {
                    "_meta": {
                        "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                        "io.modelcontextprotocol/clientInfo": {
                            "name": "modern-client",
                            "version": "2.0.0",
                        },
                        "io.modelcontextprotocol/clientCapabilities": {},
                    }
                },
            },
            headers={"HTTP_MCP_PROTOCOL_VERSION": "2026-07-28"},
        )
        self.assertEqual(discover.status_code, 200)
        self.assertEqual(discover["MCP-Protocol-Version"], "2026-07-28")
        result = discover.json()["result"]
        self.assertEqual(result["resultType"], "complete")
        self.assertIn("2026-07-28", result["supportedVersions"])
        self.assertEqual(result["cacheScope"], "public")
        self.assertGreater(result["ttlMs"], 0)
        self.assertEqual(
            result["_meta"]["io.modelcontextprotocol/serverInfo"]["name"],
            "algowiki-mcp",
        )

        # Direct stateless tools/call with 2026-07-28 _meta
        call_resp = self._post_mcp(
            {
                "jsonrpc": "2.0",
                "id": "call-1",
                "method": "tools/call",
                "params": {
                    "name": "list_wiki_categories",
                    "arguments": {"top_level": True},
                    "_meta": {
                        "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                    },
                },
            },
            headers={"HTTP_MCP_PROTOCOL_VERSION": "2026-07-28"},
        )
        self.assertEqual(call_resp.status_code, 200)
        self.assertEqual(call_resp["MCP-Protocol-Version"], "2026-07-28")
        self.assertFalse(call_resp.json()["result"]["isError"])

        # Unsupported _meta protocolVersion returns JSON-RPC -32022
        mismatch = self._post_mcp(
            {
                "jsonrpc": "2.0",
                "id": "bad-ver-1",
                "method": "server/discover",
                "params": {
                    "_meta": {
                        "io.modelcontextprotocol/protocolVersion": "1999-01-01",
                    }
                },
            },
            headers={"HTTP_MCP_PROTOCOL_VERSION": ""},
        )
        self.assertEqual(mismatch.status_code, 200)
        error = mismatch.json()["error"]
        self.assertEqual(error["code"], -32022)
        self.assertIn("2026-07-28", error["data"]["supported"])
        self.assertEqual(error["data"]["requested"], "1999-01-01")

    def test_internal_tool_exception_is_never_exposed_to_caller(self):
        with patch(
            "wiki.mcp.protocol.call_tool",
            side_effect=RuntimeError("sensitive internal db credential detail"),
        ):
            resp = self._call_tool("list_articles", {})
        self.assertEqual(resp["error"]["code"], -32603)
        self.assertEqual(
            resp["error"]["message"],
            "Internal server error while executing tool.",
        )
        self.assertNotIn("sensitive internal", json.dumps(resp))

    def test_protocol_validation_and_error_codes(self):
        # Invalid JSON
        bad_json = self.client.post(
            "/api/mcp", data="{bad", content_type="application/json"
        )
        self.assertEqual(bad_json.status_code, 400)
        self.assertEqual(bad_json.json()["error"]["code"], -32700)

        # Unsupported Content-Type
        bad_ct = self.client.post(
            "/api/mcp", data="{}", content_type="text/plain"
        )
        self.assertEqual(bad_ct.status_code, 415)

        # Unsupported Accept header on POST
        bad_accept = self._post_mcp(
            {"jsonrpc": "2.0", "id": 1, "method": "ping"},
            headers={"HTTP_ACCEPT": "text/event-stream"},
        )
        self.assertEqual(bad_accept.status_code, 406)

        # Unsupported MCP-Protocol-Version header
        bad_ver = self._post_mcp(
            {"jsonrpc": "2.0", "id": 1, "method": "ping"},
            headers={"HTTP_MCP_PROTOCOL_VERSION": "1999-01-01"},
        )
        self.assertEqual(bad_ver.status_code, 400)

        # Oversized body (> 64 KiB)
        huge_resp = self.client.post(
            "/api/mcp",
            data="x" * (65 * 1024),
            content_type="application/json",
        )
        self.assertEqual(huge_resp.status_code, 413)

        # Unknown method -> -32601
        unk_method = self._post_mcp({"jsonrpc": "2.0", "id": 9, "method": "foo/bar"})
        self.assertEqual(unk_method.status_code, 200)
        self.assertEqual(unk_method.json()["error"]["code"], -32601)

        # Unknown tool -> -32602
        unk_tool = self._call_tool("nonexistent_tool")
        self.assertEqual(unk_tool["error"]["code"], -32602)

        # Unknown parameter -> tool-level isError=True for LLM self-correction
        unk_param = self._call_tool("list_articles", {"unknown_field": 1})
        self.assertTrue(unk_param["result"]["isError"])
        self.assertIn("Unknown parameter", unk_param["result"]["content"][0]["text"])

        # Batch requests (valid + empty + too large)
        batch_ok = self._post_mcp(
            [
                {"jsonrpc": "2.0", "id": 1, "method": "ping"},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            ]
        )
        self.assertEqual(batch_ok.status_code, 200)
        batch_data = batch_ok.json()
        self.assertEqual(len(batch_data), 2)
        self.assertEqual([item["id"] for item in batch_data], [1, 2])

        batch_empty = self._post_mcp([])
        self.assertEqual(batch_empty.status_code, 400)

        batch_huge = self._post_mcp(
            [{"jsonrpc": "2.0", "id": i, "method": "ping"} for i in range(11)]
        )
        self.assertEqual(batch_huge.status_code, 400)

    def test_tools_list_advertises_all_read_only_tools(self):
        resp = self._post_mcp({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertEqual(resp.status_code, 200)
        tools = resp.json()["result"]["tools"]
        names = [tool["name"] for tool in tools]
        self.assertEqual(len(tools), len(TOOL_SPECS))
        self.assertEqual(
            names,
            [
                "list_wiki_categories",
                "list_articles",
                "get_article",
                "list_trick_terms",
                "list_tricks",
                "get_random_tricks",
                "list_practice_links",
                "list_upcoming_competition_schedules",
                "list_competition_notices",
                "get_competition_notice",
                "search_algowiki",
            ],
        )
        for tool in tools:
            self.assertTrue(tool["annotations"]["readOnlyHint"])
            self.assertFalse(tool["annotations"]["destructiveHint"])
            if tool["name"] == "get_random_tricks":
                self.assertFalse(tool["annotations"]["idempotentHint"])
            else:
                self.assertTrue(tool["annotations"]["idempotentHint"])

    @override_settings(PUBLIC_SITE_URL="https://www.algowiki.example")
    def test_categories_and_articles_tools_and_visibility(self):
        # Even with admin Token header, MCP must remain strictly public
        admin_token = Token.objects.create(user=self.admin)
        admin_headers = {"HTTP_AUTHORIZATION": f"Token {admin_token.key}"}

        cats = self._call_tool("list_wiki_categories", headers=admin_headers)["result"][
            "structuredContent"
        ]
        cat_slugs = [item["slug"] for item in cats["items"]]
        self.assertIn("dp", cat_slugs)
        self.assertIn("tree-dp", cat_slugs)
        self.assertNotIn("internal-secret", cat_slugs)

        dp_cat = next(item for item in cats["items"] if item["slug"] == "dp")
        # Only published article in root_cat (draft and hidden excluded)
        self.assertEqual(dp_cat["published_article_count"], 1)

        top_cats = self._call_tool("list_wiki_categories", {"top_level": True})["result"][
            "structuredContent"
        ]
        self.assertNotIn("tree-dp", [item["slug"] for item in top_cats["items"]])

        # List articles by parent category includes subcategories by default
        dp_articles = self._call_tool(
            "list_articles", {"category": "动态规划"}, headers=admin_headers
        )["result"]["structuredContent"]
        self.assertEqual(dp_articles["total"], 2)
        self.assertEqual(
            [item["slug"] for item in dp_articles["items"]],
            ["knapsack-dp", "rerooting-dp"],
        )
        # List endpoint must not return full content_md
        for item in dp_articles["items"]:
            self.assertNotIn("content_md", item)
            self.assertTrue(item["url"].startswith("https://www.algowiki.example/wiki/"))

        # Exact category only when include_subcategories=False
        dp_exact = self._call_tool(
            "list_articles", {"category": "dp", "include_subcategories": False}
        )["result"]["structuredContent"]
        self.assertEqual(dp_exact["total"], 1)
        self.assertEqual(dp_exact["items"][0]["slug"], "knapsack-dp")

        # Hidden category lookup returns empty
        hidden_lookup = self._call_tool("list_articles", {"category": "internal-secret"})[
            "result"
        ]["structuredContent"]
        self.assertEqual(hidden_lookup["total"], 0)
        self.assertIsNone(hidden_lookup["matched_category"])

        # Featured filter + search + deleted user author safety
        featured = self._call_tool("list_articles", {"featured": True})["result"][
            "structuredContent"
        ]
        self.assertEqual([item["slug"] for item in featured["items"]], ["knapsack-dp"])

        deleted_author_filter = self._call_tool(
            "list_articles", {"author": DELETED_USER_PLACEHOLDER_USERNAME}
        )["result"]["structuredContent"]
        self.assertEqual(deleted_author_filter["total"], 0)

        graph_articles = self._call_tool("list_articles", {"search": "优先队列"})[
            "result"
        ]["structuredContent"]
        self.assertEqual(graph_articles["total"], 1)
        self.assertEqual(graph_articles["items"][0]["author"]["username"], "已注销用户")

        # get_article returns full markdown without mutating view_count
        detail = self._call_tool(
            "get_article", {"slug": "knapsack-dp", "include_comments": True}
        )["result"]["structuredContent"]
        self.assertIn("状态转移方程", detail["content_md"])
        self.assertEqual(detail["star_count"], 1)
        self.assertEqual(len(detail["comments"]), 1)
        self.assertEqual(detail["comments"][0]["content"], "公开可见评论")
        self.art_root.refresh_from_db()
        self.assertEqual(self.art_root.view_count, 42)

        # Draft/hidden articles cannot be fetched via get_article
        draft_res = self._call_tool(
            "get_article", {"article_id": self.art_draft.id}, headers=admin_headers
        )["result"]
        self.assertTrue(draft_res["isError"])
        hidden_res = self._call_tool("get_article", {"slug": "secret-hidden"})["result"]
        self.assertTrue(hidden_res["isError"])

    def test_tricks_filter_terms_and_random_sampling(self):
        terms = self._call_tool("list_trick_terms")["result"]["structuredContent"]
        term_slugs = [item["slug"] for item in terms["items"]]
        self.assertIn("dynamic-programming", term_slugs)
        self.assertNotIn("custom-unlisted", term_slugs)
        dp_term = next(
            item for item in terms["items"] if item["slug"] == "dynamic-programming"
        )
        # Only 2 approved DP tricks (pending & rejected excluded)
        self.assertEqual(dp_term["approved_trick_count"], 2)

        # Filter by Chinese term name, sorted by likes_desc
        dp_tricks = self._call_tool("list_tricks", {"term": "动态规划"})["result"][
            "structuredContent"
        ]
        self.assertEqual(dp_tricks["total"], 2)
        self.assertEqual(dp_tricks["items"][0]["id"], self.trick_dp_1.id)
        self.assertEqual(dp_tricks["items"][0]["like_count"], 1)
        self.assertIn("content_md", dp_tricks["items"][0])

        # include_content=False returns excerpt only
        compact = self._call_tool(
            "list_tricks", {"term": "graph-theory", "include_content": False}
        )["result"]["structuredContent"]
        self.assertEqual(compact["total"], 1)
        self.assertNotIn("content_md", compact["items"][0])
        self.assertIn("DFS", compact["items"][0]["excerpt"])

        # Random tricks with term filter + exclude_ids
        rand_dp = self._call_tool(
            "get_random_tricks",
            {"term": "dynamic-programming", "count": 2},
        )["result"]["structuredContent"]
        self.assertEqual(rand_dp["pool_size"], 2)
        self.assertEqual(rand_dp["count"], 2)
        picked_ids = {item["id"] for item in rand_dp["items"]}
        self.assertEqual(picked_ids, {self.trick_dp_1.id, self.trick_dp_2.id})

        rand_excl = self._call_tool(
            "get_random_tricks",
            {
                "term": "动态规划",
                "count": 5,
                "exclude_ids": [self.trick_dp_1.id],
            },
        )["result"]["structuredContent"]
        self.assertEqual(rand_excl["pool_size"], 1)
        self.assertEqual(rand_excl["count"], 1)
        self.assertEqual(rand_excl["items"][0]["id"], self.trick_dp_2.id)

        # Empty random pool
        rand_empty = self._call_tool(
            "get_random_tricks", {"search": "不存在的算法关键词XYZ"}
        )["result"]["structuredContent"]
        self.assertEqual(rand_empty["pool_size"], 0)
        self.assertEqual(rand_empty["count"], 0)
        self.assertEqual(rand_empty["items"], [])

    def test_practice_links_filtering(self):
        all_links = self._call_tool("list_practice_links")["result"]["structuredContent"]
        self.assertEqual(all_links["total"], 2)
        self.assertEqual(all_links["available_years"], [2025, 2024])
        self.assertEqual(all_links["items"][0]["id"], self.practice_2025_icpc.id)

        only_with_links = self._call_tool(
            "list_practice_links", {"has_links_only": True}
        )["result"]["structuredContent"]
        self.assertEqual(only_with_links["total"], 1)
        self.assertEqual(only_with_links["items"][0]["short_name"], "ICPC 南京站")
        self.assertEqual(len(only_with_links["items"][0]["practice_links"]), 2)

        by_filters = self._call_tool(
            "list_practice_links",
            {"year": 2024, "series": "ccpc", "stage": "regional", "search": "哈尔滨"},
        )["result"]["structuredContent"]
        self.assertEqual(by_filters["total"], 1)
        self.assertEqual(by_filters["items"][0]["id"], self.practice_2024_ccpc_empty.id)

    def test_upcoming_competition_schedules_excludes_finished_and_non_public(self):
        schedules = self._call_tool("list_upcoming_competition_schedules")["result"][
            "structuredContent"
        ]
        ids = [item["id"] for item in schedules["items"]]
        self.assertEqual(
            ids,
            [
                self.schedule_ongoing_multi.id,
                self.schedule_upcoming_soon.id,
                self.schedule_upcoming_far.id,
            ],
        )
        # Verify ongoing vs upcoming states and announcement payload
        ongoing = schedules["items"][0]
        self.assertEqual(ongoing["schedule_state"], "ongoing")
        self.assertEqual(ongoing["days_until_start"], 0)
        self.assertEqual(ongoing["announcement"]["id"], self.notice_public.id)

        soon = schedules["items"][1]
        self.assertEqual(soon["schedule_state"], "upcoming")
        self.assertEqual(soon["days_until_start"], 7)

        # within_days filter keeps ongoing + contests starting within 14 days
        within_14 = self._call_tool(
            "list_upcoming_competition_schedules", {"within_days": 14}
        )["result"]["structuredContent"]
        self.assertEqual(
            [item["id"] for item in within_14["items"]],
            [self.schedule_ongoing_multi.id, self.schedule_upcoming_soon.id],
        )

        # series & location filters
        icpc_only = self._call_tool(
            "list_upcoming_competition_schedules",
            {"series": "icpc", "location": "西安"},
        )["result"]["structuredContent"]
        self.assertEqual([item["id"] for item in icpc_only["items"]], [self.schedule_ongoing_multi.id])

    def test_competition_notices_and_global_search(self):
        notices = self._call_tool("list_competition_notices")["result"][
            "structuredContent"
        ]
        self.assertEqual(notices["total"], 1)
        self.assertEqual(notices["items"][0]["id"], self.notice_public.id)
        self.assertNotIn("content_md", notices["items"][0])

        detail = self._call_tool(
            "get_competition_notice", {"notice_id": self.notice_public.id}
        )["result"]["structuredContent"]
        self.assertIn("热身赛与正式赛说明", detail["content_md"])
        self.assertEqual(len(detail["related_schedules"]), 1)
        self.assertEqual(detail["related_schedules"][0]["id"], self.schedule_ongoing_multi.id)

        # Hidden/pending/revision notices rejected
        for forbidden_id in (
            self.notice_hidden.id,
            self.notice_pending.id,
            self.notice_revision.id,
        ):
            res = self._call_tool("get_competition_notice", {"notice_id": forbidden_id})[
                "result"
            ]
            self.assertTrue(res["isError"])

        # Global search across all scopes
        search_res = self._call_tool("search_algowiki", {"query": "西安"})["result"][
            "structuredContent"
        ]
        self.assertEqual(search_res["groups"]["notices"]["count"], 1)
        self.assertEqual(search_res["groups"]["schedules"]["count"], 1)

        # Global search must never leak draft/pending/hidden records
        secret_search = self._call_tool("search_algowiki", {"query": "绝密"})["result"][
            "structuredContent"
        ]
        self.assertEqual(secret_search["total_returned"], 0)

        # Historical schedule excluded by default, included when unfinished_schedules_only=False
        past_default = self._call_tool(
            "search_algowiki", {"query": "已结束单日省赛", "scopes": ["schedules"]}
        )["result"]["structuredContent"]
        self.assertEqual(past_default["groups"]["schedules"]["count"], 0)

        past_included = self._call_tool(
            "search_algowiki",
            {
                "query": "已结束单日省赛",
                "scopes": ["schedules"],
                "unfinished_schedules_only": False,
            },
        )["result"]["structuredContent"]
        self.assertEqual(past_included["groups"]["schedules"]["count"], 1)
        self.assertEqual(
            past_included["groups"]["schedules"]["items"][0]["schedule_state"],
            "finished",
        )

    def test_mcp_document_subpage_seeded_and_publicly_accessible(self):
        section = DocumentPageSection.objects.select_related("page").get(key="mcp-api")
        self.assertEqual(section.title, "MCP接口")
        self.assertTrue(section.is_visible)
        self.assertIsNotNone(section.page)
        self.assertEqual(section.page.slug, "mcp-api")
        self.assertEqual(section.page.access_level, ExtensionPage.AccessLevel.PUBLIC)
        self.assertTrue(section.page.is_enabled)
        self.assertIn("list_upcoming_competition_schedules", section.page.content_md)
        self.assertIn("get_random_tricks", section.page.content_md)

        nav_resp = self.client.get("/api/document-page-sections/")
        self.assertEqual(nav_resp.status_code, 200)
        nav_items = nav_resp.json()
        if isinstance(nav_items, dict):
            nav_items = nav_items.get("results", [])
        mcp_nav = next((item for item in nav_items if item.get("key") == "mcp-api"), None)
        self.assertIsNotNone(mcp_nav)
        self.assertEqual(mcp_nav["title"], "MCP接口")

        page_resp = self.client.get("/api/pages/mcp-api/")
        self.assertEqual(page_resp.status_code, 200)
        self.assertEqual(page_resp.json()["title"], "MCP接口")
        self.assertIn("/api/mcp", page_resp.json()["content_md"])

    def test_mcp_rate_limit_throttle(self):
        cache.clear()
        with patch.dict(McpRateThrottle.THROTTLE_RATES, {"mcp": "2/min"}):
            for idx in (1, 2):
                ok = self._post_mcp({"jsonrpc": "2.0", "id": idx, "method": "ping"})
                self.assertEqual(ok.status_code, 200)
            blocked = self._post_mcp({"jsonrpc": "2.0", "id": 3, "method": "ping"})
            self.assertEqual(blocked.status_code, 429)
            self.assertIn("Retry-After", blocked)
        cache.clear()
