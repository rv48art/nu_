# SPDX-License-Identifier: GPL-3.0-or-later
"""An isometric desktop map driven by the nu_ economy and construction rules."""
from game_panel import *

GOODS=('Coins','Food','Water','Timber','Stone','Study')
PALETTE=('#ffcf70','#ffac73','#85ddfb','#e7b994','#c6d8d0',MINT)
PLANS=((6,7,10,8,9,4),(11,12,13,16,15,17),(14,18,19,1,2,22))
MODES=('Manager','Caretaker','AutoGlobe')
WORLDS=('Orchard Bay','Sunrise Inlet','Amber Heights')


def conifer(g,x,y,h):
    g.line(x,y,x,y-h*.45,'#6a5741',3)
    for i,c in enumerate(('#17614f','#247955','#51a46d')):
        w=h*(.34-i*.054)
        yp=y-h*(.18+i*.18)
        g.poly([(x-w,yp),(x,yp-h*.43),(x+w,yp)],c)
        g.poly([(x,yp),(x,yp-h*.43),(x+w,yp)],'#25123634')


def cottage(g,x,y,kind,level):
    w=10 if kind in (6,8) else 12
    h=14+level*7+(7 if kind in (12,14,19) else 0)
    roof=('#cc6251','#4677a4','#679251','#ed9c52','#8668a7')[kind%5]
    g.dot(x,y+2,w+5,'#40214140',5)
    g.poly([(x-w,y-h),(x,y-h+5),(x,y+5),(x-w,y)],'#f1deaa')
    g.poly([(x+w,y-h),(x,y-h+5),(x,y+5),(x+w,y)],'#c6aa80')
    g.poly([(x-w-2,y-h),(x,y-h-13),(x+w+2,y-h),(x,y-h+6)],roof)
    g.poly([(x,y-h-13),(x+w+2,y-h),(x,y-h+6)],'#50233247')
    g.line(x-w-2,y-h,x,y-h-13,'#fff0c4',1.3)
    g.rect_fill(x-7,y-5,4,8,'#513e3a',1)
    g.rect_fill(x+4,y-8,4,5,'#eaf6bb',.5)
    if kind in (5,12,19):
        g.line(x,y-h-11,x,y-h-24,'#c6e5d5',1.3)
        g.poly([(x,y-h-25),(x+10,y-h-22),(x,y-h-18)],GOLD if kind==5 else MINT)


