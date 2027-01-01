from __future__ import annotations

import random
import re
from collections import deque
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Callable

from django.db.models import Count, Q
from django.utils import timezone

from ..models import (
    Article,
    ArticleComment,
    Category,
    CompetitionNotice,
    CompetitionPracticeLink,
    CompetitionScheduleEntry,
    TrickEntry,
    TrickTerm,
)
from ..practice_display import practice_display, with_practice_links
from ..trick_terms import (
    FIXED_TRICK_TERM_SLUG_TO_ORDER,
    FIXED_TRICK_TERM_SLUGS,
)
from ..user_identity import DELETED_USER_PLACEHOLDER_USERNAME, get_public_username
from ..visibility import public_competition_notices, public_competition_schedules

MAX_LIST_LIMIT = 50
MAX_RANDOM_TRICKS = 10
MAX_EXCLUDE_IDS = 50
MAX_SEARCH_QUERY_LEN = 100
MAX_SEARCH_SCOPE_LIMIT = 15
MAX_ARTICLE_COMMENTS = 20
MAX_CATEGORY_TREE_DEPTH = 10

SEARCH_SPLIT_RE = re.compile(r"[\s\u3000\.,，。:：;/\\|]+")
CODE_BLOCK_RE = re.compile(r"```.*?```", flags=re.S)
IMAGE_MD_RE = re.compile(r"!\[[^\]]*\]\([^)]+\)")
LINK_MD_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
MARKDOWN_PUNCT_RE = re.compile(r"[#>*_`~\-\[\](){}]+")
WHITESPACE_RE = re.compile(r"\s+")

ALL_SEARCH_SCOPES = (
    "articles",
    "tricks",
    "notices",
    "schedules",
    "practice_links",
)

ARTICLE_ORDER_CHOICES = (
    "display",
    "updated_newest",
    "updated_oldest",
    "created_newest",
    "created_oldest",
    "views_desc",
)

TRICK_ORDER_CHOICES = (
    "likes_desc",
    "created_newest",
    "created_oldest",
    "updated_newest",
)

PRACTICE_ORDER_CHOICES = (
    "year_desc",
    "year_asc",
)

NOTICE_ORDER_CHOICES = (
    "published_newest",
    "published_oldest",
)

NOTICE_SERIES_CHOICES = tuple(key for key, _label in CompetitionNotice.Series.choices)
NOTICE_STAGE_CHOICES = tuple(key for key, _label in CompetitionNotice.Stage.choices)
PRACTICE_SERIES_CHOICES = tuple(key for key, _label in CompetitionPracticeLink.Series.choices)
PRACTICE_STAGE_CHOICES = tuple(key for key, _label in CompetitionPracticeLink.Stage.choices)


@dataclass(frozen=True, slots=True)
class ToolErrorResult:
    """Non-exception result returned for invalid tool arguments or missing public records."""

    message: str


UNKNOWN_TOOL = object()


@dataclass(frozen=True, slots=True)
class McpContext:
    base_url: str = ""

    def build_url(self, path: str) -> str:
        clean_path = "/" + str(path or "").lstrip("/")
        if self.base_url:
            return f"{self.base_url.rstrip('/')}{clean_path}"
        return clean_path


@dataclass(frozen=True, slots=True)
class McpToolSpec:
    name: str
    title: str
    description: str
    input_schema: dict[str, Any]
    handler: Callable[[dict[str, Any], McpContext], dict[str, Any] | ToolErrorResult]
    idempotent: bool = True

    def to_mcp_definition(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "inputSchema": self.input_schema,
            "annotations": {
                "readOnlyHint": True,
                "destructiveHint": False,
                "idempotentHint": self.idempotent,
                "openWorldHint": False,
            },
        }


def _iso_datetime(value: datetime | None) -> str | None:
    if value is None:
        return None
    if timezone.is_aware(value):
        return timezone.localtime(value).isoformat()
    return value.isoformat()


def _iso_date(value: date | None) -> str | None:
    if value is None:
        return None
    return value.isoformat()


def _plain_excerpt(value: str | None, *, limit: int = 180) -> str:
    text = str(value or "")
    if not text:
        return ""
    text = CODE_BLOCK_RE.sub(" ", text)
    text = IMAGE_MD_RE.sub(" ", text)
    text = LINK_MD_RE.sub(r"\1", text)
    text = MARKDOWN_PUNCT_RE.sub(" ", text)
    text = WHITESPACE_RE.sub(" ", text).strip()
    if len(text) <= limit:
        return text
    return f"{text[:limit].rstrip()}..."


def _public_author(user) -> dict[str, Any] | None:
    if not user:
        return None
    return {
        "id": getattr(user, "id", None),
        "username": get_public_username(user),
    }


def _split_tokens(value: str, *, max_tokens: int = 4, max_token_len: int = 40) -> list[str]:
    raw = str(value or "").strip()
    if not raw:
        return []
    tokens = [
        token[:max_token_len]
        for token in SEARCH_SPLIT_RE.split(raw)
        if token
    ]
    return tokens[:max_tokens]


def _build_token_query(
    value: str,
    fields: list[str] | tuple[str, ...],
    *,
    max_tokens: int = 4,
    max_token_len: int = 40,
    id_field: str | None = None,
) -> Q:
    tokens = _split_tokens(value, max_tokens=max_tokens, max_token_len=max_token_len)
    if not tokens:
        return Q()
    query = Q()
    for token in tokens:
        token_q = Q()
        for field in fields:
            token_q |= Q(**{f"{field}__icontains": token})
        if id_field and token.isdigit():
            token_q |= Q(**{id_field: int(token)})
        query &= token_q
    return query


