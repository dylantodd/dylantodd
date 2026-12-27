"""Check deduplication and privacy of language summaries."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from sources import summarize,language
from render import check_source


class Source(unittest.TestCase):
    def test_vendor_and_audio(self):
        for path in ["assets/audio/scenes.js","node_modules/foo/index.js","Pods/A.m",
                     "assets/vendor/a.css","assets/app.min.js","tools/generated/index.ts",
                     "assets/js/jquery.js","x.png","x.map","file.css.map","third_party/a.py"]:
            self.assertIsNone(language(path))
        self.assertEqual(language("jsx/Index.TSX"),"TypeScript")
        self.assertEqual(language("Scripts/audio-player.js"),"JavaScript")

    def test_identical_files(self):
        a,b=("a"*40,"b"*40)
        s=summarize([[("a.js",30,a),("b.js",30,a)],[("c.js",30,a),("s.swift",40,b)],[]])
        self.assertEqual(s,dict(scanned=3,with_code=2,files=2,bytes={"JavaScript":30,"Swift":40},
                                projects={"JavaScript":2,"Swift":1}))

    def test_one_blob_with_two_extensions(self):
        shared = "a" * 40
        trees = [[("example.py", 10, shared)], [("example.js", 10, shared)]]
        for order in (trees, reversed(trees)):
            result = summarize(order)
            self.assertEqual(result["bytes"], {"JavaScript": 10})
            self.assertEqual(list(result["projects"].items()), [("JavaScript", 1), ("Python", 1)])

    def test_projects_exclude_empty_and_ignored_files(self):
        ignored = [("empty.py", 0, "a" * 40), ("vendor/app.js", 32, "b" * 40),
                   ("README.md", 110, "c" * 40)]
        for trees in ([], [[]], [ignored]):
            self.assertEqual(summarize(trees), dict(scanned=len(trees), with_code=0,
                                                    files=0, bytes={}, projects={}))

    def test_different_files_in_one_language_count_once_per_project(self):
        a = [("style.css", 200, "a" * 40), ("a.py", 5, "b" * 40), ("b.py", 12, "c" * 40)]
        b = [("new.py", 20, "d" * 40)]
        self.assertEqual(list(summarize([a, b])["projects"].items()), [("Python", 2), ("CSS", 1)])

    def test_static_sites(self):
        source=[('dist/index.html',20,'d'*40),('dist/app.css',35,'a'*40)]
        self.assertEqual(summarize([source])['bytes'],{'HTML':20,'CSS':35})
        self.assertEqual(summarize([source[1:]])['bytes'],{})
        self.assertEqual(summarize([source, source[1:]])['projects'], {'CSS': 1, 'HTML': 1})

    def test_no_extra_keys(self):
        sample=dict(scanned=3,with_code=2,files=2,bytes={"HTML":24},as_of='2026-12-18')
        check_source(sample)
        for extra in [dict(details=[]),dict(bytes={'example.org':24}),dict(scanned=1),dict(files=False)]:
            with self.assertRaises(ValueError):
                check_source({**sample,**extra})
