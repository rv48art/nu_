# SPDX-License-Identifier: GPL-3.0-or-later
"""Qt browser of installed and optional games. All game metadata comes from nu_."""
import hashlib
from pathlib import Path
import sys
from PySide6.QtCore import Qt, QStandardPaths, QThread, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog,QFileDialog,QLabel,QLineEdit,QFrame,
    QVBoxLayout,QHBoxLayout,QGridLayout,QScrollArea,QPushButton,QProgressBar,QWidget)
import haru_packs as library

class Importer(QThread):
    changed=Signal(int)
    def __init__(self,parent,game,folder,source):
        super().__init__(parent)
        self.args=game,folder,source
        self.error=''
        self.path=None
        self.sent=-1
    def report(self,done,total):
        if self.isInterruptionRequested():raise InterruptedError('Check cancelled. Your source and saves are unchanged.')
        percent=(done*100)//total
        if percent!=self.sent:
            self.sent=percent
            self.changed.emit(percent)
    def run(self):
        try:self.path=library.stage(*self.args,progress=self.report)
        except Exception as e:self.error=str(e)[:230]

def capacity(count):
    return f'{count/(1<<30):.2f} GiB' if count>=1<<30 else f'{max(1,round(count/(1<<20)))} MiB'

class Library(QDialog):
    def __init__(self,parent,folder=None):
        super().__init__(parent)
        self.setWindowTitle('Haru Studio · nu_ Games')
        self.resize(962,692)
        self.setMinimumSize(685,458)
        self.folder=folder or Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))/'Haru Games'
        self.source=library.locate()
        self.games=library.catalogue()
        self.art={}
        self.job=None
        self.started=None
        root=QVBoxLayout(self)
        root.setContentsMargins(23,20,23,19)
        root.setSpacing(12)
        top=QHBoxLayout()
        heading=QLabel('Haru Studio')
        heading.setStyleSheet('font-size:28px;font-weight:bold')
        top.addWidget(heading)
        top.addStretch()
        self.pick=QPushButton('Choose Haru Games…')
        self.pick.clicked.connect(self.choose)
        top.addWidget(self.pick)
        self.back=QPushButton('Done')
        self.back.clicked.connect(self.reject)
        top.addWidget(self.back)
        root.addLayout(top)
        tools=QHBoxLayout()
        self.query=QLineEdit()
        self.query.setAccessibleName('Filter by game or edition')
        self.query.setPlaceholderText('Find a game or edition')
        self.query.setClearButtonEnabled(True)
        tools.addWidget(self.query,1)
        self.tally=QLabel()
        self.tally.setStyleSheet('color:#b4bdc5;font-size:13px')
        tools.addWidget(self.tally)
        root.addLayout(tools)
        self.scroll=QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        view=QWidget()
        self.grid=QGridLayout(view)
        self.grid.setSpacing(12)
        self.grid.setContentsMargins(0,0,9,5)
        self.grid.setColumnStretch(0,1)
        self.grid.setColumnStretch(1,1)
        self.scroll.setWidget(view)
        root.addWidget(self.scroll,1)
        self.meter=QProgressBar()
        self.meter.setRange(0,100)
        self.meter.setTextVisible(False)
        self.meter.setFixedHeight(5)
        self.meter.hide()
        root.addWidget(self.meter)
        self.hint=QLabel()
        self.hint.setTextFormat(Qt.TextFormat.PlainText)
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet('font-size:13px;color:#c2c8ce')
        root.addWidget(self.hint)
        self.setStyleSheet("""
            QDialog,QScrollArea,QWidget{background:#050607;color:#f6f7f8}
            QLineEdit,QPushButton{border:1px solid #3c4248;border-radius:10px;padding:9px 13px;font-size:14px}
            QLineEdit:focus,QPushButton:hover,QPushButton:focus{border:1px solid white;background:#202529}
            QPushButton#game{padding:0px;text-align:left;background:#101316}
            QPushButton#game:hover,QPushButton#game:focus{border:2px solid #fafafa}
            QLabel{border:0;background:transparent}
            QProgressBar{border:0;background:#35383a} QProgressBar::chunk{background:white}
            """)
        self.tiles={}
        for g in self.games.values():
            tile=QPushButton()
            tile.setObjectName('game')
            tile.setAccessibleName(g.title+' · '+g.edition)
            tile.setMinimumHeight(113)
            tile.setCursor(Qt.CursorShape.PointingHandCursor)
            tile.setAutoDefault(False)
            row=QHBoxLayout(tile)
            row.setContentsMargins(13,10,13,10)
            row.setSpacing(13)
            mark=QLabel()
            mark.setFixedSize(78,78)
            mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
            mark.setStyleSheet('font-size:24px;border-radius:8px;background:#1a2025')
            mark.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            if g.icon not in self.art:
                f=library.TABLE/g.icon
                if f.resolve()!=f or not f.is_file() or f.stat().st_size>8<<20 or hashlib.sha256(f.read_bytes()).hexdigest()!=f.stem:
                    raise ValueError('Check the icon for '+g.title)
                pix=QPixmap(str(f))
                self.art[g.icon]=pix if pix.isNull() else pix.scaled(74,74,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
            if self.art[g.icon].isNull():mark.setText(g.title[:2].upper())
            else:mark.setPixmap(self.art[g.icon])
            row.addWidget(mark)
            lines=QVBoxLayout()
            for s,style in [(g.title,'font-weight:bold;font-size:16px'),(g.edition,'font-size:12px;color:#b8c2c9'),('','font-size:13px;color:#f8f8f8')]:
                line=QLabel(s)
                line.setTextFormat(Qt.TextFormat.PlainText)
                line.setWordWrap(True)
                line.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                line.setStyleSheet(style)
                lines.addWidget(line)
            row.addLayout(lines,1)
            tile.clicked.connect(lambda _,game=g:self.play(game))
            self.tiles[g.key]=(tile,line)
        self.query.textChanged.connect(self.render)
        self.render('')
        self.explain()
        self.query.setFocus()

    def explain(self):
        if self.source:
            self.hint.setText('Play keeps a checked local copy. Each edition has its own saves.')
        else:
            self.hint.setText('Choose the Haru Games folder from your nu_ release. Local copies work offline.')
    def choose(self):
        if self.job:return
        folder=QFileDialog.getExistingDirectory(self,'Select Haru Games',str(self.source or Path.home()))
        if not folder:return
        p=Path(folder)
        if not (p/'packs').is_dir() or not (p/library.HOSTS[sys.platform][0]).is_file():
            self.hint.setText('Choose the Haru Games folder that contains the player and packs.')
            return
        self.source=p
        self.explain()
        self.render(self.query.text())
    def render(self,query):
        words=query.lower().split()
        host_size=library.HOSTS[sys.platform][3]
        for row in range(self.grid.rowCount()):self.grid.setRowStretch(row,0)
        visible=0
        for g in self.games.values():
            btn,txt=self.tiles[g.key]
            self.grid.removeWidget(btn)
            if not all(word in (g.title+' '+g.edition+' '+g.key).lower() for word in words):
                btn.hide()
                continue
            if library.cached(g,self.folder):text='Play  →'
            elif self.source:text='Copy & play  ·  '+capacity(g.installed or g.size+host_size)
            else:text='Choose folder  ·  '+capacity(g.installed or g.size+host_size)
            txt.setText(text)
            btn.setAccessibleDescription(text)
            self.grid.addWidget(btn,visible//2,visible%2)
            btn.show()
            visible+=1
        self.tally.setText(f'{visible} of {len(self.games)} editions' if visible else 'No matching editions')
        self.grid.setRowStretch((visible+1)//2,1)
    def play(self,g):
        if self.job:return
        if not library.cached(g,self.folder) and self.source is None:
            self.choose()
            if self.source is None:return
        self.started=g
        self.pick.setEnabled(False)
        self.back.setText('Cancel')
        self.scroll.setEnabled(False)
        self.query.setEnabled(False)
        self.hint.setText('Checking '+g.title+' and its player…')
        self.meter.setValue(0)
        self.meter.show()
        self.job=Importer(self,g,self.folder,self.source)
        self.job.changed.connect(self.meter.setValue)
        self.job.finished.connect(self.finished_copy)
        self.job.start()
    def finished_copy(self):
        job=self.job
        self.job=None
        self.pick.setEnabled(True)
        self.query.setEnabled(True)
        self.scroll.setEnabled(True)
        self.back.setText('Done')
        self.meter.hide()
        self.render(self.query.text())
        if job.error:self.hint.setText(job.error)
        elif job.isInterruptionRequested():self.hint.setText('Cancelled.')
        else:
            try:
                library.run(job.path)
                self.hint.setText('Opened '+self.started.title+'.')
            except (OSError,ValueError) as e:self.hint.setText(str(e)[:210])
        job.deleteLater()
    def reject(self):
        if self.job:
            self.job.requestInterruption()
            self.hint.setText('Cancelling…')
        else:super().reject()
    def closeEvent(self,event):
        if self.job:
            self.reject()
            event.ignore()
        else:super().closeEvent(event)
