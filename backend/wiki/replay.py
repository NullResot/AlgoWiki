"""Public yearly contest records. Never request source code or require a site account."""

import json
import logging
import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .pulse.codeforces import CodeforcesClient, CodeforcesError, CodeforcesNotFound
from .security import get_client_ip

logger = logging.getLogger("algowiki.api")
CST = timezone(timedelta(hours=8))
HANDLES = {"cf": re.compile(r"[a-zA-Z0-9_.-]{1,32}"), "at": re.compile(r"[a-zA-Z0-9_]{1,32}")}
CF_VERDICTS = {
    "OK": "AC", "WRONG_ANSWER": "WA", "TIME_LIMIT_EXCEEDED": "TLE", "MEMORY_LIMIT_EXCEEDED": "MLE",
    "COMPILATION_ERROR": "CE", "RUNTIME_ERROR": "RE", "OUTPUT_LIMIT_EXCEEDED": "OLE",
    "PRESENTATION_ERROR": "PE", "TESTING": "WJ", "PRETESTS_PASSED": "WJ", "SKIPPED": "SKIP",
}
AT_PROBLEMS = "https://kenkoooo.com/atcoder/"
POOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="yearly-replay")
CAPACITY = threading.BoundedSemaphore(3)


class MissingUser(Exception):
    pass


class SourceUnavailable(Exception):
    pass


def _timestamp(value):
    return int(datetime.fromisoformat(value).timestamp())


def _period(year):
    return tuple(int(datetime(y, 1, 1, tzinfo=CST).timestamp()) for y in (year, year + 1))


def _cf_list(client, method, params):
    try:
        rows = client._request(method, params)
    except CodeforcesNotFound as exc:
        raise MissingUser from exc
    except CodeforcesError as exc:
        # This method only receives fixed pagination parameters and a validated handle.
        if isinstance(exc.__cause__, HTTPError) and exc.__cause__.code == 400:
            raise MissingUser from exc
        raise SourceUnavailable from exc
    if not isinstance(rows, list):
        raise SourceUnavailable
    return rows


def _cf_submissions(client, handle, start, end):
    records = {}
    page_size = 2000
    for page in range(50):
        rows = _cf_list(client, "user.status", {"handle": handle, "from": 1 + page * page_size, "count": page_size})
        for row in rows:
            when = row["creationTimeSeconds"]
            if not start <= when < end:
                continue
            problem = row["problem"]
            author = row.get("author") or {}
            verdict = row.get("verdict") or "WJ"
            in_contest = author.get("participantType") == "CONTESTANT"
            entry = {
                "platform": "cf", "time": when, "submissionId": row["id"],
                "contest": str(problem.get("contestId") or row.get("contestId") or ""),
                "problem": problem["index"], "title": problem["name"],
                "tags": [t for t in problem.get("tags", []) if not t.startswith("*")],
                "difficulty": problem.get("rating"), "lang": row.get("programmingLanguage", ""),
                "verdict": CF_VERDICTS.get(verdict, verdict), "inContest": in_contest,
            }
            if in_contest:
                elapsed = row.get("relativeTimeSeconds")
                entry["contestStart"] = (
                    when - elapsed if isinstance(elapsed, int) and 0 <= elapsed < 2147483647
                    else author.get("startTimeSeconds")
                )
            records[row["id"]] = entry
        if len(rows) < page_size or rows[-1]["creationTimeSeconds"] < start:
            return list(reversed(records.values()))
    raise SourceUnavailable


def _codeforces(handle, start, end, warnings):
    client = CodeforcesClient(timeout=10)
    try:
        submissions = _cf_submissions(client, handle, start, end)
    except SourceUnavailable:
        submissions = None
    try:
        history = _cf_list(client, "user.rating", {"handle": handle})
        rounds = [
            {"id": str(r["contestId"]), "name": r["contestName"], "time": r["ratingUpdateTimeSeconds"],
             "before": r["oldRating"], "after": r["newRating"], "rank": r["rank"]}
            for r in history if start <= r["ratingUpdateTimeSeconds"] < end
        ]
    except SourceUnavailable:
        rounds = None
    if any(s["inContest"] for s in submissions or []):
        try:
            calendar = {str(c["id"]): c for c in client.contests()}
        except CodeforcesError:
            warnings.append("比赛日程暂时不可用，部分赛时记录可能缺失。")
            calendar = {}
        for s in submissions:
            contest = calendar.get(s["contest"])
            if not s["inContest"] or not contest:
                continue
            s["contestName"] = contest["name"]
            s["contestStart"] = s.get("contestStart") or contest.get("startTimeSeconds")
            if s["contestStart"] and contest.get("durationSeconds"):
                s["contestEnd"] = s["contestStart"] + contest["durationSeconds"]
    return submissions, rounds


