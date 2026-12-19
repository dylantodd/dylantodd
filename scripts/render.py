"""Generate the profile, accessible SVGs and the optional weekly breakdown."""
import argparse
from base64 import b64encode
from datetime import date, datetime, timedelta, timezone
from html import escape
import json
import math
from pathlib import Path
from random import Random
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
START, STOP = "<!-- activity:begin -->", "<!-- activity:end -->"
WEEKDAYS = "Mon Tue Wed Thu Fri Sat Sun".split()
WIDTH = 800
PEARL, COOL, GOLD, FAINT = "#f3eee4", "#b7d8da", "#edcca3", "#a6bac4"


def validate(data):
    def count(n):
        return type(n) is int and n >= 0

    end = date.fromisoformat(data["end"])
    valid_weeks = len(data["weeks"]) == 12 and all(
        all(count(w[k]) for k in ("days", "repos", "commits"))
        and w["days"] <= min(7, w["commits"])
        and w["repos"] <= data["repos"]
        for w in data["weeks"])
    valid_hours = len(data["hours"]) == 7 and all(
        len(row) == 24 and all(count(h) for h in row) for row in data["hours"])
    if not (count(data["repos"]) and valid_weeks and valid_hours):
        raise ValueError("Invalid snapshot dimensions or counts")
    if sum(sum(row) for row in data["hours"]) != sum(w["commits"] for w in data["weeks"]):
        raise ValueError("Weekly and hourly totals disagree")
    return end - timedelta(days=83), end


def day(d):
    return f"{d:%b} {d.day}"


def timespan(a,b):
    first = day(a) + (f", {a.year}" if a.year != b.year else "")
    return f"{first} – {day(b)}, {b.year}"


def text(x,y,content,size=16,fill=PEARL,align="start",weight=400,track=0):
    return (f'<text x="{x}" y="{y}" text-anchor="{align}" fill="{fill}" '
            f'font-weight="{weight}" letter-spacing="{track}" font-size="{size}">'
            f'{escape(str(content))}</text>')


def dot(x,y,r,fill,opacity=1):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{fill}" opacity="{opacity:.2f}"/>'


def line(x,y,x2,y2,opacity=.17):
    return (f'<path d="M{x} {y} L{x2} {y2}" stroke="{FAINT}" stroke-opacity="{opacity}" '
            'stroke-width="1" fill="none"/>')


