"""Build the two TrueType faces from the original nu_ SVG catalogue.

The geometric face changes only the presentation of IDs 256 through 280.
Both faces use the original 59 private-use code points.
"""
from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPainterPath, QPainterPathStroker, QTransform
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.basePen import BasePen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'sdk/symbols'
OUTPUT=ROOT/'sdk/fonts'
SCALE=16
ASCENT=896
EM=1024
EPOCH=3859574400


class Outline(BasePen):
    def __init__(self):
        super().__init__(None)
        self.path=QPainterPath()
    def _moveTo(self,p):
        self.path.moveTo(*p)
    def _lineTo(self,p):
        self.path.lineTo(*p)
    def _curveToOne(self,p,q,r):
        self.path.cubicTo(*p,*q,*r)
    def _qCurveToOne(self,p,q):
        self.path.quadTo(*p,*q)
    def _endPath(self):
        pass
    def _closePath(self):
        self.path.closeSubpath()


def outline(xml):
    ink=QPainterPath()
    def draw(node,options):
        nonlocal ink
        tag=node.tag.rsplit('}',1)[-1]
        args={**options,**node.attrib}
        if tag in ('svg','g'):
            for child in node:draw(child,args)
            return
        path=QPainterPath()
        if tag=='circle':
            r=float(args['r'])
            path.addEllipse(QPointF(float(args['cx']),float(args['cy'])),r,r)
        elif tag=='polygon':
            for i,point in enumerate(args['points'].split()):
                xy=list(map(float,point.split(',')))
                if i:path.lineTo(*xy)
                else:path.moveTo(*xy)
            path.closeSubpath()
        elif tag=='path':
            pen=Outline()
            parse_path(args['d'],pen)
            path=pen.path
        else:raise ValueError(tag)
        path=QTransform.fromScale(SCALE,SCALE).map(path)
        if args.get('fill','black')=='black':
            ink=ink.united(path)
        if args.get('fill')=='white':
            ink=ink.subtracted(path)
        if args.get('stroke')=='black':
            stroke=QPainterPathStroker()
            stroke.setWidth(float(args.get('stroke-width',1))*SCALE)
            stroke.setJoinStyle(Qt.PenJoinStyle.RoundJoin if args.get('stroke-linejoin')=='round' else Qt.PenJoinStyle.MiterJoin)
            stroke.setCapStyle(Qt.PenCapStyle.RoundCap if args.get('stroke-linecap')=='round' else Qt.PenCapStyle.FlatCap)
            stroke.setMiterLimit(4)
            ink=ink.united(stroke.createStroke(path))
    draw(xml,{})
    return ink.simplified()


def glyph(path):
    pen=TTGlyphPen(None)
    loops=path.toSubpathPolygons()
    for i,loop in enumerate(loops):
        if len(loop)<3:continue
        depth=sum(other.containsPoint(loop[0],Qt.FillRule.OddEvenFill) for j,other in enumerate(loops) if j!=i)
        vertices=[]
        for pt in loop:
            xy=(round(pt.x()),ASCENT-round(pt.y()))
            if not vertices or xy!=vertices[-1]:vertices.append(xy)
        if vertices and vertices[0]==vertices[-1]:vertices.pop()
        if len(vertices)<3:continue
        area=sum(x*y2-y*x2 for (x,y),(x2,y2) in zip(vertices,vertices[1:]+vertices[:1]))
        if area==0:continue
        if (area<0)!=(depth%2==0):vertices.reverse()
        pen.moveTo(vertices[0])
        for xy in vertices[1:]:pen.lineTo(xy)
        pen.closePath()
    return pen.glyph()


def create(face,alternative):
    items=json.loads((FOLDER/'catalog.json').read_text('utf8'))
    rows={r['id']:r for r in (items if alternative else reversed(items))}
    if len(rows)!=59:raise ValueError('Expected 59 logical instructions')
    cmap={0xe000+i:f'uni{0xe000+i:04X}' for i in sorted(rows)}
    frame=QPainterPath()
    frame.addRect(150,160,724,704)
    frame.addRect(190,200,644,624)
    data={'.notdef':glyph(frame)}
    for code,name in cmap.items():
        row=rows[code-0xe000]
        if row['codepoint']!=f'U+{code:04X}':raise ValueError('Character map mismatch')
        data[name]=glyph(outline(ET.parse(FOLDER/row['file']).getroot()))
        if data[name].numberOfContours<=0:raise ValueError(name)
    fb=FontBuilder(EM,isTTF=True)
    fb.font.recalcTimestamp=False
    fb.setupGlyphOrder(list(data))
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(data)
    fb.setupHorizontalMetrics({name:(EM,g.xMin) for name,g in data.items()})
    fb.setupHorizontalHeader(ascent=ASCENT,descent=ASCENT-EM,lineGap=0)
    family='Nu '+face
    fb.setupNameTable({'familyName':family,'styleName':'Regular','uniqueFontIdentifier':family+' 1.089',
              'fullName':family+' Regular','psName':'Nu'+face+'-Regular','version':'Version 1.089',
              'copyright':'nu_ OS contributors. Glyphs from the nu_ language catalogue.'})
    fb.setupOS2(sTypoAscender=ASCENT,sTypoDescender=ASCENT-EM,sTypoLineGap=0,
                usWinAscent=ASCENT,usWinDescent=EM-ASCENT,usWeightClass=400)
    fb.setupPost(isFixedPitch=True)
    fb.font['head'].created=fb.font['head'].modified=EPOCH
    out=OUTPUT/('Nu'+face+'.ttf')
    fb.save(str(out))
    with TTFont(out) as font:
        if font.getBestCmap()!=cmap:raise ValueError('Character map lost')
        print(out.name,len(cmap),'assigned characters,',out.stat().st_size,'bytes')


if __name__=='__main__':
    OUTPUT.mkdir(exist_ok=True)
    create('Symbols',False)
    create('Geometry',True)
