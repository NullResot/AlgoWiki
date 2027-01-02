"""Distinguish public standings and reports from practice links.

The evidence and withdrawal rules are in docs/research/contest-references.md.
"""

import re
import unicodedata
from dataclasses import dataclass

from .practice_search import practice_query, public_station_names


@dataclass(frozen=True, slots=True)
class ArchiveReference:
    station: str
    series: str
    stage: str
    date: str
    season: str
    organizer: str
    original_note: str
    kind: str
    label: str
    url: str
    explanation: str
    original_title: str = ""
    scoreboard: str = ""

    def matches(self, row):
        return (
            row.year == int(self.date[:4]) and str(row.event_date) == self.date
            and row.event_date_text == self.date and row.source_section == self.season
            and row.short_name == self.station and row.official_name == (self.original_title or self.station)
            and row.series == self.series and row.stage == self.stage
            and row.organizer == self.organizer and row.practice_links_note == self.original_note
            and row.official_url == self.scoreboard
            and (bool(self.scoreboard) or row.practice_links == [])
        )


REFERENCES = {
    "icpc-d0fae827f0976018": ArchiveReference(
        "香港", "icpc", "regional", "2018-11-18", "2018.9-2019 赛季 43th", "", "2018-11-18",
        "standings", "ICPC 官方成绩", "https://icpc.global/regionals/finder/Hong-Kong-City-2019/standings",
        "官方成绩页标题为 2018 年香港区域赛，网址中使用 2019 赛季编号。",
    ),
    "ccpc-58b32662cc0316fe": ArchiveReference(
        "秦皇岛", "ccpc", "regional", "2018-09-28", "2018.9-2019 赛季 4th", "东北大学秦皇岛分校", "待补充",
        "report", "东北大学赛事报道", "https://cxzx.neu.edu.cn/2018/1030/c1508a29728/pagem.htm",
        "据东北大学报道，第四届 CCPC 秦皇岛站于 9 月 27 日至 28 日举行。",
    ),
    "icpc-5801e548aee351e8": ArchiveReference(
        "香港预选赛", "icpc", "network", "2017-09-10", "2017.9-2018 赛季 42th", "", "【HDU，页面疑似被隐藏】",
        "review", "主办方说明", "https://pclub.comp.polyu.edu.hk/acm/acmicpc2017.html",
        "2017 年香港区域赛主办方写明当届没有线上预选赛。原记录与该说明不符，暂无法确认对应场次。",
    ),
}

# Separate the submitted event date from the day the scored round ran.
# A contributor may update an unrelated external link without changing either.
DATE_REFERENCES = {
    "provincial_invitational-83b6ce722869c88c": ArchiveReference(
        "河南", "ccpc", "provincial", "2023-05-05", "2022-2023 赛季", "", "待补充",
        "report", "参赛高校报道", "https://www.zbu.edu.cn/xgxy/2023/0510/c238a27455/pagem.htm",
        "原记录为 5 月 5 日。正式赛榜单与参赛高校报道均为 2023 年 5 月 7 日。",
        original_title="2023 CCPC Henan Provincial Collegiate Programming Contest",
        scoreboard="https://board.xcpcio.com/provincial-contest/2023/henan",
    ),
    "provincial_invitational-a4918445654d4a96": ArchiveReference(
        "广东邀请赛", "ccpc", "invitational", "2022-06-26", "2021-2022 赛季", "", "待补充",
        "report", "华南师大报道", "https://news.scnu.edu.cn/51451",
        "原记录为 6 月 26 日。正式赛榜单和承办方报道的日期为 2022 年 6 月 5 日。",
        original_title="“小马智行杯“第十九届广东省大学生程序设计竞赛\n同时也被称呼为\n中国大学生程序设计大赛广东省赛",
        scoreboard="https://board.xcpcio.com/provincial-contest/2022/guangdong",
    ),
    "icpc-3d4e6a1940f45ce7": ArchiveReference(
        "昆明", "icpc", "regional", "2022-04-16", "2021.9-2022 赛季 46th", "在线-昆明理工大学", "待补充",
        "report", "昆明理工大学报道", "https://www.kmust.edu.cn/info/1011/43287.htm",
        "赛期为 2022 年 4 月 16 日至 17 日。原记录是首日，正式赛榜单日期为 4 月 17 日。",
        original_title="第46届ICPC亚洲区域赛（昆明）",
        scoreboard="https://board.xcpcio.com/icpc/46th/kunming",
    ),
}

REFERENCE_KINDS = ("standings", "report", "review")
_BOARD = re.compile(r"https://board\.xcpcio\.com/(?:icpc|ccpc|provincial-contest)/[^\s?#\\]+")
_KEYWORDS = {
    "standings": ("成绩榜单", "比赛榜单", "成绩榜", "排名榜", "榜单", "排名表"),
    "report": ("赛事报道", "比赛报道", "校方报道", "报道"),
    "review": ("资料待核对", "待核对", "待核实"),
}


def reference_for(row):
    if _BOARD.fullmatch(row.official_url or ""):
        result = {"kind": "standings", "label": "XCPCIO 榜单", "url": row.official_url}
        details = DATE_REFERENCES.get(row.source_key)
        if details and details.matches(row):
            result.update(
                report={"label": details.label, "url": details.url},
                explanation=details.explanation, checked_on="2027-01-02",
            )
        return result
    entry = REFERENCES.get(row.source_key)
    if entry and entry.matches(row):
        return {
            "kind": entry.kind, "label": entry.label, "url": entry.url,
            "explanation": entry.explanation, "checked_on": "2027-01-02",
        }
    return None


def reference_intent(query):
    for kind, words in _KEYWORDS.items():
        if any(word in query for word in words):
            return kind
    return ""


def _filter_reference(queryset, kind):
    """Check the original fields before pagination on both SQLite and MySQL."""
    candidates = queryset.select_related(None).prefetch_related(None).order_by()
    extra = candidates.filter(source_key__in=REFERENCES.keys() | DATE_REFERENCES.keys())
    ids = {
        row.pk for row in extra
        if (source := reference_for(row)) and (
            source["kind"] == kind or (kind == "report" and source.get("report"))
        )
    }
    if kind == "standings":
        boards = candidates.filter(official_url__startswith="https://board.xcpcio.com/")
        ids.update(pk for pk, url in boards.values_list("pk", "official_url") if _BOARD.fullmatch(url))
    return queryset.filter(pk__in=ids)


def contest_catalog(queryset, search="", reference=""):
    """Apply the same station and source filters in REST, site search and MCP."""
    text = unicodedata.normalize("NFKC", (search or "")[:120]).strip()
    kind = reference_intent(text)
    if kind:
        for word in _KEYWORDS[kind]:
            if text.endswith(word):
                prefix = text.removesuffix(word).strip().removesuffix("的")
                if not prefix or public_station_names(prefix) or re.search(r"20\d\d|[ic]cpc", prefix, re.I):
                    text = prefix
                    if reference in REFERENCE_KINDS and reference != kind:
                        return queryset.none()
                    reference = kind
                break
    if text:
        queryset = queryset.filter(practice_query(text))
    if reference in REFERENCE_KINDS:
        return _filter_reference(queryset, reference)
    return queryset