def frame(label,height):
    return [f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" role="img" aria-labelledby="heading">
<title id="heading">{escape(label)}</title>
<defs>
 <linearGradient id="ground" x2="1" y2=".38"><stop stop-color="#0b131c"/><stop offset=".6" stop-color="#101e29"/><stop offset="1" stop-color="#151a1e"/></linearGradient>
 <radialGradient id="halo">
   <stop stop-color="#ffe5bc" stop-opacity=".64"/><stop offset=".2" stop-color="#e7be93" stop-opacity=".24"/><stop offset="1" stop-color="#d79b62" stop-opacity="0"/>
 </radialGradient>
 <linearGradient id="trace"><stop stop-color="#7cb9c6"/><stop offset=".6" stop-color="#c3e4dd"/><stop offset="1" stop-color="#eac49d"/></linearGradient>
 <linearGradient id="fill" x2="0" y2="1"><stop stop-color="#8dbdc5" stop-opacity=".21"/><stop offset="1" stop-color="#7aabbf" stop-opacity="0"/></linearGradient>
 <clipPath id="window"><rect width="800" height="{height}" rx="16"/></clipPath>
</defs>
<g clip-path="url(#window)" font-family="Arial, Helvetica, sans-serif">
<rect width="800" height="{height}" fill="url(#ground)"/>"""]


def weekly(data, start, end, stamp):
    values = [w["commits"] for w in data["weeks"]]
    total, active = sum(values), sum(w["days"] for w in data["weeks"])
    span = timespan(start, end)
    svg = frame(f"Public work, {span}. Commits by week: " + ", ".join(map(str,values)), 346)
    add = svg.append
    rand = Random(944)
    # Fine dust is decoration. Only the twelve numbered points encode values.
    for _ in range(150):
        add(dot(rand.uniform(0,800),rand.uniform(0,340),rand.uniform(.2,.9),COOL,rand.uniform(.04,.35)))
    add(f'<image x="24" y="16" width="38" height="38" xlink:href="data:image/png;base64,{stamp}"/>')
    add(text(74,42,"PUBLIC ACTIVITY",16,GOLD,weight=600,track=1.9))
    add(text(770,42,span,17,FAINT,"end"))
    add(line(30,66,770,66,.27))
    for x,n,label in [(40,total,"Commits"),(295,data["repos"],"Repositories"),(555,active,"Active days")]:
        add(text(x,112,f"{n:,}",38,PEARL,weight=600))
        add(text(x,138,label,18,COOL))
    for x in (257,516):
        add(line(x,86,x,139,.21))
    peak=max(1,max(values))
    points=[(48+i*64,round(284-96*n/peak,2)) for i,n in enumerate(values)]
    # The line passes through each weekly count. No interpolated counts are published.
    def path(t=0):
        d=f"M{points[0][0]} {points[0][1]}"
        for i,((x,y),(u,v)) in enumerate(zip(points,points[1:])):
            # Filaments follow each slope and converge precisely at the observations.
            curve=t*(2+abs(v-y)*.24)*math.sin(1.74*i+.6*t)
            d+=f" C{x+29} {y+curve:.1f} {u-29} {v-curve:.1f} {u} {v}"
        return d
    add(f'<path d="{path()} L752 299 H48 Z" fill="url(#fill)"/>')
    for i in range(12):
        x,y=points[i]
        add(line(x,157,x,300,.10))
    add(line(39,284,761,284,.26))
    for i in range(-10,11):
        add(f'<path d="{path(i*.105)}" fill="none" stroke="url(#trace)" stroke-opacity=".145" stroke-width=".95"/>')
    add(f'<path d="{path()}" fill="none" stroke="url(#trace)" stroke-width="1.8"/>')
    for i,(x,y) in enumerate(points):
        peak_week=values[i]==peak
        if values[i]:
            # One grain per commit, arranged inside the space under its week.
            count=values[i]
            for j in range(min(count,1000)):
                u=math.sqrt((j+.5)/count)
                ang=j*2.39996+i
                a=x+u*18*math.cos(ang)
                b=y+(284-y)*(.54+.30*u*math.sin(ang))+6
                add(dot(a,b,1.1 if count<52 else .77,COOL,.38+.46*rand.random()))
            add(dot(x,y,23 if peak_week else 15,"url(#halo)",.96))
        add(dot(x,y,4.5,GOLD if peak_week else COOL))
        add(dot(x,y,2.6,PEARL if values[i] else "#0e1920"))
        add(text(x,y-16,values[i],18,GOLD if peak_week else PEARL,"middle",600))
    for i in [0, 3, 6, 9, 11]:
        add(text(points[i][0],322,day(start+timedelta(days=i*7)),16,FAINT,"middle"))
    add("</g></svg>")
    return "\n".join(svg)+"\n"


def clock(data):
    # The area of each circle follows the commit count in a two-hour block.
    bins=[[row[i]+row[i+1] for i in range(0,24,2)] for row in data["hours"]]
    peak=max(1,max(map(max,bins)))
    svg=frame("Commit times by day of week and two-hour block, U.S. Central time",368)
    add=svg.append
    add(text(28,38,"COMMIT TIMES",16,GOLD,weight=600,track=1.9))
    add(text(772,38,"Central time  /  2-hour blocks",17,FAINT,"end"))
    add(line(28,57,772,57))
    for i in range(12):
        x=112+i*53
        add(text(x,86,f"{i*2:02d}",15,FAINT,"middle"))
        add(line(x,100,x,347,.09))
    add(text(750,86,"Total",15,FAINT,"middle"))
    for j,row in enumerate(bins):
        y=113+j*37
        add(text(28,y+6,WEEKDAYS[j],17,PEARL))
        add(text(750,y+6,sum(row),17,PEARL,"middle",600))
        for i,n in enumerate(row):
            x=112+i*53
            if n:
                add(f'<g><title>{WEEKDAYS[j]} {2*i:02d}:00 to {2*i+2:02d}:00, {n} commits</title>')
                add(dot(x,y,16*math.sqrt(n/peak),GOLD if n==peak else COOL,.95))
                add('</g>')
            else:
                add(dot(x,y,1.5,FAINT,.28))
    add("</g></svg>")
    return "\n".join(svg)+"\n"


def mix(data):
    source=data["source"]
    groups=list(source["bytes"].items())
    groups=sorted(groups,key=lambda p:(-p[1],p[0]))
    total=sum(n for _,n in groups)
    if len(groups)>6:
        groups=groups[:5]+[("Other",sum(n for _,n in groups[5:]))]
    colors=["#9acee0","#e5bb87","#aed1b7","#c2b4de","#de9384","#a8b1bb"]
    svg=frame("Share of unique source file bytes in public repositories",209)
    add=svg.append
    add(text(30,39,"SOURCE MIX",16,GOLD,weight=600,track=1.9))
    add(text(770,39,f'{source["files"]:,} unique files  /  {source["with_code"]:,} repos',17,FAINT,"end"))
    if not total:
        add(text(30,127,"No matching source files in the current public repositories.",20,COOL))
    # Each horizontal interval is exactly proportional to the bytes counted.
    at=30
    for i,(name,n) in enumerate(groups):
        color=colors[i]
        width=n/total*740
        mid=at+width/2
        add(f'<rect x="{at:.3f}" y="62" width="{width:.3f}" height="18" fill="{color}" opacity=".9"/>')
        if width>12:
            for j in range(11):
                a=64+j*1.38
                b=77-j*1.25
                add(f'<path d="M{at:.2f} {a:.2f} Q{mid:.1f} {56+j*2.6} {at+width:.2f} {b:.2f}" stroke="#fff7ea" opacity=".28" fill="none" stroke-width=".75"/>')
        if i and width>1.2:
            add(f'<path d="M{at:.2f} 62v18" stroke="#111c28" stroke-width="1.5"/>')
        at+=width
        x=37+(i%3)*252
        y=121+(i//3)*51
        if i>=3: add(line(x-6,y-29,x+220,y-29,.16))
        add(dot(x,y-6,6,color))
        add(text(x+18,y,name,19 if len(name)<=12 else 16,PEARL))
        add(text(x+221,y,f'{100*n/total:.1f}%' if 100*n/total>=.05 else '<0.1%',19,color,'end',600))
    add("</g></svg>")
    return "\n".join(svg)+"\n"


def check_source(s):
    from sources import LANGUAGE
    valid=set(LANGUAGE.values())
    if not set(s)=={'scanned','with_code','files','bytes','as_of'}:
        raise ValueError('Unexpected keys in language data')
    date.fromisoformat(s["as_of"])
    if not all(type(s[k]) is int and s[k]>=0 for k in ('with_code','scanned','files')):
        raise ValueError('Invalid inventory')
    valid_bytes=all(k in valid and type(n) is int and n>0 for k,n in s['bytes'].items())
    if (not valid_bytes or s['with_code']>s['scanned'] or len(s['bytes'])>s['files']
           or bool(s['bytes'])!=bool(s['with_code']) or bool(s['bytes'])!=bool(s['files'])):
        raise ValueError('Invalid inventory totals')


def readme(data,start,end):
    rows=[]
    for i,w in reversed(list(enumerate(data["weeks"]))):
        start_day=start+timedelta(days=7*i)
        last=start_day+timedelta(days=6)
        rows.append(f"| {day(start_day)} to {day(last)} | {w['commits']} | {w['repos']} | {w['days']} |")
    counts=[sum(row) for row in data["hours"]]
    total=sum(counts)
    active=sum(w["days"] for w in data["weeks"])
    alt=f"{timespan(start,end)}. {total} public commits across {data['repos']} repositories on {active} UTC days."
    detail=", ".join(f"{d} {n}" for d,n in zip(WEEKDAYS,counts))
    s=data['source']
    size=sum(s['bytes'].values())
    languages=sorted(s["bytes"].items(),key=lambda p:(-p[1],p[0]))
    shares=[(k,v,f"{v/size:.2%}") for k,v in languages]
    language_alt=", ".join(f"{k} {percent}" for k,v,percent in shares) or "No matching files."
    language_rows=[f"| {k} | {n:,} | {percent} |" for k,n,percent in shares]
    return f"""{START}
![{alt}](./assets/activity.svg)

![Public source by unique file bytes. {language_alt}](./assets/languages.svg)

<details>
<summary>When I commit</summary>

![Commits by weekday in Central time. {detail}.](./assets/hours.svg)

Each column covers two hours in Central time. Larger circles mean more commits.

</details>

<details>
<summary>Languages and counting method</summary>

As of {s["as_of"]}, {s["with_code"]} of {s["scanned"]} public repositories contained matching source files. I counted {s["files"]:,} distinct files across them.

| Language | Bytes | Share |
| --- | ---: | ---: |
{chr(10).join(language_rows)}
| **Total** | **{size:,}** | **{"100%" if size else "0%"}** |

This covers the current default branches of public, non-fork repositories where GitHub indexes a commit of mine, including older work and organizations. It measures whole files, including collaborators’ code. Identical files count once. The script uses extensions and skips common dependencies, minified files and bundled audio.

</details>

<details>
<summary>Week by week</summary>

{alt}

| Week | Commits | Repos | Days |
| --- | ---: | ---: | ---: |
{chr(10).join(rows)}

The curve shows weekly commits. Dates mark the start of each week in UTC. The count covers my public commits on default branches indexed by GitHub, including work in organizations. It excludes this profile repo and counts each commit once.

</details>
{STOP}"""


def build(data,root=ROOT):
    a,b=validate(data)
    check_source(data['source'])
    stamp=b64encode((root/'assets/stamp.png').read_bytes()).decode('ascii')
    old=(root/'README.md').read_text(encoding='utf-8')
    if old.count(START)!=1 or old.count(STOP)!=1 or old.index(START)>old.index(STOP):
        raise ValueError("Expected exactly one activity block")
    md=old.split(START)[0]+readme(data,a,b)+old.split(STOP)[1]
    result={"assets/activity.svg":weekly(data,a,b,stamp),"assets/hours.svg":clock(data),
            "assets/languages.svg":mix(data),
            "snapshot.json":json.dumps(data,indent=2)+"\n","README.md":md}
    for k,s in result.items():
        if k.endswith(".svg"):
            ElementTree.fromstring(s)
    for k,s in result.items():
        (root/k).write_text(s,encoding="utf-8")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--refresh",action="store_true",help="Collect new public totals first")
    if parser.parse_args().refresh:
        from collect import collect
        snapshot=collect(datetime.now(timezone.utc).date()-timedelta(days=1), inventory=True)
    else:
        snapshot=json.loads((ROOT/"snapshot.json").read_text())
    build(snapshot)

