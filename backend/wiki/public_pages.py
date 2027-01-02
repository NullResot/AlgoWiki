"""Metadata for anonymous visitors. Never use a logged-in user's view of a page."""

import logging
import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlencode, urlsplit
from xml.etree import ElementTree

from django.conf import settings
from django.db import DatabaseError
from django.db.models.functions import Substr
from django.http import Http404, HttpResponse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.text import Truncator

from .contest_references import reference_for
from .glossary import lookup_definition
from .models import Article, CompetitionCalendarEvent, CompetitionPracticeLink, CompetitionZoneSection, TrickEntry
from .practice_search import practice_title
from .visibility import filter_visible_competition_calendar_events, public_competition_notices, public_competition_schedules


logger = logging.getLogger(__name__)
IMAGE = "/algowiki-preview-v1.jpg"


@dataclass(frozen=True, slots=True)
class PublicPage:
    path: str
    title: str
    description: str
    kind: str = "website"
    share_path: str = ""


PAGES = {
    "/": ("算法竞赛知识库", "为参加 ICPC 和 CCPC 的大学生整理竞赛术语、赛制、校队经验、近期赛程与历年赛事资料。"),
    "/wiki": ("竞赛 Wiki", "从新生入门、竞赛术语和赛制开始，按章节阅读大学生算法竞赛的知识和经验。"),
    "/school-surveys": ("高校校队调研", "查找高校校队的社区调研与选拔、训练条件等信息。具体安排以学校当年通知为准。"),
    "/announcements": ("站内公告", "查看 AlgoWiki 的公开通知、知识库更新和社区消息。"),
    "/contributions": ("社区贡献榜", "查看竞赛 Wiki、赛事资料、技巧和社区协作的贡献记录。"),
    "/pulse": ("今日话题", "与校队成员一起阅读算法竞赛话题，参与讨论和投票。"),
    "/moments/discussions": ("每日讨论", "查看算法竞赛社区的每日话题与往期公开讨论。"),
}
ZONES = {
    "practice": ("历年赛事", "按年份、赛站和资料来源查阅 ICPC 与 CCPC 的历年赛事、成绩榜单和高校报道。"),
    "calendar": ("线上赛历", "按北京时间查看各平台近期比赛、跨日时段和官网入口，下载日历文件。"),
    "schedule": ("线下赛程", "查阅已公布的线下赛程、举办日期、地点和赛事公告。"),
    "notice": ("赛事公告", "查阅已公开的赛事通知、报名安排和参赛要求。"),
    "tricks": ("竞赛技巧", "查找社区整理的算法思路、竞赛技巧和经验。"),
}


def _site(request):
    configured = getattr(settings, "PUBLIC_SITE_URL", "").rstrip("/")
    parsed = urlsplit(configured or request.build_absolute_uri("/"))
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        raise Http404("Invalid public origin.")
    public = not settings.DEBUG and parsed.hostname not in {"test.algowiki.cn", "localhost", "127.0.0.1", "::1"}
    return f"{parsed.scheme}://{parsed.netloc}", public


def _articles():
    return Article.objects.filter(status=Article.Status.PUBLISHED, category__is_visible=True)


def _number(value):
    return int(value) if re.fullmatch(r"[1-9][0-9]{0,17}", value or "") else None


def _article(pk, term):
    if not pk:
        return None
    row = _articles().filter(pk=pk).annotate(intro=Substr("summary", 1, 360)).values(
        "title", "intro", "category__slug",
    ).first()
    if not row:
        return None
    path = f"/wiki/{pk}"
    if term and len(term) <= 80 and row["category__slug"] == "xcpc-common-terms":
        definition = lookup_definition(term)
        normalized = unicodedata.normalize("NFKC", term.strip()).casefold()
        if definition and definition.article_id == pk and unicodedata.normalize("NFKC", definition.term).casefold() == normalized:
            return PublicPage(
                path, f"{definition.term} · {row['title']}", definition.description, "article",
                path + "?" + urlencode({"term": definition.term}),
            )
    summary = row["intro"].strip() or f"在 AlgoWiki 阅读《{row['title']}》，查看竞赛知识、相关说明与社区贡献。"
    return PublicPage(path, row["title"], summary, "article")


