"""Shared, bounded search across the published contest catalog."""

import re
import unicodedata

from django.db.models import Q


# Place spellings used in Chinese and English contest titles. Do not infer
# locations from arbitrary transliterations or the current user's school.
_PLACES = {
    "上海": "Shanghai", "北京": "Beijing", "西安": "Xi'an", "武汉": "Wuhan",
    "长春": "Changchun", "成都": "Chengdu", "沈阳": "Shenyang", "杭州": "Hangzhou",
    "哈尔滨": "Harbin", "合肥": "Hefei", "重庆": "Chongqing", "郑州": "Zhengzhou",
    "济南": "Jinan", "深圳": "Shenzhen", "南京": "Nanjing", "昆明": "Kunming",
    "秦皇岛": "Qinhuangdao", "南昌": "Nanchang", "桂林": "Guilin", "广州": "Guangzhou",
    "青岛": "Qingdao", "威海": "Weihai", "厦门": "Xiamen", "大连": "Dalian",
    "香港": "Hong Kong", "澳门": "Macau", "台湾": "Taiwan", "桃园": "Taoyuan",
    "台中": "Taichung", "广东": "Guangdong", "四川": "Sichuan", "贵州": "Guizhou",
    "江西": "Jiangxi", "河北": "Hebei", "河南": "Henan", "福建": "Fujian",
    "湖北": "Hubei", "湖南": "Hunan", "山西": "Shanxi", "陕西": "Shaanxi",
    "江苏": "Jiangsu", "浙江": "Zhejiang", "山东": "Shandong", "黑龙江": "Heilongjiang",
    "辽宁": "Liaoning", "吉林": "Jilin", "广西": "Guangxi", "安徽": "Anhui",
    "云南": "Yunnan", "天津": "Tianjin", "西宁": "Xining", "银川": "Yinchuan",
    "徐州": "Xuzhou", "焦作": "Jiaozuo", "宁夏": "Ningxia", "湘潭": "Xiangtan",
}
_STAGES = {
    "省赛": "provincial", "邀请赛": "invitational", "区域赛": "regional",
    "网络预选赛": "network", "网络赛": "network",
}
_ENGLISH = {name.casefold(): place for place, name in _PLACES.items()}
_ENGLISH.update({"xian": "西安", "hongkong": "香港"})
_PLACE_WORD = re.compile(
    r"(?<![a-z])(?:" + "|".join(map(re.escape, _ENGLISH)) + r")(?![a-z])", re.I
)
_FILTER = re.compile(r"((?<!\d)20[0-9]{2}(?!\d)年?|(?<![a-z])(?:icpc|ccpc)(?![a-z]))")
_SEPARATOR = re.compile(r"""[\s,.;:!?()\[\]{}<>"，。；：！？、/\\|+\-]+""")
_PRACTICE_WORDS = ("补题", "题库", "真题")


def _english_places(text):
    return [_ENGLISH[match.casefold()] for match in _PLACE_WORD.findall(text.replace("’", "'"))]


def public_station_names(text):
    """Only dictionary names may be added to an assistant link from free text."""
    return {name for name in _PLACES if name in text} | set(_english_places(text))


def practice_title(row):
    """Give compact imported identifiers a readable heading. Retain submitted fields."""
    name = row.short_name or row.official_name
    if re.search(r"[\u4e00-\u9fff]", name):
        return name
    title = row.official_name
    places = list(dict.fromkeys(_english_places(title)))
    if not places:
        return title if " " not in name and len(name) >= 28 and title else name
    if "Regional Contest" in title:
        return places[0] + "区域赛"
    if "Invitational" in title:
        labels = [places[0] + "邀请赛"]
        if len(places) == 2 and any(phrase in title for phrase in _provincial_titles(places[1])):
            labels.append(places[1] + "省赛")
        return " · ".join(labels)
    if "Provincial" in title:
        return " · ".join(places) + "省赛"
    return name


def _provincial_titles(name):
    return (
        f"{_PLACES[name]} Provincial Collegiate Programming Contest",
        f"{_PLACES[name]} Collegiate Programming Contest",
    )


def _station_query(term):
    term = re.sub(r"^(?:补题|题库|真题)|(?:补题|题库|真题)$", "", term)
    for suffix in (*_STAGES, "站", ""):
        if suffix and not term.endswith(suffix):
            continue
        candidate = term.removesuffix(suffix)
        name = _ENGLISH.get(candidate, candidate)
        if name not in _PLACES:
            continue
        match = Q(short_name__icontains=name) | Q(official_name__icontains=name)
        # Match contest titles, never invitation URLs or free-form notes.
        match |= Q(official_name__icontains=_PLACES[name]) | Q(short_name__icontains=_PLACES[name])
        if name == "西安":
            match |= Q(official_name__icontains="Xi’an")
        if suffix in _STAGES:
            match &= Q(stage=_STAGES[suffix])
            # An invitational may also serve as the provincial contest. Preserve
            # both public names without changing the explicit stage filter.
            if suffix == "省赛":
                joint = Q(short_name__icontains=name + "省赛") | Q(official_name__icontains=name + "省赛")
                for phrase in _provincial_titles(name):
                    joint |= Q(official_name__icontains=phrase)
                match |= Q(stage="invitational") & joint
        return match
    return None


def _term_query(term):
    if re.fullmatch(r"20[0-9]{2}年?", term):
        return Q(year=int(term[:4]))
    if term in ("icpc", "ccpc"):
        return Q(series=term)
    if term in _STAGES:
        return Q(stage=_STAGES[term])
    station = _station_query(term)
    if station is not None:
        return station
    query = (
        Q(short_name__icontains=term)
        | Q(official_name__icontains=term)
        | Q(organizer__icontains=term)
        | Q(practice_links_note__icontains=term)
        | Q(source_section__icontains=term)
    )
    if re.fullmatch(r"[0-9]{1,18}", term):
        query |= Q(pk=int(term))
    return query


def practice_query(value, *, max_terms=6):
    text = unicodedata.normalize("NFKC", (value or "")[:120]).casefold().replace("’", "'")
    text = text.replace("hong kong", "hongkong")
    season = re.fullmatch(r"(20[0-9]{2})-(20[0-9]{2})\s*赛季", text.strip())
    if season:
        return Q(source_section__icontains=season[1]) & Q(source_section__icontains=season[2])
    terms = []
    for word in _SEPARATOR.split(text):
        for term in _FILTER.split(word):
            if term and term not in terms:
                terms.append(term)
    if not terms and text.strip():
        return Q(pk__in=[])
    if any(_station_query(term) is not None for term in terms[:max_terms]):
        terms = [term for term in terms if term not in _PRACTICE_WORDS]
    query = Q()
    for term in terms[:max_terms]:
        query &= _term_query(term)
    return query
