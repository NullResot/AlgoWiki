"""Reviewed public judge entries for gaps in the imported contest archive.

See docs/research/practice-sources.md for the primary catalogs. No request is
made to an external judge while handling a student's query.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class JudgeEntry:
    date: str
    series: str
    stage: str
    station: str
    number: int
    category: int | None
    title: str = ""
    organizer: str = ""
    official_url: str = ""

    @property
    def link(self):
        if self.category is None:
            return {"label": "Codeforces Gym", "url": f"https://codeforces.com/gym/{self.number}"}
        return {"label": "QOJ", "url": f"https://qoj.ac/contest/{self.number}"}

    @property
    def source_url(self):
        return f"https://qoj.ac/category/{self.category}" if self.category else self.link["url"]


JUDGE_ENTRIES = {
    "icpc-cb79df80979e9a8e": JudgeEntry("2024-10-20", "icpc", "regional", "香港", 1885, 458),
    "icpc-db5533d6419ab071": JudgeEntry("2024-10-27", "icpc", "regional", "成都", 1821, 458),
    "icpc-f4d39ad1c652abe9": JudgeEntry("2024-11-10", "icpc", "regional", "杭州", 1893, 458),
    "icpc-dc3761f14548c758": JudgeEntry("2024-11-17", "icpc", "regional", "上海", 1913, 458),
    "icpc-ab8a6a66f226af8e": JudgeEntry("2024-11-24", "icpc", "regional", "沈阳", 1865, 458),
    "icpc-5c85fff45c19af33": JudgeEntry("2024-12-01", "icpc", "regional", "昆明", 1871, 458),
    "icpc-43e7e2c516c00050": JudgeEntry(
        "2024-09-07", "icpc", "network", "台湾网络预选赛", 2622, 37,
        "ICPC Asia Taiwan Online Programming Contest", "线上-",
    ),
    "icpc-9f1fcc4f30d668f6": JudgeEntry(
        "2024-11-17", "icpc", "regional", "台湾台中", 3297, 37,
        "The 2024 ICPC Asia Taichung Regional Programming Contest", "亞洲大學",
    ),
    "icpc-721e04f4be1ae070": JudgeEntry(
        "2023-10-22", "icpc", "regional", "台湾桃园", 2768, 37,
        "The 2023 ICPC Asia Taoyuan Regional Programming Contest", "桃園市立綜合體育館",
    ),
    "ccpc-e718a1042ceabe52": JudgeEntry(
        "2024-11-10", "ccpc", "regional", "重庆", 1840, 379, organizer="重庆大学",
    ),
    "ccpc-ec0b7fd5bd244466": JudgeEntry(
        "2022-09-11", "ccpc", "network", "网络预选赛", 2531, 276,
        "2022 年中国大学生程序设计竞赛网络预选赛", "在线-PTA",
        "https://board.xcpcio.com/ccpc/8th/online-qualification",
    ),
    "provincial_invitational-fe96b1afab8ee112": JudgeEntry(
        "2021-06-13", "icpc", "provincial", "东北地区", 103145, None,
        "“红旗杯”第十五届东北地区大学生程序设计竞赛",
        official_url="https://board.xcpcio.com/provincial-contest/2021/necpc",
    ),
    "provincial_invitational-2fad81d83b4079db": JudgeEntry(
        "2020-10-11", "icpc", "provincial", "东北", 102801, None,
        "“红旗杯”第十四届东北地区大学生程序设计竞赛",
        official_url="https://board.xcpcio.com/provincial-contest/2020/necpc",
    ),
}


def supplement_for(row):
    """Fail closed on ambiguous, restricted, renamed or superseded records."""
    item = JUDGE_ENTRIES.get(row.source_key)
    if not item or row.practice_links != []:
        return None
    if (
        row.year != int(item.date[:4])
        or str(row.event_date) != item.date
        or row.event_date_text != item.date
        or row.organizer != item.organizer
        or row.stage != item.stage
        or row.series != item.series
        or row.short_name != item.station
    ):
        return None
    if (
        row.official_name == (item.title or item.station)
        and row.official_url == item.official_url
        and row.practice_links_note == "待补充"
    ):
        return item
    # The published Chongqing entry was enriched after the original import.
    if (
        row.source_key == "ccpc-e718a1042ceabe52"
        and row.official_name == "第十届中国大学生程序设计竞赛 重庆站（CCPC 2024 Chongqing Site）"
        and row.official_url == item.link["url"]
        and row.practice_links_note == "清华大学 出题"
    ):
        return item
    return None
