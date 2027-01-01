# SPDX-License-Identifier: GPL-3.0-or-later
"""Qt surfaces for the shared nu_ games and the private full-game catalogue."""
from pathlib import Path
import math, os, time
from PySide6.QtCore import Qt, QPointF, QRectF, QStandardPaths, QTimer, QUrl
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient)
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                              QGridLayout, QWidget, QMessageBox, QScrollArea, QFrame)
from game_core import Scene, GAMES, NAMES, full_games, launch_game
from appearance import UI_FAMILY

ALIGN=Qt.AlignmentFlag
INK='#071523'
IVORY='#F4FAFF'
CYAN='#73e8fc'
GOLD='#ffda65'
MINT='#8deac0'
DIM='#a4c1cc'
COLORS=['#70eaff','#ffd857','#d79cf8','#ff8a6c','#52f5bf','#ff80c7','#c7d7ff','#f4ac63']


def colour(c):return QColor(c) if isinstance(c,str) else c


class Audio:
    def __init__(self,parent,scene):
        from PySide6.QtMultimedia import QAudioOutput,QMediaPlayer,QSoundEffect
        self.root=GAMES/scene/'audio'
        self.scene=scene
        self.music=QMediaPlayer(parent)
        self.audio=QAudioOutput(parent)
        self.audio.setVolume(.21)
        self.music.setAudioOutput(self.audio)
        self.music.setLoops(-1)
        self.track=-1
        self.cues=[]
        names=(['click','rise','egg','hit','over']+['growl'+str(k) for k in range(4)] if scene=='yolk' else
               ['build_chime']+['sfx/'+s for s in 'menu_open build_work delivery land_tree land_water recycle design place foot_grass pause'.split()])
        for name in names:
            clip=QSoundEffect(parent)
            clip.setVolume(.28)
            clip.setSource(QUrl.fromLocalFile(str(self.root/(name+'.wav'))))
            self.cues.append(clip)
    def signal(self,name,i,*rest):
        if name=='cue' and type(i) is int and 0<=i<len(self.cues):
            self.cues[i].play()
        if name!='music' or i==self.track:return
        self.track=i
        self.music.stop()
        if i<0:return
        sound=(('menu' if i==0 else f'course{i}')+'.ogg' if self.scene=='yolk'
               else ('meadow_wind.wav' if i else 'meadow_wonder.wav'))
        self.music.setSource(QUrl.fromLocalFile(str(self.root/sound)))
        self.music.play()
    def close(self):
        self.music.stop()
        for clip in self.cues:clip.stop()


