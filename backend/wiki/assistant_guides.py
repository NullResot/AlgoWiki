"""High-confidence navigation for a student asking in their own words.

These guides only use public content and links. They never inspect the viewer's records.
"""

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from urllib.parse import urlencode

from django.utils import timezone

from .models import Article, CompetitionPracticeLink, CompetitionZoneSection
from .practice_display import present_practice
from .practice_search import practice_query, public_station_names


@dataclass(frozen=True, slots=True)
class Guide:
    title: str
    url: str
    answer: str


def mentions(text, *words):
    return any(word in text for word in words)


def _section(view, title, answer, **filters):
    section = (
        CompetitionZoneSection.objects.filter(
            target_type=CompetitionZoneSection.TargetType.BUILTIN,
            builtin_view=view,
        )
        .values("key", "is_visible")
        .first()
    )
    if section and not section["is_visible"]:
        return Guide("训练首页", "/", f"「{title}」暂未开放。可以先在训练首页选择其他练习。")
    tab = section["key"] if section else view
    return Guide(title, "/competitions?" + urlencode({"tab": tab, **filters}), answer)


def _practice_guide(text):
    if mentions(
        text, "补签", "给代码", "代码报错", "题解", "证明", "思路", "怎么解", "怎么做这题", "提示", "求助"
    ):
        return None
    if mentions(text, "原题", "题面", "找出处") and not mentions(text, "补题", "真题"):
        return None
    if mentions(text, "遇到", "卡在") and not mentions(text, "链接", "去哪补", "题库"):
        return None
    request = mentions(
        text,
        "补题",
        "去哪补",
        "在哪补",
        "哪里补",
        "哪儿补",
        "怎么补",
        "题库",
        "往年真题",
        "历年真题",
        "赛题链接",
        "练习链接",
        "找真题",
        "我的待补",
        "我的复盘",
    )
    if not request:
        return None
    if mentions(
        text, "我的进度", "我的复盘", "补题记录", "补题进度", "我标的", "上次标的", "我的待补", "记过的"
    ):
        return Guide(
            "学习记录",
            "/profile/learning",
            "自己的补题进度在「个人中心 → 学习记录」。游客标记保存在原浏览器，可从训练首页继续，登录后可选择导入。",
        )
    if mentions(text, "申请", "投稿", "提交链接", "补充链接"):
        if mentions(text, "审核", "进度", "状态", "在哪看"):
            return Guide(
                "赛事投稿",
                "/profile/learning",
                "到「学习记录」找自己提交的补题链接、赛程或公告，可以查看审核状态和意见。",
            )
        return _section(
            "practice",
            "历年补题",
            "先查赛站。已有场次可以在详情提交修改，新场次请点「提交新场次」。审核后才会更新公开资料。",
        )

    years = set(re.findall(r"(?<!\d)20\d{2}(?!\d)", text))
    series = {key for key in ("icpc", "ccpc") if key in text}
    # Match a station already in the public catalog. Never put the raw question in a link.
    names = CompetitionPracticeLink.objects.order_by().values_list("short_name", flat=True).distinct()
    aliases = {
        re.sub(r"(?:邀请赛|预选赛|区域赛|站)$", "", re.sub(r"^20\d\d", "", name)).strip() for name in names
    }
    stations = public_station_names(text)
    places = sorted(
        {x for x in aliases if len(x) >= 2 and x.casefold() in text and not (x.isascii() and stations)}
        | stations,
        key=lambda x: (-len(x), x),
    )
    location = places[0] if places and all(place in places[0] for place in places) else ""
    if not location and "题库" in text and "补" not in text and not (years or series):
        return None

    filters = {}
    matches = CompetitionPracticeLink.objects.all()
    if location:
        filters["search"] = location
        matches = matches.filter(practice_query(location))
    if len(series) == 1:
        filters["series"] = next(iter(series))
        matches = matches.filter(series=filters["series"])
    if len(years) == 1:
        filters["year"] = next(iter(years))
        matches = matches.filter(year=filters["year"])
    for phrase, value in (
        ("邀请赛", "invitational"),
        ("区域赛", "regional"),
        ("省赛", "provincial"),
        ("网络赛", "network"),
    ):
        if phrase in text:
            if location and phrase == "省赛" and location in stations:
                filters["search"] = location + phrase
                matches = matches.filter(practice_query(filters["search"]))
            else:
                filters["stage"] = value
                matches = matches.filter(stage=value)
            break

    if not filters:
        if "找不到" in text:
            return _section(
                "practice",
                "历年补题",
                "清空年份和赛事筛选，改用城市名搜索。没有题目链接时可在赛事详情查看官网或补充链接。",
            )
        return _section(
            "practice",
            "历年补题",
            "打开「历年补题」，输入赛站或年份。把比赛标为「待补」，点题库链接练习。重写并总结卡点后，再改为「已复盘」。",
        )
    if location:
        if "昨天" in text:
            matches = matches.filter(event_date=timezone.localdate() - timedelta(days=1))
        rows = list(matches.order_by("-year", "-id")[:2])
        if not rows:
            return _section(
                "practice",
                "历年补题",
                f"暂未找到符合这些条件的{location}场次。先按赛站检索，再核对年份、日期和赛制。",
                search=location,
            )
        if len(rows) == 1 and len(years) <= 1 and len(series) <= 1:
            row = rows[0]
            display = present_practice(row)
            label = f"{row.year} {row.series.upper()} {display.get('title', row.short_name)}"
            note = (
                "打开场次后选择题库，也可以先记为「待补」。"
                if display["links"]
                else "这场还没有题库链接。可在场次详情查看官网或提交补充。"
            )
            return _section("practice", "历年补题", f"找到「{label}」。{note}", practice=row.id)
    return _section(
        "practice",
        "历年补题",
        "已按可识别的条件筛选。请核对年份与赛站，勾选「含补题链接」可只看已收录题库的场次。",
        **filters,
    )


