import gzip
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import SimpleTestCase


class FrontendAssetTests(SimpleTestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.assets = self.root / "assets"
        self.assets.mkdir()
        self.enterContext(self.settings(SERVE_FRONTEND=True, FRONTEND_DIST_DIR=self.root))
        self.raw = b"const e = 10;"
        self.gzip = gzip.compress(self.raw)
        self.br = b"brotli-sidecar"
        (self.assets / "site.js").write_bytes(self.raw)
        (self.assets / "site.js.gz").write_bytes(self.gzip)
        (self.assets / "site.js.br").write_bytes(self.br)
        (self.root / "index.html").write_bytes(b"index")

    def test_encoded_assets_are_selected_by_client_preference(self):
        for header, expected, body in (
            ("gzip, deflate, br", "br", self.br),
            ("gzip;q=0.9, br;q=0.5", "gzip", self.gzip),
            ("br;q=0, GZIP", "gzip", self.gzip),
            ("gzip;q=0, br;q=0", None, self.raw),
            ("identity;q=1, gzip;q=0.2", None, self.raw),
            ("gzip;q=invalid", None, self.raw),
            ("", None, self.raw),
            ("br;q=0, *", "gzip", self.gzip),
        ):
            with self.subTest(header=header):
                response = self.client.get("/assets/site.js", HTTP_ACCEPT_ENCODING=header)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get("Content-Encoding"), expected)
                self.assertIn("javascript", response["Content-Type"])
                self.assertIn("Accept-Encoding", response["Vary"])
                self.assertIn("immutable", response["Cache-Control"])
                self.assertEqual(b"".join(response.streaming_content), body)

    def test_missing_variants_and_unversioned_html(self):
        (self.assets / "style.css").write_bytes(self.raw)
        (self.assets / "style.css.gz").write_bytes(self.gzip)
        response = self.client.get("/assets/style.css", HTTP_ACCEPT_ENCODING="br, gzip")
        self.assertEqual(response["Content-Encoding"], "gzip")
        self.assertEqual(response["Content-Type"], "text/css")
        self.assertEqual(gzip.decompress(b"".join(response.streaming_content)), self.raw)
        response = self.client.get("/assets/style.css", HTTP_ACCEPT_ENCODING="br")
        self.assertIsNone(response.get("Content-Encoding"))
        self.assertEqual(b"".join(response.streaming_content), self.raw)
        response = self.client.get("/wiki", HTTP_ACCEPT_ENCODING="br, gzip")
        self.assertIsNone(response.get("Content-Encoding"))
        self.assertIn("no-cache", response["Cache-Control"])
        self.assertEqual(b"".join(response.streaming_content), b"index")

    def test_only_original_build_files_have_public_names(self):
        (self.assets / "orphan.js.gz").write_bytes(self.gzip)
        for name in ("site.js.gz", "site.js.br", "orphan.js", "orphan.js.gz", "missing.js"):
            with self.subTest(name=name):
                response = self.client.get(f"/assets/{name}", HTTP_ACCEPT_ENCODING="br, gzip")
                self.assertEqual(response.status_code, 404)

    def test_fonts_stay_unencoded_and_rebuilds_refresh_the_index(self):
        (self.assets / "body.woff2").write_bytes(b"font")
        (self.assets / "body.woff2.br").write_bytes(b"unused")
        response = self.client.get("/assets/body.woff2", HTTP_ACCEPT_ENCODING="br")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.get("Content-Encoding"))
        self.assertEqual(b"".join(response.streaming_content), b"font")
        timestamp = self.assets.stat().st_mtime_ns + 2_000_000_000
        (self.assets / "next.js").write_bytes(self.raw)
        os.utime(self.assets, ns=(timestamp, timestamp))
        response = self.client.get("/assets/next.js", HTTP_ACCEPT_ENCODING="br, gzip")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), self.raw)

    def test_build_index_ignores_linked_files_and_variants(self):
        (self.assets / "theme.css").write_bytes(b"body {}")
        try:
            (self.assets / "linked.js").symlink_to(self.assets / "site.js")
            (self.assets / "theme.css.br").symlink_to(self.assets / "site.js.br")
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                self.skipTest("Windows symlink privilege unavailable")
            raise
        self.assertEqual(self.client.get("/assets/linked.js").status_code, 404)
        response = self.client.get("/assets/theme.css", HTTP_ACCEPT_ENCODING="br")
        self.assertIsNone(response.get("Content-Encoding"))
        self.assertEqual(b"".join(response.streaming_content), b"body {}")
