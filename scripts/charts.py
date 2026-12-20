"""Standalone SVG charts. All facts stay visible with animation disabled."""
from datetime import timedelta
from html import escape
from math import pi, sin, cos
from random import Random

INK, ICE, GOLD, DIM, SKY = '#f4f9fc','#6ae5cf','#ffbf72','#abc1d4','#0b1525'
PALETTE = (ICE,GOLD,'#88b2ff','#cbb1ff','#ff907e','#c9df73','#68c9ff','#abb4ce')
DURATION = 9


def day(d):
    return f'{d:%b} {d.day}'


def timespan(a,b):
    return day(a) + (f', {a.year}' if a.year != b.year else '') + f' – {day(b)}, {b.year}'


def text(x,y,s,size=17,color=INK,align='start',weight=400,track=0):
    return (f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{align}" fill="{color}" letter-spacing="{track}">{escape(str(s))}</text>')


def dot(x,y,r,fill,alpha=1):
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{fill}" opacity="{alpha:.3f}"/>'


def line(x,y,x2,y2,color=DIM,a=.18,width=1):
    return f'<path d="M{x:.2f} {y:.2f}L{x2:.2f} {y2:.2f}" stroke="{color}" opacity="{a:.3f}" stroke-width="{width}" stroke-linecap="round"/>'


def frame(title,desc,h,caption,right,stamp=None):
    parts = [f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
 width="900" height="{h}" viewBox="0 0 900 {h}" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc>
<defs>
 <linearGradient id="sky" x2="1" y2=".5"><stop stop-color="#0c1627"/><stop offset=".6" stop-color="#0e1b2e"/><stop offset="1" stop-color="#102837"/></linearGradient>
 <linearGradient id="ray" x2="1" y2="0"><stop stop-color="#56b9ed"/><stop offset=".6" stop-color="#70ecce"/><stop offset=".82" stop-color="#95e7bd"/><stop offset="1" stop-color="#ffba69"/></linearGradient>
 <linearGradient id="mist" x2="0" y2="1"><stop stop-color="#78dece" stop-opacity=".36"/><stop offset="1" stop-color="#5fcede" stop-opacity=".045"/></linearGradient>
 <linearGradient id="warm" x2="0" y2="1"><stop stop-color="#ffb456" stop-opacity=".41"/><stop offset="1" stop-color="#ffb456" stop-opacity=".03"/></linearGradient>
 <radialGradient id="glow"><stop stop-color="#ffedb8" stop-opacity=".9"/><stop offset=".15" stop-color="#ffd284" stop-opacity=".36"/><stop offset="1" stop-color="#ffa84f" stop-opacity="0"/></radialGradient>
 <radialGradient id="aqua"><stop stop-color="#99fff2" stop-opacity=".66"/><stop offset=".25" stop-color="#50edd2" stop-opacity=".21"/><stop offset="1" stop-color="#2cc696" stop-opacity="0"/></radialGradient>
</defs>
<g font-family="Arial, Helvetica, sans-serif" style="font-variant-numeric:tabular-nums">
<rect x=".5" y=".5" width="899" height="{h-1}" rx="18" fill="url(#sky)" stroke="#233749"/>"""]
    if stamp:
        parts.append(f'<image x="29" y="14" width="40" height="40" xlink:href="data:image/png;base64,{stamp}"/>')
    parts.extend([text(85 if stamp else 36,41,caption,17,ICE,weight=700,track=2.1),
                  text(864,41,right,17,DIM,'end'),line(36,66,864,66,a=.22)])
    return parts


def close(parts):
    return '\n'.join(parts+['</g></svg>',''])


def sweep(parts, name, coords, radius=4):
    """A light follows real coordinates. No change to the plotted values."""
    keys=[]
    for i,(x,y) in enumerate(coords):
        t=i/(len(coords)-1)
        opacity=min(1,24*t,24*(1-t))
        keys.append(f'{t*100:.4f}%{{transform:translate({x:.2f}px,{y:.2f}px);opacity:{opacity:.3f}}}')
    parts.extend([f'<style>@keyframes {name}{{{"".join(keys)}}}',
                  '@media (prefers-reduced-motion: no-preference){',
                  f'.{name}{{animation:{name} {DURATION}s linear infinite}}'+'}</style>',
                  f'<g class="{name}" opacity="0">',dot(0,0,32,'url(#glow)'),dot(0,0,radius+2,GOLD,.6),
                  dot(0,0,radius,'#fffce7'),'</g>'])


def dial(svg,x,y):
    """The illuminated radius and the cumulative trace advance at one week per spoke."""
    svg.append(f'<style>@keyframes dial{{from{{transform:rotate(0deg)}}to{{transform:rotate(360deg)}}}}'
               '@media (prefers-reduced-motion: no-preference){'
               f'.dial{{opacity:1;animation:dial {DURATION}s linear infinite}}'+'}</style>')
    svg.append(f'<g transform="translate({x},{y})"><g class="dial" opacity="0">')
    for i in range(50):
        a=-i*pi/250
        svg.append(line(74*sin(a),-74*cos(a),133*sin(a),-133*cos(a),ICE,.01+.21*(1-i/50)**2,1.85))
    svg.extend([line(0,-73,0,-143,INK,.82,1.45),
                dot(0,-143,16,'url(#glow)'),dot(0,-143,3.4,'#fff3ce'),'</g></g>'])


def weeks(counts):
    return [sum(counts[i:i+7]) for i in range(0,len(counts),7)]


def weekly(daily,end,stamp):
    counts=daily[-84:]
    values=weeks(counts)
    start=end-timedelta(days=83)
    peak=max(values)
    unit=max(1,(peak+119)//120)
    span=timespan(start,end)
    brief='Weekly GitHub contributions in order. '+', '.join(map(str,values))+'.'
    svg=frame('GitHub contributions, '+span,brief,390,'WEEKLY ACTIVITY',span,stamp)
    add=svg.append
    rng=Random(11)
    for _ in range(138):
        add(dot(rng.uniform(24,875),rng.uniform(162,319),rng.uniform(.28,1.02),ICE,rng.uniform(.06,.3)))
    total=sum(values)
    size=59 if total<10000 else 44 if total<1000000 else 34
    add(text(35,139,f'{total:,}',size,INK,weight=700,track=-2))
    add(text(41+len(f'{total:,}')*size*.565,138,'contributions' if total!=1 else 'contribution',26,INK))
    active=sum(v>0 for v in counts)
    add(text(859,116,f"Public + private   /   {active} active {'day' if active==1 else 'days'}",20,INK,'end',600))
    detail='One dot per contribution' if unit==1 else f'One dot ≈ {unit} contributions'
    add(text(859,144,detail,16,DIM,'end'))
    base=316
    xy=[(64+i*70,base-n/max(peak,1)*127) for i,n in enumerate(values)]
    for x,y in xy:
        add(line(x,177,x,330,a=.105))
    add(line(35,base,864,base,a=.24))
    # The value at each week is exact, with smooth monotone interpolation between weeks.
    def points(warp=0, steps=14):
        path=[]
        for (x,y),(u,v) in zip(xy,xy[1:]):
            for j in range(steps):
                t=j/steps
                f=t*t*(3-2*t)
                path.append((x+(u-x)*t,y+(v-y)*(f+warp*16*t*t*(1-t)*(1-t))))
        return path+[xy[-1]]
    def curve(warp=0):
        return 'M'+' '.join(f'{x:.2f},{y:.2f}' for x,y in points(warp))
    # Extend the endpoint half a bin so even the final week's dots fit under the curve.
    add(f'<path d="M36 {xy[0][1]:.2f} L{curve()[1:]} H862 V{base} H36 Z" fill="url(#mist)"/>')
    for k in (-4,-3,-2,-1,1,2,3,4):
        add(f'<path d="{curve(k*.03)}" stroke="url(#ray)" fill="none" stroke-width=".9" opacity=".17"/>')
    add(f'<path d="{curve()}" stroke="url(#ray)" stroke-width="2.7" fill="none"/>')
    for i,(x,y) in enumerate(xy):
        n=values[i]
        best=n and n==peak
        color=GOLD if best else ICE
        # Place grains inside the actual curve. Sample only when the legend says so.
        m=max(1,round(n/unit)) if n else 0
        grid=[]
        def top(dx):
            k=i+(-1 if dx<0 else 1)
            ref=xy[k][1] if 0<=k<len(xy) else y
            q=abs(dx)/70
            return y+(ref-y)*q*q*(3-2*q)
        if m:
            for spacing in (7.1,6.1,5.3,4.7,4.1,3.5,3,2.5,2,1.5):
                grid=[]
                for row in range(1,1+int(127/spacing)):
                    b=base-row*spacing*.92
                    for j in range(-int(26/spacing)-1,int(26/spacing)+2):
                        dx=spacing*(j+.5*(row%2))
                        if abs(dx)<26 and b>=top(dx)+4.0 and (abs(dx)>6 or b>=y+10):
                            grid.append((x+dx,b))
                if len(grid)>=m: break
            if len(grid)>=m:
                rng.shuffle(grid)
                r=min(2.15,spacing*.315)
                for a,b in grid[:m]:
                    add(dot(a+rng.uniform(-.25,.25),b+rng.uniform(-.25,.25),r,color,rng.uniform(.63,1)))
            else:
                # Use the baseline gutter where the curve is too low to fit a dot.
                for j in range(m):
                    add(dot(x+(j-(m-1)/2)*min(6,48/m),base+12,min(2.15,18/m),color,.94))
            add(dot(x,y,27 if best else 14,'url(#glow)' if best else 'url(#aqua)'))
        add(dot(x,y,6.1 if best else 4.2 if n else 3.5,color if n else DIM))
        add(dot(x,y,2.6 if best else 2.1,SKY if not best else INK))
        if n: add(text(x,y-15,f'{n:,}',19 if n<1000 else 14,color if best else INK,'middle',600))
        add(text(x,359,day(start+timedelta(days=i*7)),15.5,color if best else DIM,'middle',600 if best else 400))
    sweep(svg,'trace',points(steps=15))
    return close(svg)


def year(daily,end):
    series=weeks(daily)
    start=end-timedelta(days=363)
    total=sum(series)
    recent=sum(series[-12:])
    pct=('100%' if recent==total else '>99%' if recent/total>=.995 else '<1%' if 0<recent/total<.005 else f'{recent/total:.0%}') if total else '0%'
    brief=f'One spoke per week, clockwise from the top. {total} contributions in 52 weeks. {recent} in the last 12 weeks and {total-recent} in the preceding 40.'
    svg=frame('52 weeks of GitHub activity',brief,394,'52 WEEKS',timespan(start,end))
    add=svg.append
    x,y=187,228
    # One spoke per week, starting just clockwise of 12 o'clock. The inset dots show active days.
    def polar(i,r):
        a=(i+.5)*pi/26
        return x+sin(a)*r,y-cos(a)*r
    for r in (73,97,121):
        add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{DIM}" stroke-opacity=".16" stroke-dasharray="1.4 4.5"/>')
    peak=max(1,max(series))
    for i,n in enumerate(series):
        color=ICE if i<40 else GOLD
        add(line(*polar(i,77),*polar(i,131),color,.105,5.4))
        add(line(*polar(i,135),*polar(i,140 if i%13 else 144),color,.65 if n else .24,1.8))
        add(dot(*polar(i,70),2.45,color,.93 if n else .22))
        if n:
            add(line(*polar(i,77),*polar(i,77+54*n/peak),color,.96,5.4))
            if n==peak: add(dot(*polar(i,131),21,'url(#aqua)' if i<40 else 'url(#glow)'))
        for j in range(7):
            v=daily[7*i+j]
            if v: add(dot(*polar(i,57+1.65*j),.78,color))
    dial(svg,x,y)
    add(text(x,y+3,f'{total:,}',43 if total<10000 else 28,INK,'middle',700,-1))
    add(text(x,y+25,'contributions',15,DIM,'middle'))
    add(line(361,99,361,359,a=.18))
    add(text(398,114,'CUMULATIVE CONTRIBUTIONS',15,DIM,weight=600,track=1.9))
    add(text(396,169,pct if total else '0',49,GOLD,weight=700,track=-1.5))
    add(text(414+len(pct if total else '0')*30,166,'in the last 12 weeks',23,INK))
    left,right,base=400,857,303
    xs=[left+(right-left)*i/52 for i in range(53)]
    pts=list(zip(xs,[base-101*sum(series[:i])/max(1,total) for i in range(53)]))
    for i in (0,13,26,39,52):
        add(line(xs[i],196,xs[i],base,a=.1))
    add(line(left,base,right,base,a=.26))
    for group,color,paint in ((pts[:41],ICE,'mist'),(pts[40:],GOLD,'warm')):
        path='M'+' '.join(f'{a:.2f},{b:.2f}' for a,b in group)
        add(f'<path d="{path} V{base} H{group[0][0]:.2f}Z" fill="url(#{paint})"/>')
        add(f'<path d="{path}" fill="none" stroke="{color}" stroke-linejoin="round" stroke-width="2.6"/>')
    add(line(xs[40],196,xs[40],base,GOLD,.38))
    add(dot(*pts[40],4.5,GOLD))
    add(dot(*pts[-1],19,'url(#glow)'))
    add(dot(*pts[-1],4.5,GOLD))
    for x0,label,color in [(403,f'First 40 weeks  ·  {total-recent:,}',ICE),(656,f'Last 12 weeks  ·  {recent:,}',GOLD)]:
        add(dot(x0,344,4.5,color))
        add(text(x0+13,350,label,17,color,weight=600))
    sweep(svg,'accumulate',pts,3.4)
    return close(svg)


def percent(v,amount):
    if not v: return '0%'
    return '<0.1%' if v/amount<.0005 else f'{v/amount:.1%}'


def mix(data):
    groups=[data['public'],data['private']]
    keys=sorted(set().union(*(g['bytes'] for g in groups)),
                key=lambda k:(-sum(s['bytes'].get(k,0) for s in groups),k))
    shown=keys if len(keys)<=8 else keys[:7]+['Other']
    svg=frame('Languages by visibility','Share of distinct source bytes in each group of accessible repositories.',
              382,'SOURCE LANGUAGES','By file size  /  '+groups[0]['as_of'])
    add=svg.append
    add(line(450,90,450,350))
    for i,(label,group) in enumerate(zip(['Public','Private'],groups)):
        offset=450*i
        x,y,r=offset+125,228,72
        amount=sum(group['bytes'].values())
        add(text(offset+35,112,label,24,INK,weight=600))
        add(text(offset+416,111,f"{group['with_code']:,} repos with source",16,DIM,'end'))
        add(f'<circle cx="{x}" cy="{y}" r="{r}" stroke="#263c52" stroke-width="19" fill="none"/>')
        total=0
        for j,(key,color) in enumerate(zip(shown,PALETTE)):
            n=(sum(group['bytes'].get(k,0) for k in keys[7:]) if key=='Other'
               else group['bytes'].get(key,0))
            if n:
                circumference=2*pi*r
                arc=circumference*n/amount
                add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{color}" '
                    f'stroke-width="19" stroke-dasharray="{arc:.5f} {circumference:.5f}" '
                    f'transform="rotate({360*total/amount-90:.5f} {x} {y})"/>')
                total+=n
            pos=y+6+26*(j-(len(shown)-1)/2)
            add(dot(offset+232,pos-5,4.8,color,1 if n else .24))
            add(text(offset+245,pos,key,15 if len(key)>10 else 17,INK if n else DIM))
            add(text(offset+420,pos,percent(n,amount) if n else '·',16,color if n else DIM,'end',600))
        add(text(x,y+2,f"{group['files']:,}",27 if group['files']<100000 else 19,INK,'middle',600))
        add(text(x,y+23,'unique files',15,DIM,'middle'))
        for k in range(60):
            a=k*pi/30
            stop=94 if k%5==0 else 90
            add(line(x+88*cos(a),y+88*sin(a),x+stop*cos(a),y+stop*sin(a),a=.42 if k%5==0 else .24))
        if not amount: add(text(x,y+117,'No matching source files',15,DIM,'middle'))
    return close(svg)
