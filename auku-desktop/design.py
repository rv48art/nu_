# SPDX-License-Identifier: GPL-3.0-or-later
"""Native controls and the procedural auku_ mark."""
from PySide6.QtCore import Qt, QPointF, QRectF, QSize, QByteArray, QTimer, Signal
from PySide6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
    QTextEdit, QFrame, QPlainTextEdit, QApplication)
from PySide6.QtGui import QPainter,QPainterPath,QIcon,QPixmap,QPen,QColor,QImage,QFont,QFontDatabase
from PySide6.QtSvg import QSvgRenderer
from pathlib import Path
import math, struct
GLYPHS={
 'compute':'M5 5h14v14H5z M9 9h6v6H9z M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3',
 'mic':'M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0zM5 10v2a7 7 0 0 0 14 0v-2m-7 9v3m-3 0h6',
 'sound':'M3 9h4l5-4v14l-5-4H3z M16 9a5 5 0 0 1 0 6M19 6a9 9 0 0 1 0 12',
 'new':'M12 5v14 M5 12h14',
 'close':'M6 6l12 12M6 18L18 6',
 'send':'M12 20V4m-7 7 7-7 7 7',
 'stop':'M6 6h12v12H6z',
 'side':'M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2M9 4v16',
 'code':'m7 7-5 5 5 5m10-10 5 5-5 5m-4-13-3 16',
 'text':'M4 5h16M4 10h13M4 15h15M4 20h8',
 'star':'M12 3l2.8 6.2L21 12l-6.2 2.8L12 21l-2.8-6.2L3 12l6.2-2.8z',
 'down':'M6 9l6 6 6-6',
 'copy':'M9 9h11v12H9z M5 16H3V3h11v2',
 'list':'M5 3h14v18l-7-5-7 5z',
 'save':'M6 4h12v16l-6-4-6 4z',
 'trash':'M3 6h18M9 6V3h6v3m-10 0 1 15h12l1-15m-9 4v7m4-7v7',
 'edit':'m4 16 13-13 4 4L8 20l-5 1z M14 6l4 4',
 'more':'M5 12h.2M12 12h.2M19 12h.2',
 'memory':'M12 3 2 8l10 5 10-5z M3 12l9 4.5 9-4.5 M3 16l9 4.5 9-4.5',
 'find':'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6',
 'history':'M4 5v5h5M4 10a8.5 8.5 0 1 1 1 7M12 7v5l3 2',
 'attach':'M8 13l7-7a3 3 0 0 1 4 4l-9 9a5 5 0 0 1-7-7l9-9M6 15l9-9',
 'check':'M4 12l5 5 11-11',
 'chat':'M6 4H18Q21 4 21 7v8q0 3-3 3H9L4 21v-4q-1-1-1-3V7q0-3 3-3z',
 'book':'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
 'local':'M3 4H21v13H3z M8 21h8M12 17v4',
 'refresh':'M20 5v6h-6m6 0a8 8 0 1 0-1.6 6',
 'up':'M4 10h3l5-8q3 0 2 4l-1 4h6q2 0 1 3l-2 7H7V10m0 10H3V10h4',
 'bad':'M4 14h3l5 8q3 0 2-4l-1-4h6q2 0 1-3l-2-7H7v10M7 4H3v10h4',
 'globe':'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2q-9 10 0 20 9-10 0-20'
}
def icon(key,color='#dcdcdc',size=18):
    pix=QPixmap(size*2,size*2);pix.fill(Qt.transparent)
    xml=f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path d="{GLYPHS[key]}" stroke="{color}" stroke-width="{3 if key=="more" else 1.7}" stroke-linecap="round" stroke-linejoin="round" fill="{"#101010" if key=="stop" else "none"}"/></svg>'
    p=QPainter(pix);QSvgRenderer(QByteArray(xml.encode())).render(p);p.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)

