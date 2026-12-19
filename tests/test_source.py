"""Offline inventory tests with fictional public metadata."""
from datetime import date
from pathlib import Path
from unittest.mock import patch
import json
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import collect
from sources import summarize,language
from render import mix,check_source,readme

END = date(2026,12,17)
def repo(n):
    return dict(id=n,private=False,visibility="public",fork=False,full_name=f"sample/repo{n}",default_branch="main")
def commit(n,day):
    return dict(repository=repo(n),author=dict(login="dylantodd"),sha=f"{n:040x}",
                commit=dict(committer=dict(date=day+"T10:54:02Z")))
def tree(n,extension):
    return dict(truncated=False,tree=[dict(type="blob",mode="100644",sha=f"{n:040x}",size=n*1024,
                                         path="private-file-name."+extension)])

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

    @patch.object(collect,'_get')
    def test_visibility_change(self,get):
        # Repository 2 is private by the second run. It is absent from the
        # public commit search, and neither chart should carry it forward.
        get.side_effect=[
            dict(total_count=3,items=[commit(1,"2020-12-02"),commit(2,"2026-12-16"),commit(3,"2026-12-18")]),
            repo(1),tree(1,'swift'),repo(2),tree(2,'ts'),repo(3),tree(3,'py'),
            dict(total_count=2,items=[commit(1,"2020-12-02"),commit(3,"2026-12-18")]),
            repo(1),tree(1,'swift'),repo(3),tree(3,'py')]
        first=collect.collect(END,inventory=True)
        second=collect.collect(END,inventory=True)
        self.assertEqual([first['repos'],second['repos']],[1,0])
        self.assertEqual([first['source']['scanned'],second['source']['scanned']],[3,2])
        self.assertIn('TypeScript',first['source']['bytes'])
        self.assertEqual(second['source']['bytes'],{'Swift':1024,'Python':3072})
        self.assertEqual(sum(map(sum,second["hours"])),0)
        self.assertNotIn('sample/',json.dumps(first))
        self.assertNotIn('private-file-name',json.dumps(first))
        self.assertNotIn('TypeScript',mix(second))
        self.assertNotIn('TypeScript',readme(second, date(2026,9,25), END))

    @patch.object(collect,'_get')
    def test_race_or_truncation(self,get):
        for flag in [{"private":True},{"visibility":"private"},{"id":9}]:
            get.side_effect=[dict(total_count=1,items=[commit(1,'2026-12-01')]),{**repo(1),**flag}]
            with self.assertRaises(RuntimeError):
                collect.collect(END,inventory=True)
        get.side_effect=[dict(total_count=1,items=[commit(1,'2026-12-01')]),repo(1),dict(truncated=True,tree=[])]
        with self.assertRaises(RuntimeError):
            collect.collect(END,inventory=True)

    @patch.object(collect,'_get')
    def test_zero_inventory(self,get):
        get.side_effect=[dict(total_count=0,items=[])]
        data=collect.collect(END,inventory=True)
        check_source(data["source"])
        self.assertIn("No matching",mix(data))
        self.assertNotIn('nan',mix(data))

    def test_no_extra_keys(self):
        unknown=dict(scanned=3,with_code=2,files=2,bytes={"HTML":24},as_of='2026-12-18',details=[])
        with self.assertRaises(ValueError):
            check_source(unknown)

