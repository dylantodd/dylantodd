"""Read GitHub's signed-out contribution calendar. Keep only complete daily totals."""
from datetime import date, timedelta
from html.parser import HTMLParser
import re
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


USER = "dylantodd"
DAY = timedelta(days=1)
DAYS = 52 * 7
CALENDAR = f"https://github.com/users/{USER}/contributions"
MAX_BYTES = 3_000_000

# GitHub labels days in English as "No contributions on May 4th.",
# "1 contribution on May 5th." or "1,234 contributions on May 6th.".
_COUNT = re.compile(
    r"(No|0|[1-9][0-9]*|[1-9][0-9]{0,2}(?:,[0-9]{3})+) contribution(s?)"
    r"(?: on [A-Za-z]+ [0-9]{1,2}(?:st|nd|rd|th)?(?:,? [0-9]{4})?)?\.?",
    re.IGNORECASE,
)


class _Calendar(HTMLParser):
    """Match tooltip labels by cell ID, independent of the order of rows."""

    def __init__(self):
        super().__init__()
        self.cells = {}
        self.labels = {}
        self.target = None
        self.parts = []

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag in ("td", "rect") and "data-date" in fields:
            raw = fields["data-date"]
            key = fields.get("id")
            if not raw or not key or key in self.cells:
                raise ValueError("Missing or repeated contribution cell ID.")
            day = date.fromisoformat(raw)
            if day.isoformat() != raw:
                raise ValueError("Invalid contribution date.")
            self.cells[key] = day
        elif tag == "tool-tip":
            if self.target is not None:
                raise ValueError("Nested contribution tooltips.")
            self.target = fields.get("for")
            self.parts = []

    def handle_data(self, data):
        if self.target is not None:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "tool-tip" and self.target is not None:
            label = " ".join("".join(self.parts).split())
            self.labels.setdefault(self.target, []).append(label)
            self.target = None

    def counts(self):
        result = {}
        for key, day in self.cells.items():
            labels = self.labels.get(key, [])
            if day in result or len(labels) != 1:
                raise ValueError("Duplicate date or missing or repeated contribution count.")
            match = _COUNT.fullmatch(labels[0])
            if not match:
                raise ValueError("Unrecognized GitHub contribution count.")
            value, plural = match.groups()
            n = 0 if value.lower() == "no" else int(value.replace(",", ""))
            if (n != 1) != bool(plural):
                raise ValueError("Invalid contribution label.")
            result[day] = n
        return result


def _read(url):
    request = Request(url, headers={
        "Accept": "text/html",
        "Accept-Language": "en-US,en;q=0.9",
        "User-Agent": f"{USER}-profile-charts",
    })
    try:
        with urlopen(request, timeout=25) as response:
            raw = response.read(MAX_BYTES + 1)
    except (URLError, TimeoutError, OSError) as error:
        raise RuntimeError("GitHub calendar unavailable. Keep the last snapshot.") from error
    if len(raw) > MAX_BYTES:
        raise ValueError("Unexpectedly large GitHub calendar.")
    parser = _Calendar()
    parser.feed(raw.decode("utf-8"))
    parser.close()
    return parser.counts()


def collect(end: date) -> list[int]:
    """Return 364 days in chronological order ending on the supplied date, inclusive.

    These are contributions visible on the public profile. Private totals follow
    GitHub's sharing settings. No repository access, names or times are needed.
    """
    start = end - (DAYS - 1) * DAY
    days = [start + i * DAY for i in range(DAYS)]
    totals = _read(CALENDAR)
    # Usually the rolling calendar covers every date in one request. Recover
    # omitted dates by calendar year, never by guessing from the color level.
    for year in sorted({d.year for d in days if d not in totals}):
        query = urlencode({"from": date(year, 1, 1), "to": min(end, date(year, 12, 31))})
        extra = _read(f"{CALENDAR}?{query}")
        for day, count in extra.items():
            if day in totals and totals[day] != count and start <= day <= end:
                raise ValueError("Contribution counts changed during refresh. Retry later.")
            totals[day] = count
    if any(d not in totals for d in days):
        raise ValueError("GitHub returned an incomplete calendar. Keep the last snapshot.")
    return [totals[d] for d in days]
