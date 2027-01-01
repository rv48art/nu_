# SPDX-License-Identifier: OFL-1.1
"""Build the four nu_ OS faces, their rounded outlines and the instruction alphabet.
Requires fontTools 4.69.1. No platform font installation or network input.
"""
from pathlib import Path
import math
from fontTools.ttLib import TTFont
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.basePen import BasePen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen

HERE=Path(__file__).resolve().parent
SOURCES=HERE/'sources'
OUTPUT=HERE/'fonts'
OUTPUT.mkdir(exist_ok=True)
OPCODES=[*range(29),*range(256,286)]
BUILD_TIME=3880656000

# Decompose composites before changing outlines so accents and components see
# identical radii. All point math stays in native units until the final pen.
class Contours(BasePen):
    def __init__(self,source):
        super().__init__(source)
        self.loops=[]
    def _moveTo(self,p):
        self.segs=[]
        self.first=self.at=complex(*p)
    def _lineTo(self,p):
        end=complex(*p)
        if abs(end-self.at)>.05:self.segs.append((self.at,end))
        self.at=end
    def _curveToOne(self,p,q,end):
        self.segs.append((self.at,complex(*p),complex(*q),complex(*end)))
        self.at=complex(*end)
    def _closePath(self):
        self._lineTo(pair(self.first))
        if self.segs:self.loops.append(self.segs)
    _endPath=_closePath

def pair(p):return (p.real,p.imag)
def mono_shapes(pen,segs,r):
    # Match the chosen code specimen exactly. Round line joins while keeping
    # the original curved terminal cuts on c, s and similar glyphs.
    corners=[]
    for i,edge in enumerate(segs):
        left=segs[i-1]
        p=edge[0]
        c=None
        if len(edge)==len(left)==2:
            a,b=left[0]-p,edge[-1]-p
            x,y=abs(a),abs(b)
            if min(x,y)>1:
                a,b=a/x,b/y
                theta=math.acos(max(-1,min(1,(a.conjugate()*b).real)))
                if 0.18<theta<3.06:
                    d=min(x*.4999,y*.4999,r,r/math.tan(theta/2))
                    h=d*math.tan(theta/2)*4/3*math.tan((math.pi-theta)/4)
                    c=(p+a*d,p+a*(d-h),p+b*(d-h),p+b*d)
        corners.append(c)
    pen.moveTo(pair(corners[0][-1] if corners[0] else segs[0][0]))
    for i,edge in enumerate(segs):
        c=corners[(i+1)%len(segs)]
        if len(edge)==2:pen.lineTo(pair(c[0] if c else edge[-1]))
        else:pen.curveTo(*(pair(k) for k in edge[1:]))
        if c:pen.curveTo(*(pair(k) for k in c[1:]))
    pen.closePath()

def at(seg,t):
    a,d=seg[0],seg[-1]
    if len(seg)==2:return (a+(d-a)*t,d-a)
    _,b,c,_=seg
    u=1-t
    return (u**3*a+3*u*u*t*b+3*u*t*t*c+t**3*d,
            3*(u*u*(b-a)+2*u*t*(c-b)+t*t*(d-c)))