def _glossary_entry(question):
    if not mentions(
        question, "什么是", "是什么", "啥意思", "什么意思", "啥叫", "啥是", "是啥", "指什么", "全称"
    ):
        return None
    if mentions(question, "赛制", "题解", "怎么做", "为什么", "报名", "算法", "提交代码"):
        return None
    words = set(re.findall(r"[a-z][a-z0-9]{1,9}", question))
    if len(words) != 1:
        return None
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
        for line in article["content_md"].splitlines():
            if not line.strip().startswith("|"):
                continue
            cells = [cell.strip(" *\x60") for cell in line.strip().strip("|").split("|")]
            if len(cells) < 2 or cells[0].casefold() not in words:
                continue
            description = " ".join(part for part in cells[1:] if part)
            if description:
                return Guide(
                    article["title"], f"/wiki/{article['id']}", f"{cells[0].upper()} 指 {description[:320]}"
                )
    return None


def student_guide(question):
    text = re.sub(r"[\s，。！？、,.?!]+", "", unicodedata.normalize("NFKC", question).casefold())
    if not text or len(text) > 100 or "\x60" in text:
        return None

    if mentions(text, "补签", "写一份", "帮我调", "请帮我写", "编译报错", "运行错误", "这段代码"):
        return None
    profile_guide = _account_guide(text)
    if profile_guide:
        return profile_guide
    return _learning_guide(text) or _glossary_entry(question.casefold())