class _ArgReader:
    """Validates MCP tool arguments without raising exceptions."""

    def __init__(self, args: dict[str, Any]):
        self._args = args
        self.error: str | None = None

    def _fail(self, message: str, fallback: Any = None) -> Any:
        if self.error is None:
            self.error = message
        return fallback

    def str(
        self,
        key: str,
        *,
        default: str = "",
        max_length: int = 200,
        required: bool = False,
    ) -> str:
        value = self._args.get(key)
        if value is None:
            if required:
                return self._fail(f"Missing required parameter '{key}'.", default)
            return default
        if not isinstance(value, str):
            return self._fail(f"Parameter '{key}' must be a string.", default)
        cleaned = value.strip()
        if required and not cleaned:
            return self._fail(f"Parameter '{key}' cannot be empty.", default)
        if len(cleaned) > max_length:
            return self._fail(
                f"Parameter '{key}' exceeds maximum length of {max_length} characters.",
                default,
            )
        return cleaned

    def int(
        self,
        key: str,
        *,
        default: int | None = None,
        minimum: int | None = None,
        maximum: int | None = None,
        required: bool = False,
    ) -> int | None:
        value = self._args.get(key)
        if value is None or value == "":
            if required:
                return self._fail(f"Missing required parameter '{key}'.", default)
            return default
        if isinstance(value, bool) or not isinstance(value, int):
            return self._fail(f"Parameter '{key}' must be an integer.", default)
        if minimum is not None and value < minimum:
            return self._fail(f"Parameter '{key}' must be >= {minimum}.", default)
        if maximum is not None and value > maximum:
            return self._fail(f"Parameter '{key}' must be <= {maximum}.", default)
        return value

    def bool(
        self,
        key: str,
        *,
        default: bool | None = None,
    ) -> bool | None:
        value = self._args.get(key)
        if value is None:
            return default
        if not isinstance(value, bool):
            return self._fail(f"Parameter '{key}' must be a boolean.", default)
        return value

    def enum(
        self,
        key: str,
        allowed: tuple[str, ...],
        *,
        default: str | None = None,
    ) -> str | None:
        value = self._args.get(key)
        if value is None or value == "":
            return default
        if not isinstance(value, str):
            return self._fail(f"Parameter '{key}' must be a string.", default)
        cleaned = value.strip()
        if cleaned not in allowed:
            allowed_text = ", ".join(allowed)
            return self._fail(
                f"Invalid value '{cleaned}' for parameter '{key}'. Allowed values: {allowed_text}.",
                default,
            )
        return cleaned

    def int_list(
        self,
        key: str,
        *,
        max_items: int = MAX_EXCLUDE_IDS,
    ) -> list[int]:
        value = self._args.get(key)
        if value is None:
            return []
        if not isinstance(value, list):
            return self._fail(f"Parameter '{key}' must be an array of integers.", [])
        if len(value) > max_items:
            return self._fail(
                f"Parameter '{key}' accepts at most {max_items} items.",
                [],
            )
        parsed: list[int] = []
        for item in value:
            if isinstance(item, bool) or not isinstance(item, int) or item <= 0:
                return self._fail(
                    f"All items in '{key}' must be positive integers.",
                    [],
                )
            if item not in parsed:
                parsed.append(item)
        return parsed

    def str_list(
        self,
        key: str,
        allowed: tuple[str, ...],
        *,
        default: tuple[str, ...],
    ) -> list[str]:
        value = self._args.get(key)
        if value is None:
            return list(default)
        if not isinstance(value, list):
            return self._fail(
                f"Parameter '{key}' must be an array of strings.",
                list(default),
            )
        if not value:
            return list(default)
        parsed: list[str] = []
        for item in value:
            if not isinstance(item, str):
                return self._fail(
                    f"All items in '{key}' must be strings.",
                    list(default),
                )
            cleaned = item.strip()
            if cleaned not in allowed:
                allowed_text = ", ".join(allowed)
                return self._fail(
                    f"Invalid scope '{cleaned}' in '{key}'. Allowed values: {allowed_text}.",
                    list(default),
                )
            if cleaned not in parsed:
                parsed.append(cleaned)
        return parsed


def _collect_category_descendant_ids(root_id: int) -> list[int]:
    children_map: dict[int | None, list[int]] = {}
    for cat_id, parent_id in Category.objects.filter(is_visible=True).values_list(
        "id", "parent_id"
    ):
        children_map.setdefault(parent_id, []).append(cat_id)

    collected: list[int] = []
    visited: set[int] = {root_id}
    queue: deque[tuple[int, int]] = deque([(root_id, 0)])
    while queue:
        current_id, depth = queue.popleft()
        collected.append(current_id)
        if depth >= MAX_CATEGORY_TREE_DEPTH:
            continue
        for child_id in children_map.get(current_id, ()):
            if child_id not in visited:
                visited.add(child_id)
                queue.append((child_id, depth + 1))
    return collected


def _resolve_category(category_filter: str) -> Category | None:
    visible = Category.objects.filter(is_visible=True)
    if category_filter.isdigit():
        return visible.filter(pk=int(category_filter)).first()
    return (
        visible.filter(
            Q(slug__iexact=category_filter) | Q(name__iexact=category_filter)
        )
        .order_by("order", "id")
        .first()
    )


def _serialize_trick(
    entry: TrickEntry,
    ctx: McpContext,
    *,
    include_content: bool = True,
) -> dict[str, Any]:
    path = f"/competitions?tab=tricks&trick={entry.id}"
    payload: dict[str, Any] = {
        "id": entry.id,
        "title": entry.title,
        "keywords": entry.keywords_text,
        "terms": [
            {"id": term.id, "name": term.name, "slug": term.slug}
            for term in entry.terms.all()
            if term.is_active
        ],
        "author": _public_author(entry.author),
        "like_count": int(getattr(entry, "like_count", 0) or 0),
        "downvote_count": int(getattr(entry, "downvote_count", 0) or 0),
        "created_at": _iso_datetime(entry.created_at),
        "updated_at": _iso_datetime(entry.updated_at),
        "path": path,
        "url": ctx.build_url(path),
    }
    if include_content:
        payload["content_md"] = entry.content_md
    else:
        payload["excerpt"] = _plain_excerpt(entry.content_md, limit=200)
    return payload


def _build_filtered_tricks_queryset(reader: _ArgReader):
    queryset = (
        TrickEntry.objects.select_related("author")
        .prefetch_related("terms")
        .filter(status=TrickEntry.Status.APPROVED)
    )

    term_filter = reader.str("term", max_length=100)
    search = reader.str("search", max_length=MAX_SEARCH_QUERY_LEN)
    author = reader.str("author", max_length=80)
    if reader.error:
        return None

    if term_filter:
        if term_filter.isdigit():
            queryset = queryset.filter(terms__id=int(term_filter), terms__is_active=True)
        else:
            queryset = queryset.filter(
                Q(terms__slug__iexact=term_filter) | Q(terms__name__iexact=term_filter),
                terms__is_active=True,
            )

    if search:
        queryset = queryset.filter(
            _build_token_query(
                search,
                ["title", "content_md", "keywords_text", "terms__name"],
                max_tokens=4,
            )
        )

    if author:
        queryset = queryset.exclude(
            author__username=DELETED_USER_PLACEHOLDER_USERNAME
        ).filter(author__username__icontains=author)

    return queryset


