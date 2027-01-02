"""Present published practice links without editing a contributor's data."""

import re
from urllib.parse import urlsplit

from django.db.models import Q

from .contest_references import reference_for
from .practice_search import practice_title
from .practice_sources import JUDGE_ENTRIES, supplement_for

_GENERIC_LABELS = {"", "链接", "补题链接", "题目链接", "URL"}
# Only explicitly labelled, complete contest addresses are extracted from notes.
# General advice, restrictions and arbitrary URLs remain plain text.
_NOTE_PART = re.compile(r"(加入团队|热身赛|正式赛|补题|题库|练习)(?:链接)?\s*[:：]\s*(https://\S+)")
_PLATFORMS = {
    "qoj.ac": "QOJ",
    "ac.nowcoder.com": "牛客",
    "www.luogu.com.cn": "洛谷",
    "luogu.com.cn": "洛谷",
    "vjudge.net": "VJudge",
    "pintia.cn": "PTA",
}


def _platform(url):
    try:
        parsed = urlsplit(url)
    except ValueError:
        return ""
    if parsed.scheme not in ("https", "http"):
        return ""
    host = parsed.netloc.lower()
    if host in ("codeforces.com", "www.codeforces.com"):
        if parsed.path.startswith("/gym/"):
            return "Codeforces Gym"
        if parsed.path.startswith("/contestInvitation/"):
            return "Codeforces 邀请"
        return "Codeforces"
    return _PLATFORMS.get(host, "")


def _note_link(part):
    hit = _NOTE_PART.fullmatch(part.strip())
    if not hit:
        return None
    label, url = hit.groups()
    if label == "加入团队":
        if re.fullmatch(r"https://qoj\.ac/group/join/[A-Za-z0-9._@-]+/?", url):
            return False, {"label": "QOJ 加入团队", "url": url}
        return None
    if not re.fullmatch(
        r"https://(?:(?:qoj\.ac|(?:www\.)?luogu\.com\.cn)/contest|"
        r"(?:www\.)?codeforces\.com/(?:gym|contest)|ac\.nowcoder\.com/acm/contest)/[0-9]+/?",
        url,
    ):
        return None
    title = _platform(url)
    if label in ("热身赛", "正式赛"):
        title += " " + label
    return True, {"label": title, "url": url}


def practice_display(links, note):
    """Return link buttons and remaining instructions. The edit form retains the raw fields."""
    actions = []
    seen = set()
    for item in links or ():
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        label = str(item.get("label") or "").strip()
        if not url:
            continue
        if label in _GENERIC_LABELS or label == url:
            label = _platform(url) or label or "打开题库"
        actions.append({"url": url, "label": label})
        seen.add(url)

    note = note or ""
    if "https://" not in note:
        return actions, note
    found = []
    remaining = []
    for part in re.split(r"[；;\n]", note):
        result = _note_link(part)
        if result:
            found.append(result)
        elif part.strip():
            remaining.append(part.strip())

    # An invitation alone does not give a student a practice contest.
    if not any(is_contest for is_contest, _ in found):
        return actions, note
    for _, item in found:
        if item["url"] not in seen:
            actions.append(item)
            seen.add(item["url"])
    return actions, "；".join(remaining)


def present_practice(row):
    """Construct the same non-editable projection for REST, search, MCP and chat."""
    links, note = practice_display(row.practice_links, row.practice_links_note)
    result = {"links": links, "note": note}
    title = practice_title(row)
    if title != row.short_name:
        result["title"] = title
    reference = reference_for(row)
    if reference:
        result["reference"] = reference
        if note in ("待补充", str(row.event_date)) or reference["kind"] == "review":
            result["note"] = ""
    source = supplement_for(row)
    if source:
        result["links"] = [source.link]
        result["source_url"] = source.source_url
        if note == "待补充":
            result["note"] = ""
    return result


def with_practice_links(queryset):
    """Validate legacy notes and reviewed sources before paginating the result."""
    candidates = (
        queryset.filter(Q(practice_links_note__icontains="https://") | Q(source_key__in=JUDGE_ENTRIES))
        .select_related(None)
        .prefetch_related(None)
        .only(
            "pk", "source_key", "year", "series", "stage", "short_name", "official_name",
            "event_date", "event_date_text", "organizer", "official_url",
            "practice_links", "practice_links_note",
        )
        .order_by()
    )
    extra = [
        item.pk for item in candidates
        if supplement_for(item) or practice_display([], item.practice_links_note)[0]
    ]
    return queryset.filter(Q(practice_links__0__url__isnull=False) | Q(pk__in=extra))
