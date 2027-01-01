"""nu_ Files. One offline reader and encoder for desktop nu_ OS and Windows."""
from __future__ import annotations
from pathlib import Path
import math
import os
import sys
import threading
import time
from PySide6.QtCore import Qt, QProcess, QThread, Signal, QTimer, QSize, QRectF, QPointF, QUrl
from PySide6.QtGui import (QColor,QFont,QFontDatabase,QImage,QPainter,QPainterPath,QPen,QPixmap,
                           QIcon,QShortcut,QKeySequence,QTextCursor,QTextDocument,QLinearGradient,QBrush)
from PySide6.QtWidgets import (QApplication,QDialog,QWidget,QLabel,QFrame,QVBoxLayout,QHBoxLayout,QGridLayout,
                              QToolButton,QPushButton,QFileDialog,QMessageBox,QProgressBar,QScrollArea,
                              QSizePolicy,QPlainTextEdit,QLineEdit,QSlider)
if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parent))
import file_reader as reader
from file_reader import bytes_label,codec

A=Qt.AlignmentFlag
ALIGN=A.AlignCenter
NO=Qt.PenStyle.NoPen
family="nu_ Mono"
kinds=["","Pictures","Audio","Video","Programs","Documents"]
subtitles=["","PNG, JPEG, WebP","MP3, WAV, FLAC","MP4, MOV, WebM","nu_, EXE, APK","PDF, text, archives"]
filters=["All files (*)","Pictures (*.png *.jpg *.jpeg *.webp *.gif *.tif *.bmp *.nuimg)",
         "Audio (*.mp3 *.m4a *.ogg *.flac *.wav *.nuaud)","Video (*.mov *.mp4 *.webm *.avi *.mkv *.nuvid)",
         "Programs (*.nu *.nub *.exe *.apk *.msi *.jar *.py *.nuapp)","Documents (*.pdf *.txt *.md *.csv *.zip *.docx *.nufile)"]

def font(size,weight=QFont.Weight.Normal):
    f=QFont(family);f.setPixelSize(size);f.setWeight(weight);return f

def label(text,size=14,colour="#f8f8f8",bold=False,wrap=False):
    l=QLabel();l.setTextFormat(Qt.TextFormat.PlainText);l.setText(text)
    l.setFont(font(size,QFont.Weight.Bold if bold else QFont.Weight.Normal))
    l.setStyleSheet("color:"+colour+"; background:transparent; border:0;")
    if wrap:l.setWordWrap(True)
    return l

def layout(orientation=0,margin=0,space=0):
    l=(QVBoxLayout if orientation==0 else QHBoxLayout)();l.setContentsMargins(margin,margin,margin,margin);l.setSpacing(space)
    return l

def button(text,cb,primary=False,quiet=False):
    b=QPushButton(text);b.setAutoDefault(False);b.setDefault(False)
    b.setFont(font(14 if primary else 13,QFont.Weight.Bold if primary else QFont.Weight.Normal))
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setObjectName("primary" if primary else "quiet" if quiet else "action")
    b.setMinimumHeight(47 if primary else 36);b.clicked.connect(lambda _:cb())
    return b

def rule():
    line=QFrame();line.setFixedHeight(1);line.setStyleSheet("background:#262626;");return line

def pen(colour,width=1.6):
    p=QPen(QColor(colour),width)
    p.setCapStyle(Qt.PenCapStyle.RoundCap);p.setJoinStyle(Qt.PenJoinStyle.RoundJoin);return p

def stroke(p,*values):
    path=QPainterPath(QPointF(*values[0:2]))
    for i in range(2,len(values),2):path.lineTo(*values[i:i+2])
    p.drawPath(path)

def icon(k,colour="#eeeeee",size=28):
    surface=QPixmap(size*2,size*2);surface.fill(Qt.GlobalColor.transparent)
    p=QPainter(surface);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.scale(size/16,size/16)
    p.setPen(pen(colour,1.8))
    if k==1:
        p.drawRoundedRect(QRectF(4,5,24,22),4,4);p.drawEllipse(QPointF(11,12),2,2)
        stroke(p,5,23,12,16,16,20,22,14,28,21)
    elif k==2:
        for i,h in enumerate((3,7,11,5,9,3)):stroke(p,5+i*4.4,16-h,5+i*4.4,16+h)
    elif k==3:
        p.drawRoundedRect(QRectF(3,6,26,20),4,4);stroke(p,13,11,21,16,13,21,13,11)
    elif k==4:
        stroke(p,10,9,3,16,10,23);stroke(p,22,9,29,16,22,23);stroke(p,19,6,13,26)
    elif k==5:
        stroke(p,6,4,19,4,26,11,26,28,6,28,6,4);stroke(p,19,4,19,11,26,11)
        stroke(p,11,17,21,17);stroke(p,11,22,17,22)
    elif k==6:
        stroke(p,4,9,14,9,17,12,28,12,28,26,4,26,4,9);stroke(p,10,19,21,19,17,15)
    elif k==7:
        stroke(p,8,24,24,8,12,8);stroke(p,24,8,24,20)
    elif k==8:
        stroke(p,17,7,8,16,17,25);stroke(p,8,16,26,16)
    elif k==9:
        p.drawEllipse(QPointF(16,16),12,12);stroke(p,10,16,14,20,22,12)
    elif k==10:
        stroke(p,11,16,16,11,21,16);stroke(p,16,11,16,27)
        stroke(p,7,21,4,21,4,5,28,5,28,21,25,21)
    p.end();surface.setDevicePixelRatio(2);return surface