def shapes(pen,segs,r):
    # Clip both sides at a corner. Reconstruct the shortened Bezier by its
    # endpoint derivatives and join with a tangent circular approximation.
    # Three iterations account for the varying speed of a cubic.
    n=len(segs)
    starts=[0.]*n
    ends=[1.]*n
    bends=[0.]*n
    for i,edge in enumerate(segs):
        left=segs[i-1]
        if len(edge)>2 and len(left)>2:continue
        p=edge[0]
        a,b=-at(left,1)[1],at(edge,0)[1]
        x,y=abs(a),abs(b)
        if min(x,y)<=1:continue
        a,b=a/x,b/y
        theta=math.acos(max(-1,min(1,(a.conjugate()*b).real)))
        if not .18<theta<3.06:continue
        d=min(r,r/math.tan(theta/2),abs(left[0]-p)*.499,abs(edge[-1]-p)*.499)
        if d<.4:continue
        def frac(s,v,back):
            t=min(.499,d/v)
            if len(s)==4:
                for _ in range(3):t=min(.48,t*d/max(.2,abs(at(s,1-t if back else t)[0]-p)))
            return t
        ends[i-1]=1-frac(left,x,True)
        starts[i]=frac(edge,y,False)
        bends[i]=d*math.tan(theta/2)*4/3*math.tan((math.pi-theta)/4)
    for i,s in enumerate(segs):
        t,u=starts[i],ends[i]
        a,b=at(s,t)
        d,c=at(s,u)
        if i==0:pen.moveTo(pair(a))
        if len(s)==2:pen.lineTo(pair(d))
        else:pen.curveTo(pair(a+b*((u-t)/3)),pair(d-c*((u-t)/3)),pair(d))
        j=(i+1)%n
        h=bends[j]
        if h:
            q,v=at(segs[j],starts[j])
            pen.curveTo(pair(d+c*h/max(.01,abs(c))),pair(q-v*h/max(.01,abs(v))),pair(q))
    pen.closePath()

def path(pen,pts,r=0,hole=False):
    a=[complex(*p) for p in pts]
    if (sum((p.conjugate()*q).imag for p,q in zip(a,a[1:]+a[:1]))>0)!=hole:a.reverse()
    shapes(pen,list(zip(a,a[1:]+a[:1])),r)

def disk(pen,x,y,r,hole=False):
    k=.55228475
    p=complex(x,y)
    pen.moveTo((x+r,y))
    z=r
    for _ in range(4):
        t=z*(1j if hole else -1j)
        pen.curveTo(pair(p+z+t*k),pair(p+t+z*k),pair(p+t))
        z=t
    pen.closePath()

def stroke(pen,p,q,w):
    a,b=complex(*p),complex(*q)
    v=(b-a)/abs(b-a)*w/2
    n=v*1j
    k=.55228475
    pen.moveTo(pair(a+n))
    pen.lineTo(pair(b+n))
    pen.curveTo(pair(b+n+v*k),pair(b+v+n*k),pair(b+v))
    pen.curveTo(pair(b+v-n*k),pair(b-n+v*k),pair(b-n))
    pen.lineTo(pair(a-n))
    pen.curveTo(pair(a-n-v*k),pair(a-v-n*k),pair(a-v))
    pen.curveTo(pair(a-v+n*k),pair(a+n-v*k),pair(a+n))
    pen.closePath()

def letter(pen,width,xh,s,up):
    # n and u share a shoulder, reflected about both axes. The overshoot
    # and slightly shorter inner curve keep the bowl open at small sizes.
    if up:pen=TransformPen(pen,(-1,0,0,-1,width,xh))
    m=width*.129
    w=width-2*m
    s=min(w*.339,s)
    r=s/2
    t=xh*.012
    pen=TransformPen(pen,(1,0,0,1,m,0))
    pen.moveTo((0,r))
    pen.lineTo((0,xh-r))
    pen.curveTo((0,xh+r/3),(s,xh+r/3),(s,xh-r))
    pen.lineTo((s,xh*.817))
    pen.curveTo((w*.395,xh*.96),(w*.50,xh+t),(w*.603,xh+t))
    pen.curveTo((w*.847,xh+t),(w,xh*.857),(w,xh*.605))
    pen.lineTo((w,r))
    pen.curveTo((w,-r/3),(w-s,-r/3),(w-s,r))
    pen.lineTo((w-s,xh*.58))
    h=xh+t-s*.91
    pen.curveTo((w-s,h-.113*xh),(w*.692,h),(w*.527,h))
    pen.curveTo((w*.365,h),(s,h-.122*xh),(s,xh*.544))
    pen.lineTo((s,r))
    pen.curveTo((s,-r/3),(0,-r/3),(0,r))
    pen.closePath()

