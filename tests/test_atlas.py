"""Checks for the public project map and migration from byte-only snapshots."""
from contextlib import redirect_stdout
from copy import deepcopy
from datetime import datetime, timezone
from io import StringIO
import json
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import atlas
import render
import test_render
from test_render import saved, group


def sample():
    public = dict(group(), projects={'HTML': 4, 'JavaScript': 3, 'Python': 1}, scanned=5,
                  owners={'dylantodd': {'scanned': 3, 'with_code': 3},
                          'hyphalfarms': {'scanned': 2, 'with_code': 1}})
    return dict(saved(), languages={'public': public, 'private': group(False)})


class Atlas(TestCase):
    setUp = test_render.TestRender.setUp

    def test_byte_only_migration_and_removal(self):
        data = sample()
        render.build(data, self.root)
        mapped = self.assets/'ecosystem.svg'
        svg = mapped.read_text(encoding='utf8')
        ET.fromstring(svg)
        self.assertIn('5 public repositories on the map.', svg)
        self.assertNotIn('total only', svg)
        self.assertIn('>Hyphal</text>', svg)
        self.assertNotIn('Hyphal Farms', svg)
        self.assertIn('prefers-reduced-motion: no-preference', svg)
        for token in ['<script', 'foreignObject', 'href=', 'https:', 'NaN']:
            self.assertNotIn(token, svg)
        readme = self.md.read_text(encoding='utf8')
        self.assertTrue(readme.startswith('Intro\n'))
        self.assertTrue(readme.endswith('\nEnd\n'))
        self.assertIn('HTML 4, JavaScript 3, Python 1', readme)
        self.assertEqual(readme.count('Repositories using each language.'), 1)
        self.assertEqual(readme.count('!['), 4)
        self.assertIn('year.svg', readme.split('<details>')[1].split('</details>')[0])
        data['languages']['private']['projects'] = {'Python': 3, 'Go': 2, 'TypeScript': 2}
        render.build(data, self.root)
        self.assertIn('Python 3, Go 2, TypeScript 2', self.md.read_text(encoding='utf8'))
        self.assertEqual(mapped.read_text(encoding='utf8'), svg)
        render.build(saved(), self.root)
        self.assertFalse(mapped.exists())
        self.assertNotIn('ecosystem.svg', self.md.read_text(encoding='utf8'))

    def test_public_and_private_counts_without_links(self):
        data = sample()
        groups = data['languages']
        groups['private']['map_counts'] = {'hyphalfarms': 1, 'oddfieldproductions': 1, 'idleprophets': 1}
        render.build(data, self.root)
        nodes = atlas.nodes(groups)
        self.assertEqual(nodes['hyphalfarms'].total, 3)
        self.assertEqual(nodes['oddfieldproductions'].public, 0)
        self.assertEqual(sum(n.total for n in nodes.values()), 8)
        self.assertEqual(atlas.totals(groups), atlas.Counts(5, 3))
        content = self.md.read_text(encoding='utf8')
        self.assertNotIn('https://', content)
        self.assertNotIn('[Hyphal]', content)
        self.assertNotIn('[Faro]', content)
        svg = (self.assets/'ecosystem.svg').read_text(encoding='utf8')
        self.assertNotIn('total only', svg)
        self.assertNotIn('2 public  ·  1 private', svg)
        self.assertIn('>9 repositories · 4 featured accounts · Dec 20, 2026</text>', svg)
        summary = '9 repositories in total. The map shows 8 of them across 4 featured accounts.'
        self.assertIn(f'<desc id="desc">{summary}', svg)
        self.assertIn(f'![{summary}', content)
        for label in ('Public', 'Private'):
            self.assertEqual(svg.count(f'>{label}</text>'), 1)
        self.assertIn('@keyframes orbit', svg)
        self.assertIn('@keyframes stream', svg)
        self.assertNotIn('https://', svg)
        self.assertNotIn('href=', svg)

    def test_unfeatured_repositories_change_total_without_adding_orbits(self):
        data = sample()
        groups = data['languages']
        groups['public'].pop('owners')
        groups['private']['map_counts'] = {'idleprophets': 2}
        for scanned, total in [(5, '9'), (1000, '1,004')]:
            with self.subTest(scanned=scanned):
                groups['public']['scanned'] = scanned
                render.build(data, self.root)
                svg = ET.parse(self.assets/'ecosystem.svg').getroot()
                self.assertEqual(len(svg.findall('.//*[@class="orbit"]')), 1)
                self.assertIn(f'{total} repositories · 1 featured account · Dec 20, 2026',
                              list(svg.itertext()))
                self.assertIn('The map shows 2 of them across 1 featured account.',
                              self.md.read_text(encoding='utf8'))

    def test_malformed_or_unapproved_private_counts_rejected(self):
        for counts in [{'notapproved': 1}, {'secret': 1}, {'dylantodd': False},
                       {'dylantodd': 5}, {'dotlao': 0}, {'hyphalfarms': -1},
                       {'idleprophets': {'name': 'secret'}}, None, []]:
            with self.subTest(counts=counts), self.assertRaises(ValueError):
                data = sample()
                data['languages']['private']['map_counts'] = counts
                render.build(data, self.root)

    def test_six_organizations_and_personal_orbit(self):
        data = sample()
        groups = data['languages']
        groups['private'].update(scanned=40, map_counts={
            'dylantodd': 1, 'farodigitalstudio': 29, 'clewinvestigations': 2, 'dotlao': 1,
            'oddfieldproductions': 2, 'idleprophets': 5})
        render.build(data, self.root)
        self.assertEqual(atlas.totals(groups).total, 45)
        self.assertEqual(len(atlas.nodes(groups)), 7)
        svg = ET.parse(self.assets/'ecosystem.svg').getroot()
        self.assertEqual(len(svg.findall('.//*[@class="stream"]')), 6)
        self.assertEqual(len(svg.findall('.//*[@class="orbit"]')), 7)
        self.assertNotIn('https://', self.md.read_text(encoding='utf8'))

    def test_unknown_or_private_owners_rejected(self):
        for scope, update in [
            ('private', {'owners': {'dylantodd': {'scanned': 1, 'with_code': 1}}}),
            ('public', {'owners': {'unlisted': {'scanned': 1, 'with_code': 1}}}),
            ('public', {'owners': {'dylantodd': {'scanned': 3, 'with_code': 1}}}),
            ('public', {'owners': {'dylantodd': {'scanned': 2, 'with_code': True}}}),
            ('public', {'owners': {'dylantodd': {'scanned': 1, 'with_code': 1, 'repo': 'secret'}}}),
        ]:
            with self.subTest(update=update), self.assertRaises(ValueError):
                data = sample()
                data['languages'][scope].update(update)
                render.build(data, self.root)
        self.assertFalse((self.root/'snapshot.json').exists())

    def test_project_counts_must_be_aggregate_and_possible(self):
        for update in [{'HTML': True}, {'HTML': 5}, {'HTML': 0}, {'repo': 1}, {}]:
            data = sample()
            counts = data['languages']['public']['projects']
            if update:
                counts.update(update)
            else:
                counts.clear()
            with self.subTest(update=update), self.assertRaises(ValueError):
                render.validate(data)

    def test_calendar_refresh_keeps_map_and_source_data(self):
        data = sample()
        data['languages']['private']['map_counts'] = {'idleprophets': 2}
        before = deepcopy(data['languages'])
        render.build(data, self.root)
        charts = [self.assets/name for name in ('languages.svg', 'ecosystem.svg')]
        original = [path.read_bytes() for path in charts]
        with patch.object(render, 'collect', return_value=data['daily'][1:]+[3]):
            after = render.refresh(data, render.validate(data)+render.DAY)
        render.build(after, self.root)
        self.assertEqual(after['languages'], before)
        self.assertEqual([path.read_bytes() for path in charts], original)

    def test_dense_map_and_no_source(self):
        data = sample()
        block = data['languages']['public']
        block.update(scanned=len(atlas.OWNERS)*25, with_code=0, projects={}, files=0, bytes={},
                     owners={name: {'scanned': 25, 'with_code': 0} for name in atlas.OWNERS})
        render.build(data, self.root)
        self.assertIn('>Clew</text>', (self.assets/'ecosystem.svg').read_text(encoding='utf8'))
        self.assertIn('No matching files', (self.assets/'languages.svg').read_text(encoding='utf8'))

    def run_update(self, groups):
        with patch.object(render, 'ROOT', self.root), patch.object(sys, 'argv', ['render.py', '--update']), \
                patch.object(render, 'collect', return_value=saved()['daily'][1:]+[12]), \
                patch.object(render, 'datetime', wraps=datetime) as clock, \
                patch('portfolio.inventory', return_value=groups), redirect_stdout(StringIO()):
            clock.now.return_value = datetime(2026, 12, 21, tzinfo=timezone.utc)
            render.main()

    def test_local_update_and_coverage_guard(self):
        render.build(sample(), self.root)
        groups = sample()['languages']
        groups['private']['projects'] = {'Python': 3, 'Go': 2, 'TypeScript': 2}
        self.run_update(groups)
        result = json.loads((self.root/'snapshot.json').read_text(encoding='utf8'))
        self.assertEqual(result['end'], '2026-12-20')
        self.assertEqual(result['daily'][-1], 12)
        self.assertEqual(result['languages'], groups)
        before = {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        groups['private']['scanned'] -= 1
        with self.assertRaisesRegex(RuntimeError, 'Private coverage'):
            self.run_update(groups)
        self.assertTrue(all(p.read_bytes() == content for p, content in before.items()))

    def test_update_replaces_selected_commits_with_account_contributions(self):
        old = dict(sample(), scope='selected-default-branch-commits-v1', daily=[999]*364)
        file = self.root/'snapshot.json'
        file.write_text(json.dumps(old), encoding='utf8')
        groups = sample()['languages']
        groups['private']['map_counts'] = {'idleprophets': 2}
        self.run_update(groups)
        updated = json.loads(file.read_text(encoding='utf8'))
        self.assertNotIn('scope', updated)
        self.assertEqual(updated['daily'], saved()['daily'][1:]+[12])
        self.assertEqual(updated['languages'], groups)
        content = self.md.read_text(encoding='utf8')
        self.assertIn('GitHub contributions', content)
        self.assertIn('Explore 52 weeks of contributions', content)
        self.assertNotIn('https://', content)

    def test_update_removes_old_attribution_even_if_list_changed(self):
        old = sample()
        old['languages']['public']['owners']['retired-org'] = {'scanned': 2, 'with_code': 1}
        old['languages']['private']['map_counts'] = {'retired-org': 1}
        file = self.root/'snapshot.json'
        file.write_text(json.dumps(old), encoding='utf8')
        groups = sample()['languages']
        self.run_update(groups)
        self.assertEqual(json.loads(file.read_text(encoding='utf8'))['languages'], groups)
        for path in self.root.rglob('*'):
            if path.is_file():
                self.assertNotIn(b'retired-org', path.read_bytes())
