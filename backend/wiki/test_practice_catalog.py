import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from rest_framework.test import APITestCase

from .assistant import build_training_digest
from .mcp.tools import McpContext, tool_list_practice_links, tool_search_algowiki
from .models import CompetitionPracticeLink as Contest, User
from .practice_display import present_practice, with_practice_links
from .practice_search import public_station_names
from .practice_sources import JUDGE_ENTRIES


ENDPOINT = "/api/competition-practice-links/"


class StationSearchTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        for key, year, short, title, series, stage in [
            ("sy24", 2024, "沈阳", "沈阳", "icpc", "regional"),
            ("sy25", 2025, "2025ICPCAsiaShenyangRegionalContes", "The 2025 ICPC Asia Shenyang Regional Contest", "icpc", "regional"),
            ("cd", 2025, "2025ICPCAsiaChengduRegionalContest", "The 2025 ICPC Asia Chengdu Regional Contest", "icpc", "regional"),
            ("qhd", 2026, "2026NationalInvitationalofCCPC(Qin", "2026 National Invitational of CCPC (Qinhuangdao) and the 10th Hebei Collegiate Programming Contest", "ccpc", "invitational"),
            ("xian", 2026, "Shaanxi", "The Shaanxi Provincial Collegiate Programming Contest", "icpc", "provincial"),
            ("sx", 2026, "Shanxi", "The Shanxi Provincial Collegiate Programming Contest", "icpc", "provincial"),
            ("ex", 2024, "西安站", "西北大学邀请赛", "icpc", "invitational"),
        ]:
            Contest.objects.create(
                source_key=key, year=year, series=series, stage=stage, short_name=short,
                official_name=title, source_section="2024-2025 赛季" if year == 2024 else "",
            )

    def test_compact_queries_station_names_and_exact_years(self):
        for term, key in [
            ("2025 沈阳", "sy25"), ("沈阳站2024", "sy24"), ("２０２５年ＩＣＰＣ成都站", "cd"),
            ("icpc2025成都", "cd"), ("成都区域赛", "cd"), ("2026 秦皇岛", "qhd"),
            ("CCPC 秦皇岛邀请赛", "qhd"), ("2026 河北", "qhd"), ("2026 陕西", "xian"),
            ("2026 河北省赛", "qhd"), ("2025沈阳站补题", "sy25"), ("补题 2025 沈阳站", "sy25"),
            ("2026 河北 省赛", "qhd"), ("2025 年 ICPC 沈阳", "sy25"),
            ("2026 山西", "sx"), ("2024 Shenyang", "sy24"), ("西北大学", "ex"),
            ("2024 Xi'an", "ex"), ("2025 CCPC 沈阳", None), ("2024 秦皇岛", None),
            ("错误地区站", None), ("2025 西安", None), ("！！", None),
        ]:
            with self.subTest(term=term):
                data = self.client.get(ENDPOINT, {"search": term}).data
                self.assertEqual([x["source_key"] for x in data["results"]], [key] if key else [])

    def test_global_search_and_both_mcp_tools_agree(self):
        term = "2025年沈阳站"
        expected = Contest.objects.get(source_key="sy25").id
        groups = self.client.get("/api/search/", {"q": term}).data["groups"]
        rows = [item for group in groups for item in group["results"] if item["type"] == "practice_link"]
        self.assertEqual([row["id"] for row in rows], [expected])
        self.assertIn("沈阳", rows[0]["title"])
        found = tool_search_algowiki({"query": term, "scopes": ["practice_links"]}, McpContext())
        listed = tool_list_practice_links({"search": term}, McpContext())
        for items in [found["groups"]["practice_links"]["items"], listed["items"]]:
            self.assertEqual([item["id"] for item in items], [expected])

    def test_assistant_uses_the_public_station_and_never_copies_the_question(self):
        for request, key in [
            ("我们队 secret-note 想补题，2025 沈阳站的链接呢", "sy25"),
            ("2026 年 CCPC 秦皇岛邀请赛去哪补？", "qhd"),
            ("河北省赛的题库在哪儿？", "qhd"),
            ("Chengdu 2025 ICPC 怎么补题？", "cd"),
            ("2025 ICPC Chengdu 怎么补题？", "cd"),
            ("２０２６ Shaanxi 怎么补题？", "xian"),
        ]:
            with self.subTest(request=request):
                digest = build_training_digest(request)
                query = parse_qs(urlsplit(digest["sources"][0]["url"]).query)
                self.assertEqual(query.get("practice"), [str(Contest.objects.get(source_key=key).pk)])
                self.assertNotIn("secret", str(query))

    def test_only_known_location_words_are_shortened(self):
        data = self.client.get(ENDPOINT, {"search": "西北大学", "stage": "invitational"}).data
        self.assertEqual(data["results"][0]["short_name"], "西安站")
        self.assertEqual(self.client.get(ENDPOINT, {"search": "西安", "year": "2025"}).data["count"], 0)
        self.assertEqual(self.client.get(ENDPOINT, {"search": "沈阳区域赛", "year": 2024}).data["count"], 1)
        self.assertEqual(self.client.get(ENDPOINT, {"search": "沈阳邀请赛"}).data["count"], 0)
        data = self.client.get(ENDPOINT, {"search": "河北省赛", "stage": "provincial"}).data
        self.assertEqual(data["count"], 0)
        self.assertEqual(self.client.get(ENDPOINT, {"search": "2024-2025 赛季"}).data["count"], 2)
        self.assertEqual(public_station_names("Xıan"), set())

    def test_season_plus_station_across_list_assistant_and_global_search(self):
        expected = Contest.objects.get(source_key="sy24")
        term = "2024-2025 赛季 沈阳"
        records = self.client.get(ENDPOINT, {"search": term}).data["results"]
        self.assertEqual([row["id"] for row in records], [expected.pk])
        groups = self.client.get("/api/search/", {"q": term}).data["groups"]
        hits = [item["id"] for group in groups for item in group["results"] if item["type"] == "practice_link"]
        self.assertEqual(hits, [expected.pk])
        digest = build_training_digest(term + "去哪补题？")
        self.assertEqual(parse_qs(urlsplit(digest["sources"][0]["url"]).query)["practice"], [str(expected.pk)])

    def test_progress_retains_original_and_display_names(self):
        current = Contest.objects.get(source_key="sy25")
        self.client.force_authenticate(User.objects.create_user(username="catalog_student"))
        path = "/api/training/progress/"
        response = self.client.post(f"{path}{current.pk}/", {"status": "planned", "source_key": current.source_key})
        self.assertEqual(response.status_code, 200)
        for record in (response.data, self.client.get(path).data[0]):
            self.assertEqual(record["short_name"], current.short_name)
            self.assertEqual(record["display_name"], "沈阳区域赛")


class PublishedSupplementTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        path = Path(__file__).resolve().parents[1] / "data" / "competition_practice_links_snapshot.json"
        cls.source = json.loads(path.read_text(encoding="utf-8"))
        cls.snapshot = [row for row in cls.source if row["source_key"] in {
            "icpc-f4d39ad1c652abe9", "icpc-43e7e2c516c00050", "ccpc-e718a1042ceabe52",
            "provincial_invitational-fe96b1afab8ee112", "provincial_invitational-498bd9d977cf259c",
        }]
        for item in cls.snapshot:
            Contest.objects.create(**item)

    def test_supplements_are_visible_across_surfaces_without_overwriting_submissions(self):
        response = self.client.get(ENDPOINT, {"search": "2024杭州站", "has_links": "1"}).data
        self.assertEqual(response["count"], 1)
        row = response["results"][0]
        self.assertEqual(row["practice_links"], [])
        self.assertEqual(row["practice_links_text"], "待补充")
        expected_links = [{"label": "QOJ", "url": "https://qoj.ac/contest/1893"}]
        self.assertEqual(row["practice_display"]["links"], expected_links)
        self.assertEqual(row["practice_display"]["source_url"], "https://qoj.ac/category/458")
        self.assertEqual(Contest.objects.get(pk=row["id"]).practice_links, [])
        answer = build_training_digest("2024 杭州站怎么补题？")
        self.assertNotIn("没有题库链接", answer["answer"])
        result = tool_list_practice_links({"has_links_only": True, "search": "Hangzhou"}, McpContext())
        self.assertEqual(result["items"][0]["practice_links"], expected_links)

    def test_filter_works_before_pagination_and_ignores_unconfirmed_contests(self):
        data = self.client.get(ENDPOINT, {"has_links": "1", "page_size": 1}).data
        self.assertEqual(data["count"], 4)
        self.assertEqual(len(data["results"]), 1)
        self.assertEqual(self.client.get(ENDPOINT, {"search": "河北", "has_links": "1"}).data["count"], 0)
        self.assertEqual(tool_list_practice_links({"has_links_only": True}, McpContext())["total"], 4)

    def test_existing_links_and_restrictions_always_win(self):
        current = Contest.objects.get(short_name="杭州")
        supplied = [{"label": "题库", "url": "https://example.org/contest/38"}]
        for field, value in [
            ("practice_links_note", "目前不能访问"), ("short_name", "重庆"), ("year", 2025),
            ("event_date", "2024-10-11"), ("stage", "network"), ("series", "ccpc"),
            ("official_name", "另一场比赛"), ("practice_links", supplied),
            ("event_date_text", "2024-11-17"), ("organizer", "题库已关闭"),
            ("official_url", "https://example.org/announcements/"),
        ]:
            with self.subTest(field=field):
                original = getattr(current, field)
                Contest.objects.filter(pk=current.pk).update(**{field: value})
                entry = self.client.get(ENDPOINT, {"practice": current.pk}).data["results"][0]
                self.assertIsNone(entry["practice_display"])
                count = self.client.get(ENDPOINT, {"practice": current.pk, "has_links": "1"}).data["count"]
                self.assertEqual(count, int(field == "practice_links"))
                Contest.objects.filter(pk=current.pk).update(**{field: original})

    def test_full_imported_catalog_and_filter_stay_consistent_in_two_queries(self):
        Contest.objects.bulk_create([
            Contest(**item) for item in self.source if item not in self.snapshot
        ])
        expected = set()
        supplements = set()
        for contest in Contest.objects.all():
            display = present_practice(contest)
            if display["links"]:
                expected.add(contest.pk)
            if "source_url" in display:
                self.assertRegex(display["source_url"], r"^https://(?:qoj\.ac/category|codeforces\.com/gym)/[0-9]+$")
                self.assertEqual(len(display["links"]), 1)
                supplements.add(contest.source_key)
        self.assertEqual(supplements, set(JUDGE_ENTRIES))
        with self.assertNumQueries(2):
            self.assertEqual(set(with_practice_links(Contest.objects.all()).values_list("pk", flat=True)), expected)
        for term in ("2024 台湾台中站", "2024 新疆站", "2023-2024 赛季 南京"):
            with self.subTest(term=term):
                self.assertGreater(self.client.get(ENDPOINT, {"search": term}).data["count"], 0)

    def test_chongqing_notes_and_original_source_are_preserved(self):
        current = Contest.objects.get(short_name="重庆")
        current.official_name = "第十届中国大学生程序设计竞赛 重庆站（CCPC 2024 Chongqing Site）"
        current.official_url = "https://qoj.ac/contest/1840"
        current.practice_links_note = "清华大学 出题"
        current.save()
        result = self.client.get(ENDPOINT, {"search": "2024 重庆站", "has_links": "1"}).data["results"][0]
        self.assertEqual(result["practice_display"]["links"][0]["url"], "https://qoj.ac/contest/1840")
        self.assertEqual(result["practice_display"]["note"], current.practice_links_note)
        self.assertEqual(result["practice_links_text"], current.practice_links_note)
        self.assertEqual(result["practice_links"], [])
