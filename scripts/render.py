"""Build self-contained charts from daily totals and an optional local language scan."""
from argparse import ArgumentParser
from datetime import date, datetime, timezone
import json
from pathlib import Path
from xml.etree import ElementTree

import charts
from atlas import OWNERS, description, nodes
from collect import collect, DAY, DAYS
from sources import LANGUAGE

ROOT = Path(__file__).resolve().parents[1]
START, STOP = "<!-- activity:begin -->", "<!-- activity:end -->"


def valid_date(s):
    d = date.fromisoformat(s)
    if d.isoformat() != s:
        raise ValueError('Unexpected date format.')
    return d


def check_source(s, *, public=False):
    required = {'scanned', 'with_code', 'files', 'bytes', 'as_of'}
    allowed = required | {'projects'}
    allowed.add('owners' if public else 'map_counts')
    if type(s) is not dict or not required <= set(s) <= allowed or type(s['bytes']) is not dict:
        raise ValueError('Unexpected language fields.')
    valid_date(s['as_of'])
    if not all(type(s[k]) is int and s[k] >= 0 for k in ('scanned', 'with_code', 'files')):
        raise ValueError('Unexpected inventory count.')
    scanned, source = s['scanned'], s['with_code']
    if (scanned <= 0 or source > scanned or len(s['bytes']) > s['files']
            or bool(s['bytes']) != bool(source) or bool(s['bytes']) != bool(s['files'])
            or any(k not in LANGUAGE.values() or type(v) is not int or v < 1 for k, v in s['bytes'].items())):
        raise ValueError('Invalid language totals.')
    # Old snapshots had only byte counts. Missing project counts are unknown.
    if 'projects' in s:
        counts = s['projects']
        if (type(counts) is not dict or not set(s['bytes']) <= set(counts)
                or any(k not in LANGUAGE.values() or type(v) is not int or not 1 <= v <= source
                       for k, v in counts.items()) or sum(counts.values()) < source):
            raise ValueError('Invalid language project counts.')
    if 'map_counts' in s:
        counts = s['map_counts']
        if (type(counts) is not dict or not set(counts) <= set(OWNERS)
                or any(type(n) is not int or n < 1 for n in counts.values())
                or sum(counts.values()) > scanned):
            raise ValueError('Invalid private map counts.')
    if 'owners' in s:
        owners = s['owners']
        if type(owners) is not dict or not owners or not set(owners) <= set(OWNERS):
            raise ValueError('Unexpected public owners.')
        for item in owners.values():
            if (type(item) is not dict or set(item) != {'scanned', 'with_code'}
                    or any(type(n) is not int for n in item.values())
                    or item['scanned'] < 1 or not 0 <= item['with_code'] <= item['scanned']):
                raise ValueError('Invalid public owner counts.')
        remaining = scanned - sum(item['scanned'] for item in owners.values())
        with_code = source - sum(item['with_code'] for item in owners.values())
        if not 0 <= with_code <= remaining:
            raise ValueError('Public map exceeds the inventory.')


def validate(data):
    if type(data) is not dict or set(data) not in ({'daily','end'}, {'daily','end','languages'}):
        raise ValueError('Unexpected snapshot fields.')
    end=valid_date(data['end'])
    values=data['daily']
    if (type(values) is not list or len(values)!=DAYS
            or any(type(v) is not int or v<0 or v>1000000 for v in values)):
        raise ValueError('Expected 52 complete weeks of daily totals.')
    if 'languages' in data:
        groups=data['languages']
        if type(groups) is not dict or set(groups)!={'public','private'}:
            raise ValueError('Expected both public and private language totals.')
        for scope, group in groups.items():
            check_source(group, public=scope == 'public')
        if groups['public']['as_of']!=groups['private']['as_of']:
            raise ValueError('Language scan dates disagree.')
    return end


def readme(data):
    end = validate(data)
    daily = data['daily']
    a = charts.timespan(end-83*DAY, end)
    b = charts.timespan(end-363*DAY, end)
    labels = ', '.join(map(str, charts.weeks(daily[-84:])))
    weekly = (f"![{a}. {sum(daily[-84:]):,} GitHub contributions over "
              f"{sum(bool(v) for v in daily[-84:])} active days. Weekly totals in order, "
              f"{labels}.](./assets/activity.svg)")
    year = (f"![{b}. {sum(daily):,} contributions in 52 weeks, clockwise from the top. "
            f"{sum(daily[:-84]):,} in the first 40 weeks and {sum(daily[-84:]):,} in the last 12.]"
            "(./assets/year.svg)")
    groups = data.get('languages')
    owners = groups and nodes(groups)
    blocks = [START]
    if owners:
        blocks.append(f"![{description(groups)}](./assets/ecosystem.svg)")
    blocks.append(weekly)
    if not owners:
        blocks.append(year)
    if 'languages' in data:
        summary = []
        for name in ('public', 'private'):
            group = data['languages'][name]
            amount = sum(group['bytes'].values())
            shares = ', '.join(f'{k} {charts.percent(v,amount)}' for k,v in group['bytes'].items())
            summary.append(f"{name.title()} source by bytes. {shares or 'No matching files'}.")
            if group.get('projects'):
                counts = ', '.join(f'{k} {v}' for k, v in group['projects'].items())
                summary.append(f"Repositories using each language. {counts}.")
        blocks.append(f"![{' '.join(summary)}](./assets/languages.svg)")
    if owners:
        blocks.extend(['<details>\n<summary>Explore 52 weeks of contributions</summary>', year, '</details>'])
    return '\n\n'.join(blocks + [STOP])