def _serialize_schedule(
    entry: CompetitionScheduleEntry,
    ctx: McpContext,
    *,
    today: date,
) -> dict[str, Any]:
    effective_end = entry.end_date or entry.event_date
    is_past = bool(effective_end and effective_end < today)
    if is_past:
        schedule_state = "finished"
    elif entry.event_date <= today <= effective_end:
        schedule_state = "ongoing"
    else:
        schedule_state = "upcoming"

    announcement_payload = None
    announcement = entry.announcement
    if (
        announcement is not None
        and announcement.revision_of_id is None
        and announcement.is_visible
        and announcement.status == CompetitionNotice.Status.APPROVED
    ):
        notice_path = f"/competitions?tab=notice&notice={announcement.id}"
        announcement_payload = {
            "id": announcement.id,
            "title": announcement.title,
            "series": announcement.series,
            "series_label": announcement.get_series_display(),
            "year": announcement.year,
            "stage": announcement.stage,
            "stage_label": announcement.get_stage_display(),
            "path": notice_path,
            "url": ctx.build_url(notice_path),
        }

    path = f"/competitions?tab=schedule&schedule={entry.id}"
    return {
        "id": entry.id,
        "event_date": _iso_date(entry.event_date),
        "end_date": _iso_date(entry.end_date),
        "effective_end_date": _iso_date(effective_end),
        "competition_time_range": entry.competition_time_range,
        "competition_type": entry.competition_type,
        "location": entry.location,
        "qq_group": entry.qq_group,
        "schedule_state": schedule_state,
        "days_until_start": max(0, (entry.event_date - today).days) if not is_past else None,
        "announcement": announcement_payload,
        "path": path,
        "url": ctx.build_url(path),
    }


def _serialize_practice_link(
    item: CompetitionPracticeLink,
    ctx: McpContext,
) -> dict[str, Any]:
    path = f"/competitions?tab=practice&practice={item.id}"
    links, note = practice_display(item.practice_links, item.practice_links_note)
    return {
        "id": item.id,
        "year": item.year,
        "series": item.series,
        "series_label": item.get_series_display(),
        "stage": item.stage,
        "stage_label": item.get_stage_display(),
        "short_name": item.short_name,
        "official_name": item.official_name,
        "official_url": item.official_url,
        "event_date": _iso_date(item.event_date),
        "event_date_text": item.event_date_text,
        "organizer": item.organizer,
        "practice_links": links,
        "practice_links_note": note,
        "source_section": item.source_section,
        "path": path,
        "url": ctx.build_url(path),
    }


def tool_list_wiki_categories(
    args: dict[str, Any], ctx: McpContext
) -> dict[str, Any] | ToolErrorResult:
    reader = _ArgReader(args)
    parent_id = reader.int("parent_id", minimum=1)
    top_level = reader.bool("top_level", default=False)
    search = reader.str("search", max_length=MAX_SEARCH_QUERY_LEN)
    if reader.error:
        return ToolErrorResult(reader.error)

    queryset = (
        Category.objects.select_related("parent")
        .filter(is_visible=True)
        .annotate(
            published_article_count=Count(
                "articles",
                filter=Q(articles__status=Article.Status.PUBLISHED),
                distinct=True,
            )
        )
    )
    if top_level:
        queryset = queryset.filter(parent__isnull=True)
    if parent_id is not None:
        queryset = queryset.filter(parent_id=parent_id)
    if search:
        queryset = queryset.filter(
            _build_token_query(search, ["name", "slug", "description"], max_tokens=4)
        )

    categories = list(queryset.order_by("order", "name", "id")[:200])
    items = []
    for cat in categories:
        path = f"/wiki?category={cat.slug or cat.id}"
        items.append(
            {
                "id": cat.id,
                "name": cat.name,
                "slug": cat.slug,
                "description": cat.description,
                "parent_id": cat.parent_id,
                "parent_name": cat.parent.name if cat.parent else None,
                "order": cat.order,
                "moderation_scope": cat.moderation_scope,
                "published_article_count": int(getattr(cat, "published_article_count", 0) or 0),
                "path": path,
                "url": ctx.build_url(path),
            }
        )
    return {
        "total": len(items),
        "items": items,
    }


def tool_list_articles(
    args: dict[str, Any], ctx: McpContext
) -> dict[str, Any] | ToolErrorResult:
    reader = _ArgReader(args)
    category_filter = reader.str("category", max_length=140)
    include_subcategories = reader.bool("include_subcategories", default=True)
    search = reader.str("search", max_length=MAX_SEARCH_QUERY_LEN)
    author = reader.str("author", max_length=80)
    featured = reader.bool("featured", default=None)
    order = reader.enum("order", ARTICLE_ORDER_CHOICES, default="display")
    limit = reader.int("limit", default=20, minimum=1, maximum=MAX_LIST_LIMIT)
    offset = reader.int("offset", default=0, minimum=0)
    if reader.error:
        return ToolErrorResult(reader.error)

    queryset = (
        Article.objects.select_related("category", "author")
        .filter(status=Article.Status.PUBLISHED)
        .annotate(star_count=Count("stargazers", distinct=True))
    )

    matched_category = None
    if category_filter:
        category = _resolve_category(category_filter)
        if category is None:
            return {
                "total": 0,
                "limit": limit,
                "offset": offset,
                "has_more": False,
                "matched_category": None,
                "items": [],
            }
        matched_category = {
            "id": category.id,
            "name": category.name,
            "slug": category.slug,
        }
        if include_subcategories:
            cat_ids = _collect_category_descendant_ids(category.id)
            queryset = queryset.filter(category_id__in=cat_ids)
        else:
            queryset = queryset.filter(category_id=category.id)

    if search:
        queryset = queryset.filter(
            _build_token_query(
                search,
                ["title", "summary", "content_md"],
                max_tokens=4,
            )
        )

    if author:
        queryset = queryset.exclude(
            author__username=DELETED_USER_PLACEHOLDER_USERNAME
        ).filter(author__username__icontains=author)

    if featured is not None:
        queryset = queryset.filter(is_featured=featured)

    order_map = {
        "display": ("display_order", "id"),
        "updated_newest": ("-updated_at", "-id"),
        "updated_oldest": ("updated_at", "id"),
        "created_newest": ("-created_at", "-id"),
        "created_oldest": ("created_at", "id"),
        "views_desc": ("-view_count", "-updated_at", "-id"),
    }
    queryset = queryset.order_by(*order_map[order])

    total = queryset.count()
    rows = list(queryset[offset : offset + limit])
    items = []
    for article in rows:
        path = f"/wiki/{article.id}"
        items.append(
            {
                "id": article.id,
                "slug": article.slug,
                "title": article.title,
                "summary": (article.summary or "").strip()
                or _plain_excerpt(article.content_md, limit=180),
                "category": {
                    "id": article.category_id,
                    "name": article.category.name,
                    "slug": article.category.slug,
                },
                "author": _public_author(article.author),
                "is_featured": article.is_featured,
                "view_count": article.view_count,
                "star_count": int(getattr(article, "star_count", 0) or 0),
                "published_at": _iso_datetime(article.published_at),
                "updated_at": _iso_datetime(article.updated_at),
                "path": path,
                "url": ctx.build_url(path),
            }
        )

    result: dict[str, Any] = {
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": (offset + len(items)) < total,
        "items": items,
    }
    if category_filter:
        result["matched_category"] = matched_category
    return result


