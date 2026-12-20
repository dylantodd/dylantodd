"""Generate the profile, accessible SVGs and the optional weekly breakdown."""
import argparse
from base64 import b64encode
from datetime import date, datetime, timedelta, timezone
from charts import weekly, clock, mix, day, timespan, DAYS, total, pair
import json
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
START, STOP = "<!-- activity:begin -->", "<!-- activity:end -->"


def validate(data):
    def count(n):
        return type(n) is int and n >= 0

    if type(data) is not dict or set(data) != {'end','repos','hours','weeks','source'} or type(data['weeks']) is not list or any(
            set(w) != {'days','repos','commits'} for w in data['weeks']):
        raise ValueError('Unexpected snapshot field')
    end = date.fromisoformat(data["end"])
    if end.isoformat() != data['end'] or data['source']['as_of'] != (end+timedelta(days=1)).isoformat():
        raise ValueError('Unexpected date range.')
    check_source(data['source'])
    valid_weeks = len(data["weeks"]) == 12 and all(
        all(count(w[k]) for k in ("days", "repos", "commits"))
        and w["days"] <= min(7, w["commits"])
        and w["repos"] <= data["repos"]
        and bool(w["commits"]) == bool(w["days"]) == bool(w["repos"])
        for w in data["weeks"])
    valid_hours = type(data["hours"]) is list and len(data["hours"]) == 7 and all(
        type(row) is list and len(row) == 24 and all(count(h) for h in row) for row in data["hours"])
    if not (count(data["repos"]) and valid_weeks and valid_hours):
        raise ValueError("Invalid snapshot dimensions or counts")
    if sum(sum(row) for row in data["hours"]) != sum(w["commits"] for w in data["weeks"]):
        raise ValueError("Weekly and hourly totals disagree")
    if data['repos']>sum(w['repos'] for w in data['weeks']):
        raise ValueError('Inconsistent repository count.')
    return end - timedelta(days=83), end


def check_source(s):
    from sources import LANGUAGE
    valid=set(LANGUAGE.values())
    if type(s) is not dict or type(s.get('bytes')) is not dict or not set(s)=={'scanned','with_code','files','bytes','as_of'}:
        raise ValueError('Unexpected keys in language data')
    if date.fromisoformat(s["as_of"]).isoformat()!=s["as_of"]:
        raise ValueError("Unexpected date format.")
    if not all(type(s[k]) is int and s[k]>=0 for k in ('with_code','scanned','files')):
        raise ValueError('Invalid inventory')
    valid_bytes=all(k in valid and type(n) is int and n>0 for k,n in s['bytes'].items())
    if (not valid_bytes or s['with_code']>s['scanned'] or len(s['bytes'])>s['files']
           or bool(s['bytes'])!=bool(s['with_code']) or bool(s['bytes'])!=bool(s['files'])):
        raise ValueError('Invalid inventory totals')


def check(data):
    if 'private' not in data:
        return validate(data)
    if type(data) is not dict or set(data) != {'public','private','active_days'}:
        raise ValueError('Unexpected paired snapshot field.')
    a,b=pair(data)
    bounds=validate(a)
    if bounds != validate(b):
        raise ValueError('Mismatched public and private dates.')
    lo=sum(max(x['days'],y['days']) for x,y in zip(a['weeks'],b['weeks']))
    hi=sum(min(7,x['days']+y['days']) for x,y in zip(a['weeks'],b['weeks']))
    if type(data['active_days']) is not int or not lo<=data['active_days']<=hi:
        raise ValueError('Invalid count of unique active days.')
    return bounds


