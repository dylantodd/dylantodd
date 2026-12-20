"""Offline build, motion, privacy and refresh tests."""
from datetime import date
from pathlib import Path
import json
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import render as r

END = date(2026,12,19)


def saved():
    return dict(end=END.isoformat(), daily=[1,0,2,0,0,0,3]*52)


def group(public=True):
    counts={'HTML':810,'JavaScript':100,'Python':90} if public else {'Python':430,'Go':22,'TypeScript':370}
    return dict(scanned=4,with_code=4,files=10,bytes=counts,as_of='2026-12-20')


class TestRender(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        self.assets=self.root/'assets'
        self.assets.mkdir()
        shutil.copyfile(r.ROOT/'assets/stamp.png',self.assets/'stamp.png')
        self.md=self.root/'README.md'
        self.md.write_text('Intro\n'+r.START+'old'+r.STOP+'\nEnd\n', encoding="utf-8")

    def test_rebuild(self):
        data=saved()
        r.build(data,self.root)
        result=self.md.read_text(encoding="utf-8")
        self.assertTrue(result.startswith('Intro\n'))
        self.assertTrue(result.endswith('\nEnd\n'))
        self.assertIn('72 public and private GitHub contributions over 36 active days',result)
        self.assertIn('312 contributions in 52 weeks',result)
        self.assertNotIn('hour',result.lower())
        self.assertNotIn('<details',result)
        self.assertNotIn('|',result)
        self.assertEqual(result.count('!['),2)
        for f in ['activity','year']:
            svg=(self.assets/(f+'.svg')).read_text(encoding="utf-8")
            ElementTree.fromstring(svg)
            self.assertIn('prefers-reduced-motion: no-preference',svg)
            self.assertIn('@keyframes',svg)
            for bad in ('<script','foreignObject','hour','NaN','href="https:'):
                self.assertNotIn(bad,svg)
        before={f:f.read_bytes() for f in self.root.rglob('*') if f.is_file()}
        r.build(data,self.root)
        self.assertTrue(all(f.read_bytes()==v for f,v in before.items()))

    def test_overlay_cleanup(self):
        for name in ('hours.svg','languages.svg'):
            (self.assets/name).write_text('old', encoding="utf-8")
        r.build(saved(),self.root)
        for name in ('hours.svg','languages.svg'):
            self.assertFalse((self.assets/name).exists())

    def test_reject_extras(self):
        sample=saved()
        for update in [dict(daily=[]),dict(daily=[1]*363+[False]),dict(daily=[-1]*364),
                       dict(hours=[]),dict(repository='example'),dict(languages={'public':group()}),
                       dict(languages={'public':group(),'private':dict(group(),as_of='2021-12-12')})]:
            with self.assertRaises(ValueError):
                r.build({**sample,**update},self.root)
        self.assertFalse((self.root/'snapshot.json').exists())

    def test_zero_and_large(self):
        for n in [0,1,3400]:
            r.build(dict(saved(),daily=[n]*364),self.root)
            svg=(self.assets/'activity.svg').read_text(encoding="utf-8")
            self.assertNotIn('nan',svg.lower())
            if n==3400: self.assertIn('≈',svg)

    def test_pair(self):
        groups={'public':group(),'private':group(False)}
        sample=dict(saved(),languages=groups)
        r.build(sample,self.root)
        self.assertIn('Public source',self.md.read_text(encoding="utf-8"))
        self.assertIn('Private source',self.md.read_text(encoding="utf-8"))
        self.assertIn('TypeScript',(self.assets/'languages.svg').read_text(encoding="utf-8"))
        self.assertEqual(self.md.read_text(encoding="utf-8").count('!['),3)
        self.assertEqual(json.loads((self.root/'snapshot.json').read_text(encoding="utf-8")),sample)

    def test_refresh_preserves_language_scan(self):
        sample=dict(saved(),languages={'public':group(),'private':group(False)})
        counts=sample['daily'][1:]+[10]
        with patch.object(r,'collect',return_value=counts):
            fresh=r.refresh(sample,END+r.DAY)
        self.assertEqual(fresh['languages'],sample['languages'])
        self.assertEqual(fresh['daily'],counts)
        self.assertEqual(fresh['end'],'2026-12-20')

    def test_detects_large_loss(self):
        with patch.object(r,'collect',return_value=[0]*364):
            with self.assertRaises(RuntimeError):
                r.refresh(saved(),END+r.DAY)
            self.assertEqual(r.refresh(saved(),END+r.DAY,accept_drop=True)['daily'],[0]*364)

    def test_bad_response_cannot_replace_data(self):
        r.build(saved(),self.root)
        previous=self.md.read_text(encoding="utf-8")
        with patch.object(r,'collect',return_value=[5]*363):
            with self.assertRaises(ValueError):
                r.build(r.refresh(saved(),END+r.DAY),self.root)
        self.assertEqual(self.md.read_text(encoding="utf-8"),previous)