def tool_get_article(
    args: dict[str, Any], ctx: McpContext
) -> dict[str, Any] | ToolErrorResult:
    reader = _ArgReader(args)
    article_id = reader.int("article_id", minimum=1)
    slug = reader.str("slug", max_length=240)
    include_comments = reader.bool("include_comments", default=False)
    if reader.error:
        return ToolErrorResult(reader.error)

    if article_id is None and not slug:
        return ToolErrorResult("Provide either 'article_id' or 'slug'.")

    queryset = (
        Article.objects.select_related("category", "author", "last_editor")
        .annotate(star_count=Count("stargazers", distinct=True))
        .filter(status=Article.Status.PUBLISHED)
    )
    if article_id is not None:
        queryset = queryset.filter(pk=article_id)
    if slug:
        queryset = queryset.filter(slug=slug)

    article = queryset.first()
    if article is None:
        return ToolErrorResult("Article not found or not published.")

    path = f"/wiki/{article.id}"
    payload: dict[str, Any] = {
        "id": article.id,
        "slug": article.slug,
        "title": article.title,
        "summary": article.summary,
        "content_md": article.content_md,
        "category": {
            "id": article.category_id,
            "name": article.category.name,
            "slug": article.category.slug,
        },
        "author": _public_author(article.author),
        "last_editor": _public_author(article.last_editor),
        "is_featured": article.is_featured,
        "view_count": article.view_count,
        "star_count": int(getattr(article, "star_count", 0) or 0),
        "published_at": _iso_datetime(article.published_at),
        "created_at": _iso_datetime(article.created_at),
        "updated_at": _iso_datetime(article.updated_at),
        "path": path,
        "url": ctx.build_url(path),
    }

    if include_comments:
        comments = (
            ArticleComment.objects.select_related("author")
            .filter(article=article, status=ArticleComment.Status.VISIBLE)
            .order_by("created_at", "id")[:MAX_ARTICLE_COMMENTS]
        )
        payload["comments"] = [
            {
                "id": comment.id,
                "parent_id": comment.parent_id,
                "author": _public_author(comment.author),
                "content": comment.content,
                "created_at": _iso_datetime(comment.created_at),
            }
            for comment in comments
        ]

    return payload


def tool_list_trick_terms(
    args: dict[str, Any], ctx: McpContext
) -> dict[str, Any] | ToolErrorResult:
    reader = _ArgReader(args)
    search = reader.str("search", max_length=MAX_SEARCH_QUERY_LEN)
    if reader.error:
        return ToolErrorResult(reader.error)

    queryset = (
        TrickTerm.objects.filter(
            is_active=True,
            is_builtin=True,
            slug__in=FIXED_TRICK_TERM_SLUGS,
        )
        .annotate(
            approved_trick_count=Count(
                "trick_entries",
                filter=Q(trick_entries__status=TrickEntry.Status.APPROVED),
                distinct=True,
            )
        )
    )
    if search:
        queryset = queryset.filter(
            _build_token_query(search, ["name", "slug", "description"], max_tokens=4)
        )

    terms = sorted(
        queryset,
        key=lambda item: (FIXED_TRICK_TERM_SLUG_TO_ORDER.get(item.slug, 999), item.name),
    )
    return {
        "total": len(terms),
        "items": [
            {
                "id": term.id,
                "name": term.name,
                "slug": term.slug,
                "description": term.description,
                "approved_trick_count": int(getattr(term, "approved_trick_count", 0) or 0),
            }
            for term in terms
        ],
    }


def tool_list_tricks(
    args: dict[str, Any], ctx: McpContext
) -> dict[str, Any] | ToolErrorResult:
    reader = _ArgReader(args)
    order = reader.enum("order", TRICK_ORDER_CHOICES, default="likes_desc")
    include_content = reader.bool("include_content", default=True)
    limit = reader.int("limit", default=10, minimum=1, maximum=MAX_LIST_LIMIT)
    offset = reader.int("offset", default=0, minimum=0)

    filtered_qs = _build_filtered_tricks_queryset(reader)
    if reader.error or filtered_qs is None:
        return ToolErrorResult(reader.error or "Invalid trick query parameters.")

    queryset = filtered_qs.annotate(
        like_count=Count("like_records", distinct=True),
        downvote_count=Count("downvote_records", distinct=True),
    )

    order_map = {
        "likes_desc": ("-like_count", "-created_at", "-id"),
        "created_newest": ("-created_at", "-id"),
        "created_oldest": ("created_at", "id"),
        "updated_newest": ("-updated_at", "-id"),
    }
    queryset = queryset.order_by(*order_map[order]).distinct()

    total = queryset.count()
    rows = list(queryset[offset : offset + limit])
    items = [_serialize_trick(entry, ctx, include_content=include_content) for entry in rows]
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": (offset + len(items)) < total,
        "items": items,
    }


def tool_get_random_tricks(
    args: dict[str, Any], ctx: McpContext
) -> dict[str, Any] | ToolErrorResult:
    reader = _ArgReader(args)
    count = reader.int("count", default=1, minimum=1, maximum=MAX_RANDOM_TRICKS)
    exclude_ids = reader.int_list("exclude_ids", max_items=MAX_EXCLUDE_IDS)

    filtered_qs = _build_filtered_tricks_queryset(reader)
    if reader.error or filtered_qs is None:
        return ToolErrorResult(reader.error or "Invalid trick query parameters.")
    if exclude_ids:
        filtered_qs = filtered_qs.exclude(id__in=exclude_ids)

    candidate_ids = list(filtered_qs.values_list("id", flat=True).distinct())
    pool_size = len(candidate_ids)
    if not candidate_ids:
        return {
            "pool_size": 0,
            "count": 0,
            "items": [],
        }

    picked_ids = random.sample(candidate_ids, min(count, pool_size))
    fetched = (
        TrickEntry.objects.select_related("author")
        .prefetch_related("terms")
        .filter(id__in=picked_ids, status=TrickEntry.Status.APPROVED)
        .annotate(
            like_count=Count("like_records", distinct=True),
            downvote_count=Count("downvote_records", distinct=True),
        )
    )
    by_id = {entry.id: entry for entry in fetched}
    items = [
        _serialize_trick(by_id[trick_id], ctx, include_content=True)
        for trick_id in picked_ids
        if trick_id in by_id
    ]
    return {
        "pool_size": pool_size,
        "count": len(items),
        "items": items,
    }