def _account_guide(text):
    looking = mentions(
        text,
        "怎么",
        "如何",
        "哪里",
        "哪个",
        "哪找",
        "在哪",
        "找不到",
        "想看",
        "想找",
        "翻翻",
        "找回",
        "入口",
        "去哪",
        "咋",
    )
    if looking and mentions(text, "动态", "帖子", "发的帖"):
        if mentions(text, "点过赞", "赞过", "点赞过", "我点赞", "点赞记录"):
            return Guide(
                "社区动态",
                "/moments",
                "目前没有独立的点赞列表。可在动态页按帖子内容或 ID 搜索。以后想留着复习，可以点收藏，再从「我的收藏」找回。",
            )
        if "收藏" in text:
            return Guide(
                "收藏的动态",
                "/moments?feed=favorites",
                "在动态页切换到「我的收藏」，或从个人中心的「我的收藏」进入。只能查看仍对你公开的动态。",
            )
    if looking and mentions(text, "收藏的文章", "收藏的wiki", "文章收藏", "我的收藏", "收藏夹"):
        return Guide(
            "我的收藏",
            "/profile/stars",
            "在个人中心打开「我的收藏」，可以查收藏的文章，也可以跳到收藏的动态。",
        )
    if not mentions(text, "问卷", "校队调研", "外站", "codeforces", "洛谷", "牛客", "atcoder") and mentions(
        text,
        "改学校",
        "修改学校",
        "换学校",
        "学校填错",
        "改昵称",
        "改头像",
        "换头像",
        "修改头像",
        "修改个人资料",
        "修改用户名",
    ):
        return Guide(
            "个人资料",
            "/profile",
            "到「个人中心 → 个人资料」，点「编辑资料」。改好学校、昵称或头像后点「保存」。",
        )
    if (
        looking
        and mentions(text, "校队", "学校", "高校")
        and mentions(text, "经费", "保研", "问卷", "调研", "训练条件")
    ):
        return Guide(
            "高校校队调研",
            "/school-surveys",
            "在校队调研里搜索学校，优先看已有问卷的结果。信息来自社区，具体政策请核对学校当年的公开文件。",
        )
    if looking and mentions(text, "验证邮箱", "绑定邮箱", "邮箱验证", "换邮箱", "修改邮箱", "邮箱绑定"):
        return Guide(
            "账号安全",
            "/profile/security?focus=email",
            "登录后找到「邮箱验证与修改」，填写自己的邮箱和当前密码。验证码只填在验证表单中，不要发给助手。",
        )
    if mentions(text, "忘记密码", "密码忘了", "找回密码", "重置密码") and not mentions(
        text, "codeforces", "cf", "洛谷", "牛客", "atcoder", "邮箱密码"
    ):
        return Guide(
            "找回密码",
            "/auth?mode=reset",
            "在「找回密码」里使用之前已验证的邮箱接收验证码。不要把登录密码或验证码发在聊天中。",
        )
    if mentions(text, "解绑", "解除绑定", "换绑") and mentions(text, "codeforces", "cf"):
        return Guide(
            "Codeforces 绑定",
            "/profile/codeforces",
            "进入个人中心的 Codeforces 绑定，阅读解除绑定后的转移冷却提示。请只在站内确认表单输入 AlgoWiki 密码，不要发在聊天里。",
        )
    if looking and (
        mentions(text, "绑定cf", "cf绑定", "绑定codeforces", "codeforces绑定")
        or ("每日挑战" in text and mentions(text, "参加", "参与", "开始", "进去", "入口", "在哪"))
    ):
        return Guide(
            "绑定 Codeforces",
            "/profile/codeforces",
            "登录后，在个人中心的 Codeforces 页面点「去绑定」。开始验证后，按提示在 10 分钟内重新通过 4A，再回站内验证。无需提供 Codeforces 密码。",
        )
    if looking and mentions(text, "反馈问题", "提交反馈", "提工单", "报告问题", "工单进度"):
        return Guide(
            "问题反馈",
            "/profile/feedback",
            "登录后打开「问题反馈」，写清所在页面、操作步骤和遇到的问题。请勿附带密码或验证码。",
        )
    if mentions(text, "上次", "之前", "刚刚") and mentions(
        text, "那篇", "读到", "看到哪", "读过", "继续看", "阅读记录"
    ):
        return Guide(
            "训练首页",
            "/",
            "上次阅读保存在原浏览器。回首页点「上次阅读」继续。没有记录时可以按文章标题搜索，助手无法读取你本机的阅读记录。",
        )

    return None


