"""Build self-contained charts from daily totals and an optional local language scan."""
from argparse import ArgumentParser
from base64 import b64encode
from datetime import date, datetime, timezone
import json
from pathlib import Path
from xml.etree import ElementTree

import charts
from collect import collect, DAY, DAYS
from sources import LANGUAGE

ROOT = Path(__file__).resolve().parents[1]
START, STOP = "<!-- activity:begin -->", "<!-- activity:end -->"


def valid_date(s):
    d = date.fromisoformat(s)
    if d.isoformat() != s:
        raise ValueError('Unexpected date format.')
    return d


def check_source(s):
    if (type(s) is not dict or set(s) != {'scanned','with_code','files','bytes','as_of'}
            or type(s['bytes']) is not dict):
        raise ValueError('Unexpected language fields.')
    valid_date(s['as_of'])
    if not all(type(s[k]) is int and s[k]>=0 for k in ('scanned','with_code','files')):
        raise ValueError('Unexpected inventory count.')
    if (s['scanned']<=0 or s['with_code']>s['scanned'] or len(s['bytes'])>s['files']
            or bool(s['bytes'])!=bool(s['with_code']) or bool(s['bytes'])!=bool(s['files'])
            or any(k not in LANGUAGE.values() or type(v) is not int or v<1 for k,v in s['bytes'].items())):
        raise ValueError('Invalid language totals.')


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
        for group in groups.values():
            check_source(group)
        if groups['public']['as_of']!=groups['private']['as_of']:
            raise ValueError('Language scan dates disagree.')
    return end


def readme(data):
    end=validate(data)
    daily=data['daily']
    a=charts.timespan(end-83*DAY,end)
    b=charts.timespan(end-363*DAY,end)
    labels=', '.join(map(str,charts.weeks(daily[-84:])))
    lines=[START,
        f"![{a}. {sum(daily[-84:]):,} public and private GitHub contributions over {sum(bool(v) for v in daily[-84:])} active days. Weekly totals in order, {labels}.](./assets/activity.svg)",
        "",f"![{b}. {sum(daily):,} contributions in 52 weeks, clockwise from the top. {sum(daily[:-84]):,} in the first 40 weeks and {sum(daily[-84:]):,} in the last 12.](./assets/year.svg)"]
    if 'languages' in data:
        summary=[]
        for name in ('public','private'):
            group=data['languages'][name]
            amount=sum(group['bytes'].values())
            shares=', '.join(f'{k} {charts.percent(v,amount)}' for k,v in group['bytes'].items())
            summary.append(f"{name.title()} source by bytes. {shares or 'No matching files'}.")
        lines.extend(['',f"![{' '.join(summary)}](./assets/languages.svg)"])
    return '\n'.join(lines+[STOP])


def build(data,root=ROOT):
    end=validate(data)
    stamp=b64encode((root/'assets/stamp.png').read_bytes()).decode('ascii')
    old=(root/'README.md').read_text(encoding='utf-8')
    if old.count(START)!=1 or old.count(STOP)!=1 or old.index(START)>old.index(STOP):
        raise ValueError('Expected exactly one activity block.')
    result={'README.md':old.split(START)[0]+readme(data)+old.split(STOP)[1],
            'assets/activity.svg':charts.weekly(data['daily'],end,stamp),
            'assets/year.svg':charts.year(data['daily'],end),
            'snapshot.json':json.dumps(data,separators=(',',':'))+'\n'}
    if 'languages' in data:
        result['assets/languages.svg']=charts.mix(data['languages'])
    for k,s in result.items():
        if k.endswith('.svg'):
            ElementTree.fromstring(s)
    for k,s in result.items():
        (root/k).write_text(s,encoding='utf-8',newline='\n')
    # Remove only the two obsolete generated assets, including on a v2 overlay.
    (root/'assets/hours.svg').unlink(missing_ok=True)
    if 'languages' not in data:
        (root/'assets/languages.svg').unlink(missing_ok=True)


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
    mode.add_argument('--refresh',action='store_true',help='Update the shared calendar. Preserve both language charts.')
    mode.add_argument('--all',action='store_true',help='Add or refresh both language donuts using the local gh login.')
    mode.add_argument('--no-languages',action='store_true',help='Remove the language snapshot and both donuts.')
    parser.add_argument('--accept-drop',action='store_true',help='Allow a verified decrease in historical calendar counts or private coverage.')
    args=parser.parse_args()
    today=datetime.now(timezone.utc).date()
    data=json.loads((ROOT/'snapshot.json').read_text(encoding='utf8'))
    validate(data)
    if args.refresh:
        data=refresh(data,today-DAY,accept_drop=args.accept_drop)
    elif args.all:
        from portfolio import inventory
        groups=inventory(today)
        if 'languages' in data and not args.accept_drop:
            if groups['private']['scanned']<data['languages']['private']['scanned']:
                raise RuntimeError('Private coverage fell. Check organization access before accepting a drop.')
        data['languages']=groups
    elif args.no_languages:
        data.pop('languages',None)
    build(data)
    print('Profile ready. Review the generated charts and aggregates before committing.')


if __name__=='__main__':
    try:
        main()
    except (ValueError,RuntimeError) as exc:
        raise SystemExit(str(exc)) from None
    except (KeyError,TypeError,AttributeError,OSError,IndexError):
        raise SystemExit('Cannot verify or write the profile. Check access and input format.') from None
