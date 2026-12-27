"""Offline checks for the local language inventory. All sample paths are fictional."""
from contextlib import redirect_stdout
from datetime import date
from io import StringIO
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import portfolio as p

TODAY = date(2026, 12, 20)


def repo(n, scope='private', fork=False):
    return dict(id=n, full_name=f'example-org/project-{n}', visibility=scope, fork=fork,
                private=scope != 'public', default_branch='release/site')


def simulate(*, changed=False, truncated=False, private=True, no_author=False):
    reads = 0

    def get(endpoint, fields):
        nonlocal reads
        url = urlsplit(endpoint)
        args = parse_qs(url.query)
        if url.path == 'user':
            return {'login': 'DylanTodd'}
        if url.path == 'user/repos':
            reads += 1
            assert args['visibility'] == ['all']
            assert args['affiliation'] == ['owner,collaborator,organization_member']
            rows = [repo(1, 'public'), repo(4, fork=True), repo(5, 'internal')]
            if private:
                rows.extend([repo(2), repo(3), repo(6)])
            if changed and reads > 1:
                rows.pop()
            return rows
        n = int(url.path.split('/')[2].split('-')[-1])
        assert n not in (4, 5)
        if url.path.endswith('/commits'):
            assert args == {'author': ['dylantodd'], 'sha': ['release/site'], 'per_page': ['1']}
            assert fields == '[.[] | .author.login]'
            return [] if n == 6 or (no_author and n != 1) else ['dylantodd']
        assert '/git/trees/release%2Fsite' in url.path and args == {'recursive': ['1']}
        assert n != 6
        return dict(truncated=truncated, tree=[
            dict(path='dist/index.html', size=80, sha='a'*40, mode='100644'),
            dict(path='dist/confidential.css', size=100, sha=f'{n:040x}', mode='100755'),
            dict(path='dist/vendor/lib.js', size=400, sha='d'*40, mode='100644'),
            dict(path='dist/app.min.js', size=250, sha='e'*40, mode='100644'),
            dict(path='dist/link.py', size=12, sha='f'*40, mode='120000'),
        ])
    return get


class Portfolio(unittest.TestCase):
    def setUp(self):
        env = patch.dict(p.os.environ, {'GITHUB_ACTIONS': 'false'})
        env.start()
        self.addCleanup(env.stop)

    def test_only_aggregates_and_counts(self):
        stream = StringIO()
        with patch.object(p, '_get', side_effect=simulate()), redirect_stdout(stream):
            groups = p.inventory(TODAY)
        self.assertEqual(groups, {
            'public': dict(scanned=1, with_code=1, files=2, projects={'CSS': 1, 'HTML': 1}, bytes={'HTML': 80, 'CSS': 100}, as_of='2026-12-20'),
            'private': dict(scanned=2, with_code=2, files=3, projects={'CSS': 2, 'HTML': 2}, bytes={'HTML': 80, 'CSS': 200}, as_of='2026-12-20'),
        })
        self.assertIn('Private repositories scanned: 2', stream.getvalue())
        for text in ['confidential', 'example-org', 'release/site', 'a'*40]:
            self.assertNotIn(text, json.dumps(groups) + stream.getvalue())

    def test_public_map_only_includes_listed_public_owners(self):
        fetch = simulate()

        def mixed(endpoint, fields):
            data = fetch(endpoint, fields)
            if endpoint.startswith('user/repos?'):
                for row in data:
                    # Even a listed organization with private repos stays off the map.
                    owner = 'HyphalFarms' if row['private'] else 'DylanTodd'
                    row['full_name'] = row['full_name'].replace('example-org', owner)
            return data

        with patch.object(p, '_get', side_effect=mixed), redirect_stdout(StringIO()):
            groups = p.inventory(TODAY)
        self.assertEqual(groups['public']['owners'], {'dylantodd': {'scanned': 1, 'with_code': 1}})
        self.assertNotIn('owners', groups['private'])
        for token in ('project-', 'hyphalfarms', 'release/site', 'confidential'):
            self.assertNotIn(token, json.dumps(groups).lower())

    def test_incomplete_or_invisible_coverage(self):
        for kwargs in [dict(changed=True), dict(private=False), dict(truncated=True), dict(no_author=True)]:
            with self.subTest(kwargs=kwargs), patch.object(p, '_get', side_effect=simulate(**kwargs)):
                with self.assertRaises(RuntimeError):
                    p.inventory(TODAY)

    def test_account_check(self):
        with patch.object(p, '_get', return_value={'login': 'another-account'}):
            with self.assertRaisesRegex(RuntimeError, 'dylantodd'):
                p.inventory(TODAY)

    def test_pagination(self):
        with patch.object(p, '_get', side_effect=[{'login': 'dylantodd'},
                                                [repo(i) for i in range(1, 101)], [repo(101)]]) as get:
            self.assertEqual(len(p._catalog()), 101)
            self.assertIn('page=2', get.call_args.args[0])

    def test_no_actions_scan(self):
        with patch.dict(p.os.environ, {'GITHUB_ACTIONS': 'true'}), patch.object(p, '_get') as get:
            with self.assertRaisesRegex(RuntimeError, 'locally'):
                p.inventory(TODAY)
            get.assert_not_called()

    def test_private_errors_are_not_printed(self):
        failure = Mock(returncode=1, stderr=b'hidden private details', stdout=b'confidential')
        with patch.object(p.subprocess, 'run', return_value=failure):
            with self.assertRaisesRegex(RuntimeError, 'GitHub read failed') as err:
                p.inventory(TODAY)
            self.assertNotIn('hidden', str(err.exception))
            self.assertNotIn('confidential', str(err.exception))

    def test_uninitialized_repo(self):
        error = Mock(returncode=1, stderr=b'gh: Git Repository is empty. (HTTP 409)', stdout=b'')
        with patch.object(p.subprocess, 'run', return_value=error):
            self.assertEqual(p._get('repos/owner/repo/commits?author=dylantodd', '.'), [])
            with self.assertRaises(RuntimeError):
                p._get('user/repos', '.')

    def test_partial_organization_access(self):
        response = Mock(returncode=0, stdout=b'HTTP/2.0 200 OK\r\nX-GitHub-SSO: partial-results; organizations=42\r\n\r\n[]')
        with patch.object(p.subprocess, 'run', return_value=response):
            with self.assertRaisesRegex(RuntimeError, 'Partial GitHub access'):
                p._get('user/repos', '.')

    def test_existing_login_only(self):
        response = Mock(returncode=0, stdout=b'HTTP/2.0 200 OK\nContent-Type: application/json\n\n{"login":"dylantodd"}')
        with patch.dict(p.os.environ, {'GH_TOKEN': 'unused', 'GITHUB_TOKEN': 'unused'}):
            with patch.object(p.subprocess, 'run', return_value=response) as run:
                self.assertEqual(p._get('user', '{login}'), {'login': 'dylantodd'})
                self.assertIn('GET', run.call_args.args[0])
                self.assertNotIn('GH_TOKEN', run.call_args.kwargs['env'])
                self.assertNotIn('GITHUB_TOKEN', run.call_args.kwargs['env'])
                self.assertTrue(run.call_args.kwargs['capture_output'])
