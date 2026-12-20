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
        self.assertEqual(s,dict(scanned=3,with_code=2,files=2,bytes={"JavaScript":30,"Swift":40}))

    def test_static_sites(self):
        source=[('dist/index.html',20,'d'*40),('dist/app.css',35,'a'*40)]
        self.assertEqual(summarize([source])['bytes'],{'HTML':20,'CSS':35})
        self.assertEqual(summarize([source[1:]])['bytes'],{})

    def test_no_extra_keys(self):
        sample=dict(scanned=3,with_code=2,files=2,bytes={"HTML":24},as_of='2026-12-18')
        check_source(sample)
        for extra in [dict(details=[]),dict(bytes={'example.org':24}),dict(scanned=1),dict(files=False)]:
            with self.assertRaises(ValueError):
                check_source({**sample,**extra})
