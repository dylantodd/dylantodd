"""Offline collector tests with mock responses."""
from datetime import date
from io import BytesIO
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import collect as api

END = date(2026, 12, 17)


def result(n, when="2026-09-25T00:00:00Z", repo=1):
    return {"repository": {"private": False, "full_name": f"quiet/name{repo}", "id": repo},
            "author": {"login": api.USER}, "sha": f"{n:040x}",
            "commit": {"committer": {"date": when}, "message": "never return this"}}


def page(rows, total=None, incomplete=False):
    data = {"total_count": len(rows) if total is None else total,
            "incomplete_results": incomplete, "items": rows}
    return BytesIO(json.dumps(data).encode())


class Collection(unittest.TestCase):
    def setUp(self):
        network = patch.object(api, "urlopen")
        self.transport = network.start()
        self.addCleanup(network.stop)
        timer = patch.object(api.time, "sleep")
        timer.start()
        self.addCleanup(timer.stop)

    def read(self, *pages):
        self.transport.side_effect = pages
        return api.collect(END)

    def test_boundaries_and_query(self):
        out = self.read(page([
            result(1), result(1, repo=2), result(2, "2026-10-01T23:59:59Z"),
            result(3, "2026-10-02T00:00:00+00:00", 2),
            result(4, "2026-12-18T00:59:59+01:00", 3),
        ]))
        request = self.transport.call_args.args[0]
        query = parse_qs(urlsplit(request.full_url).query)["q"][0]
        self.assertIn("committer-date:2026-09-25..2026-12-17", query)
        self.assertIn(f"-repo:{api.PROFILE}", query)
        self.assertIn("is:public", query)
        self.assertFalse(request.has_header("Authorization"))
        self.assertEqual(out["weeks"][0], {"commits": 2, "days": 2, "repos": 2})
        self.assertEqual(out["weeks"][1]["commits"], 1)
        self.assertEqual(out["weeks"][-1]["commits"], 1)
        self.assertEqual(out["repos"], 3)
        self.assertEqual(sum(map(sum, out["hours"])), 4)
        self.assertEqual(out["hours"][3][19], 2)  # Thursday CDT
        self.assertEqual(out["hours"][3][17], 1)  # Thursday CST
        self.assertNotIn("quiet", json.dumps(out))
        self.assertNotIn("never", json.dumps(out))

    def test_pagination(self):
        data = self.read(page([result(i) for i in range(100)], 101), page([result(100)], 101))
        self.assertEqual(data["weeks"][0]["commits"], 101)
        self.assertIn("page=2", self.transport.call_args.args[0].full_url)

    def test_truncated_and_drift(self):
        for pages in [(page([result(1)], 20),),
                      (page([result(i) for i in range(100)], 101), page([result(100)], 100)),
                      (page([], 1001), page([]), page([]))]:
            with self.assertRaises(RuntimeError):
                self.read(*pages)

    def test_bad_rows(self):
        for rows in [[result(1), result(1)],
                     [result(1), result(1, "2026-12-01T06:30:00Z", 2)],
                     [result(1, "2026-12-18T00:00:00Z")],
                     [result(1, "2026-09-24T23:59:59Z")],
                     [result(1, "2026-09-25T04:00:00")],
                     [dict(result(1), author=None)], [dict(result(1), sha="")],
                     [dict(result(1), author={"login":"other"})]]:
            with self.assertRaises(ValueError):
                self.read(page(rows))
        for overrides in [{"private": True}, {"visibility": "internal"}, {"id": None},
                          {"full_name": api.PROFILE}]:
            row = result(1)
            row["repository"].update(overrides)
            with self.assertRaises(ValueError):
                self.read(page([row]))

    def test_incomplete_retry_then_fail_or_empty(self):
        with self.assertRaises(RuntimeError):
            self.read(*(page([], incomplete=True) for _ in range(3)))
        out = self.read(page([], incomplete=True), page([]))
        self.assertEqual(sum(w["commits"] for w in out["weeks"]), 0)
        self.assertEqual(out["repos"], 0)


if __name__ == "__main__":
    unittest.main()
