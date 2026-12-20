"""No network or credentials required. All identities and file data here are fictional."""
from datetime import datetime,date,timezone,timedelta
from pathlib import Path
import sys, os, unittest, json
from unittest.mock import patch, Mock
from urllib.parse import urlsplit,parse_qs
from copy import deepcopy
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from shutil import copyfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import collect, portfolio as p, render, charts
from sources import summarize
END=date(2026,12,19)


def sample_repo(i,scope='private',fork=False):
    return dict(id=i,full_name=f'hidden-owner/hidden-{i}',private=scope!='public',
                visibility=scope,default_branch='new/default',fork=fork)


def get_api(*,drift=False,truncate=False,private=True,public_only=False):
    reads=0
    def get(path):
        nonlocal reads
        url=urlsplit(path)
        args=parse_qs(url.query)
        if url.path=='user':
            return {'login':'DylanTodd'}
        if url.path=='user/repos':
            reads+=1
            rows=[sample_repo(1,'public')] if args['visibility']==['all'] else []
            if private and not public_only:
                rows.extend([sample_repo(2),sample_repo(3),sample_repo(4,fork=True),sample_repo(5,'internal')])
            if drift and reads>1:
                rows.pop(1)
            return rows
        number=int(url.path.split('/')[2].split('-')[-1])
        if url.path.endswith('/commits'):
            assert args['author']==['dylantodd'] and args['sha']==['new/default']
            if 'since' in args:
                assert args['since']==['2026-09-27T00:00:00Z'] and args['until']==['2026-12-19T23:59:59Z']
            if number==3 and 'since' in args:
                return []
            def make(i):
                return {'sha':f'{i:040x}', 'author':{'login':'dylantodd'},'commit':{
                    'committer':{'date':'2026-12-18T18:00:00Z'},'message':'private-message'}}
            return [make(1),make(2)] if number==2 else [make(number)]
        assert '/git/trees/new%2Fdefault' in path
        return dict(truncated=truncate,tree=[dict(path='dist/index.html',sha='a'*40,
            size=300,mode='100644',type='blob'),dict(path='dist/hidden-path.css',
            sha=f'{100+number:040x}',size=200,mode='100644',type='blob')])
    return get


