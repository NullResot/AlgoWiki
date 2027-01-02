"""Resolve competition formats against the relevant public Wiki section.

Do not infer a contest's format from a passing comparison inside an unrelated
article, or infer positive scoring rules from keywords inside a negation.
"""

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class FormatGuide:
    answer: str
    sections: tuple
    references: tuple = ()


_FORMATS = {
    "acm": "ACM 赛制先比通过题数，题数相同再比总用时。单题没有部分分，未通过的题不计罚时。",
    "oi": "OI 赛制通常在赛后评测，可以获得部分分。要留意比赛是否只评测最后一次提交。",
    "ioi": "IOI 赛制可以在比赛中看到评测反馈，按子任务计分。各子任务的计分方法以当届规则为准。",
}
_SOURCES = {
    "icpc": ("ICPC 北美 ECNA 赛区计分说明", "https://ec.na.icpc.global/rules-info/"),
    "ccpc": ("第六届 CCPC 总决赛规则", "https://final.ccpc.io/rules/"),
}
_TERMS = re.compile(r"(?<![a-z0-9_])(icpc|ccpc|xcpc|acm|ioi|oi|noi|noip|codeforces|cf|atcoder)(?![a-z0-9_])")
_LABEL = re.compile(r"(?<![a-z0-9_])(ioi|oi|acm|icpc)\s*赛制")
_PENALTY = re.compile(
    r"(?:请问|请|帮我|能不能|可以)?(?:讲讲|说说|解释一下|介绍一下)?"
    r"(?:什么是罚时|罚时(?:的)?(?:规则|是什么|是什么意思|怎么(?:算|计算))?)"
    r"(?:吗|呢)?[?。]?"
)
_EVENTS = {
    "蓝桥杯": ("蓝桥杯", "蓝桥杯大赛"),
    "天梯赛": ("天梯赛", "团体程序设计天梯赛"),
    "百度之星": ("百度之星", "百度之星程序设计大赛"),
    "牛客多校": ("牛客多校", "牛客暑期多校"),
    "杭电多校": ("杭电多校", "杭电暑期多校"),
}


def _normalize(text):
    return unicodedata.normalize("NFKC", text).casefold()


def is_format_question(query):
    text = _normalize(query)
    if _PENALTY.fullmatch(text):
        return True
    if "赛制" in text or re.search(r"(?:oi|acm|ioi)\s*还是\s*(?:oi|acm|ioi)", text):
        return True
    return bool(
        re.search(r"罚时|部分分|判分|封榜|计分|排名规则", text)
        and (_TERMS.search(text) or "赛" in text or any(key in text for key in _EVENTS))
    )


def _titles(row):
    return [_normalize(part).strip() for part in re.split(r"\s*/\s*|[｜|]", row["title"])]


def _format_section(articles, name):
    # The last heading names the format. The paragraph itself may compare
    # multiple systems and can contain terms such as “不存在部分分”.
    for row in articles:
        titles = _titles(row)
        label = _LABEL.match(titles[-1])
        if label and "赛制" in titles and label[1] in (("acm", "icpc") if name == "acm" else (name,)):
            return row
    return None


def _event_guide(articles, name):
    for row in articles:
        if not set(_titles(row)).intersection(_EVENTS[name]):
            continue
        body = _normalize(row["text"])
        declaration = re.search(
            r"(?:采用(?:的是)?|赛制为|遵循)(?:经典的)?\s*(?:个人|团队)?\s*(ioi|oi|acm|icpc)\s*赛制", body
        )
        if not declaration or re.search(r"(?:不|未|非|不再|不是|没有)\s*$", body[:declaration.start()]):
            continue
        label = declaration[1].upper()
        answer = f"按站内赛事介绍，{name}采用 {label} 赛制。"
        if label == "OI" and re.search(r"(?:根据|按|取)最后一次提交判分", body):
            answer += "文中说明按最后一次提交判分。"
        return FormatGuide(answer + "请再核对当届、对应组别的竞赛规程。", (row,))
    return None