def _learning_guide(text):
    if mentions(text, "加到日历", "导入日历", "保存赛程", "加入日历", "导出日历"):
        return _section(
            "calendar",
            "线上赛历",
            "在比赛旁点「加到日历」，打开下载的 .ics 文件，在系统日历中确认时间并保存。比赛改期后请重新核对。",
        )
    if mentions(text, "赛事公告和赛程有什么区别", "赛事公告和赛事时刻表有什么区别"):
        return _section(
            "notice",
            "赛事公告",
            "查报名要求、资格和通知，选「赛事公告」。查线下赛站、时间和地点，选「线下赛程」。线上平台的比赛在「线上赛历」。",
        )
    if text in {"algowiki是做什么的", "algowiki是什么", "这个网站是干嘛的"}:
        return Guide(
            "训练首页",
            "/",
            "AlgoWiki 帮你找入门题单、比赛时间和往届真题。先按基础选择一个任务，或直接进入历年补题，记录复盘进度。",
        )

    practice = _practice_guide(text)
    if practice:
        return practice
    if (
        "二分" in text
        and mentions(text, "提示", "验证答案", "判定函数", "单调性")
        and not mentions(text, "完整代码", "写代码给我", "二分图", "二分匹配", "二分搜索树")
    ):
        return _section(
            "tricks",
            "解题技巧",
            "如果你在二分答案，先固定一个候选值，把“可行”写成一句能判断真假的话。把限制放宽一点，原来可行的方案还成立吗？先用两个相邻的值试一下。",
        )
    if mentions(
        text, "只会", "零基础", "刚入门", "刚进校队", "刚进集训队", "刚学", "新手", "萌新", "算法竞赛"
    ) and mentions(
        text,
        "怎么开始",
        "怎么入门",
        "怎么学",
        "第一题",
        "第一道题",
        "学啥",
        "学什么",
        "从哪",
        "先做什么",
        "练啥",
        "如何开始",
    ):
        if not mentions(text, "循环", "语法", "会写代码"):
            return Guide(
                "入门题单",
                "/training/start",
                "从入门题单的 A+B 开始。手算一组输入，再去洛谷提交代码。通过后，试试输入中有负数的情况。",
            )
    if "基础题单在哪" in text or (
        mentions(text, "会写循环", "会循环", "学完循环", "学完语法", "语法基础", "会写代码", "会写for")
        and mentions(text, "练", "刷", "学什么", "学啥", "下一步", "从哪")
    ):
        return Guide(
            "基础题单",
            "/training/basics",
            "先练计数。写循环前，想清楚遇到恰好相等的情况算不算。再练整数运算和按时间顺序模拟。",
        )
    if text in {"代码提交后显示wa怎么办", "wa怎么办", "提交wa了怎么办", "wa了怎么办", "答案错误怎么办"}:
        return Guide(
            "基础题单",
            "/training/basics",
            "WA 表示答案错误。先比对样例的行数和空格，删掉额外输出。然后自己造最小输入和刚好等于边界的输入，手算预期结果，找出程序第一次和预期不同的地方。",
        )
    return None


@dataclass(frozen=True, slots=True)
class ContestWindow:
    label: str
    start: datetime
    until: datetime | None


def contest_window(text: str, now: datetime) -> ContestWindow:
    """Calendar periods are half-open, in the site's Shanghai time zone."""
    today = timezone.localdate(now)

    def window(label, first, days, hour=0):
        start = timezone.make_aware(datetime.combine(first, time(hour)))
        end = timezone.make_aware(datetime.combine(first + timedelta(days=days), time.min))
        return ContestWindow(label, max(start, now), end)

    if mentions(text, "明晚", "明天晚上"):
        return window("明晚", today + timedelta(days=1), 1, 18)
    if mentions(text, "今晚", "今天晚上"):
        return window("今晚", today, 1, 18)
    for label, offset in (("后天", 2), ("明天", 1), ("今天", 0)):
        if label in text:
            return window(label, today + timedelta(days=offset), 1)
    monday = today - timedelta(days=today.weekday())
    if "周末" in text:
        next_week = mentions(text, "下周末", "下个周末")
        return window(
            "下周末" if next_week else "本周末", monday + timedelta(days=12 if next_week else 5), 2
        )
    if mentions(text, "下周", "下星期"):
        return window("下周", monday + timedelta(days=7), 7)
    if mentions(text, "本周", "这周", "这星期"):
        return window("本周", monday, 7)
    if "本月" in text:
        first = today.replace(day=1)
        following = (first + timedelta(days=32)).replace(day=1)
        return window("本月", first, (following - first).days)
    return ContestWindow("近期", now, None)


def calendar_sites(text):
    """Return only explicitly named platforms, keeping aliases as whole words."""
    sites = []
    if "codeforces" in text or re.search(r"(?<![a-z])cf(?![a-z])", text):
        sites.append("codeforces")
    if "atcoder" in text or re.search(r"(?<![a-z])(?:abc|arc|agc)(?![a-z])", text):
        sites.append("atcoder")
    if mentions(text, "牛客", "nowcoder"):
        sites.append("nowcoder")
    if mentions(text, "洛谷", "luogu"):
        sites.append("luogu")
    return sites