def tool_list_practice_links(
    args: dict[str, Any], ctx: McpContext
) -> dict[str, Any] | ToolErrorResult:
    reader = _ArgReader(args)
    year = reader.int("year", minimum=2000, maximum=2100)
    series = reader.enum("series", PRACTICE_SERIES_CHOICES)
    stage = reader.enum("stage", PRACTICE_STAGE_CHOICES)
    search = reader.str("search", max_length=MAX_SEARCH_QUERY_LEN)
    has_links_only = reader.bool("has_links_only", default=False)
    order = reader.enum("order", PRACTICE_ORDER_CHOICES, default="year_desc")
    limit = reader.int("limit", default=20, minimum=1, maximum=MAX_LIST_LIMIT)
    offset = reader.int("offset", default=0, minimum=0)
    if reader.error:
        return ToolErrorResult(reader.error)

    queryset = CompetitionPracticeLink.objects.all()
    if year is not None:
        queryset = queryset.filter(year=year)
    if series:
        queryset = queryset.filter(series=series)
    if stage:
        queryset = queryset.filter(stage=stage)
    if search:
        queryset = queryset.filter(
            _build_token_query(
                search,
                [
                    "short_name",
                    "official_name",
                    "organizer",
                    "practice_links_note",
                    "source_section",
                ],
                max_tokens=4,
                id_field="pk",
            )
        )
    if has_links_only:
        queryset = with_practice_links(queryset)

    if order == "year_asc":
        queryset = queryset.order_by("year", "display_order", "id")
    else:
        queryset = queryset.order_by("-year", "display_order", "id")

    total = queryset.count()
    rows = list(queryset[offset : offset + limit])
    available_years = sorted(
        set(CompetitionPracticeLink.objects.values_list("year", flat=True)),
        reverse=True,
    )
    items = [_serialize_practice_link(item, ctx) for item in rows]
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": (offset + len(items)) < total,
        "available_years": available_years,
        "items": items,
    }


def tool_list_upcoming_competition_schedules(
    args: dict[str, Any], ctx: McpContext
) -> dict[str, Any] | ToolErrorResult:
    reader = _ArgReader(args)
    year = reader.int("year", minimum=2000, maximum=2100)
    series = reader.enum("series", NOTICE_SERIES_CHOICES)
    competition_type = reader.str("competition_type", max_length=120)
    location = reader.str("location", max_length=120)
    search = reader.str("search", max_length=MAX_SEARCH_QUERY_LEN)
    within_days = reader.int("within_days", minimum=1, maximum=365)
    limit = reader.int("limit", default=20, minimum=1, maximum=MAX_LIST_LIMIT)
    offset = reader.int("offset", default=0, minimum=0)
    if reader.error:
        return ToolErrorResult(reader.error)

    today = timezone.localdate()
    queryset = public_competition_schedules(
        CompetitionScheduleEntry.objects.select_related("announcement")
    ).filter(
        Q(end_date__gte=today) | Q(end_date__isnull=True, event_date__gte=today)
    )

    if year is not None:
        queryset = queryset.filter(Q(event_date__year=year) | Q(end_date__year=year))
    if series:
        queryset = queryset.filter(announcement__series=series)
    if competition_type:
        queryset = queryset.filter(competition_type__icontains=competition_type)
    if location:
        queryset = queryset.filter(location__icontains=location)
    if search:
        queryset = queryset.filter(
            _build_token_query(
                search,
                [
                    "competition_type",
                    "location",
                    "qq_group",
                    "competition_time_range",
                    "announcement__title",
                ],
                max_tokens=4,
            )
        )
    if within_days is not None:
        cutoff = today + timedelta(days=within_days)
        queryset = queryset.filter(event_date__lte=cutoff)

    queryset = queryset.order_by("event_date", "end_date", "id")

    total = queryset.count()
    rows = list(queryset[offset : offset + limit])
    items = [_serialize_schedule(entry, ctx, today=today) for entry in rows]
    return {
        "as_of_date": _iso_date(today),
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": (offset + len(items)) < total,
        "items": items,
    }


def tool_list_competition_notices(
    args: dict[str, Any], ctx: McpContext
) -> dict[str, Any] | ToolErrorResult:
    reader = _ArgReader(args)
    series = reader.enum("series", NOTICE_SERIES_CHOICES)
    year = reader.int("year", minimum=2000, maximum=2100)
    stage = reader.enum("stage", NOTICE_STAGE_CHOICES)
    search = reader.str("search", max_length=MAX_SEARCH_QUERY_LEN)
    order = reader.enum("order", NOTICE_ORDER_CHOICES, default="published_newest")
    limit = reader.int("limit", default=20, minimum=1, maximum=MAX_LIST_LIMIT)
    offset = reader.int("offset", default=0, minimum=0)
    if reader.error:
        return ToolErrorResult(reader.error)

    queryset = public_competition_notices(
        CompetitionNotice.objects.select_related("created_by")
    )
    if series:
        queryset = queryset.filter(series=series)
    if year is not None:
        queryset = queryset.filter(year=year)
    if stage:
        queryset = queryset.filter(stage=stage)
    if search:
        queryset = queryset.filter(
            _build_token_query(search, ["title", "content_md"], max_tokens=4)
        )

    if order == "published_oldest":
        queryset = queryset.order_by("published_at", "id")
    else:
        queryset = queryset.order_by("-published_at", "-id")

    total = queryset.count()
    rows = list(queryset[offset : offset + limit])
    items = []
    for notice in rows:
        path = f"/competitions?tab=notice&notice={notice.id}"
        items.append(
            {
                "id": notice.id,
                "title": notice.title,
                "series": notice.series,
                "series_label": notice.get_series_display(),
                "year": notice.year,
                "stage": notice.stage,
                "stage_label": notice.get_stage_display(),
                "excerpt": _plain_excerpt(notice.content_md, limit=200),
                "author": _public_author(notice.created_by),
                "published_at": _iso_datetime(notice.published_at),
                "updated_at": _iso_datetime(notice.updated_at),
                "path": path,
                "url": ctx.build_url(path),
            }
        )
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": (offset + len(items)) < total,
        "items": items,
    }


def tool_get_competition_notice(
    args: dict[str, Any], ctx: McpContext
) -> dict[str, Any] | ToolErrorResult:
    reader = _ArgReader(args)
    notice_id = reader.int("notice_id", minimum=1, required=True)
    if reader.error:
        return ToolErrorResult(reader.error)
    notice = (
        public_competition_notices(
            CompetitionNotice.objects.select_related("created_by", "updated_by")
        )
        .filter(pk=notice_id)
        .first()
    )
    if notice is None:
        return ToolErrorResult("Competition notice not found or not visible.")

    today = timezone.localdate()
    schedules = list(
        public_competition_schedules(notice.schedule_entries.all()).order_by(
            "event_date", "end_date", "id"
        )[:20]
    )
    path = f"/competitions?tab=notice&notice={notice.id}"
    return {
        "id": notice.id,
        "title": notice.title,
        "series": notice.series,
        "series_label": notice.get_series_display(),
        "year": notice.year,
        "stage": notice.stage,
        "stage_label": notice.get_stage_display(),
        "content_md": notice.content_md,
        "author": _public_author(notice.created_by),
        "updated_by": _public_author(notice.updated_by),
        "published_at": _iso_datetime(notice.published_at),
        "created_at": _iso_datetime(notice.created_at),
        "updated_at": _iso_datetime(notice.updated_at),
        "related_schedules": [
            _serialize_schedule(entry, ctx, today=today) for entry in schedules
        ],
        "path": path,
        "url": ctx.build_url(path),
    }


