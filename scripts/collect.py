"""Read public GitHub commit and file metadata. Persist only summary counts."""
from datetime import date, datetime, timedelta, timezone
import json
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from sources import summarize

USER = "dylantodd"
try:
    LOCAL = ZoneInfo("America/Chicago")
except ZoneInfoNotFoundError:
    LOCAL = None
DAY = timedelta(days=1)


def _page(start, end, page):
    params = urlencode({
        "q": f"author:{USER} is:public committer-date:{start}..{end}",
        "sort": "committer-date", "order": "asc", "per_page": 100, "page": page,
    })
    return _get("search/commits?" + params, search=True)


def _get(path, search=False):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-activity",
        "X-GitHub-Api-Version": "2026-03-10",
    }
    token = os.environ.get('PROFILE_API_TOKEN')
    if token:
        headers["Authorization"] = "Bearer " + token
    req = Request("https://api.github.com/" + path, headers=headers)
    for attempt in range(3):
        if attempt:
            time.sleep(2 ** attempt)
        try:
            with urlopen(req, timeout=25) as response:
                data = json.load(response)
            if isinstance(data, dict) and (not search or data.get("incomplete_results") is False):
                return data
        except HTTPError as error:
            if error.code < 500:
                raise RuntimeError(f"GitHub request failed (HTTP {error.code}).") from None
        except (URLError, TimeoutError, ValueError):
            pass
    raise RuntimeError("GitHub data unavailable or incomplete. Keep the previous snapshot.")


def _scan(start, end, records, names=None):
    """Check page totals and identities. Split windows beyond GitHub's search cap."""
    first = _page(start, end, 1)
    total = first.get("total_count")
    if type(total) is not int or total < 0:
        raise ValueError("Missing search total.")
    if total > 1000:
        if start == end:
            raise RuntimeError("Daily results exceed the GitHub search limit.")
        middle = start + (end - start) // 2
        if _scan(start, middle, records, names) + _scan(middle + DAY, end, records, names) != total:
            raise RuntimeError("Search changed between requests.")
        return total

    for offset in range(0, max(total, 1), 100):
        data = first if not offset else _page(start, end, offset // 100 + 1)
        rows = data.get("items")
        if (data.get("total_count") != total or not isinstance(rows, list)
                or len(rows) != min(total - offset, 100)):
            raise RuntimeError("Truncated or inconsistent search results.")
        for row in rows:
            try:
                repo = row["repository"]
                repo_id = repo["id"]
                name = repo["full_name"].lower()
                sha = row["sha"].lower()
                stamp = datetime.fromisoformat(row["commit"]["committer"]["date"].replace("Z", "+00:00"))
                valid = (repo["private"] is False and repo.get("visibility", "public") == "public"
                         and type(repo_id) is int and repo_id > 0 and "/" in name
                         and row["author"]["login"].lower() == USER and re.fullmatch(r"[a-f0-9]{40}", sha)
                         and stamp.tzinfo is not None)
            except (AttributeError, KeyError, TypeError, ValueError):
                valid = False
            if not valid:
                raise ValueError("Unexpected commit metadata or visibility.")
            stamp = stamp.astimezone(timezone.utc)
            if not start <= stamp.date() <= end:
                raise ValueError("Commit outside the requested UTC date range.")
            # A mirrored commit may occur in several repos. Count its time once.
            when, repos = records.setdefault(sha, (stamp, set()))
            if when != stamp or repo_id in repos:
                raise ValueError("Inconsistent or repeated result.")
            repos.add(repo_id)
            if names is not None:
                if not re.fullmatch(r'[a-z0-9-]+/[a-z0-9_.-]+', name) or name.split('/')[1] in ('.','..'):
                    raise ValueError("Invalid public repository identifier.")
                if names.setdefault(repo_id, name) != name:
                    raise RuntimeError("Repository changed during collection.")
    return total


def _trees(names):
    """Look up the current default branch and verify public access before reading it."""
    for repo_id, name in sorted(names.items()):
        path = "repos/" + name
        repo = _get(path)
        if (repo.get("private") is not False or repo.get("visibility") != "public"
                or repo.get("id") != repo_id or repo.get("full_name","").lower() != name):
            raise RuntimeError("A repository changed visibility or identity. Retry after indexing.")
        if repo.get("fork"):
            continue
        branch = quote(repo["default_branch"],safe="")
        tree = _get(path + "/git/trees/" + branch + "?recursive=1")
        if tree.get("truncated") is not False or not isinstance(tree.get("tree"),list):
            raise RuntimeError("Incomplete file inventory. Previous totals retained.")
        yield [(f["path"],f["size"],f["sha"]) for f in tree["tree"]
               if f["type"] == "blob" and f["mode"].startswith("100")]


def collect(end: date, *, inventory=False) -> dict:
    """Return counts only. Never persist commit text, names, emails, or hashes."""
    start = end - 83 * DAY
    records = {}
    names = {}
    if inventory:
        # Search the full history for repository membership. The activity graph
        # still uses only the 84 complete UTC days that end yesterday.
        _scan(date(1970,1,1), end + DAY, records, names)
    else:
        _scan(start, end, records)
    return summarize_activity(end, records, list(_trees(names)) if inventory else None)


def central(stamp):
    """Use IANA tzdata when available. On stock Windows use US rules since 2007."""
    if LOCAL is not None:
        return stamp.astimezone(LOCAL)
    y = stamp.year
    if y < 2007:
        raise ValueError("Historical dates require the tzdata package.")
    spring = datetime(y, 3, 8, 8, tzinfo=timezone.utc)
    autumn = datetime(y, 11, 1, 7, tzinfo=timezone.utc)
    spring += DAY * ((6 - spring.weekday()) % 7)
    autumn += DAY * ((6 - autumn.weekday()) % 7)
    return stamp.astimezone(timezone(timedelta(hours=-5 if spring <= stamp < autumn else -6)))


def summarize_activity(end, records, trees=None):
    start = end - 83 * DAY
    hours = [[0] * 24 for _ in range(7)]
    days = [set() for _ in range(12)]
    repos = [set() for _ in range(12)]
    commits = [0] * 12
    for stamp, ids in records.values():
        if not start <= stamp.date() <= end:
            continue
        week = (stamp.date() - start).days // 7
        commits[week] += 1
        days[week].add(stamp.date())
        repos[week].update(ids)
        local = central(stamp)
        hours[local.weekday()][local.hour] += 1
    weeks = [{"commits": n, "days": len(d), "repos": len(r)}
             for n, d, r in zip(commits, days, repos)]
    result = {"end": end.isoformat(), "weeks": weeks,
            "repos": len(set().union(*repos)), "hours": hours}

    if trees is not None:
        result["source"] = summarize(trees)
        result["source"]["as_of"] = (end + DAY).isoformat()
    return result
