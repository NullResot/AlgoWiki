"""High-confidence navigation for a student asking in their own words.

These guides only use public content and links. They never inspect the viewer's records.
"""

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from urllib.parse import urlencode

from django.utils import timezone

from .contest_references import contest_catalog, reference_intent
from .glossary import lookup_definition
from .models import CompetitionPracticeLink, CompetitionZoneSection
from .practice_display import present_practice
from .practice_search import STAGE_WORDS, public_station_names, split_season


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
        return Guide("知识库首页", "/", f"「{title}」暂未开放。可回到首页查看其他资料。")
    tab = section["key"] if section else view
    return Guide(title, "/competitions?" + urlencode({"tab": tab, **filters}), answer)


def _practice_guide(text, question):
    if mentions(
        text, "补签", "给代码", "代码报错", "题解", "证明", "思路", "怎么解", "怎么做这题", "提示", "求助"
    ):
        return None
    if mentions(text, "原题", "题面", "找出处") and not mentions(text, "补题", "真题"):
        return None
    if mentions(text, "遇到", "卡在") and not mentions(text, "链接", "去哪补", "题库"):
        return None
    source_kind = reference_intent(text)
    if source_kind and not (public_station_names(question) or re.search(r"20[0-9]{2}|icpc|ccpc|历年赛事", text)):
        source_kind = ""
    request = source_kind or mentions(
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
        "往届赛站",
        "赛站资料",
        "历年赛事",
        "往届赛事",
        "往年比赛",
    )
    if not request:
        return None
    if mentions(
        text, "我的进度", "我的复盘", "补题记录", "补题进度", "我标的", "上次标的", "我的待补", "记过的"
    ):
        return Guide(
            "我的收藏",
            "/profile/stars",
            "已保存的场次在「我的收藏 → 收藏的赛事资料」。游客收藏保存在原浏览器，登录后可选择导入。",
        )
    if mentions(text, "申请", "投稿", "提交链接", "补充链接"):
        if mentions(text, "审核", "进度", "状态", "在哪看"):
            return Guide(
                "赛事投稿",
                "/profile/learning",
                "到「赛事投稿」找自己提交的赛事资料、赛程或公告，可以查看审核状态和意见。",
            )
        return _section(
            "practice",
            "历年赛事",
            "先查赛站。已有场次可以在详情提交修改，新场次请点「提交新场次」。审核后才会更新公开资料。",
        )

    season, remainder = split_season(question)
    years = set(re.findall(r"(?<!\d)20\d{2}(?!\d)", remainder))
    series = {key for key in ("icpc", "ccpc") if key in text}
    # Preserve word boundaries for English stations. Links only use names from
    # the public dictionary or catalog, not arbitrary text from the question.
    stations = public_station_names(remainder)
    if len(stations) == 1:
        location = next(iter(stations))
    else:
        names = CompetitionPracticeLink.objects.order_by().values_list("short_name", flat=True).distinct()
        aliases = {
            re.sub(r"(?:邀请赛|预选赛|区域赛|站)$", "", re.sub(r"^20\d\d", "", name)).strip() for name in names
        }
        places = sorted(
            {x for x in aliases if len(x) >= 2 and x.casefold() in text} | stations,
            key=lambda x: (-len(x), x),
        )
        location = places[0] if places and all(place in places[0] for place in places) else ""
    if not location and "题库" in text and "补" not in text and not (years or series or season):
        return None

    filters = {}
    search = location
    if len(series) == 1:
        filters["series"] = next(iter(series))
    if len(years) == 1:
        filters["year"] = next(iter(years))
    for phrase, value in STAGE_WORDS.items():
        if phrase in text:
            if phrase == "省赛" and location in stations:
                search += phrase
            else:
                filters["stage"] = value
            break
    matches = CompetitionPracticeLink.objects.filter(**filters)
    if season or search:
        filters["search"] = " ".join(part for part in (season, search) if part)
    if source_kind:
        filters["reference"] = source_kind
    unfiltered = matches
    matches = contest_catalog(unfiltered, filters.get("search"), source_kind)

    if not filters:
        if "找不到" in text:
            return _section(
                "practice",
                "历年赛事",
                "清空年份和赛事筛选，改用城市名搜索。展开赛名可核对原始资料，缺少出处时可提交补充。",
            )
        return _section(
            "practice",
            "历年赛事",
            "打开「历年赛事」，输入年份和赛站名。展开场次可核对原始资料，点「收藏」可留着下次查看。",
        )
    if location:
        if "昨天" in text:
            matches = matches.filter(event_date=timezone.localdate() - timedelta(days=1))
        rows = list(matches.order_by("-year", "-id")[:2])
        if not rows and source_kind in ("standings", "report") and len(years) == 1 and "昨天" not in text:
            # A disputed date is not a reason to substitute another contest or year.
            disputed = contest_catalog(unfiltered, filters.get("search"), "review")
            rows = list(disputed.order_by("-year", "-id")[:2])
        if not rows:
            return _section(
                "practice",
                "历年赛事",
                f"暂未找到符合这些条件的{location}场次。先按赛站检索，再核对年份、日期和赛制。",
                search=location,
            )
        if len(rows) == 1 and len(years) <= 1 and len(series) <= 1:
            row = rows[0]
            display = present_practice(row)
            label = f"{row.year} {row.series.upper()} {display.get('title', row.short_name)}"
            reference = display.get("reference")
            if reference and reference["kind"] == "review":
                note = "这条资料待核对。" + reference["explanation"]
            elif reference:
                source = reference.get("report", reference) if source_kind == "report" else reference
                note = reference.get("explanation", "") + f"在详情里点「{source['label']}」可核对来源。"
            elif display["links"]:
                note = "展开场次查看资料来源和外部链接，也可以收藏该场。"
            else:
                note = "这场还没有题库链接。可在场次详情查看原始资料或提交补充。"
            return _section("practice", "历年赛事", f"找到「{label}」。{note}", practice=row.id)
    return _section(
        "practice",
        "历年赛事",
        "已按可识别的条件筛选。请核对年份与赛站，可按资料来源进一步筛选。",
        **filters,
    )