def readme(data,start,end):
    groups=pair(data)
    dual=len(groups)==2
    names=['Public','Private'] if dual else ['Public']
    counts=[sum(sum(g['hours'][i]) for g in groups) for i in range(7)]
    alt=f"{timespan(start,end)}. " + ', '.join(f'{total(g):,} {name.lower()} commits' for g,name in zip(groups,names))
    detail=", ".join(f"{d} {n}" for d,n in zip(DAYS,counts))
    inventory=[g['source'] for g in groups]
    keys=sorted(set().union(*(s['bytes'] for s in inventory)),
                key=lambda k:(-sum(s['bytes'].get(k,0) for s in inventory),k))
    shares=[]
    for name,s in zip(names,inventory):
        amount=sum(s['bytes'].values())
        share=', '.join(f'{k} {v/amount:.1%}' for k,v in sorted(s['bytes'].items(),key=lambda x:-x[1]))
        shares.append(f"{name} source. {share or 'No matching files'}")
    cols=' | '.join(f'{name} bytes | Share' for name in names)
    languages=[f'| Language | {cols} |','| --- |'+' ---: | ---: |'*len(groups)]
    for k in keys+['**Total**']:
        entry='| '+k+' |'
        for s in inventory:
            size=sum(s['bytes'].values())
            n=size if k=='**Total**' else s['bytes'].get(k,0)
            pct=f'{n/size:.2%}' if size else '0%'
            entry+=f' {n:,} | {pct} |'
        languages.append(entry)
    info=' '.join(f"{name} work includes {s['files']:,} distinct source files in {s['with_code']} of {s['scanned']} repos."
                  for name,s in zip(names,inventory))
    weeks=['| Week starting | '+' | '.join(n+' commits | Repos | Days' for n in names)+' |',
           '| --- |'+' ---: | ---: | ---: |'*len(names)]
    for i in reversed(range(12)):
        line='| '+day(start+timedelta(days=i*7))+' |'
        for group in groups:
            w=group['weeks'][i]
            line+=f" {w['commits']:,} | {w['repos']} | {w['days']} |"
        weeks.append(line)
    hours=['| Day | '+' | '.join(f'{i:02}' for i in range(0,24,2))+' |','| --- |'+' ---: |'*12]
    for j,label in enumerate(DAYS):
        row=[sum(sum(g['hours'][j][i:i+2]) for g in groups) for i in range(0,24,2)]
        hours.append('| '+label+' | '+' | '.join(str(x) if x else '·' for x in row)+' |')
    groups_text='public and private repositories' if dual else 'public repositories'
    public_note=' Shared commits count once, on the public side. Active days count a shared date once.' if dual else ''
    colors=' Teal marks public commits and amber marks private ones.' if dual else ''
    return f"""{START}
![{alt}.](./assets/activity.svg)

![{'. '.join(shares)}.](./assets/languages.svg)

![Commits by weekday in Central time. {detail}.](./assets/hours.svg)

<details>
<summary>Weekly activity</summary>

{chr(10).join(weeks)}

I count my commits on default branches of {groups_text} over 84 complete UTC days. Each point shows a weekly total. The dots beneath it represent individual commits, sampled proportionally above 300 per week.{colors}{public_note}

</details>

<details>
<summary>Languages and file counts</summary>

{info}

{chr(10).join(languages)}

The language mix covers the latest default branches of non-fork repos I've contributed to, including older projects. Identical files count once per visibility group. I include static sites under `dist/` and skip common third-party and minified files. These percentages include collaborators' code and templates.

</details>

<details>
<summary>Commit times by weekday</summary>

{chr(10).join(hours)}

Each column starts a two-hour block in U.S. Central time. Circle area represents commit count. The largest blocks appear in amber.

</details>
{STOP}"""


def build(data,root=ROOT):
    a,b=check(data)
    stamp=b64encode((root/'assets/stamp.png').read_bytes()).decode('ascii')
    old=(root/'README.md').read_text(encoding='utf-8')
    if old.count(START)!=1 or old.count(STOP)!=1 or old.index(START)>old.index(STOP):
        raise ValueError('Expected exactly one activity block')
    md=old.split(START)[0]+readme(data,a,b)+old.split(STOP)[1]
    result={'assets/activity.svg':weekly(data,a,b,stamp),'assets/hours.svg':clock(data),
            'assets/languages.svg':mix(data),'snapshot.json':json.dumps(data,indent=2)+'\n','README.md':md}
    for k,s in result.items():
        if k.endswith('.svg'):
            ElementTree.fromstring(s)
    for k,s in result.items():
        (root/k).write_text(s,encoding='utf-8',newline='\n')


def main():
    parser=argparse.ArgumentParser(description='Generate Dylan Todd’s GitHub profile graphics.')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--all',action='store_true',help='Refresh public and private totals via the local gh login.')
    mode.add_argument('--public',action='store_true',help='Explicitly replace any paired data with public activity.')
    mode.add_argument('--refresh',action='store_true',help='Weekly refresh. Preserve a paired snapshot without readers.')
    args=parser.parse_args()
    today=datetime.now(timezone.utc).date()
    end=today-timedelta(days=1)
    saved=json.loads((ROOT/'snapshot.json').read_text(encoding='utf8'))
    if args.all:
        from portfolio import paired
        data=paired(end)
        if 'private' in saved:
            previous=saved['private']['source']['scanned']
            now=data['private']['source']['scanned']
            if now<previous:
                print(f'Private repository coverage fell from {previous} to {now}. Check organization access.')
                if input('Replace the saved totals? [y/N] ').lower()!='y':
                    return
    elif args.public:
        from collect import collect
        data=collect(end, inventory=True)
        if not data['source']['scanned']:
            raise RuntimeError('No public coverage. Keep previous snapshot.')
    elif args.refresh:
        from portfolio import scheduled
        data=scheduled(end,saved)
        if data is None:
            return
        if 'private' in saved and data['private']['source']['scanned'] < saved['private']['source']['scanned']:
            raise RuntimeError('Private coverage dropped. Verify access, then refresh locally.')
    else:
        data=saved
    build(data)
    print('Profile generated. Review README.md, snapshot.json and the three SVGs before committing.')
    if 'private' in data:
        for name in ['public','private']:
            print(f"{name.title()} repos in inventory: {data[name]['source']['scanned']}")


if __name__=='__main__':
    try:
        main()
    except RuntimeError as err:
        raise SystemExit(str(err)) from None
    except (ValueError,KeyError,TypeError,AttributeError,EOFError,OSError,IndexError):
        raise SystemExit('Cannot validate the data or write the profile. Check access, dates and file permissions.') from None