class Illustration(QWidget):
    def __init__(self):
        super().__init__();self.setMinimumHeight(105);self.setMaximumHeight(210)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(self.width()/2,self.height()/2)
        s=min(self.width()/370,self.height()/176);p.scale(s,s)
        p.setPen(NO)
        for x in range(-16,17):
            for y in range(-7,8):
                ink=max(0,95-4*abs(x)-7*abs(y))
                p.setBrush(QColor(246,246,246,ink));p.drawEllipse(QPointF(12*x,12*y),.8,.8)
        def panel(angle):
            p.save();p.translate(0,44);p.rotate(angle);p.translate(0,-44)
            g=QLinearGradient(-40,-63,42,50);g.setColorAt(0,QColor("#292929"));g.setColorAt(1,QColor("#0c0c0c"))
            p.setBrush(g);p.setPen(pen("#858585",1.3));p.drawRoundedRect(QRectF(-42,-61,84,119),9,9)
            p.setPen(pen("#c9c9c9",2.3));p.setBrush(Qt.BrushStyle.NoBrush)
            if angle<0:
                p.drawEllipse(QPointF(-24,-34),5,5);stroke(p,-40,4,-21,-14,-2,5,19,-15)
            else:
                for i,h in enumerate([8,14,5,16,10,6]):stroke(p,3+i*5,-8-h,3+i*5,-8+h)
            p.restore()
        p.save();p.translate(-19,0);panel(-21);p.restore()
        p.save();p.translate(19,0);panel(21);p.restore()
        for i in range(8,0,-1):
            p.setPen(NO);p.setBrush(QColor(0,0,0,10));p.drawRoundedRect(QRectF(-47-i,-64-i,94+i*2,121+i*2),10+i,10+i)
        g=QLinearGradient(0,-70,0,50);g.setColorAt(0,QColor("#ffffff"));g.setColorAt(1,QColor("#e4e4e4"))
        p.setPen(pen("#ffffff"));p.setBrush(g);p.drawRoundedRect(QRectF(-47,-69,94,121),10,10)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(pen("#101010",3.3));stroke(p,-23,-18,23,-18,11,-30);stroke(p,23,1,-23,1,-11,13)
        p.setPen(pen("#777777",1.4));stroke(p,-33,-54,-9,-54)
        p.setPen(pen("#111111",2));stroke(p,17,37,33,37)
        p.end()