def _glossary_entry(question):
    match = lookup_definition(question)
    if not match:
        return None
    label = match.term.upper() if match.term.isascii() and match.term.isalpha() else match.term
    target = f"/wiki/{match.article_id}?" + urlencode({"term": match.term})
    return Guide(match.title, target, f"{label} 指 {match.description}")


def _bookmarks_guide():
    return Guide(
        "我的收藏", "/bookmarks",
        "游客在公开文章旁点「本机收藏」，在原浏览器打开「本机收藏」找回文章和赛事。"
        "登录后在「我的收藏」勾选要导入的记录，确认账号后再导入。共用电脑时只选自己的收藏。",
    )


def site_direction(question):
    """Short, unambiguous site actions also useful on the search page."""
    text = re.sub(r"[\s，。！？、,.?!]+", "", unicodedata.normalize("NFKC", question).casefold())
    if len(text) > 90:
        return None
    if re.fullmatch(
        r"(?:请问)?(?:我|我的)?(?:刚|刚才|之前|上次)?(?:提交|投|投稿|补充|修改)(?:过|了)?的?"
        r"(?:比赛资料|赛事资料|赛事公告|赛事链接|比赛链接|赛程|赛事投稿)"
        r"(?:的)?(?:审核进度|审核状态|审核结果|审核意见|进度|通过了没有|有没有通过|审核通过了吗)?"
        r"(?:去哪|哪里|在哪里|在哪|怎么|如何)(?:查|查看|看|找到|找)(?:我的)?(?:审核进度|审核状态|审核结果|审核意见|进度)?(?:呢|到)?", text,
    ) or text in {"我的赛事投稿", "赛事投稿", "赛事投稿在哪", "赛事投稿进度", "怎么看我的赛事投稿", "我的赛事投稿在哪看"}:
        return Guide(
            "我的赛事投稿", "/profile/learning",
            "登录后在「个人中心 → 赛事投稿」查看自己的审核结果和意见。已通过的场次可点「查看已发布资料」。",
        )
    if re.fullmatch(
        r"(?:我|我的)?(?:上次|刚才|之前|本机)?收藏(?:过)?的(?:比赛|赛事|赛站|场次)(?:资料)?"
        r"(?:在|去)?(?:哪儿|哪里|哪|怎么|如何)(?:找|看|查|查看|找回)?(?:呢|了)?", text,
    ) or re.fullmatch(r"(?:我的)?(?:赛事|比赛)收藏夹(?:在哪儿?|在哪里|怎么找)?", text) or text in {
        "我的赛事收藏", "我的比赛收藏",
    }:
        return Guide(
            "我的收藏", "/profile/stars",
            "登录后打开「个人中心 → 我的收藏」。游客在原浏览器的首页点「本机收藏」查看。",
        )
    if re.fullmatch(
        r"(?:请问)?(?:哪找|怎么找|如何找回|想找|在哪看|去哪看)?(?:我|我的)?(?:上次|刚才|之前|昨天)?"
        r"(?:本机|游客|文章|wiki)?收藏(?:夹|过)?(?:的(?:wiki)?(?:文章|资料|条目))?"
        r"(?:(?:在|去)?(?:哪儿|哪里|哪|怎么|如何)(?:找|看|查|查看|找回|导入)?)?(?:呢|了)?", text,
    ) or re.fullmatch(
        r"(?:请问)?(?:游客|不登录|没登录|未登录|登录后|换电脑了)?(?:可以|能|怎么|如何)(?:收藏(?:wiki)?文章|导入(?:本机|游客)收藏|本机收藏)(?:吗|呢)?",
        text,
    ) or text in {"没登录能收藏吗", "游客能收藏吗", "未登录能收藏吗"}:
        return _bookmarks_guide()
    if re.fullmatch(
        r"(?:请问)?(?:在)?(?:algowiki|这里|本站|这个网站|这个站|这个平台)"
        r"(?:(?:能不能|可不可以|能|可以|支持|怎么|如何|在哪|是否支持)(?:提交代码|交代码|判题|做题|刷题)|(?:是|是不是)oj)"
        r"(?:吗|么|啊|呢)?", text,
    ) or re.fullmatch(
        r"(?:请问)?(?:现在)?(?:能|可以|能不能|可不可以)在(?:algowiki|本站|这里|这个网站)上?"
        r"(?:提交代码|交代码|刷题|做题|判题)(?:吗|么|呢)?", text
    ) or text in {"在哪提交代码", "哪里提交代码", "怎么在本站提交代码", "在这里怎么做题", "帮我判题"}:
        return Guide(
            "AlgoWiki 的用途", "/",
            "AlgoWiki 提供竞赛知识、参赛经验和赛事资料。代码提交与判题请前往原比赛平台。这里可以查赛制、术语和赛程。",
        )
    if re.fullmatch(
        r"(?:请问)?(?:怎么|怎样|如何)(?:把|将)?(?:比赛时间|比赛|线上赛|赛程)(?:导入|加入|加到|保存到)(?:手机|系统|我的)?日历", text,
    ):
        return _section(
            "calendar", "线上赛历",
            "在未结束的比赛旁点「加到日历」，用手机或电脑的日历打开下载的 .ics 文件。比赛改期后请核对主办方通知。",
        )
    if text in {"github", "github仓库", "项目仓库", "开源地址", "项目源码", "给项目点星", "怎么给algowiki点赞"} or (
        "github" in text and mentions(text, "star", "点赞", "点星", "支持", "仓库在哪")
    ):
        return Guide(
            "在 GitHub 支持 AlgoWiki", "/#support-project",
            "首页点「去 GitHub 点 Star」会打开官方仓库 NullResot/AlgoWiki。登录 GitHub 后可自行点 Star。",
        )
    if re.fullmatch(r"(?:请问)?(?:本站|这里|今天|今日|每天)?(?:怎么|哪里|如何|在哪儿?|去哪儿?)?(?:打卡|签到)(?:在哪儿?|入口|啊|呀|呢)?", text):
        return Guide(
            "今日签到", "/pulse",
            "登录后在「今日话题」的共读区点「今日签到」，每天一次，按北京时间换日。无需绑定外站账号。",
        )
    if re.fullmatch(
        r"(?:我想|想|怎么|如何|怎样|新生怎么|大一怎么)(?:加入|进入?|参加)"
        r"(?:(?:我们|咱们)?学校的?|本校的?)?(?:acm|icpc|算法竞赛)?(?:校队|集训队)(?:啊|呀|呢)?",
        text,
    ):
        return Guide(
            "高校校队调研", "/school-surveys",
            "先搜自己的学校，了解校队招新和训练情况。调研来自社区，报名时间与选拔要求请核对本校当年的通知。",
        )
    return None