def tool_search_algowiki(
    args: dict[str, Any], ctx: McpContext
) -> dict[str, Any] | ToolErrorResult:
    reader = _ArgReader(args)
    query = reader.str("query", max_length=MAX_SEARCH_QUERY_LEN, required=True)
    scopes = reader.str_list("scopes", ALL_SEARCH_SCOPES, default=ALL_SEARCH_SCOPES)
    unfinished_schedules_only = reader.bool("unfinished_schedules_only", default=True)
    limit_per_scope = reader.int(
        "limit_per_scope", default=5, minimum=1, maximum=MAX_SEARCH_SCOPE_LIMIT
    )
    if reader.error:
        return ToolErrorResult(reader.error)

    today = timezone.localdate()
    groups: dict[str, dict[str, Any]] = {}
    total_returned = 0

    if "articles" in scopes:
        qs = (
            Article.objects.select_related("category", "author")
            .filter(status=Article.Status.PUBLISHED)
            .filter(
                _build_token_query(
                    query, ["title", "summary", "content_md"], max_tokens=3, id_field="pk"
                )
            )
            .order_by("display_order", "id")[: limit_per_scope + 1]
        )
        rows = list(qs)
        has_more = len(rows) > limit_per_scope
        items = []
        for article in rows[:limit_per_scope]:
            path = f"/wiki/{article.id}"
            items.append(
                {
                    "id": article.id,
                    "slug": article.slug,
                    "title": article.title,
                    "excerpt": (article.summary or "").strip()
                    or _plain_excerpt(article.content_md, limit=160),
                    "category_name": article.category.name if article.category else "",
                    "updated_at": _iso_datetime(article.updated_at),
                    "path": path,
                    "url": ctx.build_url(path),
                }
            )
        groups["articles"] = {
            "count": len(items),
            "has_more": has_more,
            "items": items,
        }
        total_returned += len(items)

    if "tricks" in scopes:
        qs = (
            TrickEntry.objects.select_related("author")
            .prefetch_related("terms")
            .filter(status=TrickEntry.Status.APPROVED)
            .filter(
                _build_token_query(
                    query,
                    ["title", "content_md", "keywords_text"],
                    max_tokens=3,
                    id_field="pk",
                )
            )
            .order_by("-updated_at", "-id")[: limit_per_scope + 1]
        )
        rows = list(qs)
        has_more = len(rows) > limit_per_scope
        items = []
        for trick in rows[:limit_per_scope]:
            path = f"/competitions?tab=tricks&trick={trick.id}"
            items.append(
                {
                    "id": trick.id,
                    "title": trick.title,
                    "excerpt": _plain_excerpt(trick.content_md, limit=160),
                    "keywords": trick.keywords_text,
                    "terms": [t.name for t in trick.terms.all() if t.is_active],
                    "updated_at": _iso_datetime(trick.updated_at),
                    "path": path,
                    "url": ctx.build_url(path),
                }
            )
        groups["tricks"] = {
            "count": len(items),
            "has_more": has_more,
            "items": items,
        }
        total_returned += len(items)

    if "notices" in scopes:
        qs = (
            public_competition_notices(
                CompetitionNotice.objects.select_related("created_by")
            )
            .filter(
                _build_token_query(
                    query, ["title", "content_md"], max_tokens=3, id_field="pk"
                )
            )
            .order_by("-published_at", "-id")[: limit_per_scope + 1]
        )
        rows = list(qs)
        has_more = len(rows) > limit_per_scope
        items = []
        for notice in rows[:limit_per_scope]:
            path = f"/competitions?tab=notice&notice={notice.id}"
            items.append(
                {
                    "id": notice.id,
                    "title": notice.title,
                    "series": notice.series,
                    "series_label": notice.get_series_display(),
                    "year": notice.year,
                    "stage": notice.stage,
                    "stage_label": notice.get_stage_display(),
                    "excerpt": _plain_excerpt(notice.content_md, limit=160),
                    "published_at": _iso_datetime(notice.published_at),
                    "path": path,
                    "url": ctx.build_url(path),
                }
            )
        groups["notices"] = {
            "count": len(items),
            "has_more": has_more,
            "items": items,
        }
        total_returned += len(items)

    if "schedules" in scopes:
        schedule_qs = public_competition_schedules(
            CompetitionScheduleEntry.objects.select_related("announcement")
        )
        if unfinished_schedules_only:
            schedule_qs = schedule_qs.filter(
                Q(end_date__gte=today) | Q(end_date__isnull=True, event_date__gte=today)
            )
        rows = list(
            schedule_qs.filter(
                _build_token_query(
                    query,
                    [
                        "competition_type",
                        "location",
                        "qq_group",
                        "competition_time_range",
                        "announcement__title",
                    ],
                    max_tokens=3,
                    id_field="pk",
                )
            ).order_by("event_date", "end_date", "id")[: limit_per_scope + 1]
        )
        has_more = len(rows) > limit_per_scope
        items = [
            _serialize_schedule(entry, ctx, today=today)
            for entry in rows[:limit_per_scope]
        ]
        groups["schedules"] = {
            "count": len(items),
            "has_more": has_more,
            "unfinished_only": unfinished_schedules_only,
            "items": items,
        }
        total_returned += len(items)

    if "practice_links" in scopes:
        rows = list(
            CompetitionPracticeLink.objects.filter(
                _build_token_query(
                    query,
                    [
                        "short_name",
                        "official_name",
                        "organizer",
                        "practice_links_note",
                        "source_section",
                    ],
                    max_tokens=3,
                    id_field="pk",
                )
            ).order_by("-year", "display_order", "id")[: limit_per_scope + 1]
        )
        has_more = len(rows) > limit_per_scope
        items = [
            _serialize_practice_link(item, ctx) for item in rows[:limit_per_scope]
        ]
        groups["practice_links"] = {
            "count": len(items),
            "has_more": has_more,
            "items": items,
        }
        total_returned += len(items)

    return {
        "query": query,
        "scopes": scopes,
        "limit_per_scope": limit_per_scope,
        "total_returned": total_returned,
        "groups": groups,
    }


