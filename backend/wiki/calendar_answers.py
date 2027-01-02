"""Resolve public contest times without interpreting problem IDs as contest rounds."""

import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import parse_qs, urlencode, urlsplit

from django.db.models import F, Q
from django.utils import timezone

from .assistant_guides import contest_window
from .models import CompetitionCalendarEvent as Event, CompetitionZoneSection
from .visibility import filter_visible_competition_calendar_events


ATCODER = {"abc": "Beginner", "arc": "Regular", "agc": "Grand", "ahc": "Heuristic"}
_DATE = re.compile(r"(?:(20[0-9]{2})年)?([0-9]{1,2})月([0-9]{1,2})[号日]")
_DAY = re.compile(
    r"今天晚上|明天晚上|今天|今晚|明天|明晚|后天|昨天|[这下]个周末|[上本这下]?周末|"
    r"[上本这下]?(?:周|星期)[一二三四五六日天]|[上本这下](?:周|星期)|本月|"
    r"(?:20[0-9]{2}年)?[0-9]{1,2}月[0-9]{1,2}[号日]"
)
_WHEN = re.compile(
    r"(?:几点(?:钟)?(?:开打|打|开赛|开始|结束|截止)?|什么时候(?:开打|打|开赛|开始|结束|截止)?|"
    r"什么时间(?:打|开始|结束)?|(?:开赛|开始|比赛|结束)?时间|哪天(?:打|开始)?|"
    r"还有吗|有吗|开始了吗|结束了吗|几点开始几点结束|从?几点到几点|几号|哪场)(?:的|呢|啊|呀)?$"
)
_FIRST = re.compile(r"下一场|下一次|下一个|下场|下次|最近一场")
_CF_ROUND = re.compile(r"(educational)?codeforcesround#?0*(\d+)(?!\d)")
_NOWCODER = re.compile(r"牛客(周赛|小白月赛|练习赛|挑战赛)(?:round|第)?#?0*(\d+)")
_AT_TITLE = re.compile(r"atcoder(beginner|regular|grand|heuristic)contest0*(\d+)")


@dataclass(frozen=True, slots=True)
class CalendarRequest:
    site: str
    series: str = ""
    number: str = ""
    day: str = ""
    first: bool = False


def _compact(value):
    return re.sub(r"[\s，、。！？,?!]+", "", unicodedata.normalize("NFKC", value).casefold())


def time_question(query):
    """A bare contest label can also be a useful article search."""
    text = _compact(query)
    return bool(_WHEN.search(text) or _DAY.search(text) or _FIRST.search(text))


def _request(text):
    """Only consume a complete time question or a recognizable round label."""
    text = re.sub(r"^(?:请问一下|请问|我想知道|帮我查一下|查一下|想问一下)", "", text)
    days = _DAY.findall(text)
    if len(days) > 1:
        return None
    day = days[0] if days else ""
    if day:
        text = text.replace(day, "", 1).strip("的")
    text, first = _FIRST.subn("", text, count=1)
    text, asking = _WHEN.subn("", text)
    text = text.strip("的")
    if day and text.startswith("有") and text.endswith("吗"):
        text = text[1:-1]
    if asking:
        text = text.removesuffix("是").removesuffix("比赛").strip("的")

    def request(site, series="", number=""):
        if not (number or first or asking or day):
            return None
        return CalendarRequest(site, series, str(int(number)) if number else "", day, bool(first))

    if text in ("atcoder", "牛客", "nowcoder", "洛谷", "luogu", "线上赛", "线上"):
        site = {"牛客": "nowcoder", "洛谷": "luogu", "线上赛": "", "线上": ""}.get(text, text)
        return request(site)
    for code, name in ATCODER.items():
        text = text.replace("atcoder" + name.casefold() + "contest", code)
    at = re.fullmatch(r"(?:atcoder)?(abc|arc|agc|ahc)#?([0-9]{0,5})", text)
    if at:
        return request("atcoder", *at.groups())
    cf = re.fullmatch(
        r"(?:(educational|edu)?(?:cf|codeforces))(round|contest|edu|编号|第)?#?([0-9]{0,7})(?:轮|场)?", text
    )
    if cf:
        education, kind, number = cf.groups()
        if education or kind == "edu":
            family = "edu"
        elif kind in ("round", "第"):
            family = "round"
        else:
            family = "id" if kind else ""
        return request("codeforces", family, number)
    numbered = re.fullmatch(r"第([0-9]{1,7})[场期轮]牛客(周赛|小白月赛|练习赛|挑战赛)", text)
    if numbered:
        return request("nowcoder", numbered[2], numbered[1])
    nc = re.fullmatch(r"(?:牛客|nowcoder)(周赛|小白月赛|练习赛|挑战赛)(?:round|第)?#?([0-9]{0,7})(?:场|期)?", text)
    if nc:
        return request("nowcoder", *nc.groups())
    return None


def calendar_key():
    section = CompetitionZoneSection.objects.filter(
        target_type=CompetitionZoneSection.TargetType.BUILTIN,
        builtin_view="calendar",
    ).values("is_visible", "key").first()
    if not section:
        return "calendar"
    return section["key"] if section["is_visible"] else None