def _platform_guide(articles, platform):
    for row in articles:
        parts = _titles(row)
        if platform not in parts:
            continue
        text = _normalize(row["text"])
        if platform == "codeforces" and "div" in text and "赛制" in text:
            return FormatGuide(
                "Codeforces 不同组别的计分方式有差别。请先看比赛名中的 Div. 和比赛类型，再核对该场公告中的计分规则。",
                (row,),
            )
        if platform == "atcoder" and parts[-1] == "比赛页面" and "罚时" in text:
            return FormatGuide(
                "站内 AtCoder 指南介绍了按得分和用时排名的例子。具体场次请查看比赛页面的计分和罚时规则。",
                (row,),
            )
    return None


def format_guide(query, *, current_path, corpus):
    text = _normalize(query)
    terms = set(_TERMS.findall(text))
    articles = [row for row in corpus if row["source_type"] == "article"]
    events = {name for name, aliases in _EVENTS.items() if any(alias in text for alias in aliases)}
    platforms = terms & {"cf", "codeforces", "atcoder"}
    families = terms & {"icpc", "ccpc", "xcpc"}
    olympiads = terms & {"noi", "noip"}
    if sum(map(bool, (events, platforms, families, olympiads))) > 1 or len(events) > 1:
        return None
    if "封榜" in text:
        # The time at which the scoreboard freezes belongs to a specific event.
        return None
    if events:
        return _event_guide(articles, next(iter(events)))
    if platforms:
        if "atcoder" in platforms and len(platforms) > 1:
            return None
        return _platform_guide(articles, "atcoder" if "atcoder" in platforms else "codeforces")

    if families:
        row = _format_section(articles, "acm")
        if not row:
            return None
        name = "XCPC" if "xcpc" in families else "、".join(sorted(term.upper() for term in families))
        refs = ("icpc", "ccpc") if "xcpc" in families else tuple(sorted(families))
        return FormatGuide(
            f"{name} 通常采用 ACM 赛制。" + _FORMATS["acm"].removeprefix("ACM 赛制")
            + "各站的具体罚时规则请核对当届规程。",
            (row,), tuple(_SOURCES[key] for key in refs),
        )

    if _PENALTY.fullmatch(text):
        row = _format_section(articles, "acm")
        if row:
            return FormatGuide(
                "以 ICPC 为例，先比通过题数。通过题数相同时，比较已通过各题的用时和加罚时间之和。"
                "没有通过的题不计罚时，哪些提交会加罚请核对当届规则。",
                (row,), (_SOURCES["icpc"],),
            )
        return None
    if olympiads:
        terms.add("oi")
    requested = [key for key in _FORMATS if key in terms]
    if not requested:
        # Only accept a contextual question for a specifically opened event
        # article. An arbitrary page title supplied by a client is not evidence.
        if re.fullmatch(r"(?:请问)?(?:这场比赛|这项比赛|这个比赛|这篇文章|当前比赛|本场比赛)(?:的)?(?:采用|是|属于)?什么赛制[?。]?", text):
            page = current_path.split("?", 1)[0]
            matching = [r for r in articles if r["url"].split("#", 1)[0] == page]
            for name in _EVENTS:
                guide = _event_guide(matching, name)
                if guide:
                    return guide
        return None
    # A format named in a question is not evidence that an unknown event uses it.
    if re.search(r"杯|锦标赛|校赛|邀请赛|选拔赛|新生赛|这场|这项|本次|采用|属于", text):
        return None
    selections = [_format_section(articles, key) for key in requested]
    if not all(selections):
        return None
    prefix = ""
    if olympiads:
        oi = selections[requested.index("oi")]
        if not olympiads <= set(_TERMS.findall(_normalize(oi["text"]))):
            return None
        names = "、".join(sorted(name.upper() for name in olympiads))
        prefix = f"站内将 {names} 列为 OI 赛制的例子。"
    return FormatGuide(
        prefix + "\n".join(_FORMATS[key] for key in requested), tuple(selections),
        (_SOURCES["icpc"],) if "acm" in requested else (),
    )
