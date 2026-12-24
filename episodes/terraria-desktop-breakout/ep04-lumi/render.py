# -*- coding: utf-8 -*-
"""Lumi • a 22 s scripted desktop film. No desktop access. Python 3.9+ / Pillow / FFmpeg."""
import os, math, sys, shutil, subprocess, random, argparse
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from math import sin,cos,pi
ROOT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser()
ap.add_argument('--fps',type=int,default=30)
ap.add_argument('--preview',action='store_true')
ap.add_argument('--font',default=os.getenv('LUMI_FONT',''))
args=ap.parse_args()
S=1.5
W,H=1080,1920
def q(v):return round(v*S)
def pos(*v):return tuple(q(x) for x in v)
def pts(v):return [pos(x,y) for x,y in v]
def clamp(a):return max(0,min(1,a))
def sm(a):
    a=clamp(a)
    return a*a*(3-2*a)
def tween(t,keys):
    if t<keys[0][0]:return keys[0][1]
    for (a,x),(b,y) in zip(keys,keys[1:]):
        if t<=b:return x+(y-x)*sm((t-a)/(b-a))
    return keys[-1][1]
def path(t,keys):
    return tuple(tween(t,[(k[0],k[i]) for k in keys]) for i in (1,2))
def col(a,b,f):return tuple(round(i+(j-i)*f) for i,j in zip(a,b))
def rr(x,y,w,h,r,c,o=None,l=1):D.rounded_rectangle(pos(x,y,x+w,y+h),q(r),fill=c,outline=o,width=max(1,q(l)))
def el(x,y,w,h,c,o=None,l=1):D.ellipse(pos(x-w,y-h,x+w,y+h),fill=c,outline=o,width=max(1,q(l)))
def poly(p,c):D.polygon(pts(p),fill=c)
def line(p,c,w=2):D.line(pts(p),fill=c,width=max(1,q(w)),joint='curve')
def arc(x,y,w,h,a,b,c,l=2):D.arc(pos(x-w,y-h,x+w,y+h),a,b,fill=c,width=max(1,q(l)))
def star(x,y,s,c):
    poly([(x+s*cos(i*pi/4)*(0.28 if i%2 else 1),y+1.25*s*sin(i*pi/4)*(0.28 if i%2 else 1)) for i in range(8)],c)
fontroot=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
def pick(paths):
    return next((str(p) for p in paths if p and Path(p).is_file()),None)
reg=pick([args.font,fontroot/'msyh.ttc',fontroot/'msyhbd.ttc',fontroot/'simhei.ttf','/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc','/System/Library/Fonts/PingFang.ttc',ROOT/'font.ttf'])
bold=pick([args.font,fontroot/'msyhbd.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',reg])
if not reg:raise RuntimeError('Use --font with a Simplified Chinese font file.')
@lru_cache(None)
def font(s,b):return ImageFont.truetype(bold if b else reg,q(s))
def txt(x,y,m,s,c='white',b=False,edge=0,ec='#172442',anchor='mm'):
    D.text(pos(x,y),m,font=font(s,b),fill=c,anchor=anchor,stroke_width=q(edge),stroke_fill=ec)
def name(x,y,m):
    txt(x+1,y+2,m,21,(12,21,62,165),True,2)
    txt(x,y,m,21,'white',True,1,'#344366')
ink='#1d2649'
def setup(im):
    global D
    D=ImageDraw.Draw(im,'RGBA')
def heart(x,y,s):
    def shape(x,y,s,c):
        poly([(x+s*sin(a)**3,y-s*(13*cos(a)-5*cos(2*a)-2*cos(3*a)-cos(4*a))/16) for a in [i*pi/40 for i in range(80)]],c)
    shape(x,y+2,s*1.11,'#922e60')
    shape(x,y-1,s*1.06,'#fff1e2')
    shape(x,y,s,'#f63565')
    shape(x,y-s*.09,s*.84,'#ff5470')
    el(x-s*.43,y-s*.42,.18*s,.13*s,'#fff4d8')