class Portfolio(unittest.TestCase):
    @patch.object(p,'github',return_value=get_api())
    def test_summary_and_no_metadata(self,gh):
        out=p.paired(END)
        self.assertEqual(out['active_days'],1)
        self.assertEqual(charts.total(out['public']),1)
        self.assertEqual(charts.total(out['private']),1)
        self.assertEqual(out['private']['repos'],1)
        self.assertEqual(out['private']['source']['scanned'],2)
        self.assertEqual(out['private']['source']['bytes'],{'HTML':300,'CSS':400})
        self.assertEqual(out['public']['source']['files'],2)
        with TemporaryDirectory() as folder:
            path=Path(folder)
            (path/'assets').mkdir()
            copyfile(ROOT/'README.md',path/'README.md')
            copyfile(ROOT/'assets/stamp.png',path/'assets/stamp.png')
            render.build(out,path)
            for f in (path/'assets').glob('*.svg'):
                ET.parse(f)
            full=''.join(f.read_text(encoding='utf8') for f in path.rglob('*') if f.is_file() and f.suffix!='.png')
            for forbidden in ['hidden-owner','hidden-path','new/default','a'*40,'private-message']:
                self.assertNotIn(forbidden,full)
            self.assertIn('Private bytes',full)
            self.assertIn('Public bytes',full)

    def test_missing_or_changing_access(self):
        for kwargs in [dict(drift=True),dict(private=False),dict(truncate=True)]:
            with patch.object(p,'github',return_value=get_api(**kwargs)):
                with self.assertRaises(RuntimeError):
                    p.paired(END)

    def test_uses_only_account_requested(self):
        with self.assertRaises(RuntimeError):
            p.catalog(lambda path: {'login':'someoneelse'},'all')

    def test_pages(self):
        pages=Mock(side_effect=[list(range(100)),[100]])
        self.assertEqual(list(p.pages(pages,'test')),list(range(101)))
        self.assertIn('page=2',pages.call_args.args[0])

    def test_private_reader(self):
        with patch.object(p,'github',return_value=get_api()),patch.object(p,'_scan') as scan,patch.object(p,'_trees') as trees:
            scan.side_effect=lambda a,b,r,n:n.update({101:'example/project'})
            trees.return_value=[[('example.py',11,'b'*40)]]
            paired=p.paired(END,readers=['unused'])
            render.check(paired)
            with self.assertRaises(RuntimeError):
                p.paired(END,readers=['unused','unused'])
        with patch.dict(os.environ,{'READ_01':'classic-not-allowed'},clear=True):
            with self.assertRaises(RuntimeError):
                p.scheduled(END,{})

    def test_protect_manual_data(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertIsNone(p.scheduled(END,{'private':{}}))

    def test_error_redaction(self):
        with patch.object(p.subprocess,'run') as run:
            run.return_value=Mock(returncode=1,stderr=b'private message',stdout=b'secret')
            with self.assertRaisesRegex(RuntimeError,'GitHub read failed') as error:
                p.github('fake')('user')
            self.assertNotIn('secret',str(error.exception))
            self.assertNotIn('private message',str(error.exception))
            self.assertNotIn('fake',str(run.call_args.args[0]))
            self.assertEqual(run.call_args.kwargs['env']['GH_TOKEN'],'fake')
            self.assertIn('GET',run.call_args.args[0])

    def test_empty_repository(self):
        with patch.object(p.subprocess,'run') as run:
            run.return_value=Mock(returncode=1,stderr=b'HTTP 409',stdout=b'Git Repository is empty.')
            self.assertEqual(p.github()('repos/hello/world/commits?author=dylantodd'),[])

    def test_windows_time(self):
        with patch.object(collect,'LOCAL',None):
            for day,hour,offset in [('2026-03-08',7,-6),('2026-03-08',8,-5),
                                    ('2026-11-01',6,-5),('2026-11-01',7,-6)]:
                t=datetime.fromisoformat(day).replace(hour=hour,tzinfo=timezone.utc)
                self.assertEqual(collect.central(t).utcoffset(),timedelta(hours=offset))

    def test_cloudflare_dist(self):
        tree=[('dist/index.html',20,'a'*40),('dist/assets/app.js',10,'b'*40),
              ('dist/vendor/lib.js',30,'c'*40),('dist/main.min.js',45,'d'*40),
              ('dist/dist/app.ts',10,'e'*40),('dist/node_modules/a.css',10,'4'*40)]
        self.assertEqual(summarize([tree])['bytes'],{'HTML':20,'JavaScript':10})
        self.assertEqual(summarize([tree[1:]])['files'],0)

    def test_validation(self):
        with patch.object(p,'github',return_value=get_api()):
            saved=p.paired(END)
        for change in (lambda s:s.update(debug='not allowed'),
                       lambda s:s['private'].update(identities=[]),
                       lambda s:s['private']['source']['bytes'].update(secret=42),
                       lambda s:s['private']['weeks'][0].update(path='example'),
                       lambda s:s.update(active_days=22),
                       lambda s:s['public'].update(end='2026-01-01')):
            copy=deepcopy(saved)
            change(copy)
            with self.assertRaises(ValueError):
                render.check(copy)

    def test_many_languages_and_large_counts(self):
        with patch.object(p,'github',return_value=get_api()):
            data=p.paired(END)
        data['private']['source']['bytes']={k:100 for k in
            'Go PowerShell C# Python R Swift TypeScript JavaScript HTML CSS'.split()}
        data['private']['weeks'][11]['commits']=3000
        for markup in [charts.mix(data),charts.clock(data),charts.weekly(data,END-timedelta(days=83),END,'')]:
            ET.fromstring(markup)
            self.assertNotIn('nan',markup)
        self.assertIn('Other',charts.mix(data))

    def test_non_code_private_repos_and_empty_groups(self):
        with patch.object(p,'github',return_value=get_api()):
            data=p.paired(END)
        for key in ['private','public']:
            data[key]['source'].update(with_code=0,files=0,bytes={})
            a,b=render.check(data)
            ET.fromstring(charts.mix(data))
            self.assertIn('No matching files',charts.mix(data))
            self.assertIn('No matching files',render.readme(data,a,b))

    def test_empty_repository_stderr_only(self):
        with patch.object(p.subprocess,'run') as run:
            run.return_value=Mock(returncode=1,stderr=b'gh: Git Repository is empty. (HTTP 409)',stdout=b'')
            self.assertEqual(p.github()('repos/foo/bar/commits?author=dylantodd'),[])

    def test_docs_align_with_automation(self):
        wf=(ROOT/'.github/workflows/activity.yml').read_text(encoding='utf8')
        for name in p.SLOTS:
            self.assertIn('secrets.PROFILE_'+name,wf)
        self.assertNotIn('pull_request_target',wf)