def orbit(p,size,phase=0,compact=False):
    p.save();p.setRenderHint(QPainter.Antialiasing);p.scale(size/200,size/200)
    p.translate(100,100);p.rotate(-27)
    count=20 if compact else 90
    for i in range(count):
        a=i*math.tau/count
        r=54+8*math.cos(3*a+phase)
        x,y=r*math.cos(a),r*math.sin(a)*.94
        p.save();p.translate(x,y);p.rotate(180/math.pi*(a+.75*math.sin(3*a+phase)+.43))
        c=QColor(246,246,246,240 if compact else int(143+76*math.cos(3*a+phase-.6)))
        p.setPen(QPen(c,4.2 if compact else 1.22))
        p.drawEllipse(QRectF(-31,-22-7*math.sin(3*a+phase),62,44+14*math.sin(3*a+phase)));p.restore()
    p.restore()

class Mark(QWidget):
    def __init__(self,size):
        super().__init__();self.setFixedSize(size,size);self.phase=0
    def paintEvent(self,e):
        p=QPainter(self);orbit(p,self.width(),self.phase,self.width()<70);p.end()

def save_icon(path):
    blocks=[]
    for size in (16,24,32,48,64,128,256):
        pic=QImage(size,size,QImage.Format_ARGB32);pic.fill(Qt.transparent)
        p=QPainter(pic);p.setRenderHint(QPainter.Antialiasing);p.setBrush(QColor('#0d0d0e'))
        p.setPen(QPen(QColor('#4a4a4a'),max(.5,size/128)));p.drawRoundedRect(QRectF(.5,.5,size-1,size-1),size*.22,size*.22)
        p.translate(size*.07,size*.07);orbit(p,size*.86,0,True);p.end()
        from PySide6.QtCore import QBuffer,QIODevice
        buf=QBuffer();buf.open(QIODevice.WriteOnly);pic.save(buf,'PNG');blocks.append((size,bytes(buf.data())))
    header=struct.pack('<HHH',0,1,len(blocks));body=b''
    for size,b in blocks:
        header+=struct.pack('<BBBBHHII',size%256,size%256,0,0,1,32,len(b),6+16*len(blocks)+len(body));body+=b
    path.write_bytes(header+body)

def box(vertical=True,parent=None,margins=(0,0,0,0),gap=0):
    layout=(QVBoxLayout if vertical else QHBoxLayout)(parent)
    layout.setContentsMargins(*margins);layout.setSpacing(gap)
    return layout
def text(s,kind='',wrap=False):
    label=QLabel();label.setTextFormat(Qt.PlainText);label.setText(s);label.setObjectName(kind)
    label.setWordWrap(wrap);return label
def button(title,fn,kind='flat',key='',tip=''):
    btn=QPushButton(title);btn.setObjectName(kind);btn.setAutoDefault(False);btn.setCursor(Qt.PointingHandCursor)
    btn.setAccessibleName(tip or title)
    if tip:btn.setToolTip(tip)
    if key:btn.setIcon(icon(key,'#101010' if kind in ('light','submit') else '#dcdcdc'))
    if fn:btn.clicked.connect(lambda checked=False:fn())
    return btn
def line():
    f=QFrame();f.setFixedHeight(1);f.setStyleSheet('background:#282828');return f
class Composer(QPlainTextEdit):
    send=Signal()
    def __init__(self):
        super().__init__();self.setPlaceholderText('Message auku_');self.setAccessibleName('Message auku_')
        self.setTabChangesFocus(True);self.setFrameStyle(0);self.setFixedHeight(50)
        self.textChanged.connect(self.fit)
    def fit(self):
        height=int(self.document().size().height()*self.fontMetrics().lineSpacing()+18)
        self.setFixedHeight(max(50,min(148,height)))
    def keyPressEvent(self,e):
        if e.key() in (Qt.Key_Return,Qt.Key_Enter) and not e.modifiers()&Qt.ShiftModifier:
            if not e.isAutoRepeat():self.send.emit()
            return
        super().keyPressEvent(e)