TOOL_SPECS: tuple[McpToolSpec, ...] = (
    McpToolSpec(
        name="list_wiki_categories",
        title="列出 Wiki 分类目录",
        description=(
            "列出 AlgoWiki 公开可见的 Wiki 分类目录及每个分类下已发布的文章数。"
            "在按分类筛选文章前，可先调用此工具获取分类 id 或 slug。"
        ),
        input_schema={
            "type": "object",
            "properties": {
                "parent_id": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "可选：按父分类 ID 筛选子分类。",
                },
                "top_level": {
                    "type": "boolean",
                    "description": "可选：是否只返回顶级分类，默认 false。",
                },
                "search": {
                    "type": "string",
                    "maxLength": MAX_SEARCH_QUERY_LEN,
                    "description": "可选：按分类名称、slug 或描述筛选。",
                },
            },
            "additionalProperties": False,
        },
        handler=tool_list_wiki_categories,
    ),
    McpToolSpec(
        name="list_articles",
        title="筛选 AlgoWiki 文章列表",
        description=(
            "筛选并列出 AlgoWiki 已发布的公开文章（返回标题、摘要、分类、作者等元信息，不含全文以节省上下文）。"
            "如需阅读某篇文章的完整 Markdown 正文，请随后调用 get_article。"
        ),
        input_schema={
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "maxLength": 140,
                    "description": "可选：按分类筛选，支持传分类 ID、slug 或分类名称。",
                },
                "include_subcategories": {
                    "type": "boolean",
                    "description": "可选：按分类筛选时是否同时包含其子分类下的文章，默认 true。",
                },
                "search": {
                    "type": "string",
                    "maxLength": MAX_SEARCH_QUERY_LEN,
                    "description": "可选：关键词筛选（支持空格分词），匹配标题、摘要和正文。",
                },
                "author": {
                    "type": "string",
                    "maxLength": 80,
                    "description": "可选：按作者用户名包含匹配。",
                },
                "featured": {
                    "type": "boolean",
                    "description": "可选：true 仅看精选文章，false 仅看非精选文章。",
                },
                "order": {
                    "type": "string",
                    "enum": list(ARTICLE_ORDER_CHOICES),
                    "description": "可选：排序方式，默认 display。",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_LIST_LIMIT,
                    "description": "可选：每页返回条数（1-50），默认 20。",
                },
                "offset": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "可选：分页偏移量，默认 0。",
                },
            },
            "additionalProperties": False,
        },
        handler=tool_list_articles,
    ),
    McpToolSpec(
        name="get_article",
        title="获取单篇 AlgoWiki 文章全文",
        description="按 article_id 或 slug 获取单篇已发布 AlgoWiki 文章的完整 Markdown 正文与元信息。",
        input_schema={
            "type": "object",
            "properties": {
                "article_id": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "文章 ID（与 slug 至少传一个）。",
                },
                "slug": {
                    "type": "string",
                    "maxLength": 240,
                    "description": "文章 slug（与 article_id 至少传一个）。",
                },
                "include_comments": {
                    "type": "boolean",
                    "description": "可选：是否附带最多 20 条公开可见评论，默认 false。",
                },
            },
            "additionalProperties": False,
        },
        handler=tool_get_article,
    ),
    McpToolSpec(
        name="list_trick_terms",
        title="列出 Trick 算法词条标签",
        description=(
            "列出 AlgoWiki Trick 技巧库支持的标准算法词条标签（如数学、动态规划、字符串、图论等）"
            "及各自已通过审核的 Trick 数量。"
        ),
        input_schema={
            "type": "object",
            "properties": {
                "search": {
                    "type": "string",
                    "maxLength": MAX_SEARCH_QUERY_LEN,
                    "description": "可选：按词条名称、slug 或描述筛选。",
                },
            },
            "additionalProperties": False,
        },
        handler=tool_list_trick_terms,
    ),
    McpToolSpec(
        name="list_tricks",
        title="筛选 Trick 技巧列表",
        description=(
            "筛选并列出 AlgoWiki 已通过审核的赛时 Trick 技巧条目，"
            "支持按算法词条（ID/slug/中文名）、关键词和作者筛选。"
        ),
        input_schema={
            "type": "object",
            "properties": {
                "term": {
                    "type": "string",
                    "maxLength": 100,
                    "description": "可选：按算法词条筛选，支持词条 ID、slug（如 dynamic-programming）或中文名（如 动态规划）。",
                },
                "search": {
                    "type": "string",
                    "maxLength": MAX_SEARCH_QUERY_LEN,
                    "description": "可选：关键词筛选（支持空格分词），匹配标题、正文、关键词和词条名。",
                },
                "author": {
                    "type": "string",
                    "maxLength": 80,
                    "description": "可选：按作者用户名包含匹配。",
                },
                "order": {
                    "type": "string",
                    "enum": list(TRICK_ORDER_CHOICES),
                    "description": "可选：排序方式，默认 likes_desc（按点赞数降序）。",
                },
                "include_content": {
                    "type": "boolean",
                    "description": "可选：是否返回完整 Markdown 正文，默认 true；设为 false 时仅返回摘要。",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_LIST_LIMIT,
                    "description": "可选：返回条数（1-50），默认 10。",
                },
                "offset": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "可选：分页偏移量，默认 0。",
                },
            },
            "additionalProperties": False,
        },
        handler=tool_list_tricks,
    ),
    McpToolSpec(
        name="get_random_tricks",
        title="随机抽取 Trick 技巧",
        description=(
            "从 AlgoWiki 已通过审核的 Trick 技巧库中随机抽取 1~10 条，"
            "支持先按算法词条、关键词、作者筛选，并可排除已看过的 Trick ID。"
        ),
        input_schema={
            "type": "object",
            "properties": {
                "count": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_RANDOM_TRICKS,
                    "description": "可选：随机抽取条数（1-10），默认 1。",
                },
                "term": {
                    "type": "string",
                    "maxLength": 100,
                    "description": "可选：限定算法词条（ID、slug 或中文名）。",
                },
                "search": {
                    "type": "string",
                    "maxLength": MAX_SEARCH_QUERY_LEN,
                    "description": "可选：先按关键词过滤再随机抽取。",
                },
                "author": {
                    "type": "string",
                    "maxLength": 80,
                    "description": "可选：限定作者用户名。",
                },
                "exclude_ids": {
                    "type": "array",
                    "items": {"type": "integer", "minimum": 1},
                    "maxItems": MAX_EXCLUDE_IDS,
                    "description": "可选：要排除的 Trick ID 列表（最多 50 个），避免连续抽题重复。",
                },
            },
            "additionalProperties": False,
        },
        handler=tool_get_random_tricks,
        idempotent=False,
    ),
    McpToolSpec(
        name="list_practice_links",
        title="筛选补题链接",
        description=(
            "筛选并列出 AlgoWiki 历年 ICPC / CCPC 补题链接（支持按年份、系列、赛段、关键词及是否已有链接筛选）。"
        ),
        input_schema={
            "type": "object",
            "properties": {
                "year": {
                    "type": "integer",
                    "minimum": 2000,
                    "maximum": 2100,
                    "description": "可选：赛事年份（如 2025）。",
                },
                "series": {
                    "type": "string",
                    "enum": list(PRACTICE_SERIES_CHOICES),
                    "description": "可选：赛事系列（icpc 或 ccpc）。",
                },
                "stage": {
                    "type": "string",
                    "enum": list(PRACTICE_STAGE_CHOICES),
                    "description": "可选：赛段（network/regional/invitational/provincial）。",
                },
                "search": {
                    "type": "string",
                    "maxLength": MAX_SEARCH_QUERY_LEN,
                    "description": "可选：按赛事简称、全称、承办方、备注或分组关键词搜索。",
                },
                "has_links_only": {
                    "type": "boolean",
                    "description": "可选：是否只返回已收录至少一条补题链接的赛事，默认 false。",
                },
                "order": {
                    "type": "string",
                    "enum": list(PRACTICE_ORDER_CHOICES),
                    "description": "可选：排序方式，默认 year_desc（按年份倒序）。",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_LIST_LIMIT,
                    "description": "可选：返回条数（1-50），默认 20。",
                },
                "offset": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "可选：分页偏移量，默认 0。",
                },
            },
            "additionalProperties": False,
        },
        handler=tool_list_practice_links,
    ),
    McpToolSpec(
        name="list_upcoming_competition_schedules",
        title="获取未结束的线下赛事时刻表",
        description=(
            "获取 AlgoWiki 线下锦标赛时刻表中尚未结束的比赛（进行中与即将开始的区域赛、省赛、邀请赛等），"
            "返回日期、时间段、地点、QQ 群和关联赛事公告摘要。"
        ),
        input_schema={
            "type": "object",
            "properties": {
                "year": {
                    "type": "integer",
                    "minimum": 2000,
                    "maximum": 2100,
                    "description": "可选：按年份筛选。",
                },
                "series": {
                    "type": "string",
                    "enum": list(NOTICE_SERIES_CHOICES),
                    "description": "可选：按关联公告系列筛选（icpc/ccpc/lanqiao/tianti）。",
                },
                "competition_type": {
                    "type": "string",
                    "maxLength": 120,
                    "description": "可选：按比赛类型/名称关键词筛选（如 区域赛、省赛、邀请赛）。",
                },
                "location": {
                    "type": "string",
                    "maxLength": 120,
                    "description": "可选：按举办地点关键词筛选。",
                },
                "search": {
                    "type": "string",
                    "maxLength": MAX_SEARCH_QUERY_LEN,
                    "description": "可选：综合关键词搜索（匹配赛事类型、地点、QQ 群、关联公告标题）。",
                },
                "within_days": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 365,
                    "description": "可选：仅看当前进行中以及未来 N 天内开赛的比赛。",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_LIST_LIMIT,
                    "description": "可选：返回条数（1-50），默认 20。",
                },
                "offset": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "可选：分页偏移量，默认 0。",
                },
            },
            "additionalProperties": False,
        },
        handler=tool_list_upcoming_competition_schedules,
    ),
    McpToolSpec(
        name="list_competition_notices",
        title="筛选赛事公告",
        description=(
            "筛选并列出 AlgoWiki 公开的赛事公告（ICPC / CCPC / 蓝桥杯 / 天梯赛），返回元信息与摘要。"
            "如需查看完整公告正文，请调用 get_competition_notice。"
        ),
        input_schema={
            "type": "object",
            "properties": {
                "series": {
                    "type": "string",
                    "enum": list(NOTICE_SERIES_CHOICES),
                    "description": "可选：赛事系列（icpc/ccpc/lanqiao/tianti）。",
                },
                "year": {
                    "type": "integer",
                    "minimum": 2000,
                    "maximum": 2100,
                    "description": "可选：赛事年份。",
                },
                "stage": {
                    "type": "string",
                    "enum": list(NOTICE_STAGE_CHOICES),
                    "description": "可选：赛段（general/regional/invitational/provincial/network/national/popular/standard）。",
                },
                "search": {
                    "type": "string",
                    "maxLength": MAX_SEARCH_QUERY_LEN,
                    "description": "可选：按公告标题与正文关键词搜索。",
                },
                "order": {
                    "type": "string",
                    "enum": list(NOTICE_ORDER_CHOICES),
                    "description": "可选：排序方式，默认 published_newest。",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_LIST_LIMIT,
                    "description": "可选：返回条数（1-50），默认 20。",
                },
                "offset": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "可选：分页偏移量，默认 0。",
                },
            },
            "additionalProperties": False,
        },
        handler=tool_list_competition_notices,
    ),
    McpToolSpec(
        name="get_competition_notice",
        title="获取单篇赛事公告全文",
        description="按 notice_id 获取单篇公开赛事公告的完整 Markdown 正文及其关联的线下赛事时刻表条目。",
        input_schema={
            "type": "object",
            "properties": {
                "notice_id": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "赛事公告 ID。",
                },
            },
            "required": ["notice_id"],
            "additionalProperties": False,
        },
        handler=tool_get_competition_notice,
    ),
    McpToolSpec(
        name="search_algowiki",
        title="全站统一检索 AlgoWiki",
        description=(
            "一次检索 AlgoWiki 多个公开模块：Wiki 文章、Trick 技巧、赛事公告、线下锦标赛时刻表和补题链接。"
            "不确定内容属于哪个板块时推荐先调用此工具。"
        ),
        input_schema={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": MAX_SEARCH_QUERY_LEN,
                    "description": "必填：搜索关键词（最多取前 3 个词）。",
                },
                "scopes": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "enum": list(ALL_SEARCH_SCOPES),
                    },
                    "description": "可选：限定检索板块，默认全部 5 类（articles/tricks/notices/schedules/practice_links）。",
                },
                "unfinished_schedules_only": {
                    "type": "boolean",
                    "description": "可选：检索 schedules 时是否仅包含未结束的比赛，默认 true。",
                },
                "limit_per_scope": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_SEARCH_SCOPE_LIMIT,
                    "description": "可选：每个板块最多返回条数（1-15），默认 5。",
                },
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        handler=tool_search_algowiki,
    ),
)

TOOLS_BY_NAME: dict[str, McpToolSpec] = {spec.name: spec for spec in TOOL_SPECS}


def list_tool_definitions() -> list[dict[str, Any]]:
    return [spec.to_mcp_definition() for spec in TOOL_SPECS]


def call_tool(
    name: str,
    arguments: dict[str, Any],
    *,
    context: McpContext,
) -> dict[str, Any] | ToolErrorResult | object:
    spec = TOOLS_BY_NAME.get(name)
    if spec is None:
        return UNKNOWN_TOOL
    allowed_keys = set(spec.input_schema.get("properties", {}).keys())
    unknown_keys = sorted(key for key in arguments.keys() if key not in allowed_keys)
    if unknown_keys:
        return ToolErrorResult(
            f"Unknown parameter(s) for '{name}': {', '.join(unknown_keys)}. "
            f"Allowed parameters: {', '.join(sorted(allowed_keys)) or '(none)'}."
        )
    return spec.handler(arguments, context)
