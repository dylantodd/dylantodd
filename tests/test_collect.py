"""Synthetic GitHub calendar fragments. No network access or account needed."""
from datetime import date
from io import BytesIO
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import collect

END = date(2026, 12, 19)
DAY = collect.DAY
START = END - 363 * DAY


def cell(day, count, name=None):
    name = name or "contribution-day-component-" + day.isoformat()
    return (
        f'<td data-date="{day}" id="{name}" data-level="1" role="gridcell"></td>'
        f'<tool-tip for="{name}" popover="manual">{count} on May 4th.</tool-tip>'
    )


def response(html):
    return BytesIO(html.encode("utf-8"))


def full(start=START):
    return "".join(cell(start + DAY * i, f"{i+2} contributions") for i in reversed(range(364)))


class CalendarTests(TestCase):
    def setUp(self):
        network = patch.object(collect, "urlopen")
        self.network = network.start()
        self.addCleanup(network.stop)

    def test_calendar_window(self):
        html = ('<h2>100 contributions in the last year</h2>' + full()
                + cell(END + DAY, "1 contribution") + cell(START - DAY, "No contributions"))
        self.network.return_value = response(html)
        self.assertEqual(collect.collect(END), list(range(2, 366)))
        self.network.assert_called_once()
        request = self.network.call_args.args[0]
        self.assertEqual(request.full_url, "https://github.com/users/dylantodd/contributions")
        self.assertFalse(request.has_header("Authorization"))
        self.assertFalse(request.has_header("Cookie"))
        self.assertEqual(request.get_method(), "GET")

    def test_english_counts_and_tooltip_order(self):
        html = (
            '<tool-tip for="other">unrelated</tool-tip>'
            '<tool-tip for="last">1,234 contributions on December 19th.</tool-tip>'
            '<td id="first" data-date="2025-12-21"></td>'
            '<td id="next" data-date="2025-12-22"></td>'
            '<td id="last" data-date="2026-12-19"></td>'
            '<tool-tip for="next">No&nbsp;contributions on December 22nd.</tool-tip>'
            '<tool-tip for="first">  <strong>1</strong> contribution on December 21st. </tool-tip>'
        )
        self.network.return_value = response(html)
        self.assertEqual(collect._read(collect.CALENDAR),
                         {START: 1, START + DAY: 0, END: 1234})

    def test_previous_year_recovery(self):
        html = full().replace(cell(START, "2 contributions"), "")
        self.network.side_effect = [response(html), response(cell(START, "2 contributions"))]
        self.assertEqual(collect.collect(END), list(range(2, 366)))
        self.assertEqual(self.network.call_count, 2)
        query = urlsplit(self.network.call_args.args[0].full_url).query
        self.assertEqual(parse_qs(query), {"from": ["2025-01-01"], "to": ["2025-12-31"]})

    def test_missing_day_never_becomes_zero(self):
        self.network.side_effect = [response(full(START + DAY)), response("")]
        with self.assertRaises(ValueError):
            collect.collect(END)

    def test_mismatched_overlap(self):
        self.network.side_effect = [response(full(START + DAY)), response(full())]
        with self.assertRaises(ValueError):
            collect.collect(END)

    def test_invalid_identifiers_and_duplicate_counts(self):
        good = cell(END, "1 contribution", "abc")
        errors = [
            good + cell(END, "2 contributions", "other"),
            good + cell(END - DAY, "1 contribution", "abc"),
            good + '<tool-tip for="abc">1 contribution</tool-tip>',
            '<td data-date="2026-12-19" id="empty" data-level="0"></td>',
            good.replace('id="abc"', ""),
            good.replace("2026-12-19", "2026-13-19"),
        ]
        for html in errors:
            with self.subTest(html=html):
                self.network.return_value = response(html)
                with self.assertRaises(ValueError):
                    collect.collect(END)

    def test_invalid_labels(self):
        for value in ("-1 contributions", "2.5 contributions", "1,2 contributions",
                      "unknown contributions", "1 contributions", "5 commits", ""):
            with self.subTest(value=value):
                self.network.return_value = response(cell(END, value))
                with self.assertRaises(ValueError):
                    collect.collect(END)

    def test_leap_day(self):
        first = date(2024, 1, 1)
        self.network.return_value = response(full(first))
        self.assertEqual(collect.collect(first + 363 * DAY)[59], 61)

    def test_unavailable(self):
        self.network.side_effect = URLError("Offline")
        with self.assertRaises(RuntimeError):
            collect.collect(END)