class FormatRow(QPushButton):
    def __init__(self,index,cb):
        super().__init__();self.index=index;self.setAutoDefault(False)
        self.setMinimumHeight(57);self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMaximumHeight(92);self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
        self.setAccessibleName(kinds[index]+" ."+codec.SUFFIX[index])
        self.clicked.connect(lambda _:cb())
        self.mark=icon(index,size=27)
    def paintEvent(self,ev):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w,h=self.width(),self.height()
        if self.underMouse() or self.hasFocus():
            p.setBrush(QColor("#1a1a1a"));p.setPen(pen("#dddddd") if self.hasFocus() else NO)
            p.drawRoundedRect(QRectF(2,2,w-4,h-4),9,9)
        p.drawPixmap(11,h//2-13,self.mark)
        p.setPen(QColor("#f4f4f4"));p.setFont(font(14));p.drawText(53,h//2-2,kinds[self.index])
        p.setPen(QColor("#999999"));p.setFont(font(11));p.drawText(53,h//2+16,subtitles[self.index])
        p.setPen(QColor("#d5d5d5"));p.setFont(font(13))
        p.drawText(QRectF(w-102,0,91,h),A.AlignRight|A.AlignVCenter,"."+codec.SUFFIX[self.index])
        p.end()

class Task(QThread):
    change=Signal(str)
    complete=Signal(object,object)
    def __init__(self,owner,fn):
        super().__init__(owner);self.fn=fn;self.abort=threading.Event();self.when=0
    def progress(self,n,total):
        if self.abort.is_set():return False
        if time.monotonic()-self.when>.15:
            self.when=time.monotonic()
            self.change.emit(f"{bytes_label(n)} of {bytes_label(total)}" if total else "Converting media")
        return True
    def run(self):
        try:
            value=self.fn(self.progress)
        except Exception as e:self.complete.emit(None,e)
        else:self.complete.emit(value,None)

class DropArea(QFrame):
    def __init__(self):
        super().__init__();self.setObjectName("drop")
        self.setProperty("active",False)
    def active(self,b):
        self.setProperty("active",b);self.style().unpolish(self);self.style().polish(self);self.update()

SKIN="""
QDialog#nuFiles { background:#050505; color:#f8f8f8 }
QFrame#drop { border:1px solid #303030; border-radius:18px; background:#0d0d0d }
QFrame#drop[active=true] { border:2px solid #fefefe; background:#191919 }
QPushButton { color:#eee; border-radius:9px; border:1px solid #373737; background:#141414; padding:4px 14px }
QPushButton:hover { background:#232323; border-color:#555 }
QPushButton#primary { color:#101010; background:#f6f6f5; border-color:#f6f6f5; padding:6px 21px }
QPushButton#primary:hover { background:#ddd }
QPushButton#primary:pressed { background:#c9c9c9 }
QPushButton#quiet { border:1px solid transparent; background:transparent; color:#c8c8c8 }
QPushButton#quiet:hover { background:#1b1b1b }
QPushButton:focus { border-color:white }
QPushButton:disabled { color:#6f6f6f; border-color:#333; background:#111 }
QScrollArea, QPlainTextEdit { background:#0d0d0d; color:#eee; border:none; selection-background-color:#eeeeee; selection-color:#111 }
QScrollArea > QWidget > QWidget { background:transparent }
QLineEdit { background:#171717; color:white; border:1px solid #404040; border-radius:7px; padding:6px }
QScrollBar:vertical { width:8px; background:transparent }
QScrollBar:horizontal { height:8px; background:transparent }
QScrollBar::handle { border-radius:4px; background:#555 }
QScrollBar::add-line, QScrollBar::sub-line { height:0; width:0 }
QProgressBar { background:#333; border:0; max-height:3px }
QProgressBar::chunk { background:white }
QSlider { min-height:24px }
QSlider::groove:horizontal { height:3px; background:#414141 }
QSlider::handle:horizontal { width:14px; margin:-5px 0; border-radius:7px; background:#eee }
"""

class ImageArea(QScrollArea):
    def __init__(self,img):
        super().__init__();self.img=img;self.zoom=0
        self.setAlignment(ALIGN)
        self.canvas=QLabel();self.canvas.setAlignment(ALIGN)
        self.setWidget(self.canvas);self.canvas.setCursor(Qt.CursorShape.PointingHandCursor)
        self.canvas.mousePressEvent=lambda e:self.change()
        self.setMinimumSize(125,110)
    def change(self):
        self.zoom=(self.zoom+1)%3;self.update_image()
    def resizeEvent(self,ev):
        super().resizeEvent(ev);self.update_image()
    def update_image(self):
        if not self.img:return
        size=self.viewport().size()
        if size.width()<=1 or size.height()<=1:return
        if self.zoom==0:size=self.img.size().scaled(size,Qt.AspectRatioMode.KeepAspectRatio)
        elif self.zoom==1:size=self.img.size()
        else:size=self.img.size()*1.5
        p=QPixmap.fromImage(self.img).scaled(size,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
        self.canvas.resize(p.size());self.canvas.setPixmap(p)

class Player(QWidget):
    def __init__(self,path,kind,poster=None):
        super().__init__()
        from PySide6.QtMultimedia import QAudioOutput,QMediaPlayer
        from PySide6.QtMultimediaWidgets import QVideoWidget
        self.poster=None
        self.player=QMediaPlayer(self);self.audio=QAudioOutput(self)
        self.player.setAudioOutput(self.audio);self.audio.setVolume(.6)
        self.path=path;self.started=False
        l=layout(space=14);self.setLayout(l)
        if kind==3:
            self.video=QVideoWidget();self.player.setVideoOutput(self.video)
            self.video.setMinimumSize(100,80)
            l.addWidget(self.video,1)
            self.video.hide()
            if poster is not None:
                self.poster=ImageArea(poster)
            else:
                self.poster=QLabel();self.poster.setPixmap(icon(3,size=88));self.poster.setAlignment(ALIGN)
            l.addWidget(self.poster,1)
        else:
            mark=QLabel();mark.setPixmap(icon(2,size=88));mark.setAlignment(ALIGN);l.addWidget(mark,1)
        self.message=label("Local preview",12,"#aaa");l.addWidget(self.message)
        row=layout(1,space=12)
        self.toggle=button("Play",self.play);row.addWidget(self.toggle)
        self.seek=QSlider(Qt.Orientation.Horizontal);self.seek.setAccessibleName("Position")
        self.seek.setRange(0,0);row.addWidget(self.seek,1)
        self.timer=label("0:00",12);row.addWidget(self.timer);l.addLayout(row)
        self.seek.sliderMoved.connect(self.player.setPosition)
        self.player.positionChanged.connect(self.sync)
        self.player.durationChanged.connect(lambda t:self.seek.setRange(0,min(t,2**31-1)))
        self.player.playbackStateChanged.connect(lambda state:self.toggle.setText("Pause" if self.player.isPlaying() else "Play"))
        self.player.errorOccurred.connect(lambda *args:self.message.setText("Preview unavailable. The original can still be saved."))
    def sync(self,t):
        if not self.seek.isSliderDown():self.seek.setValue(min(t,2**31-1))
        self.timer.setText(f"{t//60000}:{t//1000%60:02}")
    def play(self):
        if not self.started:
            self.started=True
            if self.poster is not None:self.poster.hide();self.video.show()
            self.player.setSource(QUrl.fromLocalFile(str(self.path)))
        if self.player.isPlaying():self.player.pause()
        else:self.player.play()
    def stop(self):
        self.player.stop();self.player.setSource(QUrl());self.player.setVideoOutput(None)

class ProgramDialog(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.setWindowTitle("Read with nu_")
        self.setObjectName("nuFiles");self.setStyleSheet(SKIN)
        self.doc=parent.doc
        self.default=reader.BASE/'sdk/examples/Read.nu'
        self.selected=None
        self.proc=QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self.proc.finished.connect(self.finished_read)
        self.proc.errorOccurred.connect(self.process_error)
        self.timer=QTimer(self);self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.expire)
        self.reason=""
        self.resize(642,490);self.setMinimumSize(550,408)
        page=layout(0,24,12);self.setLayout(page)
        self.name=label("Read with nu_",22,bold=True);page.addWidget(self.name)
        self.input=label(self.doc.info.original+"   /   "+bytes_label(self.doc.info.size),13,"#bbb")
        self.input.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred);page.addWidget(self.input)
        page.addWidget(rule())
        row=layout(1,space=8)
        self.file=label("Read.nu",14,bold=True)
        self.file.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
        row.addWidget(self.file,1)
        self.choose=button("Choose program",self.pick);row.addWidget(self.choose)
        self.reset=button("Use Read.nu",lambda:self.select(self.default),quiet=True);row.addWidget(self.reset)
        page.addLayout(row)
        self.note=label("",12,"#bbb",wrap=True)
        page.addWidget(self.note)
        modes=layout(1,space=8);self.options=[]
        for caption,mode in [("File details","info"),("Text lines","lines"),("Raw bytes","bytes")]:
            b=button(caption,lambda action=mode:self.read(action))
            modes.addWidget(b,1);self.options.append(b)
        page.addLayout(modes)
        self.results=QPlainTextEdit();self.results.setReadOnly(True);self.results.setFont(font(14))
        self.results.setStyleSheet("padding:12px; border-radius:9px")
        self.results.setMaximumBlockCount(65537)
        page.addWidget(self.results,1)
        last=layout(1,space=8)
        self.state=label("Ready",12,"#aaa");last.addWidget(self.state,1)
        self.back=button("Done",self.reject,quiet=True);last.addWidget(self.back)
        page.addLayout(last)
        self.select(self.default)

    def toggle(self,running):
        for b in [self.choose,self.reset,*self.options]:b.setEnabled(not running)
        self.back.setText("Cancel" if running else "Done")
    def select(self,path):
        self.selected=path
        self.file.setText(path.name)
        self.file.setToolTip(path.name)
        self.note.setText("Read.nu reports file identity, record count and total payload bytes." if path==self.default else
                          "Only run a program you trust. It receives the selected file as data.")
        self.state.setText("Select an input mode")
        self.results.setPlainText("")
    def pick(self):
        path,_=QFileDialog.getOpenFileName(self,"Select a reader",str(self.doc.path.parent),"nu_ programs (*.nu *.nub *.nuapp)")
        if path:self.select(Path(path))
    def read(self,mode):
        if self.proc.state()!=QProcess.ProcessState.NotRunning:return
        try:
            import apphost
            import hashlib
            p=codec.check_file(self.selected)
            if p.stat().st_size>2097152:raise ValueError("Select a program up to 1 MiB.")
            program=apphost.program(p,{})
            digest=hashlib.sha256(program).hexdigest()
        except (ValueError,OSError,ArithmeticError,KeyError,IndexError,TypeError,RuntimeError) as error:
            self.results.setPlainText(str(error)[:250]);self.state.setText("Choose a valid nu_ program");return
        if p!=self.default:
            q=QMessageBox(self)
            q.setIcon(QMessageBox.Icon.Question);q.setWindowTitle("Run nu_ program?")
            q.setTextFormat(Qt.TextFormat.PlainText)
            q.setText(f"Run {p.name} on {self.doc.info.original}?\n\nThe program will receive {mode} input. Only run code you trust.\n\nProgram SHA-256   {digest[:16]}…")
            q.setStandardButtons(QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
            q.setDefaultButton(QMessageBox.StandardButton.No)
            if q.exec()!=QMessageBox.StandardButton.Yes:return
        self.reason="";self.toggle(True);self.results.setPlainText("");self.state.setText("Verifying input and reading…")
        self.timer.start(90000)
        self.proc.start(sys.executable,["-IB","-X","utf8",str(Path(__file__).with_name("file_input.py")),
                                        str(p),str(self.doc.path),mode,self.doc.info.sha256,digest])
    def process_error(self,error):
        if error==QProcess.ProcessError.FailedToStart:
            self.timer.stop();self.toggle(False);self.state.setText("Cannot start the reader")
    def expire(self):
        self.reason="Time limit reached";self.proc.kill()
    def finished_read(self,code,how):
        self.timer.stop();self.toggle(False)
        out=bytes(self.proc.readAllStandardOutput()).decode("utf8","replace")
        err=bytes(self.proc.readAllStandardError()).decode("utf8","replace")
        ok=not code and how==QProcess.ExitStatus.NormalExit
        self.state.setText(self.reason or ("Completed locally" if ok else "Program stopped"))
        self.results.setPlainText("" if self.reason else out if ok else err[:300] or "Could not read this input.")
    def reject(self):
        if self.proc.state()!=QProcess.ProcessState.NotRunning:
            self.reason="Cancelled";self.proc.kill();return
        super().reject()

class FilePanel(QDialog):
    def __init__(self,parent=None,initial=None):
        super().__init__(parent)
        self.setWindowTitle("nu_ Files  ·  File & media encoder");self.setObjectName("nuFiles")
        self.setWindowIcon(QIcon(icon(6,size=52)))
        self.setMinimumSize(792,546);self.resize(1030,676)
        self.setStyleSheet(SKIN)
        self.setAcceptDrops(True)
        self.doc=None;self.task=None;self.video=None;self.view=None;self.drop=None
        self.editor=None;self.closing=False;self.page_widget=None
        self.panel=layout(margin=0);self.setLayout(self.panel)
        top=layout(1,space=12);top.setContentsMargins(31,18,31,18)
        self.header=label("nu_ Files",23,bold=True);top.addWidget(self.header)
        top.addStretch(1)
        self.help_btn=button("Guide",self.guide,quiet=True);top.addWidget(self.help_btn)
        self.new_btn=button("Open file",self.choose);self.new_btn.setIcon(QIcon(icon(6,size=19)));self.new_btn.setIconSize(QSize(19,19));top.addWidget(self.new_btn)
        self.panel.addLayout(top);self.panel.addWidget(rule())
        self.holder=layout();self.panel.addLayout(self.holder,1)
        self.panel.addWidget(rule())
        bottom=layout(1,space=9);bottom.setContentsMargins(31,12,31,12)
        self.badge=QLabel();self.badge.setPixmap(icon(9,"#b7b7b7",17));bottom.addWidget(self.badge)
        self.status=label("",12,"#bcbcbc");self.status.setMinimumWidth(60)
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred);bottom.addWidget(self.status,1)
        self.progress=QProgressBar();self.progress.setFixedWidth(126);self.progress.setRange(0,0)
        self.progress.hide();bottom.addWidget(self.progress)
        self.cancel=button("Cancel",self.abort,quiet=True);self.cancel.hide();bottom.addWidget(self.cancel)
        self.foot=label("Ctrl + O   Open a file",11,"#888888");bottom.addWidget(self.foot);self.panel.addLayout(bottom)
        self.show_home()
        for seq,fn in [("Ctrl+O",self.choose),("Ctrl+S",self.save_default),("Ctrl+F",self.find_text),
                       ("Alt+Left",self.show_home),("Ctrl+W",self.reject)]:
            shortcut=QShortcut(QKeySequence(seq),self);shortcut.activated.connect(fn)
        if initial:QTimer.singleShot(0,lambda:self.open_file(initial))
    def guide(self):
        QMessageBox.information(self,"nu_ Files",
            "Drop a local file here or press Ctrl + O. Open pictures, media, PDF pages, code and text. Office files have a text preview. Browse ZIP names without extracting them. Click a picture to zoom.\n\n"
            "Save a nu_ copy to preserve the original bytes. Open the copy and choose Export original to get them back. Conversions can change quality or remove metadata.\n\n"
            "Programs require confirmation before export. Only run software from a source you trust. Checksums detect damaged files and do not authenticate a publisher.\n\n"
            "The original can be up to 8 GiB. Keep space for a private working copy.")
    def message(self,s):
        self.status.setText(s);self.status.setToolTip(s)
    def abort(self):
        if self.task:self.task.abort.set()
    def run(self,fn,done,status):
        if self.task:return
        self.message(status);self.progress.show();self.cancel.show();self.foot.hide()
        self.page_widget.setEnabled(False);self.new_btn.setEnabled(False)
        t=Task(self,fn);self.task=t
        t.change.connect(lambda text:self.message(status+"   /   "+text))
        t.complete.connect(lambda val,err:self.complete(t,val,err,done))
        t.start()
    def complete(self,t,value,error,done):
        t.wait();self.task=None;t.deleteLater()
        self.page_widget.setEnabled(True);self.new_btn.setEnabled(True)
        self.progress.hide();self.cancel.hide();self.foot.show()
        if self.closing:
            if isinstance(value,tuple) and isinstance(value[0],reader.Document):value[0].close()
            self.close()
            return
        if error is not None:
            self.message("Cancelled" if isinstance(error,InterruptedError) else "Could not finish")
            if not isinstance(error,InterruptedError):
                QMessageBox.warning(self,"nu_ Files",str(error)[:350] or "The file could not be opened.")
            return
        done(value)
    def clear(self,close=True):
        self.drop=None;self.editor=None
        if self.video:
            self.video.stop();self.video=None
        if self.page_widget:
            self.holder.removeWidget(self.page_widget);self.page_widget.hide();self.page_widget.deleteLater()
        if close and self.doc:
            self.doc.close();self.doc=None
        self.page_widget=QWidget();self.holder.addWidget(self.page_widget)
        row=layout(1,space=30);row.setContentsMargins(31,27,31,28);self.page_widget.setLayout(row)
        return row
    def show_home(self):
        if self.task:return
        row=self.clear()
        self.setWindowTitle("nu_ Files  ·  File & media encoder")
        self.new_btn.hide()
        self.message("Ready   /   Works offline")
        self.foot.setText("Ctrl + O   Open a file")
        self.drop=DropArea();row.addWidget(self.drop,1)
        center=layout(margin=16,space=0);self.drop.setLayout(center)
        center.addStretch(1);center.addWidget(Illustration(),5);center.addSpacing(20)
        t=label("File & media encoder",24,bold=True);t.setAlignment(ALIGN);center.addWidget(t)
        center.addSpacing(10)
        desc=label("Drop a file here to open it or save a nu_ copy.",13,"#afafaf",wrap=True)
        desc.setAlignment(ALIGN);center.addWidget(desc)
        center.addSpacing(25)
        b=button("  Choose a file",self.choose,True);b.setIcon(QIcon(icon(6,"#111111",21)));b.setIconSize(QSize(21,21));b.setMinimumWidth(205)
        center.addWidget(b,0,ALIGN);center.addStretch(2)
        side=QWidget();side.setMinimumWidth(278);side.setMaximumWidth(360);row.addWidget(side)
        side.setSizePolicy(QSizePolicy.Policy.Preferred,QSizePolicy.Policy.Expanding)
        rail=layout();rail.setContentsMargins(0,6,0,4);side.setLayout(rail)
        rail.addWidget(label("File formats",18,bold=True));rail.addSpacing(10)
        t=label("Choose a type to filter the file picker.",12,"#a8a8a8",wrap=True);rail.addWidget(t)
        rail.addSpacing(14)
        for k in range(1,6):
            rail.addWidget(rule());rail.addWidget(FormatRow(k,lambda k=k:self.choose(k)),1)
        rail.addWidget(rule());rail.addSpacing(15)
        hint=label("Your original stays in place.",12,"#a8a8a8");rail.addWidget(hint)
    def choose(self,index=0):
        if self.task:return
        path,_=QFileDialog.getOpenFileName(self,"Open a file","",";;".join([filters[index]]+filters[:index]+filters[index+1:]))
        if path:self.open_file(path)
    def dragEnterEvent(self,ev):
        urls=ev.mimeData().urls()
        if not self.task and len(urls)==1 and urls[0].isLocalFile() and not urls[0].host():
            ev.acceptProposedAction()
            if self.drop:self.drop.active(True)
    def dragLeaveEvent(self,ev):
        if self.drop:self.drop.active(False)
    def dropEvent(self,ev):
        self.dragLeaveEvent(ev);urls=ev.mimeData().urls()
        if len(urls)==1 and urls[0].isLocalFile() and not urls[0].host():
            ev.acceptProposedAction();self.open_file(urls[0].toLocalFile())
    def open_file(self,path):
        if self.task:return
        if str(path).startswith(("\\\\","//")):
            QMessageBox.information(self,"nu_ Files","Open a local copy of this file.");return
        def read(progress):
            doc=reader.Document(path,progress)
            try:return doc,doc.read()
            except Exception:
                doc.close()
                raise
        def loaded(values):
            self.clear()
            self.doc,self.view=values
            self.details()
        self.run(read,loaded,"Reading locally")
    def paginate(self,page):
        if self.task or page<0 or page>=self.view.pages:return
        def after(v):
            self.view=v;self.details()
        self.run(lambda p:self.doc.read(page),after,"Opening page "+str(page+1))
    def find_text(self):
        if self.editor:
            self.query.setFocus();self.query.selectAll()
    def search(self):
        if not self.editor or not self.query.text():return
        if not self.editor.find(self.query.text()):
            self.editor.moveCursor(QTextCursor.MoveOperation.Start)
            if not self.editor.find(self.query.text()):self.message("No match in this preview")
    def details(self):
        row=self.clear(False)
        d=self.doc;i=d.info;v=self.view
        self.new_btn.show()
        self.setWindowTitle("nu_ Files  ·  "+d.path.name)
        self.message("Checksums matched" if d.encoded else "Local file   /   Original unchanged")
        self.foot.setText("Ctrl + S   Save a copy")
        left=layout(space=12);row.addLayout(left,1)
        title=layout(1,space=8)
        close=button("",self.show_home,quiet=True);close.setIcon(QIcon(icon(8,size=22)))
        close.setAccessibleName("Back to files");close.setIconSize(QSize(22,22));close.setToolTip("Back  ·  Alt + Left")
        title.addWidget(close)
        name=label(d.path.name,18,bold=True);name.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
        name.setToolTip(d.path.name);title.addWidget(name,1)
        title.addWidget(label(v.title,12,"#aaa"));left.addLayout(title)
        pane=DropArea();inside=layout(margin=12,space=9);pane.setLayout(inside);left.addWidget(pane,1)
        if v.image is not None and v.kind!="media":
            visual=ImageArea(v.image);inside.addWidget(visual,1)
            hint=layout(1,space=10);hint.addWidget(button("Zoom",visual.change))
            hint.addStretch(1)
            if v.pages>1:self.pages(hint)
            else:hint.addWidget(label("Click the picture to change scale",11,"#aaa"))
            left.addLayout(hint)
        elif v.kind=="media":
            try:
                self.video=Player(d.source,i.kind,v.image);inside.addWidget(self.video)
            except ImportError:
                inside.addWidget(label("Media preview is unavailable.",14,"#ccc"))
        else:
            self.editor=QPlainTextEdit();self.editor.setReadOnly(True);self.editor.setFont(font(13))
            self.editor.setPlainText(v.body);self.editor.setTabStopDistance(32)
            if v.kind=="hex":self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
            self.editor.setAccessibleName("File contents")
            inside.addWidget(self.editor,1)
            r=layout(1,space=8)
            self.query=QLineEdit();self.query.setPlaceholderText("Find in preview");self.query.setFont(font(12))
            self.query.setAccessibleName("Find in preview")
            self.query.returnPressed.connect(self.search)
            r.addWidget(self.query,1);r.addWidget(button("Find",self.search))
            if v.pages>1:self.pages(r)
            left.addLayout(r)
        side=QWidget();side.setFixedWidth(280)
        side.setSizePolicy(QSizePolicy.Policy.Fixed,QSizePolicy.Policy.Expanding)
        r=layout();side.setLayout(r)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(side)
        scroll.setFixedWidth(296);scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea {background:transparent; border:none}");row.addWidget(scroll)
        r.addSpacing(4);r.addWidget(label("File details",18,bold=True));r.addSpacing(21)
        for key,val in [("Format","."+i.suffix if d.encoded else i.ext.upper()),("Original",i.ext.upper()) if d.encoded else ("nu_ type","."+i.suffix),
                        ("Size",bytes_label(i.size))]:
            pair=layout(1);pair.addWidget(label(key,13,"#aaa"));pair.addStretch(1);pair.addWidget(label(val,14));r.addLayout(pair);r.addSpacing(11)
        r.addSpacing(6);r.addWidget(rule());r.addSpacing(19)
        default=("Export original  ."+i.ext) if d.encoded else ("Save as  ."+i.suffix)
        r.addWidget(button(default,self.save_default,True));r.addSpacing(12)
        notice="The original bytes are preserved."
        if i.kind==4:notice="Only export programs you trust. Nothing runs automatically."
        elif not d.encoded and codec.extension(d.path.name) not in codec.EXT:notice="Unknown type. The original bytes will export as .bin."
        r.addWidget(label(notice,12,"#aaa",wrap=True))
        items=d.targets()
        if items:
            r.addSpacing(23);r.addWidget(label("Convert to",14,bold=True));r.addSpacing(10)
            grid=QGridLayout();grid.setSpacing(8)
            for x,ext in enumerate(items):
                caption=("Test APK" if ext=="apk" else "Build ."+ext) if items[ext]==5 else ext.upper()
                b=button(caption,lambda e=ext:self.save(e))
                grid.addWidget(b,x//3,x%3)
            r.addLayout(grid);r.addSpacing(10)
            if i.kind==1:note="Single frame. Metadata may change."
            elif i.kind==3:note="Audio exports use the first sound track."
            elif "apk" in items:note="Build a program locally. A test APK requires the Android SDK and JDK."
            elif i.kind==4:note="Compiles locally without running the result."
            else:note="Lossy exports may change quality."
            r.addWidget(label(note,12,"#aaa",wrap=True))
        r.addSpacing(16);r.addWidget(button("Read with nu_",self.read_program))
        r.addStretch(1);r.addSpacing(20);r.addWidget(rule());r.addSpacing(12)
        h=layout(1);h.addWidget(label("SHA-256",12,"#aaa"));h.addStretch(1)
        def copy():
            QApplication.clipboard().setText(i.sha256);self.message("Checksum copied")
        h.addWidget(button("Copy",copy,quiet=True));r.addLayout(h)
        checksum=label(i.sha256[:32]+"\n"+i.sha256[32:],12,"#bbb")
        checksum.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse);r.addWidget(checksum)
        r.addSpacing(9)
    def read_program(self):
        if self.task or self.doc is None:return
        if self.video:self.video.stop()
        dialog=ProgramDialog(self)
        dialog.exec();dialog.deleteLater()
    def pages(self,row):
        v=self.view
        prev=button("‹",lambda:self.paginate(v.page-1));prev.setEnabled(v.page>0)
        nxt=button("›",lambda:self.paginate(v.page+1));nxt.setEnabled(v.page+1<v.pages)
        prev.setAccessibleName("Previous page");nxt.setAccessibleName("Next page")
        row.addWidget(prev);row.addWidget(label(f"{v.page+1} / {v.pages}",12));row.addWidget(nxt)
    def save_default(self):
        if self.doc and not self.task:self.save(self.doc.info.ext if self.doc.encoded else self.doc.info.suffix)
    def save(self,ext):
        if self.task or self.doc is None:return
        i=self.doc.info;confirmed=False
        if i.kind==codec.PROGRAM and ext!=i.suffix:
            message="Save this program as ."+ext+"? Only export programs you trust. nu_ Files will not open or install it."
            if ext=="apk" and i.ext!="apk":
                message="Build a test APK from trusted nu_ code? The temporary signing key is discarded. For future updates, use the app command with your own key. No installation will take place."
            elif ext=="exe" and i.ext!="exe":
                message="Build an unsigned Windows x64 app? Only build code you trust. The app will not run automatically."
            answer=QMessageBox.question(self,"Export program?",
                message,
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
            if answer!=QMessageBox.StandardButton.Yes:return
            confirmed=True
        name=self.doc.path.with_name(i.title+"."+ext)
        path,_=QFileDialog.getSaveFileName(self,"Save a new file",str(name),ext.upper()+" (*."+ext+")",
                                           options=QFileDialog.Option.DontConfirmOverwrite)
        if not path:return
        if not Path(path).suffix:path+="."+ext
        if str(path).startswith(("\\\\","//")):
            QMessageBox.information(self,"nu_ Files","Choose a local destination.");return
        if os.path.lexists(path):
            QMessageBox.information(self,"nu_ Files","Choose a new name. The existing document will stay in place.");return
        self.run(lambda p:self.doc.export(ext,path,p,confirm=confirmed),lambda result:self.message("Saved  "+str(path)),"Saving "+ext.upper())
    def reject(self):
        if self.task:self.abort();return
        if self.doc:self.show_home();return
        super().reject()
    def closeEvent(self,ev):
        if self.task:
            self.closing=True;self.abort();ev.ignore();return
        if self.video:self.video.stop();self.video=None
        if self.doc:self.doc.close();self.doc=None
        self.done(0);ev.accept()

def start(args):
    app=QApplication.instance() or QApplication(["nu_ Files"])
    app.setApplicationName("nu_ Files")
    for folder in (reader.BASE/"sdk/fonts",reader.BASE/"typography/fonts",Path("/usr/share/fonts/truetype/nu-os")):
        file=folder/"NuMono-Regular.ttf"
        if file.is_file():
            QFontDatabase.addApplicationFont(str(file));break
    app.setFont(font(13))
    dlg=FilePanel(initial=args[0] if len(args)==1 else None)
    dlg.show()
    return app.exec()

if __name__=="__main__":
    raise SystemExit(start(sys.argv[1:]))