STYLE="""
QWidget{background:transparent;color:#f2f2f2;font-family:"nu_ Mono";font-size:14px;selection-background-color:#eeeeee;selection-color:#181818}
QWidget#root,QDialog,QMessageBox,QInputDialog,QMenu,QToolTip{background:#0b0b0c}
QFrame#rail{background:#131314;border-right:1px solid #252527}
QLabel#word{font-size:23px;color:white}
QLabel#heading{font-size:30px}
QLabel#dialogTitle{font-size:22px}
QLabel#small{font-size:12px;color:#a6a6ab}
QLabel#faint{font-size:12px;color:#88888e}
QLabel#status{font-size:12px;color:#b5b5bc}
QLabel#message{font-size:15px;line-height:1.55}
QLabel#mine{font-size:15px;background:#232325;border-radius:16px;padding:12px 16px}
QFrame#compose{background:#19191b;border:1px solid #3c3c40;border-radius:21px}
QPlainTextEdit{border:none;background:transparent;font-size:16px;padding:0}
QPushButton{padding:8px 11px;background:transparent;border-radius:9px;border:1px solid transparent;text-align:center}
QPushButton:hover,QPushButton:checked{background:#27272a}
QPushButton:pressed{background:#363638}
QPushButton:focus{border-color:#77777b}
QPushButton:disabled{color:#747478}
QPushButton#flat{text-align:left}
QPushButton#chip,QPushButton#model{border:1px solid #313134;border-radius:16px;font-size:13px;color:#e3e3e6;padding:8px 13px}
QPushButton#model{border-radius:11px;padding:7px 12px}
QPushButton#chip:hover,QPushButton#model:hover{border-color:#68686b;background:#202021}
QPushButton#light,QPushButton#submit{background:#f0f0f1;color:#121212;border-radius:11px;padding:10px 12px}
QPushButton#light:hover,QPushButton#submit:hover{background:#d9d9dd}
QPushButton#submit{border-radius:18px;padding:0}
QPushButton#submit:disabled{background:#737378}
QPushButton#minor{color:#ababaf;font-size:12px;padding:4px 7px}
QPushButton#tiny{padding:5px;border-radius:8px}
QPushButton#remove{color:#ffb5b5}
QScrollArea,QListWidget{border:none}
QListWidget{outline:none;font-size:13px;background:transparent}
QListWidget::item{border-radius:8px;padding:9px 7px;color:#bfbfc4}
QListWidget::item:hover{background:#202022}
QListWidget::item:selected{background:#2b2b2e;color:white}
QLineEdit,QTextEdit{border:1px solid #3b3b40;border-radius:10px;background:#1a1a1d;padding:9px}
QLineEdit:focus,QTextEdit:focus{border-color:#818186}
QScrollBar:vertical{background:transparent;width:8px;margin:0}
QScrollBar::handle:vertical{background:#414145;border-radius:4px;min-height:30px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:none}
QMenu,QToolTip{border:1px solid #414145;padding:5px;background:#1c1c1f;color:#f2f2f4}
QMenu::item{padding:8px 16px;border-radius:6px}
QMenu::item:selected{background:#353538}
QMenu::separator{height:1px;background:#3a3a3c;margin:5px}
QCheckBox{spacing:10px}
QCheckBox::indicator{width:32px;height:17px;border-radius:9px;border:1px solid #67676b;background:#272729}
QCheckBox::indicator:checked{background:white;border-color:white}
"""
def setup(app):
    app.setStyle('Fusion')
    for f in ('NuMono-Regular.ttf','NuSymbols.ttf'):
        QFontDatabase.addApplicationFont(str(Path(__file__).parent/'sdk/fonts'/f))
    app.setFont(QFont('nu_ Mono',11));app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon(str(Path(__file__).parent/'auku_.ico')))