def _at_request(path, *, official=False, profile=False):
    # The only configurable portion of these paths is the validated user ID or a numeric cursor.
    base = "https://atcoder.jp/users/" if official else AT_PROBLEMS
    slot = "replay:slot:" + ("atcoder" if official else "problems")
    deadline = time.monotonic() + 10
    while not cache.add(slot, 1, timeout=1.2):
        if time.monotonic() >= deadline:
            raise SourceUnavailable
        time.sleep(0.15)
    request = Request(base + path, headers={"User-Agent": "AlgoWiki-Replay/1.0"})
    try:
        with urlopen(request, timeout=12) as response:
            return True if profile else json.load(response)
    except HTTPError as exc:
        if profile and exc.code == 404:
            raise MissingUser from exc
        raise SourceUnavailable from exc
    except (URLError, TimeoutError, ValueError, OSError) as exc:
        raise SourceUnavailable from exc


def _at_submissions(handle, start, end):
    records = {}
    cursor = start
    for _ in range(65):
        query = urlencode({"user": handle, "from_second": cursor})
        batch = _at_request("atcoder-api/v3/user/submissions?" + query)
        if not isinstance(batch, list):
            raise SourceUnavailable
        for row in batch:
            if start <= row["epoch_second"] < end:
                records[row["id"]] = row
        if len(batch) < 500 or batch[-1]["epoch_second"] >= end:
            return list(records.values())
        # Keep the last second inclusive. Different submissions can have the same timestamp.
        if batch[-1]["epoch_second"] <= cursor:
            raise SourceUnavailable
        cursor = batch[-1]["epoch_second"]
    raise SourceUnavailable


def _at_metadata(key, warnings):
    cached = cache.get("replay:at:v2:" + key)
    if cached is not None:
        return cached
    try:
        raw = _at_request("resources/" + key + ".json")
        if key == "problems" and isinstance(raw, list):
            # A problem can be reused with a different letter in another contest.
            # Keep the title without its position, and only reuse a supplied index
            # if the source contest is exactly the one on the submission.
            result = {
                r["id"]: [r.get("name") or r["title"].split(". ", 1)[-1],
                          r.get("contest_id"), r.get("problem_index")]
                for r in raw
            }
        elif key == "contest-problem" and isinstance(raw, list):
            result = {}
            for r in raw:
                result.setdefault(r["contest_id"], {})[r["problem_id"]] = r["problem_index"]
        elif key == "problem-models" and isinstance(raw, dict):
            result = {}
            for pid, item in raw.items():
                rating = item.get("difficulty")
                if isinstance(rating, (float, int)):
                    result[pid] = math.floor((400 * math.exp(rating / 400 - 1) if rating < 400 else rating) + .5)
        else:
            raise SourceUnavailable
    except (SourceUnavailable, KeyError, TypeError):
        warnings.append({
            "problems": "题名暂时不可用。",
            "contest-problem": "比赛题号暂时不可用，无法确认的题目仅展示题名。",
            "problem-models": "题目难度暂时不可用。",
        }[key])
        return {}
    cache.set("replay:at:v2:" + key, result, timeout=43200)
    return result


def _at_title(contest, pid, titles, positions):
    name, source, source_index = titles.get(pid, (pid, None, None))
    index = positions.get(contest, {}).get(pid)
    if not index and source == contest:
        index = source_index
    return f"{index}. {name}" if index else name


