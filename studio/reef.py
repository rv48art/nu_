# SPDX-License-Identifier: GPL-3.0-or-later
"""The desktop camera follows the waterline and actors emitted by Yolk Volt."""
from game_panel import *

def enemy(g,k,x,y,size):
    pix=g.image('brand/choir.png')
    w=pix.width()/2;h=pix.height()/2
    g.photo('brand/choir.png',x-size/2,y-size/2,size,size,part=QRectF(w*(k%2)+2,h*(k//2)+2,w-4,h-4))


def eel(g,x,y,style,trail=None):
    tint=COLORS[style%8]
    g.glow(x-15,y,58,'#6e43ecf9')
    for i in reversed(range(22)):
        dy=trail[i] if trail is not None else y+math.sin(i*.32+time.monotonic()*3)*6
        g.dot(x-4*i,dy,11-i*.37,'#182f49')
        g.dot(x-4*i,dy-1,8.5-i*.32,tint)
        if i%5==2:g.dot(x-4*i,dy-2,2.4,'#c7ffffff')
    g.dot(x+4,y,18,'#0e3548',14)
    g.dot(x+4,y-2,16,tint,12)
    g.dot(x+12,y-5,6.6,IVORY)
    g.dot(x+14,y-5,3.8,INK)
    g.dot(x+15,y-6,1.3,IVORY)
    g.poly([(x-7,y+6),(x-22,y+17),(x-19,y+3)],GOLD)


def draw(g):
    v=g.v;mode=int(v[0])
    g.photo('brand/palace.png' if mode==0 else 'brand/archive.png',0,0,960,540,True)
    g.rect_fill(0,0,960,540,'#50061220' if mode==0 else '#ae00142b')
    if mode==0:
        g.rect_fill(24,18,229,40,'#dc061829',12)
        g.txt('nu_    /    HARU STUDIO',39,38,202,14,CYAN)
        g.glow(234,216,215,'#913674ed')
        g.photo('brand/wordmark.png',40,64+4*math.sin(time.monotonic()*1.7),393,319)
        g.rect_fill(464,25,470,490,'#f206192d',23,'#4c7283')
        g.txt('COURSE    0'+str(v[1]+1)+'  /  05',493,69,255,15,CYAN)
        g.btn(3,'‹',796,47,45);g.btn(4,'›',852,47,45)
        g.txt(v[11],491,137,410,40,IVORY,False,True)
        g.txt(v[15],493,186,413,17,DIM)
        for i in range(5):g.rect_fill(493+83*i,211,74,4,GOLD if v[1]==i else '#33516b',2)
        g.txt(f'Best  {v[16+v[1]*3]}',494,250,146,16,IVORY)
        g.txt(f'{v[12]}   ·   {v[13]} bpm',643,250,262,15,CYAN,True)
        g.action(1,'Start course',493,288,410,59)
        g.btn(2,'Daily dive     /     '+v[44],493,363,410,57)
        g.txt(f'Daily record   {v[7]}',493,467,400,15,DIM,True)
        for i,(ident,title) in enumerate([(6,v[14]),(5,'Guide'),(7,'Scores'),(8,'Music off' if v[4] else 'Music on'),(9,'FX off' if v[5] else 'FX on'),(14,'Drag' if v[6] else 'Hold')]):
            g.btn(ident,title,30+139*(i%3),393+55*(i//3),128,43)
        g.btn(-1,'Games',339,21,94)
    elif mode in (1,6,7):
        g.rect_fill(24,22,912,496,'#f0091c30',20,'#52748b')
        g.btn(10,'‹ Reef',48,45,95)
        g.txt({1:'Field guide',6:'Eel forms',7:'Local scores'}[mode],172,66,585,27,IVORY,False,True)
        if mode==6:
            for i in range(8):
                x=60+(i%4)*214;y=112+188*(i//4)
                g.rect_fill(x,y,193,166,'#12304a',17,GOLD if i==v[3] else '#456680',2)
                eel(g,x+130,y+59,i)
                g.btn(20+i,v[36+i],x+13,y+107,167,42)
        elif mode==7:
            g.txt('COURSE',66,135,304,15,CYAN)
            for i,s in enumerate(['GOLD','SILVER','BRONZE']):g.txt(s,392+i*175,135,155,15,GOLD,True)
            for i in range(5):
                y=188+60*i
                g.line(65,y-25,890,y-25,'#436276')
                g.txt(v[31+i],66,y,310,18,IVORY)
                for j in range(3):g.txt(v[16+i*3+j],392+j*175,y,155,20,IVORY,True)
            g.txt(f'Daily dive    {v[7]}     /     Orbs    {v[9]}',70,472,810,16,GOLD,True)
        else:
            for i,(name,tip) in enumerate([('Choir Maw','Pass behind it.'),('Nectar Wasp','Dodge the dash.'),('Vesper','Move on the beat.'),('Mocklight','Watch for light.')]):
                x=56+i*216
                enemy(g,i,x+100,216,185)
                g.txt(name,x,316,200,18,IVORY,True,True)
                g.txt(tip,x,350,200,15,DIM,True)
                g.btn(30+i,'Play call' if not v[5] else 'FX off',x+18,382,164)
            g.txt('Hold Space or press the water to rise. Release to sink. P pauses.',60,470,840,16,CYAN,True)
    else:ocean(g,mode)


def ocean(g,mode):
    v=g.v
    g.p.save();g.p.translate(0,20)
    g.targets.append((QRectF(0,0,960,540),100))
    for sign,edge in [(-1,-30),(1,530)]:
        path=[(i*30,v[115+i]+sign*v[56]) for i in range(33)]
        polygon=QPainterPath()
        polygon.addPolygon(QPolygonF([QPointF(x,y) for x,y in [(0,edge)]+path+[(960,edge)]]))
        g.p.save();g.p.setClipPath(polygon,Qt.ClipOperation.IntersectClip)
        g.rect_fill(0,-25,960,550,'#0b2440')
        offset=v[53]%960
        for start in [-offset,960-offset]:
            g.photo('brand/muscle.png',start,-20 if sign<0 else 244,960,283,True)
        g.rect_fill(0,-25,960,550,'#99091834')
        g.p.restore()
        for a,b in zip(path,path[1:]):
            g.line(*a,*b,'#366182',7)
            g.line(*a,*b,'#81bedc',1.8)
    for i in range(6):
        x,y,used=v[65+i*3:68+i*3]
        if not used and -40<x<1000:
            g.glow(x,y,26,'#d352c8ff');g.dot(x,y,7.5,'#183f62',edge=CYAN,lw=2.2);g.dot(x-2,y-2,2.6,IVORY)
    x,side,y=v[62:65]
    if -30<x<990:
        g.poly([(x-20,y-75*side),(x,y),(x+18,y-75*side)],'#de8380','#ffbd8b',1.5)
    for i in range(2):
        x,y,kind=v[83+i*4:86+i*4]
        if -80<x<1040:enemy(g,kind,x,y,75)
    if -60<v[60]<1020:
        x,y=v[60:62];g.glow(x,y,52,'#d0ffb600');g.dot(x,y,14,GOLD,20,IVORY,2)
    if v[54]:g.dot(194,v[46],34,'#2227e7fc',edge=CYAN,lw=2)
    eel(g,194,v[46],v[3],v[91:115])
    if v[55]:g.rect_fill(0,-20,960,540,'#35ff7068')
    g.p.restore()
    g.rect_fill(14,12,932,57,'#ea041627',17,'#42678c')
    for i in range(3):g.dot(42+i*22,40,7.5,GOLD if i<v[48] else '#2a4d5a',10)
    g.txt(f'{v[52]}   ×{v[49]}',129,40,190,20)
    g.txt(f'{v[11]}   /   Stage {v[51]}',318,40,355,17,IVORY,True,True)
    g.txt(f'{v[50]} orbs',731,40,125,16,CYAN)
    if mode==3:
        g.btn(11,'II',870,20,58,40)
        return
    g.rect_fill(231,104,498,338,'#f105172a',23,'#4a7489')
    g.txt(v[11]+('    /    Daily dive' if v[2] else ''),251,152,458,17,CYAN,True)
    if mode==2:
        g.txt('Ready to dive',251,211,458,35,IVORY,True,True)
        g.txt('Drag to steer' if v[6] else 'Hold to rise  ·  Release to sink',253,267,454,18,DIM,True)
        g.action(100,'Hold Space or press the water',278,306,404,54)
        g.btn(10,'Back to reef',310,380,340)
    else:
        g.txt('Paused' if mode==4 else 'New record' if v[59] else 'Run complete',249,200,462,33,IVORY,True,True)
        g.txt(f'Stage {v[51]}    ·    {v[52]} points    ·    {v[50]} orbs',250,256,460,17,DIM,True)
        g.action(12 if mode==4 else 13,'Resume' if mode==4 else 'Swim again',277,292,406,52)
        if mode==4:g.btn(13,'Retry',277,365,192)
        g.btn(10,'Back to reef',492 if mode==4 else 277,365,191 if mode==4 else 406)
