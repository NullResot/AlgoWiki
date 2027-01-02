"""Bounded pagination for the independently sorted sources of a search group."""

import re
from collections import Counter

from rest_framework.exceptions import ValidationError


SOURCES = {
    "wiki": ("article",),
    "tricks": ("trick",),
    "moments": ("moment",),
    "qa": ("question", "answer"),
    "competitions": ("competition_notice", "competition_schedule", "practice_link", "competition_calendar"),
    "docs": ("page", "announcement", "friendly_link"),
    "admin": ("user", "moment_report", "deleted_archive"),
}


class SearchWindow:
    """Resume only the rows already shown, never a whole prefetched batch.

    The cursor contains positions, not filters or permissions. The view must
    still construct its usual permission-filtered queryset on every request.
    """

    def __init__(self, scope, cursor):
        self.offsets = Counter()
        if not cursor:
            return
        if scope not in SOURCES or len(cursor) > 160:
            raise ValidationError({"cursor": "请指定单个搜索分类并使用该分类的翻页位置。"})
        for part in cursor.split(","):
            key, _, value = part.partition(":")
            if key not in SOURCES[scope] or key in self.offsets or not re.fullmatch("[1-9][0-9]{0,5}", value):
                raise ValidationError({"cursor": "翻页位置无效，请重新搜索。"})
            self.offsets[key] = int(value)

    def take(self, source, limit):
        start = self.offsets[source]
        return slice(start, start + limit + 1)

    def payload(self, key, label, results, limit):
        more = len(results) > limit
        page = results[:limit]
        consumed = self.offsets.copy()
        consumed.update(item["type"] for item in page)
        cursor = ",".join(f"{source}:{consumed[source]}" for source in SOURCES[key] if consumed[source])
        return {
            "key": key,
            "label": label,
            "count": sum(consumed.values()) + int(more),
            "count_is_lower_bound": more,
            "results": page,
            "next_cursor": cursor if more else None,
        }