def build(data,root=ROOT):
    end=validate(data)
    old=(root/'README.md').read_text(encoding='utf-8')
    if old.count(START)!=1 or old.count(STOP)!=1 or old.index(START)>old.index(STOP):
        raise ValueError('Expected exactly one activity block.')
    result={'README.md':old.split(START)[0]+readme(data)+old.split(STOP)[1],
            'assets/activity.svg':charts.weekly(data['daily'],end),
            'assets/year.svg':charts.year(data['daily'],end),
            'snapshot.json':json.dumps(data,separators=(',',':'))+'\n'}
    if 'languages' in data:
        result['assets/languages.svg']=charts.mix(data['languages'])
        if nodes(data['languages']):
            result['assets/ecosystem.svg'] = charts.ecosystem(data['languages'])
    for k,s in result.items():
        if k.endswith('.svg'):
            ElementTree.fromstring(s)
    for k,s in result.items():
        (root/k).write_text(s,encoding='utf-8',newline='\n')
    # Remove stale generated assets when a scan is removed or replaced.
    for asset in ('assets/hours.svg', 'assets/languages.svg', 'assets/ecosystem.svg'):
        if asset not in result:
            (root/asset).unlink(missing_ok=True)


def refresh(saved,end,*,accept_drop=False):
    last=validate(saved)
    if end<last:
        raise RuntimeError('Check the system date. The saved snapshot is newer.')
    fresh=collect(end)
    overlap=DAYS-(end-last).days
    if overlap>0 and not accept_drop:
        before=sum(saved['daily'][-overlap:])
        after=sum(fresh[:overlap])
        if after<before*.90:
            raise RuntimeError('Overlapping calendar dates lost over 10% of their contributions. '
                               'Check private sharing and GitHub indexing before accepting a drop.')
    updated=dict(saved,end=end.isoformat(),daily=fresh)
    validate(updated)
    return updated


def main():
    parser=ArgumentParser(description='Generate Dylan Todd’s GitHub profile graphics.')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--update', action='store_true',
                      help='Refresh the calendar, both language charts and the map locally in one pass.')
    mode.add_argument('--refresh',action='store_true',help='Update the shared calendar. Preserve both language charts.')
    mode.add_argument('--all',action='store_true',help='Refresh both language charts and the project map using the local gh login.')
    mode.add_argument('--no-languages',action='store_true',help='Remove the source inventory, the language charts and the map.')
    parser.add_argument('--accept-drop',action='store_true',help='Allow a verified decrease in historical calendar counts or private coverage.')
    args=parser.parse_args()
    today=datetime.now(timezone.utc).date()
    data=json.loads((ROOT/'snapshot.json').read_text(encoding='utf8'))
    # A commit-only snapshot has different units and repository scope.
    # Replace both datasets together, without comparing unlike totals.
    if data.get('scope') == 'selected-default-branch-commits-v1':
        if not args.update:
            raise ValueError('Run --update locally once to restore the GitHub contribution calendar.')
        data = {'end': (today-DAY).isoformat(), 'daily': collect(today-DAY)}
    else:
        if args.update or args.all:
            # Discard any former map membership before validating an older scan.
            # Keep full inventory totals for the private coverage check.
            for scope, field in [('public', 'owners'), ('private', 'map_counts')]:
                data.get('languages', {}).get(scope, {}).pop(field, None)
        validate(data)
        if args.refresh or args.update:
            data=refresh(data,today-DAY,accept_drop=args.accept_drop)
    if args.all or args.update:
        from portfolio import inventory
        groups=inventory(today)
        if 'languages' in data and not args.accept_drop:
            if groups['private']['scanned']<data['languages']['private']['scanned']:
                raise RuntimeError('Private coverage fell. Check organization access before accepting a drop.')
        data['languages']=groups
    elif args.no_languages:
        data.pop('languages',None)
    build(data, ROOT)
    print('Profile ready. Review the generated charts and aggregates before committing.')


if __name__=='__main__':
    try:
        main()
    except (ValueError,RuntimeError) as exc:
        raise SystemExit(str(exc)) from None
    except (KeyError,TypeError,AttributeError,OSError,IndexError):
        raise SystemExit('Cannot verify or write the profile. Check access and input format.') from None