def student_guide(question):
    question = unicodedata.normalize("NFKC", question).casefold()
    text = re.sub(r"[\s，。！？、,.?!]+", "", question)
    if not text or len(text) > 100 or "\x60" in text:
        return None

    if mentions(text, "补签", "写一份", "帮我调", "请帮我写", "编译报错", "运行错误", "这段代码"):
        return None
    profile_guide = site_direction(question) or _account_guide(text)
    if profile_guide:
        return profile_guide
    return _learning_guide(text, question) or _glossary_entry(question)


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
    if "收藏" in text and mentions(text, "赛事", "比赛", "赛站", "场次"):
        return Guide(
            "收藏的赛事资料", "/profile/stars",
            "在「赛事资料 → 历年赛事」找到场次，点「收藏」。登录后可在「我的收藏」查看。游客收藏只保存在当前浏览器。",
        )
    if looking and mentions(text, "收藏的文章", "收藏的wiki", "文章收藏", "我的收藏", "收藏夹"):
        if not mentions(text, "外站", "洛谷", "codeforces", "atcoder", "牛客", "github", "浏览器收藏夹"):
            return _bookmarks_guide()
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
    if looking and mentions(text, "绑定cf", "cf绑定", "绑定codeforces", "codeforces绑定"):
        return Guide("Codeforces 绑定", "/profile/codeforces",
                     "浏览知识库和赛事资料无需绑定外站账号。已有绑定可在个人中心管理。请勿把密码或验证码告诉助手。")
    if mentions(text, "往期讨论", "以前的讨论", "历史讨论"):
        return Guide("每日讨论", "/moments/discussions", "在每日讨论中按日期浏览往期话题和公开的讨论内容。")
    if mentions(text, "每日挑战", "每日一题", "今日投票", "今日话题", "今日签到") and mentions(
        text, "参与", "参加", "开始", "打开", "签到在哪", "入口", "在哪", "怎么投"
    ):
        return Guide("今日话题", "/pulse", "今日话题可以参与讨论和投票，无需完成编程题。")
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
            "知识库首页",
            "/",
            "上次阅读保存在原浏览器。回首页点「上次阅读」继续。没有记录时可以按文章标题搜索，助手无法读取你本机的阅读记录。",
        )

    return None