def calendar_url(key, event=None):
    params = {"tab": key}
    if event:
        params["event"] = event.pk
    return "/competitions?" + urlencode(params)


def _matches(item, request):
    if not request.series and not request.number:
        return True
    title = _compact(item.title)
    code = item.source_id.casefold()
    number = request.number
    if request.site == "atcoder":
        found = re.fullmatch(r"(abc|arc|agc|ahc)0*(\d+)", code)
        if found:
            return found[1] == request.series and (not number or found[2] == number)
        found = _AT_TITLE.search(title)
        return bool(found and ATCODER[request.series].casefold() == found[1] and (not number or found[2] == number))
    if request.site == "codeforces":
        if request.series in ("", "id") and number and code == number:
            return True
        found = _CF_ROUND.search(title)
        if not found or request.series == "id" or bool(found[1]) != (request.series == "edu"):
            return False
        return not number or found[2] == number
    found = _NOWCODER.search(title)
    return bool(found and found[1] == request.series and (not number or found[2] == number))


def _choices(events, request, now):
    window = contest_window(request.day, now, include_finished=True)
    date = _DATE.fullmatch(request.day)

    def in_period(row):
        if date:
            # Match the supplied month and day, even across the New Year.
            start = timezone.localdate(row.start_time)
            return (
                (not date[1] or start.year == int(date[1]))
                and start.month == int(date[2]) and start.day == int(date[3])
            )
        return row.start_time < window.until and row.end_time > window.start

    if request.site:
        events = events.filter(source_site=request.site)
    if request.number:
        # A site's contest ID and the round printed in the title may differ.
        events = events.filter(Q(title__contains=request.number) | Q(source_id__contains=request.number))
    elif request.first:
        events = events.filter(start_time__gt=now)
    elif not request.day:
        events = events.filter(end_time__gt=now)
    if request.day and not date and not request.number:
        events = events.filter(start_time__lt=window.until, end_time__gt=window.start)
    limit = 1 if request.first and not request.number else 3
    matches = []
    for row in events.order_by("start_time", "pk").iterator(chunk_size=32):
        if date and not request.number and not in_period(row):
            continue
        if _matches(row, request):
            matches.append(row)
            if len(matches) == limit:
                break
    notice = ""
    if request.number and request.day and matches:
        in_window = [row for row in matches if in_period(row)]
        if in_window:
            matches = in_window
        else:
            notice = f"实际赛程不在{request.day if date else window.label}的时段内。请核对下方的场次和日期。"
    if not matches:
        notice = "当前赛历暂未收录符合条件的场次。请核对平台、场次编号或日期。"
    elif len(matches) > 1:
        notice = "有多个匹配的场次，请核对赛名和组别。" if request.number else "按开赛时间列出，最多显示三场。"
    return matches, notice


def event_period(event, now):
    start = timezone.localtime(event.start_time)
    end = timezone.localtime(event.end_time)
    end_label = end.strftime("%H:%M" if start.date() == end.date() else "%Y-%m-%d %H:%M")
    state = "已结束" if now >= end else "进行中" if now >= start else "未开始"
    return f"{start:%Y-%m-%d %H:%M} – {end_label} · {state}"


def _context_id(path, key):
    try:
        parts = urlsplit(path)
        params = parse_qs(parts.query, max_num_fields=6)
    except ValueError:
        return None
    if parts.scheme or parts.netloc or parts.path != "/competitions" or params.get("tab") != [key]:
        return None
    ids = params.get("event") or []
    return int(ids[0]) if len(ids) == 1 and re.fullmatch(r"[1-9]\d{0,17}", ids[0]) else None


def calendar_answer(question, *, current_path=""):
    if not question or len(question) > 90:
        return None
    text = _compact(question)
    context = bool(current_path and re.fullmatch(r"(?:这场|本场|这场比赛|这个比赛)" + _WHEN.pattern, text))
    request = None if context else _request(text)
    if not (context or request):
        return None
    key = calendar_key()
    if not key:
        return {"kind": "navigation", "title": "知识库首页", "text": "线上赛历暂未开放。", "url": "/"}
    now = timezone.now()
    events = filter_visible_competition_calendar_events(
        Event.objects.only("id", "title", "source_site", "source_id", "start_time", "end_time", "url"), now=now,
    ).filter(end_time__gt=F("start_time"))
    if context:
        pk = _context_id(current_path, key)
        if not pk:
            return None
        rows = list(events.filter(pk=pk))
        notice = "" if rows else "这场比赛已不在公开赛历中，请重新查找。"
    else:
        rows, notice = _choices(events, request, now)
    links = [
        {
            "id": item.pk, "title": item.title, "site": item.get_source_site_display(),
            "source_site": item.source_site, "source_id": item.source_id, "official_url": item.url,
            "start_time": item.start_time.isoformat(), "end_time": item.end_time.isoformat(),
            "url": calendar_url(key, item),
        }
        for item in rows
    ]
    lines = [notice] if notice else []
    lines.extend(f"{event.title}\n北京时间 {event_period(event, now)}" for event in rows)
    return {
        "kind": "calendar", "title": "线上赛历", "text": "\n".join(lines),
        "notice": notice, "events": links, "url": links[0]["url"] if len(links) == 1 else calendar_url(key),
    }
