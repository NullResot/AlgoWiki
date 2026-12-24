from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from . import replay


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}})
class ReplayTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def test_direct_link_serves_replay_without_caching_html(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "replay").mkdir()
            (root / "index.html").write_text("wiki")
            (root / "replay" / "index.html").write_text("annual")
            with self.settings(SERVE_FRONTEND=True, FRONTEND_DIST_DIR=root):
                for path in ["/replay", "/replay/?demo=1", "/replay/index.html"]:
                    response = self.client.get(path)
                    self.assertEqual(b"".join(response.streaming_content), b"annual")
                    self.assertIn("no-cache", response["Cache-Control"])
                response = self.client.get("/wiki/1")
                self.assertEqual(b"".join(response.streaming_content), b"wiki")

    def test_invalid_input_never_queues_a_lookup(self):
        with patch.object(replay.POOL, "submit") as submit:
            for params in [
                {"platform": "cf", "id": "test", "year": "2024"},
                {"platform": "at", "id": "../test"},
                {"platform": "x", "id": "test"},
            ]:
                self.assertEqual(self.client.get("/api/replay/", params).status_code, 400)
            submit.assert_not_called()

    def test_repeated_requests_share_work_and_results(self):
        params = {"platform": "cf", "id": "sample"}
        with patch.object(replay.POOL, "submit") as submit:
            for _ in range(2):
                response = self.client.get("/api/replay/", params)
                self.assertEqual(response.status_code, 202)
                self.assertIn("no-store", response["Cache-Control"])
            submit.assert_called_once()
            fn, *args = submit.call_args.args
            with patch.object(replay, "build_report", return_value={"warnings": [], "handle": "sample"}):
                fn(*args)
            self.assertEqual(self.client.get("/api/replay/", params).json()["handle"], "sample")
            submit.assert_called_once()

    def test_cf_time_metadata_and_year_window(self):
        start, end = replay._period(2026)
        record = {
            "id": 11, "contestId": 10, "creationTimeSeconds": start + 70, "relativeTimeSeconds": 70,
            "problem": {"index": "A", "name": "Practice A", "rating": 1200, "tags": ["math"]},
            "author": {"participantType": "CONTESTANT"}, "verdict": "OK",
        }
        change = {
            "contestId": 10, "contestName": "First", "rank": 1, "oldRating": 900,
            "newRating": 1000, "ratingUpdateTimeSeconds": start + 8000,
        }
        with patch.object(replay, "CodeforcesClient") as client:
            client.return_value._request.side_effect = [
                [dict(record, id=12, creationTimeSeconds=end), record], [change],
            ]
            client.return_value.contests.return_value = [{"id": 10, "name": "First", "durationSeconds": 7200}]
            data = replay.build_report("cf", "sample", 2026)
        self.assertEqual(len(data["submissions"]), 1)
        row = data["submissions"][0]
        self.assertEqual(row["verdict"], "AC")
        self.assertEqual(row["contestEnd"] - row["contestStart"], 7200)
        self.assertEqual(data["rounds"][0]["after"], 1000)

    def test_atcoder_time_metadata_and_exclusive_end(self):
        start, _ = replay._period(2026)
        record = {"id": 1, "contest_id": "abc", "problem_id": "abc_a", "result": "AC", "epoch_second": start}
        change = {
            "ContestScreenName": "abc.contest.atcoder.jp", "ContestName": "ABC", "IsRated": True,
            "StartTime": "2026-01-01T01:00:00+09:00", "EndTime": "2026-01-01T03:00:00+09:00",
            "OldRating": 900, "NewRating": 1000, "Place": 15,
        }
        with patch.object(replay, "_at_request", side_effect=[
            [record, dict(record, id=2, epoch_second=start + 7200)], [change],
            [{"id": "abc_a", "title": "A"}], {"abc_a": {"difficulty": 0}},
        ]):
            data = replay.build_report("at", "sample", 2026)
        first, last = data["submissions"]
        self.assertTrue(first["inContest"])
        self.assertEqual(first["difficulty"], 147)
        self.assertFalse(last["inContest"])
        self.assertEqual(data["rounds"][0]["rank"], 15)

    def test_no_results_checks_if_user_exists(self):
        with patch.object(replay, "_at_request", side_effect=[[], [], replay.MissingUser]):
            with self.assertRaises(replay.MissingUser):
                replay.build_report("at", "sample", 2026)