# The drawing vocabulary uses a 100 unit square, the same IDs as the nu_
# compiler and independent geometry. 25 opcodes use geometric spellings.
def instruction(p,i):
    def seg(a,b,w=5):stroke(p,a,b,w)
    def chain(pts,w=5):
        for a,b in zip(pts,pts[1:]):seg(a,b,w)
    def arc(a,b,r,x=50,y=50):
        chain([(x+r*math.cos(a+(b-a)*t/28),y+r*math.sin(a+(b-a)*t/28)) for t in range(29)])
    if i<29:
        for j in range(8):
            x=36+28*(j%2);y=86-24*(j//2)
            disk(p,x,y,9.7)
            if not (i&(128>>j)):disk(p,x,y,5.6,True)
    elif i<281:
        shape,mark=divmod(i-256,5)
        sides=[3,4,5,6,8][shape]
        def polygon(r):
            return [(50+math.sin(j*math.tau/sides)*r,50+math.cos(j*math.tau/sides)*r) for j in range(sides)]
        path(p,polygon(48),6)
        path(p,polygon(48-5/math.cos(math.pi/sides)),3,True)
        if mark in (0,3):seg((37,50),(63,50),5.4)
        if mark in (1,3):seg((50,37),(50,63),5.4)
        if mark==2:seg((41,41),(59,59),5.4)
        if mark==4:
            disk(p,50,50,14)
            disk(p,50,50,9,True)
    elif i==281:
        arc(0,math.pi,39,50,40)
        path(p,[(29,15),(29,56),(71,56),(71,15)],6)
        path(p,[(34,20),(34,51),(66,51),(66,20)],3,True)
    elif i==282:
        arc(math.pi,math.pi*-.69,38,50,51)
        chain([(27,48),(38,48),(47,32),(62,65),(75,65)])
    elif i in (283,284):
        for sign in (-1,1):
            chain([(8+t*3.5,50+(sign*18 if i==283 else 0)+(11 if i==283 else sign*21)*math.sin(t*math.pi/12)) for t in range(25)])
        if i==283:
            seg((42,86),(58,86));seg((50,78),(50,94))
        else:
            seg((50,13),(50,24));seg((50,76),(50,87))
    else:
        disk(p,50,50,43);disk(p,50,50,38,True)
        seg((29,62),(71,62));chain([(29,38),(50,38),(69,51)])

def redraw(file,style,weight,mono):
    font=TTFont(SOURCES/file,recalcTimestamp=False)
    base=font.getGlyphSet()
    em=font['head'].unitsPerEm
    xh=font['OS/2'].sxHeight; cap=font['OS/2'].sCapHeight
    widths=font['hmtx'].metrics
    stroke_width=90 if mono else {400:180,600:261,700:311}[weight]
    stem=stroke_width
    outlines={}
    order=font.getGlyphOrder()[:]
    cmap=font.getBestCmap().copy()
    rev='CFF ' in font
    specials={cmap[ord(c)]:c for c in 'nu_I0'}
    for g in order:
        dest=TTGlyphPen(None)
        w=widths[g][0]
        letter_id=specials.get(g)
        custom=letter_id in ('n','u','_') or (letter_id=='I' and not mono)
        pen=Cu2QuPen(dest,em/1800,reverse_direction=rev and not custom)
        if letter_id in ('n','u'):
            letter(pen,w,xh,stem,letter_id=='u')
        elif letter_id=='_':
            wd=stem*.854
            stroke(pen,(wd*.68,-em*.074),(w-wd*.68,-em*.074),wd)
        elif letter_id=='I' and not mono:
            w=int(em*.398)
            width=stem*.85
            stroke(pen,(w/2,width/2),(w/2,cap-width/2),stem)
            for y in (width/2,cap-width/2):stroke(pen,(width*.78,y),(w-width*.78,y),width)
        else:
            lines=Contours(base)
            base[g].draw(lines)
            for loop in lines.loops:(mono_shapes if mono else shapes)(pen,loop,stem*.53)
            if letter_id=='0' and not mono and len(lines.loops)==2:
                disk(pen,w/2,cap/2,em*.056,True)
        glyph=dest.glyph()
        glyph.recalcBounds(None)
        widths[g]=(w,glyph.xMin)
        outlines[g]=glyph
    for i in OPCODES:
        code=0xe000+i
        name='nuOp%d'%i
        order.append(name)
        cmap[code]=name
        w=600 if mono else round(em*(.75 if i<=28 else .94))
        size=em*(.63 if mono else .87)
        sx=size if not mono else em*(.76 if i<29 else .596)
        pen=TTGlyphPen(None)
        advanced=TransformPen(Cu2QuPen(pen,em/2400),(sx/100,0,0,size/100,(w-sx)/2,(cap-size)/2))
        instruction(advanced,i)
        glyph=pen.glyph()
        glyph.recalcBounds(None)
        widths[name]=(w,glyph.xMin)
        outlines[name]=glyph
    family='nu_ Mono' if mono else 'nu_ Round'
    ps='NuMono' if mono else 'NuRound'
    # Keep positioning and multilingual shaping, disable programming ligatures.
    if mono and 'GSUB' in font:
        for feat in font['GSUB'].table.FeatureList.FeatureRecord:
            if feat.FeatureTag in ('liga','calt','dlig'):
                feat.Feature.LookupListIndex=[]
                feat.Feature.LookupCount=0
    for tag in ('CFF ','glyf','loca','maxp','fpgm','prep','cvt ','DSIG','gasp'):
        if tag in font:del font[tag]
    font.sfntVersion='\x00\x01\x00\x00'
    font.setGlyphOrder(order)
    fb=FontBuilder(font=font)
    fb.isTTF=True
    fb.setupMaxp()
    fb.setupGlyf(outlines)
    fb.setupCharacterMap(cmap)
    fb.setupPost(keepGlyphNames=True,isFixedPitch=int(mono),underlinePosition=-int(.09*em),underlineThickness=round(stem*.78))
    names=font['name']
    old=names.getDebugName(0)
    legacy=family+(' SemiBold' if weight==600 else '')
    for i in (0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,16,17,18,21,22,25):names.removeNames(nameID=i)
    for i,value in {
        0:old+'. Modified outlines and nu_ instructions copyright 2026 nu_ OS contributors.',
        1:legacy,2:'Bold' if weight==700 else 'Regular',3:'nuOS:1.000:'+ps+'-'+style,
        4:family+' '+style,5:'Version 1.000',6:ps+'-'+style,8:'nu_ OS',9:'nu_ OS contributors',
        10:'Rounded interface and programming type, based on '+('JetBrains Mono' if mono else 'Inter')+'.',
        13:'This Font Software is licensed under the SIL Open Font License, Version 1.1.',
        14:'https://openfontlicense.org/',16:family,17:style
    }.items():
        names.setName(value,i,3,1,0x409)
        names.setName(value,i,1,0,0)
    font['head'].fontRevision=1.0
    font['head'].modified=BUILD_TIME
    font['head'].macStyle=1 if weight==700 else 0
    os2=font['OS/2']
    os2.usWeightClass=weight
    os2.fsSelection=(os2.fsSelection & ~97)|(32 if weight==700 else (64 if weight==400 else 0))
    os2.achVendID='NUOS'
    os2.recalcUnicodeRanges(font)
    out=OUTPUT/(ps+'-'+style+'.ttf')
    font.save(out)
    check=TTFont(out)
    assert all(check.getBestCmap()[0xe000+i]=='nuOp%d'%i for i in OPCODES)
    print(out.name,len(cmap),'characters',out.stat().st_size,'bytes',flush=True)

if __name__=='__main__':
    for style,weight in [('Regular',400),('SemiBold',600),('Bold',700)]:
        redraw('Inter-'+style+'.otf',style,weight,False)
    redraw('JetBrainsMono-Regular.ttf','Regular',400,True)