def _zone_keys():
    sections = CompetitionZoneSection.objects.filter(target_type="builtin").values_list(
        "builtin_view", "key", "is_visible",
    )
    mapping = {}
    for view, key, visible in sections:
        if view in ZONES:
            mapping.setdefault(view, key if visible else None)
    return mapping or {view: view for view in ZONES}


def _competition(query):
    sections = _zone_keys()
    ids = [name for name in ("practice", "event", "schedule", "notice", "trick") if name in query]
    if len(ids) > 1:
        return None
    field = ids[0] if ids else None
    expected = {"event": "calendar", "trick": "tricks"}.get(field, field)
    tab = query.get("tab") or expected or "calendar"
    view = next((k for k, v in sections.items() if v == tab), tab)
    key = sections.get(view)
    if not key or (expected and expected != view):
        return None

    def url(**params):
        return "/competitions?" + urlencode({"tab": key, **params})

    if not field:
        return PublicPage(url(), *ZONES[view])
    pk = _number(query[field])
    if not pk:
        return None
    if field == "notice":
        notice = public_competition_notices().filter(pk=pk).only("title", "year", "series", "published_at").first()
        if not notice:
            return None
        label = {"icpc": "ICPC", "ccpc": "CCPC", "lanqiao": "蓝桥杯", "tianti": "天梯赛"}.get(notice.series, "")
        return PublicPage(
            url(notice=pk), notice.title,
            f"{notice.year or ''} {label} 赛事公告 · {timezone.localtime(notice.published_at):%Y-%m-%d} 发布。"
            "请核对公告原文中的比赛安排与主办方通知。", "article",
        )
    if field == "trick":
        title = TrickEntry.objects.filter(pk=pk, status=TrickEntry.Status.APPROVED).values_list("title", flat=True).first()
        if not title:
            return None
        return PublicPage(url(trick=pk), title + " · 竞赛技巧", f"阅读《{title}》，查看社区分享的算法思路与适用条件。", "article")
    if field == "practice":
        entry = CompetitionPracticeLink.objects.filter(pk=pk).first()
        if not entry or ("source" in query and query["source"] != entry.source_key):
            return None
        name = f"{entry.year} {entry.series.upper()} {practice_title(entry)}"
        source = reference_for(entry) or {}
        note = source.get("explanation") or "核对原始记录、资料出处和外部链接。"
        return PublicPage(
            url(practice=pk, source=entry.source_key), name + " · 历年赛事", f"{name}。{note}",
        )
    if field == "event":
        item = filter_visible_competition_calendar_events(
            CompetitionCalendarEvent.objects.filter(pk=pk).only("title", "source_site", "start_time", "end_time"),
        ).first()
        if not item:
            return None
        first, last = timezone.localtime(item.start_time), timezone.localtime(item.end_time)
        return PublicPage(
            url(event=pk), item.title,
            f"{item.get_source_site_display()} · 北京时间 {first:%Y-%m-%d %H:%M} 至 {last:%Y-%m-%d %H:%M}。"
            "请以赛事官网的最新通知为准。",
        )
    if field == "schedule":
        item = public_competition_schedules().filter(pk=pk).values(
            "competition_type", "location", "event_date", "end_date",
        ).first()
        if not item:
            return None
        dates = str(item["event_date"])
        if item["end_date"] and item["end_date"] != item["event_date"]:
            dates += " 至 " + str(item["end_date"])
        return PublicPage(url(schedule=pk), item["competition_type"], f"{dates} · {item['location']}。查看线下赛程与公告。")
    return None


