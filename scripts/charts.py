"""Self-contained, static SVG. Every chart also has a text equivalent in the README."""
from datetime import timedelta
from html import escape
from random import Random
import math

DAYS = 'Mon Tue Wed Thu Fri Sat Sun'.split()
INK, ICE, GOLD, DIM, DARK = '#f3f0e8','#8cd7cd','#f4c48e','#a2b8ca','#101d29'
PALETTE = ('#8cd7cd','#f4c48e','#9cbbf7','#c9aceb','#ed9989','#c8da8a','#79c5ed','#92a5b3')


def day(d):
    return f'{d:%b} {d.day}'


def timespan(a,b):
    return day(a) + (f', {a.year}' if a.year != b.year else '') + f' – {day(b)}, {b.year}'


def text(x,y,s,size=17,color=INK,align='start',weight=400,track=0):
    return (f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{align}" fill="{color}" letter-spacing="{track}">{escape(str(s))}</text>')


def dot(x,y,r,fill,alpha=1):
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{fill}" opacity="{alpha:.2f}"/>'


def rule(x,y,x2,y2,a=.18):
    return f'<path d="M{x} {y}L{x2} {y2}" stroke="{DIM}" opacity="{a}"/>'


def frame(title,desc,height,caption,right,stamp=None):
    parts = [f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
 width="840" height="{height}" viewBox="0 0 840 {height}" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc>
<defs>
 <linearGradient id="sky" x2=".95" y2=".42"><stop stop-color="#0c1522"/><stop offset=".72" stop-color="#102330"/><stop offset="1" stop-color="#14222c"/></linearGradient>
 <linearGradient id="ray" x2="1" y2="0"><stop stop-color="#63b9c5"/><stop offset=".55" stop-color="#a8dfd1"/><stop offset="1" stop-color="#f7c48e"/></linearGradient>
 <linearGradient id="mist" x2="0" y2="1"><stop stop-color="#88d5cf" stop-opacity=".19"/><stop offset="1" stop-color="#75cbd1" stop-opacity=".01"/></linearGradient>
 <radialGradient id="glow"><stop stop-color="#ffde9a" stop-opacity=".62"/><stop offset=".19" stop-color="#f8c585" stop-opacity=".25"/><stop offset="1" stop-color="#f4b473" stop-opacity="0"/></radialGradient>
</defs>
<g font-family="Arial, Helvetica, sans-serif" style="font-variant-numeric:tabular-nums">
<rect width="840" height="{height}" rx="15" fill="url(#sky)"/>"""]
    if stamp:
        parts.append(f'<image x="26" y="14" width="40" height="40" xlink:href="data:image/png;base64,{stamp}"/>')
    parts.extend([text(80 if stamp else 32,41,caption,16,GOLD,weight=700,track=2),
                  text(807,41,right,16,DIM,'end'),rule(32,64,808,64,.25)])
    return parts


def close(parts):
    return '\n'.join(parts+['</g></svg>',''])


def total(d):
    return sum(r['commits'] for r in d['weeks'])


def active(d):
    return sum(r['days'] for r in d['weeks'])


def pair(d):
    return [d['public'],d['private']] if 'private' in d else [d]


def weekly(data,start,end,stamp):
    groups = pair(data)
    dual = len(groups)==2
    labels = [sum(g['weeks'][i]['commits'] for g in groups) for i in range(12)]
    span = timespan(start,end)
    brief = 'Weekly commits in order. ' + ', '.join(map(str,labels))
    svg = frame('Commit activity, '+span,brief,366,'COMMIT ACTIVITY',span,stamp)
    add = svg.append
    rng=Random(44)
    for _ in range(90):
        add(dot(rng.uniform(16,821),rng.uniform(76,310),rng.uniform(.3,.83),ICE,rng.uniform(.07,.24)))
    metrics = [(sum(labels),'Commits' if dual else 'Public commits'),
               (sum(g['repos'] for g in groups),'Active repos'),
               (data['active_days'] if dual else active(data),'Active days')]
    for i,(n,label) in enumerate(metrics):
        x=39+i*269
        add(text(x,115,f'{n:,}',41,INK,weight=600,track=-1))
        add(text(x,142,label,18,ICE))
        if i: add(rule(x-31,87,x-31,143,.23))
    peak = max(max(labels),1)
    base = 290
    xy=[(52+i*(736/11),base-n/peak*103) for i,n in enumerate(labels)]
    # Cubic control points stay between observations. A zero interval stays flat.
    def path(k):
        s=f'M{xy[0][0]:.2f} {xy[0][1]:.2f}'
        for (x,y),(u,v) in zip(xy,xy[1:]):
            s+=f' C{x+30+k:.2f} {y:.2f} {u-30+k:.2f} {v:.2f} {u:.2f} {v:.2f}'
        return s
    for i,(x,y) in enumerate(xy):
        add(rule(round(x,2),167,round(x,2),301,.095))
    add(rule(32,base,808,base,.18))
    add(f'<path d="{path(0)} V{base} H52Z" fill="url(#mist)"/>')
    for k in range(-10,11,2):
        add(f'<path d="{path(k)}" stroke="url(#ray)" fill="none" stroke-width=".85" opacity=".15"/>')
    add(f'<path d="{path(0)}" stroke="url(#ray)" stroke-width="2.3" fill="none"/>')
    # One grain per commit up to 300 per week, then a proportional sample.
    for i,(x,y) in enumerate(xy):
        n=labels[i]
        if n:
            count=min(n,300)
            pub=groups[0]['weeks'][i]['commits']
            if y < base-15:
                for j in range(count):
                    # A phyllotaxis pattern confined to the space under the trace.
                    width=min(19,5+math.sqrt(count)*4)
                    theta=j*2.399963+i*.6
                    t=math.sqrt((j+.5)/count)
                    a=x+t*width*math.cos(theta)
                    b=y+(base-y)*(.59+.31*t*math.sin(theta))+2
                    color=ICE if (j+.5)*n<=pub*count else GOLD
                    add(dot(a,b,max(.65,min(2.15,10/math.sqrt(count),math.sqrt((base-y)*width/count)*.26)),color,.68+.28*rng.random()))
            else:
                for j in range(count):
                    add(dot(x+(j-(count-1)/2)*min(4.8,38/count),y+9,min(1.7,15/count),ICE if (j+.5)*n<=pub*count else GOLD))
            add(dot(x,y,25 if n==peak else 14,'url(#glow)',.9))
        add(dot(x,y,5.1 if n else 3.8,GOLD if n==peak else ICE))
        add(dot(x,y,2.7 if n else 2.0,INK if n else DARK))
        add(text(x,y-14,f'{n:,}',17 if n<1000 else 14,GOLD if n==peak else INK if n else DIM,'middle',600))
    for i in (0,3,6,9,11):
        add(text(xy[i][0],324,day(start+timedelta(days=i*7)),15,DIM,'middle'))
    if dual:
        for x,label,color,g in ((246,'public',ICE,groups[0]),(461,'private',GOLD,groups[1])):
            add(dot(x,346,3.8,color))
            add(text(x+12,351,f'{total(g):,} {label}',15,color,weight=600))
    else:
        add(text(420,351,'Commits per week',14,DIM,'middle'))
    return close(svg)


def percent(n,d):
    return ('<0.1%' if n and n/d<.0005 else f'{n/d:.1%}') if d else '0%'


def ring(parts,x,y,r,values,colors,name):
    width=22 if r>75 else 18
    length=2*math.pi*r
    total_bytes=sum(values.values())
    parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" stroke="#213646" stroke-width="{width}" fill="none"/>')
    pos=0
    for label,n in values.items():
        if not n: continue
        arc=length*n/total_bytes
        parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{colors[label]}" '
                     f'stroke-width="{width}" stroke-dasharray="{arc:.6f} {length:.6f}" '
                     f'transform="rotate({pos-90:.6f} {x} {y})"><title>{escape(label)} {escape(percent(n,total_bytes))}</title></circle>')
        pos+=360*n/total_bytes
    for i in range(60):
        t=2*math.pi*i/60
        a=r+width/2+5
        b=a+(4 if i%5==0 else 1.8)
        xx,yy=math.cos(t),math.sin(t)
        parts.append(rule(round(x+a*xx,2),round(y+a*yy,2),round(x+b*xx,2),round(y+b*yy,2),.35 if i%5==0 else .18))
    parts.extend([text(x,y+3,name,26 if len(name)<7 else 22,INK,'middle',600),
                  text(x,y+23,'source',14,DIM,'middle')])


def compact(n):
    if n>=1e6: return f'{n/1e6:.2f} MB'
    if n>=1e3: return f'{n/1e3:.0f} kB'
    return f'{n} B'


def mix(data):
    groups=pair(data)
    dual=len(groups)==2
    src=[d['source'] for d in groups]
    labels=set().union(*(s['bytes'] for s in src))
    ordered=sorted(labels,key=lambda k:(-sum(s['bytes'].get(k,0) for s in src),k))
    keys=ordered[:7]+['Other'] if len(ordered)>8 else ordered
    colors=dict(zip(keys,PALETTE))
    names=['Public','Private'] if dual else ['Public']
    height=408 if dual else 312
    svg=frame('Source languages','Language percentages by distinct file bytes. Full values in the accompanying table.',
              height,'LANGUAGES','Unique source bytes  /  '+src[0]['as_of'])
    add=svg.append
    if dual: add(rule(420,86,420,380,.23))
    for i,(s,name) in enumerate(zip(src,names)):
        x=420*i
        n=sum(s['bytes'].values())
        values={key:(sum(s['bytes'].get(k,0) for k in ordered[7:]) if key=='Other'
                     else s['bytes'].get(key,0)) for key in keys}
        if dual:
            add(dot(x+38,97,4.5,ICE if i==0 else GOLD))
            add(text(x+51,103,name,21,INK,weight=600))
            add(text(x+390,103,f"{s['files']:,} files",16,DIM,'end'))
        ring(svg, x+117 if dual else 154,234 if dual else 186,69 if dual else 88,values,colors,compact(n))
        if not n:
            add(text(x+(222 if dual else 312),228 if dual else 190,'No matching files',17,DIM))
        else:
            for j,(k,v) in enumerate(values.items()):
                col,row=divmod(j,4) if not dual else (0,j)
                left=x+220 if dual else 313+col*260
                right=x+395 if dual else left+210
                y=(240 if dual else 170)+(row-((len(keys)-1)/2 if dual else 1.5))*(28 if dual else 37)
                add(dot(left,y-5,4.6,colors[k],1 if v else .26))
                add(text(left+12,y,k,14 if dual and len(k)>10 else 16 if dual else 17,INK if v else DIM))
                add(text(right,y,percent(v,n) if v else '·',15 if dual else 17,colors[k] if v else DIM,'end',600))
        if dual:
            add(rule(x+31,358,x+389,358))
            add(text(x+32,385,f"{total(groups[i]):,} commits",16,ICE if i==0 else GOLD,weight=600))
            add(text(x+389,385,f"{groups[i]['repos']:,} active repos",16,DIM,'end'))
        else:
            add(rule(312,252,793,252))
            add(text(313,283,f"{s['files']:,} distinct files  /  {s['with_code']:,} repos with source",16,DIM))
    return close(svg)


def clock(data):
    groups=pair(data)
    bins=[[sum(sum(g['hours'][d][h:h+2]) for g in groups) for h in range(0,24,2)]
          for d in range(7)]
    peak=max(1,max(map(max,bins)))
    svg=frame('Commit times','Two-hour blocks by weekday. The area of each dot follows the number of commits.',
              348,'WHEN I COMMIT','Central time  /  2-hour blocks')
    add=svg.append
    for i in range(12):
        x=117+54*i
        add(text(x,94,f'{i*2:02}',15,DIM,'middle'))
        add(rule(x,101,x,325,.08))
    add(text(782,94,'Total',15,DIM,'middle'))
    for j,row in enumerate(bins):
        y=119+j*33
        add(text(32,y+6,DAYS[j],17))
        add(text(782,y+6,f'{sum(row):,}',17,INK if sum(row) else DIM,'middle',600))
        for i,n in enumerate(row):
            x=117+i*54
            if n:
                add(f'<g><title>{DAYS[j]} {i*2:02}:00 to {i*2+2:02}:00, {n} commits</title>')
                if n==peak: add(dot(x,y,23,'url(#glow)'))
                add(dot(x,y,14*math.sqrt(n/peak),GOLD if n==peak else ICE,.98))
                add('</g>')
            else: add(dot(x,y,1.85,DIM,.35))
    return close(svg)
