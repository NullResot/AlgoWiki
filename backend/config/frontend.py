import mimetypes
import os
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse, HttpResponseForbidden
from django.views import View
from django.utils.cache import patch_vary_headers

from wiki.public_pages import page_head, robots, sitemap


class SafeFileView(View):
    cache_forever = False

    def serve_file(self, root_dir: Path, relative_path: str):
        candidate = self._safe_join(root_dir, relative_path)
        if not candidate.is_file():
            raise Http404("File not found.")
        return self._build_response(candidate, cache_forever=self.cache_forever)

    def _safe_join(self, base_dir: Path, relative_path: str) -> Path:
        try:
            candidate = (base_dir / relative_path).resolve()
            candidate.relative_to(base_dir)
        except ValueError:
            raise Http404("Invalid file path.") from None
        return candidate

    def _build_response(self, file_path: Path, *, cache_forever: bool):
        content_type, encoding = mimetypes.guess_type(str(file_path))
        response = FileResponse(file_path.open("rb"), content_type=content_type or "application/octet-stream")
        if encoding:
            response["Content-Encoding"] = encoding
        response["Cache-Control"] = (
            "public, max-age=31536000, immutable" if cache_forever else "no-cache, no-store, must-revalidate"
        )
        return response


@lru_cache(maxsize=4)
def _asset_index(directory: Path, directory_mtime_ns: int):
    """Index flat Vite output by public URL. The timestamp invalidates local rebuilds."""
    with os.scandir(directory) as entries:
        files = {
            entry.name: Path(entry.path)
            for entry in entries
            if entry.is_file(follow_symlinks=False)
        }
    assets = {}
    for name, source in files.items():
        if source.suffix in (".gz", ".br"):
            continue
        variants = {}
        if source.suffix in (".js", ".css"):
            for encoding, suffix in (("br", ".br"), ("gzip", ".gz")):
                compressed = files.get(name + suffix)
                if compressed is not None:
                    variants[encoding] = compressed
        assets["assets/" + name] = (source, variants)
    return assets


@lru_cache(maxsize=4)
def _index_template(path, modified, size):
    # Cache only the public build, never a page's title, visibility or preview.
    return path.read_bytes().partition(b"<title>AlgoWiki</title>")


class FrontendDistView(SafeFileView):
    index_name = "index.html"

    @staticmethod
    def _accepted_encodings(header):
        weights = {}
        for part in header.lower().split(","):
            name, _, params = part.strip().partition(";")
            name = name.strip()
            if name not in ("br", "gzip", "identity", "*"):
                continue
            if not params:
                weights[name] = 1.0
            else:
                match = re.fullmatch(r"q\s*=\s*(0(?:\.\d{0,3})?|1(?:\.0{0,3})?)", params.strip())
                weights[name] = float(match.group(1)) if match else 0
        candidates = [
            (weights.get(name, weights.get("*", 0)), name)
            for name in ("br", "gzip")
        ]
        return [
            name for weight, name in sorted(candidates, key=lambda pair: -pair[0])
            if weight > 0 and weight >= weights.get("identity", 0)
        ]

    def _serve_asset(self, request, dist_root, public_name):
        # Both keys are selectors only. All opened paths come from the build directory.
        directory = dist_root / "assets"
        if directory.resolve() != directory:
            raise Http404("Invalid asset directory.")
        try:
            index = _asset_index(directory, directory.stat().st_mtime_ns)
            source, variants = index[public_name]
            for encoding in self._accepted_encodings(request.headers.get("Accept-Encoding", "")):
                compressed = variants.get(encoding)
                if compressed is None:
                    continue
                response = FileResponse(
                    compressed.open("rb"),
                    filename=source.name,
                    content_type="text/javascript" if source.suffix == ".js" else "text/css",
                )
                response["Content-Encoding"] = encoding
                response["Cache-Control"] = "public, max-age=31536000, immutable"
                break
            else:
                response = self._build_response(source, cache_forever=True)
        except (KeyError, FileNotFoundError, NotADirectoryError):
            raise Http404("Frontend asset not found.") from None
        if source.suffix in (".js", ".css"):
            patch_vary_headers(response, ("Accept-Encoding",))
        return response

    def get(self, request, path=""):
        if not getattr(settings, "SERVE_FRONTEND", False):
            raise Http404("Frontend hosting is disabled.")

        dist_root = Path(getattr(settings, "FRONTEND_DIST_DIR", "")).resolve()
        if not dist_root.exists():
            raise Http404("Frontend dist directory does not exist.")

        relative_path = str(path or "").lstrip("/")
        if relative_path == "robots.txt":
            return robots(request)
        if relative_path == "sitemap.xml":
            return sitemap(request)
        if relative_path in {"replay", "replay/", "replay/index.html"}:
            return self.serve_file(dist_root, "replay/index.html")
        if relative_path.startswith("assets/"):
            return self._serve_asset(request, dist_root, relative_path)
        if relative_path and relative_path != self.index_name:
            candidate = self._safe_join(dist_root, relative_path)
            if candidate.is_relative_to(dist_root / "assets"):
                raise Http404("Invalid asset name.")
            if candidate.is_file():
                return self._build_response(candidate, cache_forever=relative_path != self.index_name)
            if Path(relative_path).suffix:
                raise Http404("Frontend asset not found.")

        index_file = dist_root / self.index_name
        if not index_file.is_file():
            raise Http404("Frontend index.html was not found.")
        stat = index_file.stat()
        before, marker, after = _index_template(index_file, stat.st_mtime_ns, stat.st_size)
        if not marker:
            return self._build_response(index_file, cache_forever=False)
        response = HttpResponse(
            before + page_head(request).encode("utf-8") + after, content_type="text/html; charset=utf-8",
        )
        response["Cache-Control"] = "no-cache, no-store, must-revalidate"
        return response