class Game(QDialog):
    def __init__(self,parent,key,storage=None,silent=False):
        super().__init__(parent)
        self.key=key
        self.setWindowTitle('nu_  /  '+NAMES[key])
        self.setMinimumSize(720,405)
        self.resize(1056,594)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.pics={}
        self.targets=[]
        self.over=None
        self.swim=False
        self.x0=self.y0=0
        self.scale=1
        self.note=''
        self.until=0
        self.sound=None
        if not silent:
            try:self.sound=Audio(self,key)
            except (ImportError,RuntimeError):self.note='Sound unavailable';self.until=time.monotonic()+3
        path=storage if storage is not None else Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))/'Games'
        self.scene=Scene(key,path,self.signal)
        self.last=time.monotonic()
        self.timer=QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.timer.start(17 if key=='yolk' else 45)
        self.finished.connect(self.stop)
    def signal(self,tag,*args):
        if tag=='note':
            self.note=str(args[0]);self.until=time.monotonic()+3
        elif self.sound:self.sound.signal(tag,*args)
    def stop(self,*_):
        self.timer.stop()
        if self.sound:self.sound.close()
    def reject(self):
        if self.isVisible() and self.scene.view[0] and not self.scene.closed:
            self.event_in(6)
            return
        self.done(0)
    def closeEvent(self,event):
        self.stop()
        self.done(0)
        event.accept()
    def changeEvent(self,event):
        super().changeEvent(event)
        if hasattr(self,'scene') and event.type()==event.Type.ActivationChange:
            if not self.isActiveWindow():
                self.swim=False
                self.event_in(7)
                if self.sound:self.sound.music.pause()
            elif self.sound and self.sound.track>=0:self.sound.music.play()
    def tick(self):
        t=time.monotonic()
        dt=round((t-self.last)*1000)
        self.last=t
        panel=self.scene.view[0]
        if self.isVisible() and not self.isMinimized() and self.isActiveWindow():
            if panel==(3 if self.key=='yolk' else 1):self.event_in(1,dt=dt)
            elif panel==0 or self.note:self.update()
    def event_in(self,*args,**kwargs):
        try:
            self.scene.event(*args,**kwargs)
            if self.scene.closed:self.done(0)
            self.update()
        except (ValueError,OSError) as exc:
            self.stop()
            self.done(1)
            QMessageBox.warning(self.parentWidget(),'Game paused',str(exc))
    def tap(self,n):
        if n==-1:self.done(0)
        else:self.event_in(5,n)
    def locate(self,e):
        p=(e.position()-QPointF(self.x0,self.y0))/self.scale
        for rect,k in reversed(self.targets):
            if isinstance(rect,QPolygonF):
                if rect.containsPoint(p,Qt.FillRule.OddEvenFill):return k,p
            elif rect.contains(p):return k,p
        return None,p
    def mousePressEvent(self,e):
        if e.button()!=Qt.MouseButton.LeftButton:return
        action,p=self.locate(e)
        if action==100 and self.key=='yolk':
            self.swim=True;self.event_in(2,100,p.x(),p.y()-20,detail=100)
        elif action is not None:self.tap(action)
    def mouseMoveEvent(self,e):
        k,p=self.locate(e)
        if self.swim:self.event_in(3,100,p.x(),p.y()-20,detail=100)
        if k!=self.over:
            self.over=k
            self.setCursor(Qt.CursorShape.PointingHandCursor if k is not None else Qt.CursorShape.ArrowCursor)
            self.update()
    def mouseReleaseEvent(self,e):
        if self.swim:
            self.swim=False;self.event_in(4,100,200,250,force=0)
    def keyPressEvent(self,e):
        if e.isAutoRepeat():return
        key=e.key()
        panel=self.scene.view[0]
        if key==Qt.Key.Key_Escape:self.reject();return
        if self.key=='yolk':
            if key in (Qt.Key.Key_Space,Qt.Key.Key_Up,Qt.Key.Key_W):
                if panel in (0,4,5):self.tap({0:1,4:12,5:13}[panel])
                elif panel in (2,3) and not self.swim:
                    self.swim=True;self.event_in(2,100,200,250,detail=100)
                return
            action={Qt.Key.Key_P:11 if panel==3 else 12,Qt.Key.Key_R:13,Qt.Key.Key_Left:3,Qt.Key.Key_Right:4,Qt.Key.Key_M:8}.get(key)
        else:
            action={Qt.Key.Key_Space:10,Qt.Key.Key_B:6,Qt.Key.Key_T:15,Qt.Key.Key_R:12,Qt.Key.Key_Plus:13,Qt.Key.Key_Minus:14}.get(key) if panel==1 else None
        if action:self.tap(action)
    def keyReleaseEvent(self,e):
        if not e.isAutoRepeat() and e.key() in (Qt.Key.Key_Space,Qt.Key.Key_Up,Qt.Key.Key_W) and self.swim:
            self.swim=False;self.event_in(4,100,200,250,force=0)
    def paintEvent(self,e):
        p=self.p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(),QColor('#02090d'))
        self.scale=min(self.width()/960,self.height()/540)
        self.x0=(self.width()-960*self.scale)/2;self.y0=(self.height()-540*self.scale)/2
        p.translate(self.x0,self.y0)
        p.scale(self.scale,self.scale)
        p.setClipRect(QRectF(0,0,960,540))
        self.targets=[]
        self.v=self.scene.view
        try:
            if self.key=='yolk':
                import reef
                reef.draw(self)
            else:
                import orchard
                orchard.draw(self)
            if self.note and time.monotonic()<self.until:
                self.rect_fill(170,475,620,49,'#f00a1926',14,'#5d7984')
                self.txt(self.note,185,500,590,14,IVORY,True)
            else:self.note=''
        finally:p.end()
    def image(self,name):
        if name not in self.pics:self.pics[name]=QPixmap(str(GAMES/self.key/name))
        return self.pics[name]
    def photo(self,name,x,y,w,h,cover=False,part=None):
        pix=self.image(name)
        if pix.isNull():return
        src=part if part is not None else QRectF(pix.rect())
        k=(max if cover else min)(w/src.width(),h/src.height())
        W=src.width()*k;H=src.height()*k
        self.p.save()
        self.p.setClipRect(QRectF(x,y,w,h),Qt.ClipOperation.IntersectClip)
        self.p.drawPixmap(QRectF(x+(w-W)/2,y+(h-H)/2,W,H),pix,src)
        self.p.restore()
    def brush(self,fill,edge=None,lw=1):
        self.p.setBrush(colour(fill))
        self.p.setPen(QPen(colour(edge),lw) if edge else Qt.PenStyle.NoPen)
    def rect_fill(self,x,y,w,h,c,r=0,edge=None,lw=1):
        self.brush(c,edge,lw);self.p.drawRoundedRect(QRectF(x,y,w,h),r,r)
    def dot(self,x,y,r,c,sy=None,edge=None,lw=1):
        self.brush(c,edge,lw);self.p.drawEllipse(QPointF(x,y),r,r if sy is None else sy)
    def glow(self,x,y,r,c):
        gradient=QRadialGradient(QPointF(x,y),r)
        gradient.setColorAt(0,QColor(c));gradient.setColorAt(1,QColor(0,0,0,0))
        self.dot(x,y,r,gradient)
    def line(self,x,y,a,b,c,lw=1):
        pen=QPen(colour(c),lw)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        self.p.setPen(pen);self.p.drawLine(QPointF(x,y),QPointF(a,b))
    def poly(self,points,c,edge=None,lw=1):
        self.brush(c,edge,lw)
        self.p.drawPolygon(QPolygonF([QPointF(x,y) for x,y in points]))
    def txt(self,s,x,y,w,fs=15,c=IVORY,center=False,bold=False):
        font=QFont(UI_FAMILY)
        font.setPixelSize(int(fs))
        font.setBold(bold)
        text=str(s)
        while QFontMetricsF(font).horizontalAdvance(text)>w and font.pixelSize()>max(10,min(14,fs-3)):font.setPixelSize(font.pixelSize()-1)
        text=QFontMetricsF(font).elidedText(text,Qt.TextElideMode.ElideRight,w)
        self.p.setFont(font);self.p.setPen(colour(c))
        self.p.drawText(QRectF(x,y-fs,w,fs*2),ALIGN.AlignVCenter|(ALIGN.AlignHCenter if center else ALIGN.AlignLeft),text)
    def btn(self,k,s,x,y,w,h=40,fg=None,bg=None):
        hi=GOLD if self.key=='yolk' else MINT
        tint=CYAN if self.key=='yolk' else MINT
        fill=bg or ('#e30f2d45' if self.key=='yolk' else '#e716393d')
        edge=('#416378' if self.key=='yolk' else '#345650') if not bg else fill
        if k==self.over:edge=tint;fill=QColor(fill).lighter(122)
        self.rect_fill(x,y,w,h,fill,min(12,h/3),edge,1.3 if self.over==k else 1)
        self.txt(s,x+7,y+h/2,w-14,15 if h<48 else 18,fg or IVORY,True,bg in (GOLD,MINT))
        self.targets.append((QRectF(x,y,w,h),k))
    def action(self,k,s,x,y,w,h=46):
        self.btn(k,s,x,y,w,h,INK,MINT if self.key=='globe' else GOLD)