def island(g,x0,y0,scale,home=False):
    v=g.v
    flat=bool(v[46]) and not home
    k=scale*(v[5]/100 if not home else 1)
    k=min(1.38,max(.76,k))
    cx=x0+(v[6]*.7 if not home else 0)
    cy=y0+(v[7]*.7 if not home else 0)
    g.p.save();g.p.setClipRect(QRectF(8,94,550,357) if not home else QRectF(8,54,553,424),Qt.ClipOperation.IntersectClip)
    g.glow(x0,y0,268,'#7a22a993')
    g.dot(x0,y0+56,214,'#26031320',112)
    for i in range(3):
        g.dot(x0,y0+4,213+i*38,'#007eb7a7',118+i*17,'#3348ced8',1)
    cells=[]
    for p,t in enumerate(v[64:185]):
        if t<0:continue
        i,j=p%11-5,p//11-5
        for _ in range(v[4]%4 if not flat else 0):i,j=-j,i
        x,y=(i*30,j*29) if flat else ((i-j)*29,(i+j)*16)
        cells.append((y,x,p,t))
    cells.sort()
    for y,x,p,t in cells:
        kind=t%32
        xx=cx+x*k;yy=cy+y*k
        g.p.save();g.p.translate(xx,yy);g.p.scale(k,k)
        w,h=(15.4,14.9) if flat else (29.5,16.75)
        points=[(-w,-h),(w,-h),(w,h),(-w,h)] if flat else [(-w,0),(0,-h),(w,0),(0,h)]
        depth=3 if kind==2 else 11
        g.poly([(a,b+depth) for a,b in points],'#16697a' if kind==2 else '#396859')
        if not flat:
            g.poly([(0,h),(w,0),(w,depth),(0,h+depth)],'#236a7d' if kind==2 else '#335444')
        base=(('#90bb71','#9fc877','#84b06d'),('#dbb765','#d2a461','#edbd71'),('#879b6e','#abbd76','#ac9b68'))[v[3]%3][(p*7+p//11)%3]
        if kind in (2,17):base=('#388fb0','#3d9db3','#48afba')[p%3]
        elif kind in (4,5):base='#d7bd85'
        g.poly(points,base,'#30224842',.65)
        if kind==2:
            g.line(-7,-3,1,-3,'#87dbe2',1.4);g.line(1,3,7,3,'#74c6de',1.3)
        elif kind==0:
            for n in (0,1,2):
                a=(p*31+n*5)%18-9; b=(p+n*7)%10-3
                g.line(a,b,a+1,b-2,'#70e1e994',1.4)
        elif flat:
            if kind!=4:
                g.dot(0,0,10,'#ec194c42')
                g.txt(v[326+kind][:1],-12,0,24,13,IVORY,True,True)
        elif kind in (1,8,16):
            conifer(g,-9,3,23);conifer(g,2,0,34);conifer(g,10,6,20)
            if kind==8:cottage(g,-8,8,kind,t//32)
        elif kind in (3,9):
            for a,b,r in [(-8,0,7),(3,-4,10),(10,4,6)]:
                g.poly([(a-r,b+3),(a-r/2,b-r),(a+r/2,b-r-2),(a+r,b+2),(a,b+5)],'#65787e')
                g.poly([(a-r,b+3),(a-r/2,b-r),(a+r/2,b-r-2),(a,b+1)],'#afc1bd')
        elif kind==7:
            g.poly([(-21,0),(0,-11),(21,0),(0,11)],'#946b3e')
            for n in range(-2,3):g.line(-10+n*4,5+n*2,10+n*4,-5+n*2,'#f3d171',2)
        elif kind in (10,15):
            g.dot(0,0,12,'#eacfa4',7);g.dot(0,-2,9,'#399fbc',5)
            g.line(0,-4,0,-13,'#afedfc',2.2);g.dot(0,-15,2,'#dcfcff')
        elif kind==13:
            g.line(0,0,0,-29,'#f2dfaf',3)
            for i in range(3):
                a=v[10]*.003+i*math.tau/3
                g.line(0,-29,math.cos(a)*15,-29+math.sin(a)*15,IVORY,2.4)
        elif kind in (4,17):
            for a in range(-2,3):g.line(-13+4*a,-6-2*a,13+4*a,6-2*a,'#a67e48' if kind==17 else '#e7d09c',2)
        else:cottage(g,0,1,kind,t//32)
        if p==v[19] and not home:g.poly(points,'#32fff8bb','#fff3ad',2.5)
        if p==v[21] and not home:g.dot(0,-25,7,GOLD,edge=INK)
        g.p.restore()
        if v[0]==1 and not home and 16<=xx<=552 and 96<=yy<=448:
            g.targets.append((QPolygonF([QPointF(xx+a*k,yy+b*k) for a,b in points]),200+p))
    g.p.restore()


def draw(g):
    v=g.v;mode=v[0]
    bg=QLinearGradient(0,0,950,540);bg.setColorAt(0,QColor('#08212c'));bg.setColorAt(1,QColor('#081917'))
    g.rect_fill(0,0,960,540,bg)
    for i in range(52):
        x=(i*157)%550;y=31+(i*313)%464
        g.dot(x,y,1 if i%5 else 1.8,'#4060a794')
    if mode==0:
        g.txt('nu_     /     HARU STUDIO',30,37,364,14,MINT)
        g.btn(-1,'Games',447,19,96)
        island(g,280,277,1.08,True)
        g.rect_fill(563,24,372,492,'#e80b2b30',23,'#315754')
        g.photo('branding/paradise_emblem_light_1024.png',691,49,116,116)
        g.txt('PARADISE GLOBE',585,186,329,28,IVORY,True,True)
        g.txt(v[466],584,241,331,21,MINT,True)
        hint=f"Day {v[9]}   /   {v[17]} neighbours" if v[1] else 'Six neighbours. One small world.'
        g.txt(hint,580,275,338,15,DIM,True)
        g.action(1,'Continue' if v[1] else 'Begin in Orchard Bay',590,314,317,52)
        g.btn(2,'New globe' if v[1] else 'World setup',589,383,154)
        g.btn(3,'Field guide',754,383,154)
        g.btn(4,'Music off' if v[36] else 'Music on',589,438,154)
        g.btn(47,'FX off' if v[54] else 'FX on',754,438,154)
        return
    g.txt(v[466],27,34,278,25,IVORY,False,True)
    g.txt(f'Day {v[9]}  /  {v[17]} neighbours  /  {v[18]}% morale',28,70,437,15,DIM)
    island(g,278,278,1)
    g.rect_fill(563,15,383,510,'#ed0b282b',21,'#385754')
    if mode==1:
        g.btn(10,'Pause' if v[8] else 'Resume',325,15,94,39)
        g.btn(11,'3×' if v[8]>1 else '1×',430,15,49,39)
        g.btn(9,'Menu',490,15,62,39)
        for i,(ident,title,w) in enumerate([(12,'Rotate',102),(15,'Globe view' if v[46] else 'Top view',142),(14,'−',53),(13,'+',53)]):
            g.btn(ident,title,[28,143,298,364][i],464,w,43)
        g.btn(400,'Deselect',430,464,116,43)
    else:g.btn(5 if mode!=8 else 51,'‹ Back',434,24,104,42)
    def title(topic,line):
        g.txt(topic.upper(),587,50,335,14,MINT)
        g.txt(line,586,90,338,23,IVORY,False,True)
    def choice(i,txt,x,y,w,active=False):
        if active:g.action(i,txt,x,y,w,40)
        else:g.btn(i,txt,x,y,w,40)
    def stats(y):
        for i,name in enumerate(GOODS):
            x=586+(i%3)*115;yy=y+(i//3)*61
            g.rect_fill(x,yy,107,55,'#16393c',9)
            g.txt(name,x+10,yy+15,91,12,PALETTE[i])
            g.txt(v[11+i],x+10,yy+37,87,18,IVORY,False,True)
    if mode==1:
        title(v[467],v[464]);stats(122)
        job,sel,tool=v[21],v[19],v[20]
        if job>=0:
            g.txt(f'{v[326+v[49]]}   /   {(v[22]+999)//1000}s left',587,275,333,19,GOLD)
            g.txt('Crew at work',587,307,323,15,DIM)
        elif tool:
            g.txt('Choose a site for '+v[63],587,277,340,19,GOLD)
            g.btn(46,'Change design',587,309,170)
            g.btn(17,'Cancel',768,309,152)
        elif sel>=0:
            cell=v[64+sel];kind=cell%32
            g.txt(v[62]+('   ·   Level 2' if cell>=32 else ''),587,265,330,19,MINT)
            g.txt(v[441+kind],587,291,336,14,DIM)
            if kind==5:g.action(48,'View village',587,312,328,40)
            else:
                wild=0<kind<4;up=cell<32 and kind>=6 and kind!=17
                g.action(18 if wild else 21 if up else 49,'Collect' if wild else 'Upgrade' if up else 'Build',587,312,158 if kind else 332,40)
                if kind:g.btn(20,'Clear',757,312,162)
        else:
            g.txt('Select a plot on the island',587,276,330,18,MINT)
            g.txt(v[468],587,312,335,15,DIM)
        for i,(k,name) in enumerate([(6,'Build'),(7,'Village'),(8,'Trade'),(29,'Study')]):
            g.btn(k,name,586+171*(i%2),380+62*(i//2),161,51)
    elif mode==2:
        title('Build','Choose a design')
        for i,name in enumerate(['Village','Services','Special']):choice(30+i,name,585+114*i,127,106,v[44]==i)
        for i,k in enumerate(PLANS[v[44]]):
            x=586+(i%2)*172;y=187+(i//2)*103
            g.rect_fill(x,y,162,94,'#14383c',12,'#417066' if g.over==100+k else '#1e4d44')
            lock=v[418+k]>v[34]
            g.txt(v[326+k],x+9,y+22,146,16,DIM if lock else IVORY,False,True)
            import textwrap
            for n,line in enumerate(textwrap.wrap('Study needed' if lock else v[441+k],21)[:2]):
                g.txt(line,x+9,y+42+n*13,146,11,GOLD if lock else MINT)
            g.txt(str(v[349+k])+' coins',x+9,y+73,146,13,DIM)
            g.targets.append((QRectF(x,y,162,94),100+k))
    elif mode==3:
        title('Crew quote',v[63])
        g.txt(v[441+v[20]],586,133,337,15,DIM)
        for i,(label,amount) in enumerate([('Site',v[62]),('Wages',str(v[37])+' coins'),('Timber',f'{v[38]} of {v[14]}'),('Stone',f'{v[39]} of {v[15]}')]):
            y=191+i*38
            g.txt(label,586,y,120,16,DIM);g.txt(amount,715,y,208,16,IVORY)
        g.txt(v[465],586,348,336,15,MINT if v[40]==0 else GOLD)
        if v[40]==0:g.action(16,'Confirm order',586,383,335)
        g.btn(17,'Cancel plan',586,453,335)
    elif mode==4:
        title('Village',f'{v[17]} of {v[26]} homes filled')
        g.txt(f'Morale {v[18]}%    /    {v[32]} spare power',586,127,335,15,DIM)
        for i,name in enumerate(GOODS):
            y=173+i*34
            g.txt(name,587,y,130,16,PALETTE[i]);g.txt(f'{v[11+i]}    {v[25 if not i else 26+i]:+} daily',710,y,207,16)
        g.btn(25,'Invite',586,387,123);g.btn(24,'Buy supplies · 8',720,387,200)
        g.action(28,'Advance one day',586,452,334)
    elif mode==5:
        title('Trade',f'Order {v[47]+1}  /  {v[56]} {v[469]}')
        g.txt(f'Reward    {v[58]} coins',586,134,328,19,GOLD)
        g.action(23,'Send delivery',586,168,335)
        g.txt('Connect an exchange first' if not v[317] else f'{v[47]} orders delivered',586,252,336,15,DIM)
        g.btn(26,'Sell 4 food + 4 water   ·   +9',586,286,335)
        g.btn(27,'Launch ship   ·   +80',586,363,335)
        g.txt(f'Ships launched    {v[33]}',586,463,324,15,MINT)
    elif mode==6:
        title('Set up a globe','Choose your role')
        for i,name in enumerate(MODES):choice(34+i,name,583+115*i,121,108,v[42]==i)
        g.txt(('Grow the village','Care for your neighbours','Watch the world evolve')[v[42]],586,196,331,16,DIM)
        for i,world in enumerate(WORLDS):choice(37+i,world,586,241+i*53,336,v[43]==i)
        g.action(40,'Review new globe' if v[1] else 'Start '+v[472],586,439,336)
    elif mode==7:
        p=v[55]%4
        title('Field guide    /    '+str(p+1)+' of 4',('Grow a village','Commission work','Care for people','Reach orbit')[p])
        tips=(['Choose a site on the map.','Connect it to the central','lodge with paths.','Grow food and provide water.'],
              ['Select Build to see designs.','Pick a plot and review the','quote before you hire.','Keep timber and stone ready.'],
              ['Check the daily balance.','Add homes, a field and a well.','Invite a resident when you','can meet their needs.'],
              ['Use schools to unlock study.','Generate power for new sites.','Connect a sky port.','Launch a ship from Trade.'])
        for i,s in enumerate(tips[p]):g.txt(s,586,175+i*41,340,17,IVORY)
        g.btn(45,'‹ Previous',586,426,161);g.btn(44,'Next ›',758,426,163)
    elif mode==8:
        title('New globe','Replace your current world?')
        g.txt(v[466]+f'    /    Day {v[9]}',586,192,335,17,GOLD)
        g.txt('Current progress will be lost.',586,252,335,16)
        g.action(51,'Keep my world',586,352,335)
        g.btn(41,'Replace and start again',586,426,335,42,IVORY,'#793e3e')
    elif mode==9:
        title('Study',f'{v[16]} study points')
        g.txt(f'{v[34]} of 3 discoveries',586,154,335,16,MINT)
        g.txt('All designs available' if v[34]>=3 else 'Next    '+v[470],586,206,335,16,IVORY)
        if v[34]<3:g.action(22,f'Spend {v[471]} study points',586,280,335)
        g.btn(6,'Browse designs',586,407,335)
    elif mode==10:
        title(v[466],'Globe menu')
        g.action(50,'Return to the globe',586,128,334)
        g.btn(4,'Music off' if v[36] else 'Music on',586,191,160)
        g.btn(47,'FX off' if v[54] else 'FX on',757,191,163)
        for i,(n,t) in enumerate([(3,'Field guide'),(2,'New globe'),(42,'Save and return to title'),(43,'Save and close')]):
            g.btn(n,t,586,252+61*i,334,46)