def makebg():
    im=Image.new('RGB',(W,H));setup(im)
    stops=[(0,(24,32,80)),(370,(70,88,163)),(700,(178,156,215)),(867,(255,184,164)),(1010,(238,163,155)),(1280,(62,78,134))]
    for (y0,c0),(y1,c1) in zip(stops,stops[1:]):
        for j in range(q(y0),q(y1)):D.line((0,j,W,j),col(c0,c1,(j-q(y0))/(q(y1)-q(y0))))
    rng=random.Random(481)
    for _ in range(255):
        x,y=rng.randrange(720),rng.randrange(810)
        s=rng.uniform(.45,1.55);el(x,y,s,s,(242,251,255,rng.randrange(50,180)))
    for i in range(70,0,-1):el(564,226,63+i*1.75,63+i*1.75,(255,211,170,1 if i>25 else 2))
    el(564,226,64,64,'#fff2d6')
    for x,y,r in [(544,202,13),(586,250,8),(547,236,6),(573,192,5)]:el(x,y,r,r,(244,197,178,66))
    for x,y,k in [(468,267,1),(682,246,.55),(105,710,1.4),(615,775,1.8),(222,809,.74)]:
        for a,r in [(-67,11),(-25,24),(11,32),(55,17),(82,7)]:el(x+a*k,y-r*k*.39,r*1.8*k,r*.65*k,(255,232,220,38))
        rr(x-108*k,y,216*k,4*k,2,(255,241,223,92))
    for i,c in enumerate(['#9386bd','#796fa9','#565e98','#374978','#263860','#19284a']):
        ridge=[]
        for x in range(-5,731,3):
            y=890+i*57+44*sin(x*.009+i*1.7)+27*sin(x*.015+.7*i)+8*sin(x*.031+i)-abs(x-362)*.18
            ridge.append((x,y))
        poly(ridge+[(730,1290),(-10,1290)],c)
        if i>=2:
            for x,y in ridge[::2]:
                if abs(x-340)<105 and i<4:continue
                h=rng.uniform(5,18)*(.7+i*.26)*(1+abs(x-350)/380)
                for z in (0,.2,.4):
                    poly([(x,y-h+h*z),(x-h*.17,y-h*.43+h*z+6),(x+h*.17,y-h*.43+h*z+6)],c)
    for i in range(38):
        x=rng.randrange(70,630);y=rng.randrange(998,1095)
        rr(x,y,4,3,1,(255,207,150,100))
    # The desktop shortcuts and taskbar are drawn entirely within this frame.
    for i,(x,y) in enumerate([(61,64),(61,178),(61,292)]):
        if i==0:
            rr(x-27,y-18,54,36,4,'#e2f5ff',ink,1.5);rr(x-23,y-14,46,26,2,'#60a8ed')
            line([(x,y+18),(x,y+23)],'#d5e6ff',5);line([(x-15,y+23),(x+15,y+23)],'#d5e6ff',4)
        elif i==1:
            rr(x-26,y-17,27,15,3,'#ffb43e');rr(x-26,y-11,52,35,4,'#ffda72')
            rr(x-20,y-8,40,3,1,'#fff3c9')
        else:
            rr(x-19,y-24,38,48,3,'#e2f4ff');rr(x-19,y-24,38,8,2,'#51b7f7')
            for j in range(4):line([(x-12,y-8+6*j),(x+12,y-8+6*j)],'#7594ba',1.4)
        txt(x,y+44,['此电脑','视频','记事本'][i],15,'white',False,1,'#27365c')
    rr(-5,1217,732,72,0,(23,30,59,232));line([(0,1217),(720,1217)],(230,242,255,65),1)
    for i in range(4):rr(208+i%2*15,1234+i//2*15,13,13,1,'#50b3ff')
    el(275,1245,11,11,None,'#e4eaff',3);line([(283,1253),(292,1262)],'white',3)
    rr(321,1235,15,9,2,'#ffb338');rr(321,1240,33,21,3,'#ffda64');rr(327,1250,21,4,1,'#47a8ed')
    el(398,1249,16,16,'#1daedf');arc(398,1249,13,13,20,201,'#54e0ae',7)
    rr(443,1234,32,30,4,'#e9eff9');poly([(445,1260),(454,1247),(460,1253),(467,1244),(473,1260)],'#4986ce')
    el(453,1242,3,3,'#ffc252')
    line([(552,1250),(558,1244),(564,1250)],'white',2)
    for a in (6,11,16):arc(590,1255,a,a,223,317,'white',2)
    el(590,1255,1.8,1.8,'white');txt(656,1238,'21:07',14);txt(656,1258,'2026/12/24',12)
    return im
bg=makebg()
def binicon(x,y,t):
    shake=(1-sm((t-1)/.4))*(.4+.6*abs(sin(t*6)))+sm((t-2.66)/.12)*(1-sm((t-3.08)/.28))
    x+=shake*6*sin(42*t)
    el(x,y+62,68,12,(19,26,69,72))
    poly([(x-57,y-46),(x+57,y-46),(x+42,y+54),(x+32,y+62),(x-32,y+62),(x-42,y+54)],'#aecbe3')
    poly([(x-52,y-43),(x+49,y-43),(x+36,y+51),(x-34,y+51)],'#dfedf7')
    for j in (-1,0,1):
        a=j*27
        line([(x+a,y-31),(x+a*.73,y+41)],'#bad3ea',8)
    el(x,y+5,27,27,'#f3fcff')
    for i in range(3):
        a=i*pi*2/3-.5
        def tr(u,v):return (x+u*cos(a)-v*sin(a),y+5+u*sin(a)+v*cos(a))
        line([tr(-14,-8),tr(-7,-16),tr(6,-16)],'#398fcb',5)
        poly([tr(3,-23),tr(14,-16),tr(3,-10)],'#398fcb')
    y-=shake*abs(sin(24*t))*11
    rr(x-21,y-69,42,23,7,'#bcd9ee');rr(x-12,y-62,24,13,4,'#607eb0')
    rr(x-63,y-54,126,16,6,'#91b4d1');rr(x-63,y-56,126,12,5,'#effaff')
    name(164,589,'回收站')
def folder(x,y,k,front,t):
    def box(u,v,w,h,r,c):rr(x+u*k,y+v*k,w*k,h*k,r*k,c)
    if not front:
        el(x,y+51*k,98*k,13*k,(27,37,82,76))
        box(-86,-71,80,35,10,'#ffb441');box(-86,-56,172,110,10,'#eda044')
        box(-78,-46,156,87,8,'#fff5df');box(-77,-35,154,73,8,'#ffc85b')
    else:
        box(-88,-18,176,76,11,'#ffbd39');box(-88,-23,176,74,10,'#ffda6a')
        box(-82,-21,164,5,2,'#fff19c')
        if t>16.15:heart(x,y+14,12)
        if t>14.5:
            if 19.7<=t<20.83:
                rr(x-77,y+66,154,36,4,'#fffdf9','#4476c8',2)
                m='小眼的家' if t<20.02 else '我们的家'[:min(4,int((t-20.02)*7)+1)]
                if t<20.02:rr(x-46,y+70,92,28,2,'#2864be')
                txt(x,y+83,m,21,'white' if t<20.02 else ink,True)
                if t>=20.02:line([(x+len(m)*10+3,y+71),(x+len(m)*10+3,y+95)],ink,1.5)
            else:name(x,y+83,'我们的家' if t>=20.83 else '小眼的家')
def mouse(x,y,p):
    for dx,dy,c,w in [(2,5,(17,29,53,80),4),(0,0,ink,4),(0,0,'white',1)]:
        f=1-.14*p
        a=[(x+u*f+dx,y+v*f+dy) for u,v in [(0,0),(3,41),(13,31),(22,49),(30,45),(21,27),(36,27),(0,0)]]
        poly(a,c);line(a,c,w)
def pet(x,y,k,t,mx,my,scared,joy):
    # A floating mint seed with a single amber eye and a double leaf crest.
    def at(u,v):return x+u*k,y+v*k
    def ball(u,v,w,h,c,o=None,l=1):el(*at(u,v),w*k,h*k,c,o,l*k)
    def stroke(a,c,w):line([at(*p) for p in a],c,w*k)
    def curve(u,v,w,h,a,b,c,l=2):arc(*at(u,v),w*k,h*k,a,b,c,l*k)
    flap=sin(10*t)
    for d in [-1,1]:
        v=8+flap*5-24*scared
        ball(57*d,v,19,14,'#88e4cf',ink,3)
        ball(58*d,v-3,14,8,'#d5fff0')
    ball(-23,50+3*flap,15,14,'#5dc1ba',ink,3);ball(23,50-3*flap,15,14,'#5dc1ba',ink,3)
    a=5*sin(t*5)+scared*15
    stroke([(0,-46),(a,-76)],ink,6)
    for d in [-1,1]:
        h=-80+d*6+scared*8
        ball(a+14*d,h,18,10,'#a6ee85',ink,3)
        stroke([(a,-75),(a+18*d,h)],'#53ad73',2)
    ball(0,0,61,56,'#51b8b6',ink,3.6);ball(0,-6,57,48,'#87e6cf')
    ball(0,-12,52,38,'#b7ffe3')
    for d in (-1,1):
        ball(46*d,18,9,5,'#ff8b9f')
        for i in (-1,1):stroke([(46*d+3*i,16),(46*d+3*i-2,20)],'#fff1c9',1.1)
    blink=max([max(0,1-abs(t-v)/.115) for v in [1.42,4.54,6.22,8.42,10.36,13.61,16.26,18.06,20.87]])
    opening=max(0,1-max(blink,joy))
    if opening>.15:
        h=(33+scared*5)*opening
        ball(0,-3,36,h,'#fffaf0',ink,3)
        dx,dy=mx-x,my-y
        dist=max(1,math.hypot(dx,dy))
        u,v=dx/dist*12,dy/dist*9*opening-3
        r=(21-5*scared)*opening
        ball(u,v,r,r,'#ef9752',ink,2.6);ball(u,v+3*opening,r*.82,r*.78,'#ffcc67')
        ball(u,v-1,r*.64,r*.73,ink);ball(u-5*opening,v-7*opening,5*opening,5*opening,'white')
        ball(u+6*opening,v+5*opening,2.4*opening,2.4*opening,'white')
    else:curve(0,1,23,16,198,342,ink,4)
    if scared>.25:
        for d in [-1,1]:ball(30*d,15,4,9,'#84c2fa','#486397',1)
    if joy>.3:curve(0,23,9,9,5,175,ink,2.5)
    else:ball(0,36,3+scared*2,2+scared*4,ink)
    if 8.2<t<9.25 or 16.35<t<18.55:
        for d in [-1,1]:ball(d*22,42+sin(t*12)*2,12,10,'#aeffe3',ink,2)
def frame(t,dialogue=True):
    im=bg.copy();setup(im)
    for i,(x,y) in enumerate([(315,188),(647,355),(361,352),(105,396),(245,718),(582,682),(102,805),(480,108),(380,795)]):
        star(x,y,3.6+2.2*sin(t*2+i*3),(255,247,216,195))
    mx,my=path(t,[(0,623,806),(1.45,610,760),(2.72,273,463),(3.22,239,475),(3.95,363,640),(4.53,642,805),(5.42,450,643),(5.65,450,643),(6.64,647,799),(8.99,643,798),(10.51,418,574),(10.8,418,574),(11.97,254,467),(12.85,254,467),(14.12,367,350),(14.75,480,365),(15.58,513,436),(15.85,513,436),(16.75,661,765),(17.42,661,765),(18.64,318,590),(19.7,318,590),(20.9,318,590),(21.58,359,552),(22,359,552)])
    x,y=path(t,[(0,173,500),(.64,192,436),(1.36,264,428),(2.38,262,428),(2.86,163,501),(4.1,163,501),(4.66,215,458),(5.44,247,455),(6.25,262,461),(7.35,348,535),(8.2,433,583),(9.15,433,578),(9.87,433,553),(10.52,433,591),(10.8,433,591),(11.97,269,484),(12.85,269,484),(14.12,382,367),(14.75,495,382),(15.58,528,453),(15.83,528,453),(16.32,528,486),(16.74,528,464),(17.52,528,466),(18.28,485,449),(19.31,451,486),(19.82,506,461),(20.5,528,465),(21.5,528,461),(22,528,464)])
    fear=tween(t,[(0,0),(2.28,0),(2.64,1),(3.16,0),(10.75,0),(11.57,1),(13.02,1),(14.26,.05),(15.4,0)])
    joy=tween(t,[(0,0),(8.27,0),(8.46,1),(9.04,1),(9.32,0),(16.02,0),(16.35,1),(16.82,0),(21.14,0),(21.5,1),(22,1)])
    x+=fear*5*sin(t*68);y+=sin(4*t)*4+fear*3*sin(t*51)
    k=tween(t,[(0,.48),(.9,.78),(2.35,.78),(2.86,.42),(4.06,.42),(4.7,.78),(7.85,1),(8.49,1.09),(8.73,.97),(9.12,1),(10.53,1),(10.68,.9),(10.93,1),(14.81,1),(16.36,.86),(17.43,.91)])
    # Thoughts and movement marks
    if .18<t<1.04 or 2.76<t<3.32:
        for d in (-1,1):
            for i in range(2):line([(164+d*(73+6*i),437+i*20),(164+d*(89+9*i),426+i*23)],'#ffebad',4)
    if 1.52<t<2.42:txt(332,350,'?',36,'#ffe997',True,2,ink)
    if 3.21<t<4.13:txt(253,411,'…',32,'white',True,2,ink)
    if 11.37<t<13.36:
        for j in (0,1,2):line([(x+80+j*12,y-23+j*21),(x+110+j*12,y-31+j*20)],'#fff4c6',4)
        txt(x+62,y-97,'!!',40,'#ffdc80',True,2,ink)
    if 14.01<t:
        f=clamp((t-14.01)/.58);fk=1-(1-f)**3+sin(f*pi)*.11
        folder(528,522,fk,False,t)
        if t<15.23:
            for j in range(6):
                a=j*pi/3
                star(528+cos(a)*(92+f*24),522+sin(a)*(67+f*30),8*sin(pi*(t-14.01)/1.22),'#fff1a3')
    if t>=6.4:binicon(164,496,t)
    if 5.48<t<8.62:
        el(450,684,34,8,(23,32,77,64))
    if 6.5<t<15.7:el(x,690,45*k,9,(21,36,83,48))
    focus=(450,646) if 4.58<t<8.72 else (528,535) if 14.34<t<17.15 else (mx,my)
    pet(x,y,k,t,*focus,fear,joy)
    if t<6.4:binicon(164,496,t)
    if 14.01<t:folder(528,522,fk,True,t)
    if 4.42<t<8.66:
        hx,hy=path(t,[(4.42,635,812),(5.42,450,643),(5.68,450,637),(5.89,450,651),(8,450,651),(8.48,433,617)])
        size=tween(t,[(4.42,0),(4.65,26),(5.48,26),(5.61,31),(5.82,27),(8.18,27),(8.66,0)])
        if size>1:heart(hx,hy,size)
    if 8.52<t<9.93:
        p=(t-8.52)/1.41
        for j in range(7):
            a=2*pi*j/7;star(x+cos(a)*(65+60*p),y+sin(a)*(63+60*p)-p*43,8*sin(pi*p),'#ffe98d')
        if 8.7<t<9.73:heart(x+50,y-87-p*37,15*sin(pi*(t-8.7)/1.03))
    if 16.39<t:
        hx,hy=path(t,[(16.39,528,498),(17.74,528,498),(18.32,480,493),(18.87,437,514),(19.49,365,567),(20,361,567),(21.2,361,567),(21.65,393,526),(22,393,526)])
        a=tween(t,[(16.39,0),(16.75,17),(18.33,17),(19.34,28),(19.55,23),(19.79,25)])
        if a>1:heart(hx,hy+sin(6*t)*3,a)
        if 19.26<t<20.18 or 20.84<t<21.99:
            p=(t-19.26)/.92 if t<20.18 else (t-20.84)/1.15
            for j in range(5):
                ang=j*2*pi/5;star(hx+cos(ang)*(34+30*p),hy+sin(ang)*(34+30*p),6*sin(pi*p),'#fff6af')
    pressed=0
    for a in (5.51,10.57,15.79,21.46):
        p=(t-a)/.42
        if 0<=p<1:
            el(mx,my,8+36*p,8+36*p,None,(255,255,255,round(230*(1-p))),3)
            pressed=max(pressed,sin(p*pi))
    mouse(mx,my,pressed)
    # Track the desktop action, keeping dialogue in screen space.
    zoom=tween(t,[(0,1),(.36,1),(1.56,1.68),(2.62,1.72),(3.4,1.63),(4.92,1.03),(5.53,1.03),(7.87,1.48),(9.1,1.55),(10.58,1.28),(11.96,1.69),(12.84,1.69),(14.18,1.07),(15.04,1.09),(16.98,1.48),(18.37,1.48),(19.72,1.85),(20.81,1.94),(22,1.96)])
    cx,cy=path(t,[(0,360,640),(1.6,233,560),(2.65,222,560),(3.32,223,552),(4.95,360,650),(5.68,360,650),(7.87,410,650),(9.1,433,638),(10.58,365,623),(11.96,245,547),(12.84,245,547),(14.18,373,555),(15.04,383,561),(16.95,472,572),(18.37,463,561),(19.72,449,543),(22,455,546)])
    if zoom>1.0001:
        cw,ch=W/zoom,H/zoom
        left=max(0,min(W-cw,cx*S-cw/2))
        top=max(0,min(H-ch,cy*S-ch/2))
        im=im.resize((W,H),Image.Resampling.BICUBIC,box=(left,top,left+cw,top+ch))
        setup(im)
    if not dialogue:return im
    # Timed dialogue, with the last beat left free for the folder name.
    for a,b,m in [(0,2.78,'上次被我删掉的那只小眼球…'),(2.85,4.39,'还活着？'),(4.57,6.79,'给你一颗红心。'),(6.91,8.27,'我走远点。'),(9.02,10.44,'原来你怕我啊。'),(11.32,13.86,'放心，这次不删你。'),(14.28,16.94,'给你找了个家。'),(18.37,19.69,'这颗…给我的？')]:
        if a<=t<b:
            s=33 if len(m)>12 else 37
            y0=936+10*(1-sm((t-a)/.14))
            txt(360,y0+4,m,s,'#16213f',True,3.5)
            txt(360,y0,m,s,'#fff9ec',True,3,ink)
    return im
def preview():
    sheet=Image.new('RGB',(900,3*400),'#101933')
    for i,t in enumerate([0,1.9,3.37,5.68,7.52,8.9,11.98,14.64,16.67,18.8,20.42,21.75]):
        sheet.paste(frame(t).resize((225,400),Image.Resampling.LANCZOS),(i%4*225,i//4*400))
    sheet.save(ROOT/'storyboard.jpg',quality=93)
    # Use a clean hero shot for the cover title.
    cover=frame(1.89,False)
    setup(cover)
    txt(360,859,'我从回收站',54,'#fffdf2',True,5,ink)
    txt(360,942,'捡回了一只小眼球',63,'#ffdf80',True,5,ink)
    cover.save(ROOT/'cover.png')
def render():
    exe=shutil.which('ffmpeg')
    if not exe:
        import imageio_ffmpeg
        exe=imageio_ffmpeg.get_ffmpeg_exe()
    out=ROOT/'EP04-Lumi.mp4'
    temp=ROOT/'EP04-Lumi.rendering.mp4'
    cmd=[exe,'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1080x1920','-r',str(args.fps),'-i','pipe:0','-an','-vcodec','libx264','-crf','16','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(temp)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for i in range(22*args.fps):proc.stdin.write(frame(i/args.fps).tobytes())
    finally:
        proc.stdin.close()
        rc=proc.wait()
    if rc:raise RuntimeError(rc)
    check=subprocess.run([exe,'-hide_banner','-nostats','-i',str(temp),'-map','0:v:0','-f','null','-'],stderr=subprocess.PIPE,check=True)
    print(check.stderr.decode(errors='replace')[-1200:])
    temp.replace(out)
    print(out,out.stat().st_size)
if __name__=='__main__':
    preview()
    if not args.preview:render()