def _learning_guide(text, question):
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
            "知识库首页",
            "/",
            "AlgoWiki 是大学生算法竞赛知识库。可以查术语、读参赛指南、看赛事资料，也可以和队友一起修订文章。",
        )

    practice = _practice_guide(text, question)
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
        "从哪篇",
        "先看什么",
        "看哪篇",
        "练啥",
        "如何开始",
    ):
        if not mentions(text, "循环", "语法", "会写代码"):
            return Guide(
                "新生入门",
                "/wiki?level=start",
                "先阅读「阶段任务」中适合初学者的章节。遇到陌生缩写时，可从 Wiki 目录切到「常见术语」。",
            )
    if "基础题单在哪" in text or "学习路线" in text or (
        mentions(text, "会写循环", "会循环", "学完循环", "学完语法", "语法基础", "会写代码", "会写for")
        and mentions(text, "练", "刷", "学什么", "学啥", "下一步", "从哪")
    ):
        return Guide(
            "学习路线",
            "/wiki?level=basics",
            "「阶段任务」中有适合已有语法基础的阅读建议。再看「关于训练」里的学习算法和算法路线两篇。",
        )
    if text in {"代码提交后显示wa怎么办", "wa怎么办", "提交wa了怎么办", "wa了怎么办", "答案错误怎么办"}:
        return Guide(
            "竞赛术语",
            "/wiki?category=xcpc-common-terms",
            "WA 是 Wrong Answer 的缩写，表示输出与评测要求不符。可以在常见术语里对照其他评测状态，具体判定以原平台为准。",
        )
    return None


@dataclass(frozen=True, slots=True)
class ContestWindow:
    label: str
    start: datetime
    until: datetime | None


def contest_window(text: str, now: datetime, *, include_finished=False) -> ContestWindow:
    """Calendar periods are half-open, in the site's Shanghai time zone."""
    today = timezone.localdate(now)

    def window(label, first, days, hour=0):
        start = timezone.make_aware(datetime.combine(first, time(hour)))
        end = timezone.make_aware(datetime.combine(first + timedelta(days=days), time.min))
        return ContestWindow(label, start if include_finished else max(start, now), end)

    if mentions(text, "明晚", "明天晚上"):
        return window("明晚", today + timedelta(days=1), 1, 18)
    if mentions(text, "今晚", "今天晚上"):
        return window("今晚", today, 1, 18)
    for label, offset in (("后天", 2), ("明天", 1), ("今天", 0), ("昨天", -1)):
        if label in text:
            return window(label, today + timedelta(days=offset), 1)
    monday = today - timedelta(days=today.weekday())
    weekday = re.search(r"([上本这下]?)(?:周|星期)([一二三四五六日天])", text)
    if weekday:
        index = "一二三四五六日".index(weekday[2].replace("天", "日"))
        weeks = {"上": -1, "下": 1}.get(weekday[1], 0)
        if not weekday[1] and index < today.weekday():
            weeks = 1
        return window(weekday[0], monday + timedelta(days=weeks * 7 + index), 1)
    if "周末" in text:
        weeks = 1 if mentions(text, "下周末", "下个周末") else -1 if "上周末" in text else 0
        return window(
            {-1: "上周末", 0: "本周末", 1: "下周末"}[weeks], monday + timedelta(days=weeks * 7 + 5), 2
        )
    if mentions(text, "上周", "上星期"):
        return window("上周", monday - timedelta(days=7), 7)
    if mentions(text, "下周", "下星期"):
        return window("下周", monday + timedelta(days=7), 7)
    if mentions(text, "本周", "这周", "这星期", "本星期"):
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
    if "atcoder" in text or re.search(r"(?<![a-z])(?:abc|arc|agc|ahc)(?![a-z])", text):
        sites.append("atcoder")
    if mentions(text, "牛客", "nowcoder"):
        sites.append("nowcoder")
    if mentions(text, "洛谷", "luogu"):
        sites.append("luogu")
    return sites