class Arcade(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.setWindowTitle('nu_ Games')
        self.resize(922,660);self.setMinimumSize(700,460)
        root=QVBoxLayout(self);root.setContentsMargins(26,22,26,22);root.setSpacing(12)
        top=QHBoxLayout()
        heading=QLabel('Games')
        heading.setStyleSheet('font-size:30px;font-weight:bold')
        top.addWidget(heading);top.addStretch()
        if (GAMES/'Haru/Collection.nu').is_file():
            shelf=QPushButton('More games…')
            shelf.setAccessibleName('Haru Studio game library')
            shelf.clicked.connect(self.open_library)
            top.addWidget(shelf)
        close=QPushButton('Close')
        close.clicked.connect(self.accept);top.addWidget(close);root.addLayout(top)
        subtitle=QLabel('HARU STUDIO    /    ON THIS DEVICE')
        subtitle.setStyleSheet('font-size:13px;color:#a6acb4')
        root.addWidget(subtitle)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.Shape.NoFrame)
        view=QWidget()
        grid=QGridLayout(view)
        grid.setContentsMargins(0,8,7,10);grid.setSpacing(13)
        self.cards={}
        self.setStyleSheet("""QDialog,QScrollArea,QWidget{background:#050607;color:#f5f6f7}
            QPushButton{border:1px solid #383e45;border-radius:11px;padding:9px 16px;font-size:15px}
            QPushButton:focus,QPushButton:hover{border:1px solid #f2f4f6;background:#171c20}
            QPushButton#title{padding:0px;text-align:left;background:#101316}
            QPushButton#title:hover,QPushButton#title:focus{border:2px solid #f5f7fb}
            QLabel{border:0;background:transparent}""")
        titles=[
            ('yolk','nu_   /   Swim through the reef','brand/wordmark.png','#0b2548'),
            ('globe','nu_   /   Grow an island village','branding/paradise_emblem_light_1024.png','#103c35'),
            ('one','Adventure   /   1.9.4','01','#453643'),
            ('courier','Explore   /   Full edition','☾','#283158'),
            ('steward','Simulation   /   2.13.17','PG','#18473f'),
            ('five','Fighting   /   0.1.0','05','#5c332b')]
        try:library=full_games()
        except (ValueError,OSError) as exc:
            library={}
            root.addWidget(QLabel('Check the game files. '+str(exc)[:65]))
        for key,tag,art,bg in titles:
            nu_title=key in ('globe','yolk')
            if not nu_title and key not in library:continue
            i=len(self.cards)
            b=QPushButton()
            b.setObjectName('title');b.setAccessibleName(NAMES[key]);b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setMinimumHeight(143 if nu_title else 112)
            card=QHBoxLayout(b);card.setSpacing(14);card.setContentsMargins(13,13,13,13)
            mark=QLabel()
            mark.setFixedSize(96,96 if nu_title else 79)
            mark.setAlignment(ALIGN.AlignCenter)
            mark.setStyleSheet('background:'+bg+';border-radius:8px;font-size:31px;color:#eff8ff')
            if nu_title:
                pix=QPixmap(str(GAMES/key/art)).scaled(84,84,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
                mark.setPixmap(pix)
            else:mark.setText(art)
            card.addWidget(mark)
            col=QVBoxLayout()
            for s,style in [(NAMES[key],'font-weight:bold;font-size:17px'),(tag,'font-size:12px;color:#b1bfcc'),('Play  →','font-size:14px;color:#deefff')]:
                line=QLabel(s);line.setWordWrap(True);line.setStyleSheet(style)
                line.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                col.addWidget(line)
            card.addLayout(col,1)
            b.clicked.connect(lambda _,game=key:self.play(game))
            grid.addWidget(b,i//2,i%2)
            self.cards[key]=b
        grid.setRowStretch((len(self.cards)+1)//2,1)
        scroll.setWidget(view);root.addWidget(scroll)
        note=QLabel('Yolk Volt   Space to swim · P to pause      Paradise Globe   Select a plot to build')
        note.setWordWrap(True);note.setStyleSheet('color:#adb5bd;font-size:13px')
        root.addWidget(note)

    def open_library(self):
        try:
            from haru_library import Library
            child=Library(self)
            child.exec()
            child.deleteLater()
        except (ValueError,KeyError,OSError) as exc:
            QMessageBox.warning(self,'Haru Studio','Could not open this collection. '+str(exc)[:155])

    def play(self,key):
        try:
            if key in ('yolk','globe'):
                child=Game(self,key)
                child.exec()
                child.deleteLater()
            else:launch_game(key)
        except (ValueError,KeyError,OSError) as e:
            QMessageBox.warning(self,NAMES[key],'Could not start this game. '+str(e)[:200])
