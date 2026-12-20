"""Offline tests. No GitHub access required."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import render


class Charts(unittest.TestCase):
    def setUp(self):
        saved=json.loads((ROOT/'snapshot.json').read_text(encoding='utf8'))
        self.data=saved.get('public',saved)
        self.directory=TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path=Path(self.directory.name)
        (self.path/'assets').mkdir()
        shutil.copy(ROOT/'assets/stamp.png',self.path/'assets')
        self.md=self.path/'README.md'
        self.md.write_text("Keep my opening.\n"+render.START+"\n"+render.STOP+"\nKeep my closing.\n")

    def test_reproducible(self):
        render.build(self.data,self.path)
        files=['README.md','assets/activity.svg','assets/hours.svg','assets/languages.svg','snapshot.json']
        one=[(self.path/k).read_bytes() for k in files]
        render.build(self.data,self.path)
        self.assertEqual(one,[(self.path/k).read_bytes() for k in files])
        txt=self.md.read_text(encoding='utf8')
        self.assertTrue(txt.startswith('Keep my opening.'))
        self.assertTrue(txt.endswith('Keep my closing.\n'))
        self.assertEqual(txt.count('<details>'),3)
        self.assertNotIn('https://',txt)

    def test_empty(self):
        self.data.update(weeks=[dict(commits=0,repos=0,days=0)]*12,
                         hours=[[0]*24 for _ in range(7)],repos=0)
        render.build(self.data,self.path)
        self.assertIn('0 public commits',self.md.read_text(encoding='utf8'))

    def test_totals(self):
        original=self.md.read_bytes()
        self.data['hours'][0][0]+=1
        with self.assertRaises(ValueError):
            render.build(self.data,self.path)
        self.assertEqual(self.md.read_bytes(),original)

    def test_missing_marker(self):
        self.md.write_text('Personal text')
        with self.assertRaises(ValueError):
            render.build(self.data,self.path)
        self.assertEqual(self.md.read_text(encoding='utf8'),'Personal text')