def public_page(request):
    path = request.path.rstrip("/") or "/"
    if path == "/index.html":
        path = "/"
    query = request.GET
    if any(len(query.getlist(k)) > 1 for k in ("article", "term", "tab", "practice", "source", "event", "schedule", "notice", "trick")):
        return None
    if path.startswith("/wiki/") or (path == "/wiki" and "article" in query):
        raw = path[6:] if path.startswith("/wiki/") else query.get("article")
        return _article(_number(raw), query.get("term"))
    if path == "/competitions":
        return _competition(query)
    if path in PAGES:
        return PublicPage(path, *PAGES[path])
    return None


def _plain(value, limit):
    return Truncator(" ".join(value.split())).chars(limit)


def page_head(request):
    origin, public = _site(request)
    try:
        page = public_page(request)
    except DatabaseError:
        # The Vue application can still open and show its own recovery controls.
        logger.warning("Public page metadata unavailable")
        page = None
    if not page:
        return '<title>AlgoWiki</title><meta name="robots" content="noindex, nofollow" data-aw-head>'
    title = _plain(page.title, 110) + " · AlgoWiki"
    text = _plain(page.description, 165)
    markup = format_html(
        '<title>{title}</title>\n'
        '<meta name="description" content="{text}" data-aw-head>\n'
        '<link rel="canonical" href="{canonical}" data-aw-head>\n'
        '<meta property="og:type" content="{kind}" data-aw-head>\n'
        '<meta property="og:site_name" content="AlgoWiki" data-aw-head>\n'
        '<meta property="og:locale" content="zh_CN" data-aw-head>\n'
        '<meta property="og:url" content="{url}" data-aw-head>\n'
        '<meta property="og:title" content="{title}" data-aw-head>\n'
        '<meta property="og:description" content="{text}" data-aw-head>\n'
        '<meta property="og:image" content="{image}" data-aw-head>\n'
        '<meta property="og:image:width" content="1200" data-aw-head>\n'
        '<meta property="og:image:height" content="630" data-aw-head>\n'
        '<meta property="og:image:alt" content="AlgoWiki 算法竞赛知识库" data-aw-head>\n'
        '<meta name="twitter:card" content="summary_large_image" data-aw-head>',
        title=title, text=text, kind=page.kind, canonical=origin + page.path,
        url=origin + (page.share_path or page.path), image=origin + IMAGE,
    )
    if not public:
        return str(markup) + '\n<meta name="robots" content="noindex, nofollow" data-aw-head>'
    return str(markup)


def robots(request):
    origin, public = _site(request)
    lines = ["User-agent: *"]
    if public:
        lines.extend(["Disallow: /api/", "Disallow: /admin/", "Sitemap: " + origin + "/sitemap.xml"])
    else:
        lines.append("Disallow: /")
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")


def sitemap(request):
    origin, public = _site(request)
    if not public:
        raise Http404("Sitemap unavailable.")
    root = ElementTree.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")

    def add(path):
        ElementTree.SubElement(ElementTree.SubElement(root, "url"), "loc").text = origin + path

    for path in PAGES:
        add(path)
    tabs = _zone_keys()
    for tab in tabs.values():
        if tab:
            add("/competitions?" + urlencode({"tab": tab}))
    for pk in _articles().order_by("pk").values_list("pk", flat=True).iterator():
        add(f"/wiki/{pk}")
    for tab, parameter, rows in (
        (tabs.get("notice"), "notice", public_competition_notices()),
        (tabs.get("tricks"), "trick", TrickEntry.objects.filter(status=TrickEntry.Status.APPROVED)),
    ):
        if tab:
            for pk in rows.order_by("pk").values_list("pk", flat=True).iterator():
                add("/competitions?" + urlencode({"tab": tab, parameter: pk}))
    return HttpResponse(
        ElementTree.tostring(root, encoding="utf-8", xml_declaration=True),
        content_type="application/xml; charset=utf-8",
    )