def _atcoder(handle, start, end, warnings):
    try:
        rows = _at_submissions(handle, start, end)
    except SourceUnavailable:
        rows = None
    try:
        history = _at_request(handle + "/history/json", official=True)
        if not isinstance(history, list):
            raise SourceUnavailable
    except SourceUnavailable:
        history = None
    if rows is None and history is None:
        raise SourceUnavailable
    if not rows and not history:
        _at_request(handle + "?lang=en", official=True, profile=True)
    windows = {}
    rounds = [] if history is not None else None
    for r in history or []:
        contest_id = r["ContestScreenName"].split(".")[0]
        begins, ends = _timestamp(r["StartTime"]), _timestamp(r["EndTime"])
        name = r.get("ContestNameEn") or r["ContestName"]
        windows[contest_id] = (begins, ends, name)
        if r["IsRated"] and start <= ends < end:
            rounds.append({"id": contest_id, "name": name, "time": ends, "before": r["OldRating"],
                           "after": r["NewRating"], "rank": r["Place"]})
    if not rows:
        return rows, rounds
    titles = _at_metadata("problems", warnings)
    positions = _at_metadata("contest-problem", warnings)
    ratings = _at_metadata("problem-models", warnings)
    submissions = []
    for row in rows:
        pid, contest, when = row["problem_id"], row["contest_id"], row["epoch_second"]
        entry = {
            "platform": "at", "time": when, "submissionId": row["id"], "contest": contest,
            "problem": pid, "title": _at_title(contest, pid, titles, positions), "difficulty": ratings.get(pid),
            "lang": row.get("language", ""), "verdict": row["result"],
        }
        window = windows.get(contest)
        if window and window[0] <= when < window[1]:
            entry.update(inContest=True, contestStart=window[0], contestEnd=window[1], contestName=window[2])
        elif history is not None:
            entry["inContest"] = False
        submissions.append(entry)
    return submissions, rounds


def build_report(platform, handle, year):
    warnings = []
    loader = _codeforces if platform == "cf" else _atcoder
    submissions, rounds = loader(handle, *_period(year), warnings)
    if submissions is None and rounds is None:
        raise SourceUnavailable
    if submissions is None:
        warnings.append("提交记录暂时不可用，解题统计未包含此平台。")
    if rounds is None:
        warnings.append("比赛记录暂时不可用，计分赛统计未包含此平台。")
    return {
        "platform": platform, "handle": handle, "fetchedAt": int(time.time() * 1000),
        "submissions": submissions, "rounds": rounds, "warnings": warnings,
    }


def _collect(key, platform, handle, year):
    try:
        result = build_report(platform, handle, year)
        cache.set(key, [200, result], timeout=20 if result["warnings"] else 600)
    except MissingUser:
        cache.set(key, [404, {"error": "未找到该平台用户名，请检查 ID。"}], timeout=60)
    except Exception as exc:
        logger.warning("Replay unavailable for %s (%s)", platform, type(exc).__name__)
        cache.set(key, [503, {"error": "平台暂时不可用，请稍后再试。"}], timeout=8)
    finally:
        CAPACITY.release()
        cache.delete(key + ":pending")


@never_cache
@require_GET
def replay(request):
    platform = request.GET.get("platform", "")
    handle = request.GET.get("id", "").strip()
    year = request.GET.get("year", "2026")
    if platform not in HANDLES or not HANDLES[platform].fullmatch(handle) or year not in {"2025", "2026"}:
        return JsonResponse({"error": "请检查平台、用户名和年份。"}, status=400)
    key = f"replay:2026:v2:{year}:{platform}:{handle}"
    cached = cache.get(key)
    if cached:
        status, payload = cached
        return JsonResponse(payload, status=status, json_dumps_params={"ensure_ascii": False})

    # Never occupy one of the site's synchronous HTTP workers while waiting on rate-limited providers.
    if cache.add(key + ":pending", 1, timeout=165):
        bucket = "replay:requests:" + (get_client_ip(request) or "anonymous")
        cache.add(bucket, 0, timeout=60)
        if cache.incr(bucket) > 16 or not CAPACITY.acquire(blocking=False):
            cache.delete(key + ":pending")
            return JsonResponse({"error": "当前查询较多，请稍后重试。"}, status=429)
        POOL.submit(_collect, key, platform, handle, int(year))
    return JsonResponse({"pending": True}, status=202)
