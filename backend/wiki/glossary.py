"""Exact public glossary matches shared by the reader's search and assistant."""

import re
import unicodedata
from dataclasses import dataclass

from .models import Article


@dataclass(frozen=True, slots=True)
class Definition:
    article_id: int
    title: str
    term: str
    description: str


_LABEL = r"[A-Za-z0-9\u4e00-\u9fff+%/]{1,20}"
_QUESTION = re.compile(
    r"(?:请问|想问一下|能问下|请教一下|请教下|问一下)?"
    r"(?:(?:群里|群友|大家|队友|学长|学姐|同学|教练)?(?:经常|总|常)?(?:说的|提到的|聊的|发的))?"
    rf"(?:(?:什么是|啥叫|啥是|什么叫|怎么理解)(?P<after>{_LABEL})|"
    rf"(?P<before>{_LABEL}?)(?:是?什么意思|是?啥意思|是什么|指什么|是啥|的?全称(?:是什么)?|怎么理解))"
    r"(?:呀|啊|呢|吗)?"
)
_QUOTES = str.maketrans("", "", "“”‘’「」『』\"'")
_OTHER_INTENT = re.compile(r"为什么|为啥|区别|报名|赛制|怎么做|提交|代码|题解|[?;。!\n]")


def term_from_query(query):
    text = unicodedata.normalize("NFKC", query).strip().strip("。，！,?!？. ")
    if not text or len(text) > 64:
        return ""
    # Only the final, explicit question may follow a conversational preface.
    # Do not mine isolated acronyms from multi-part questions or code.
    if _OTHER_INTENT.search(text):
        return ""
    compact = re.sub(r"\s+", "", text.translate(_QUOTES))
    match = _QUESTION.fullmatch(re.split("[,:]", compact)[-1])
    if match:
        text = match["before"] or match["after"]
    else:
        text = text.translate(_QUOTES)
        if not re.fullmatch(_LABEL, text):
            return ""
    if text.isdecimal() or not any(c.isalpha() for c in text):
        return ""
    return text.casefold()


def _cell_text(value):
    value = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", value)
    return value.replace(r"\|", "|").strip(" *\x60")


def _find_row(markdown, key):
    # Only read rows in a glossary table, never literal examples in code fences.
    fence = header = ""
    in_table = False
    for line in markdown.splitlines():
        line = line.strip()
        if fence:
            if line.startswith(fence) and not line.strip(fence[0]):
                fence = ""
            continue
        marker = re.match(r"(\x60{3,}|~{3,})", line)
        if marker:
            fence = marker[1]
        if not line.startswith("|"):
            header, in_table = "", False
            continue
        cells = [_cell_text(c) for c in re.split(r"(?<!\\)\|", line.strip("|"))]
        if not in_table:
            if header and len(cells) > 1 and all(re.fullmatch(r":?-+:?", c) for c in cells):
                in_table = True
            header = cells[0] if cells[0] in {"缩写", "术语", "黑话"} else ""
            continue
        if unicodedata.normalize("NFKC", cells[0]).casefold() == key:
            description = " · ".join(c for c in cells[1:] if c)
            if description:
                return cells[0], description[:320]
    return None


def lookup_definition(query):
    key = term_from_query(query)
    if not key:
        return None
    # Use the current published revision. Do not cache a withdrawn definition.
    articles = (
        Article.objects.filter(
            status=Article.Status.PUBLISHED,
            category__is_visible=True,
            category__slug="xcpc-common-terms",
        )
        .values("id", "title", "content_md")
        .order_by("display_order", "id")
    )
    for article in articles:
        row = _find_row(article["content_md"], key)
        if row:
            return Definition(article["id"], article["title"], *row)
    return None