class MediaFileView(SafeFileView):
    cache_forever = False

    def _host_from_value(self, value: str) -> str:
        text = str(value or "").strip()
        if not text:
            return ""
        parsed = urlparse(text if "://" in text else f"//{text}")
        return (parsed.hostname or "").lower()

    def _is_hotlink_protected(self, relative_path: str) -> bool:
        if not bool(getattr(settings, "MEDIA_HOTLINK_PROTECTION", False)):
            return False
        protected_prefixes = getattr(settings, "MEDIA_HOTLINK_PROTECTED_PREFIXES", ())
        if isinstance(protected_prefixes, str):
            protected_prefixes = [protected_prefixes]
        relative = str(relative_path or "").replace("\\", "/").lstrip("/")
        for prefix in protected_prefixes:
            clean_prefix = str(prefix or "").replace("\\", "/").strip().strip("/")
            if not clean_prefix:
                continue
            if relative == clean_prefix or relative.startswith(f"{clean_prefix}/"):
                return True
        return False

    def _is_external_referer(self, request) -> bool:
        referer = str(request.META.get("HTTP_REFERER") or "").strip()
        if not referer:
            return False
        referer_host = self._host_from_value(referer)
        if not referer_host:
            return False

        allowed_hosts = {
            self._host_from_value(request.get_host()),
            *[
                self._host_from_value(item)
                for item in getattr(settings, "MEDIA_HOTLINK_ALLOWED_HOSTS", [])
            ],
            *[
                self._host_from_value(item)
                for item in getattr(settings, "ALLOWED_HOSTS", [])
                if item and item != "*"
            ],
        }
        allowed_hosts.discard("")
        return referer_host not in allowed_hosts

    def get(self, request, path=""):
        media_root = Path(settings.MEDIA_ROOT).resolve()
        if not media_root.exists():
            raise Http404("Media directory does not exist.")
        relative_path = str(path or "").replace("\\", "/").lstrip("/")
        if not relative_path:
            raise Http404("Media file path is required.")
        candidate = self._safe_join(media_root, relative_path)
        normalized_relative = candidate.relative_to(media_root).as_posix()
        if self._is_hotlink_protected(normalized_relative) and self._is_external_referer(request):
            return HttpResponseForbidden("Hotlinking is not allowed.")
        if not candidate.is_file():
            raise Http404("File not found.")
        return self._build_response(candidate, cache_forever=self.cache_forever)
