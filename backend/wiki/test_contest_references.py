from datetime import date
from urllib.parse import parse_qs, urlsplit

from django.core.cache import cache
from rest_framework.test import APITestCase

from .assistant import build_training_digest
from .contest_references import DATE_REFERENCES, REFERENCES, contest_catalog, reference_for
from .mcp.tools import McpContext, tool_list_practice_links, tool_search_algowiki
from .models import CompetitionPracticeLink as Contest
from .practice_display import present_practice, with_practice_links


class ArchiveReferenceTests(APITestCase):
    path = "/api/competition-practice-links/"

    @classmethod
    def setUpTestData(cls):
        for key, entry in REFERENCES.items():
            Contest.objects.create(
                source_key=key, series=entry.series, stage=entry.stage, short_name=entry.station,
                official_name=entry.station, year=int(entry.date[:4]), event_date=date.fromisoformat(entry.date),
                event_date_text=entry.date, organizer=entry.organizer, source_section=entry.season,
                practice_links_note=entry.original_note,
            )
        cls.board = Contest.objects.create(
            source_key="hebei-sample", year=2023, series="ccpc", stage="provincial",
            short_name="河北", official_name="河北省大学生程序设计竞赛",
            official_url="https://board.xcpcio.com/provincial-contest/2023/hebei",
            practice_links_note="待补充",
        )

    def setUp(self):
        cache.clear()

    def test_verified_materials_are_separate_from_links_and_keep_the_original_source(self):
        self.assertFalse(with_practice_links(Contest.objects.all()).exists())
        listing = self.client.get(self.path, {"reference": "standings", "page_size": 1}).data
        self.assertEqual(listing["count"], 2)
        self.assertEqual(len(listing["results"]), 1)
        row = listing["results"][0]
        self.assertEqual(row["id"], self.board.pk)
        self.assertEqual(row["practice_display"]["reference"]["label"], "XCPCIO 榜单")
        self.assertEqual(row["practice_links"], [])
        self.assertEqual(row["practice_display"]["links"], [])
        self.assertEqual(row["practice_links_note"], "待补充")
        self.assertEqual(row["practice_display"]["note"], "")
        self.assertEqual(Contest.objects.get(pk=self.board.pk).official_url, self.board.official_url)

    def test_station_and_source_agree_in_rest_site_search_and_mcp(self):
        for phrase, kind, title in (
            ("2018 香港站榜单", "standings", "ICPC 官方成绩"),
            ("2018秦皇岛赛事报道", "report", "东北大学赛事报道"),
            ("2017 香港待核对", "review", "主办方说明"),
            ("2023 河北的成绩榜", "standings", "XCPCIO 榜单"),
        ):
            with self.subTest(phrase=phrase):
                listing = self.client.get(self.path, {"search": phrase}).data
                self.assertEqual(listing["count"], 1)
                row = listing["results"][0]
                reference = row["practice_display"]["reference"]
                self.assertEqual((reference["kind"], reference["label"]), (kind, title))
                self.assertTrue(reference["url"].startswith("https://"))
                search = self.client.get("/api/search/", {"scope": "competitions", "q": phrase}).data
                items = search["groups"][0]["results"]
                self.assertEqual([x["id"] for x in items], [row["id"]])
                listed = tool_list_practice_links({"reference": kind, "search": phrase}, McpContext())
                found = tool_search_algowiki({"scopes": ["practice_links"], "query": phrase}, McpContext())
                for rows in [listed["items"], found["groups"]["practice_links"]["items"]]:
                    self.assertEqual(len(rows), 1)
                    self.assertEqual(rows[0]["reference"], reference)
                    self.assertFalse(rows[0]["practice_links"])
                guide = build_training_digest(phrase)
                params = parse_qs(urlsplit(guide["sources"][0]["url"]).query)
                self.assertEqual(params["practice"], [str(row["id"])])
                self.assertIn("待核对" if kind == "review" else title, guide["answer"])

    def test_moderated_changes_retire_the_editorial_annotation(self):
        for entry in Contest.objects.exclude(pk=self.board.pk):
            for field, value in (
                ("short_name", "新名称"), ("event_date_text", "待定"), ("organizer", "新主办方"),
                ("source_section", "不同来源"), ("official_url", "https://example.org/"),
                ("practice_links_note", "已有新信息"), ("practice_links", [{"url": "https://example.org/"}]),
            ):
                with self.subTest(entry=entry.pk, field=field):
                    qs = Contest.objects.filter(pk=entry.pk)
                    qs.update(**{field: value})
                    self.assertNotIn("reference", present_practice(qs.get()))
                    self.assertFalse(contest_catalog(qs, reference=REFERENCES[entry.source_key].kind).exists())
                    qs.update(**{field: getattr(entry, field)})

    def test_other_urls_are_not_called_standings_and_school_rankings_do_not_match(self):
        for url in ("https://board.xcpcio.com.example.org/icpc/1/a", "https://board.xcpcio.com/"):
            self.board.official_url = url
            self.assertIsNone(reference_for(self.board))
        self.assertIsNone(build_training_digest("贡献榜单在哪？"))
        self.assertFalse(contest_catalog(Contest.objects.all(), "2018 秦皇岛报道", "standings").exists())

    def test_disputed_preliminary_does_not_send_a_reader_to_a_regional_scoreboard(self):
        Contest.objects.create(
            source_key="different-event", year=2017, series="icpc", stage="regional",
            short_name="香港", official_name="香港区域赛", official_url="https://board.xcpcio.com/icpc/42nd/hongkong",
        )
        disputed = Contest.objects.get(short_name="香港预选赛")
        answer = build_training_digest("在哪里看 2017 香港预选赛榜单？")
        self.assertIn("待核对", answer["answer"])
        self.assertEqual(parse_qs(urlsplit(answer["sources"][0]["url"]).query)["practice"], [str(disputed.pk)])
        self.assertFalse(contest_catalog(Contest.objects.all(), "2017 香港预选赛榜单").exists())

    def test_host_reports_explain_date_differences_without_changing_user_data(self):
        for key, entry in DATE_REFERENCES.items():
            row = Contest.objects.create(
                source_key=key, series=entry.series, stage=entry.stage, short_name=entry.station,
                official_name=entry.original_title, year=int(entry.date[:4]), event_date=date.fromisoformat(entry.date),
                event_date_text=entry.date, organizer=entry.organizer, source_section=entry.season,
                practice_links_note=entry.original_note, official_url=entry.scoreboard,
                practice_links=[{"label": "记录", "url": "https://example.org/original"}],
            )
            source = reference_for(row)
            self.assertEqual(source["kind"], "standings")
            self.assertEqual(source["report"]["url"], entry.url)
            self.assertEqual(source["url"], entry.scoreboard)
            self.assertEqual(present_practice(row)["links"], row.practice_links)
            filtered = contest_catalog(Contest.objects.filter(pk=row.pk), reference="report")
            self.assertTrue(filtered.exists())
            guide = build_training_digest(f"{row.year} {entry.station} 赛事报道")
            self.assertIn(entry.label, guide["answer"])
            self.assertIn(entry.explanation, guide["answer"])
            row.event_date_text = "日期已调整"
            row.save(update_fields=["event_date_text"])
            self.assertNotIn("report", reference_for(row))
            self.assertFalse(contest_catalog(Contest.objects.filter(pk=row.pk), reference="report").exists())
            self.assertEqual(reference_for(row)["url"], entry.scoreboard)
