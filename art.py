"""Generate the line art used on the landing page. No remote assets."""
from math import sin,cos,exp,pi,sqrt
from pathlib import Path
import random

folder=Path(__file__).parent/'web'
def start(w,h):
    global out
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" fill="none">']
def write(name):
    (folder/(name+'.svg')).write_text(''.join(out)+'</svg>')
def path(points,c,width=1,opacity=1,fill='none',end=''):
    d='M'+' '.join('%.1f,%.1f'%p for p in points)
    out.append(f'<path d="{d}{end}" fill="{fill}" stroke="{c}" stroke-opacity="{opacity:.2f}" stroke-width="{width}" stroke-linejoin="round"/>')
def dot(x,y,r,c,opacity=1):
    out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{c}" opacity="{opacity}"/>')
def grad(a,b):
    out.append(f'<defs><linearGradient id="g" x2="1" y2="1"><stop stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient></defs><path fill="url(#g)" d="M0 0h400v150H0z"/>')
start(850,205)
out.append('''<defs>
<linearGradient id="ink"><stop stop-color="#3cb49f" stop-opacity="0"/><stop offset=".36" stop-color="#3bbba5"/><stop offset=".77" stop-color="#1bb79a"/><stop offset="1" stop-color="#37b99f" stop-opacity="0"/></linearGradient>
<linearGradient id="sail" x2=".8" y2="1"><stop stop-color="#96f0d2"/><stop offset="1" stop-color="#12a58e"/></linearGradient>
<linearGradient id="wing" x2="1" y2=".3"><stop stop-color="#24bba4"/><stop offset="1" stop-color="#087269"/></linearGradient>
</defs>''')
for i in range(45):
    t=i/44
    ps=[]
    for x in range(0,855,5):
        y=145+t*75-48*exp(-((x-315-120*t)/120)**2)*(.9-.4*t)-91*exp(-((x-663-78*t)/127)**2)*(1-.1*t)+16*sin(x/70+t*3)
        ps.append((x,y))
    path(ps,'url(#ink)',.8,.18+.11*(1-t))
for i in range(29):
    t=i/28
    path([(x,148+48*t+25*cos(x/69-t*3)-55*exp(-((x-535+32*t)/94)**2)) for x in range(0,845,5)],'url(#ink)',.72,.23)
out.append('''<path d="M212 102C273 54 403 124 464 68C496 38 442 33 442 68S503 98 551 57" stroke="#219f8a" stroke-opacity=".75" stroke-width="1.5" stroke-dasharray="4 5" stroke-linecap="round"/>
<g transform="translate(550,15) rotate(-7 44 39)">
<path d="M0 28 102 0 36 44Z" fill="url(#sail)"/>
<path d="M36 44 102 0 42 69Z" fill="#077667"/>
<path d="M42 69 50 48 102 0Z" fill="#38bca4"/>
<path d="M45 43 102 0 79 70Z" fill="url(#wing)"/>
</g>''')
for x,y,r in [(390,49,2),(676,32,3),(730,57,2),(327,120,3.2),(637,120,2),(520,32,1.6),(270,68,1.8),(494,111,3),(565,103,1.6)]:
    dot(x,y,r,'#34b89e',.7)
write('flight')
random.seed(39)
start(400,150)
grad('#e0f6ed','#c4eee3')
def grid(c):
    for i in range(9,400,14):
        for j in range(7,150,14):
            dot(i,j,.68,c,.29)
grid('#2b947e')
for i in range(3):
    out.append(f'<ellipse cx="204" cy="75" rx="{159+i*18}" ry="{43+i*6}" stroke="#289581" stroke-opacity=".24" stroke-width=".8" transform="rotate(-13 204 75)"/>')
for _ in range(15):dot(random.randint(32,362),random.randint(8,142),random.choice([1,2,2.8]),'#13937e',.68)
# Oblique, twisting helix formed from successively tilted sections.
for i in range(122):
    t=2*pi*i/122
    points=[]
    for j in range(67):
        a=j*2*pi/66
        r=74+29*cos(a)*(.88+.22*sin(3*t))
        u=r*cos(t)
        v=.52*r*sin(t)+25*sin(a)+15*cos(2*t+.8)
        points.append((205+u*1.12+v*.33,75-u*.19+v*.79))
    path(points,'#007b6e',.84,.61,'none','z')
write('rag')
start(400,150)
grad('#e9edff','#d4ddfb')
grid('#818ad9')
for x,y in [(91,40),(289,94),(105,127),(308,31)]:
    path([(x-18,y-7),(x,y),(x+38,y-13)],'#617bd7',.8,.5)
    dot(x,y,2.4,'#5471ce')
for ly in range(5):
    def surf(i,j):
        x=(i-j)*88
        y=(i+j-1)*32-ly*18+26*sin(i*4.3+.9)*cos(j*3.5+1)*.75
        return (202+x,111+y)
    a=[surf(i/50,0) for i in range(51)]+[surf(1,j/50) for j in range(51)]+[surf(i/50,1) for i in reversed(range(51))]+[surf(0,j/50) for j in reversed(range(51))]
    path(a,'#4967bb',1,.96,['#97abea','#afc0fc','#c6d2ff','#d3defd','#f4f6ff'][ly],'z')
    for i in range(27):
        for f in (lambda t:surf(i/26,t),lambda t:surf(t,i/26)):
            path([f(j/32) for j in range(33)],'#4463c5',.65,.67)
write('transformer')
start(400,150)
grad('#fff0db','#f9dfc7')
grid('#cb8848')
for i in range(3):
    out.append(f'<ellipse cx="200" cy="75" rx="{125+18*i}" ry="{49+i*4}" stroke="#d98546" stroke-opacity=".36" stroke-width=".8" transform="rotate({-12+i*12} 200 75)"/>')
pts=[]
for x,y in [(122,77),(196,47),(270,75),(207,112)]:
    pts.append((x,y,8))
    for i in range(10):
        a=i*.628+random.random()*.42
        r=random.uniform(23,56)
        pts.append((x+r*cos(a),y+.72*r*sin(a),random.uniform(1,3.7)))
for i,(x,y,r) in enumerate(pts):
    for X,Y,R in pts[:i]:
        if (x-X)**2+(y-Y)**2<(88 if r==R==8 else 52 if max(r,R)==8 else 34)**2:
            path([(x,y),(X,Y)],'#cd6b24',.94 if max(r,R)==8 else .8,.78 if max(r,R)==8 else .47)
for x,y,r in pts:
    if r==8:dot(x,y,12,'#e78639',.32)
    dot(x,y,r+1,'#fff1da')
    dot(x,y,r,'#dc742e' if r>2.5 else '#eba24f')
    if r==8:dot(x-2,y-2,2.5,'#ffc58a',.9)
write('agents')
