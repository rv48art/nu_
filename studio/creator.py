# SPDX-License-Identifier: GPL-3.0-or-later
"""Launch only fixed creator views and installed, known applications."""
from pathlib import Path
import sys
import os
import subprocess
HERE=Path(__file__).resolve().parent
MODES=("draw","game","app","site","code")
if __name__=="__main__":
    sys.path.insert(0,str(HERE))
    if len(sys.argv)!=2 or sys.argv[1] not in MODES:raise SystemExit(2)
    import browser_host
    try:browser_host.launch(sys.argv[1])
    except (OSError,ValueError,subprocess.SubprocessError):raise SystemExit(1)
    raise SystemExit(0)

from PySide6.QtCore import Qt,QProcess,QTimer
from PySide6.QtWidgets import (QDialog,QWidget,QLabel,QPushButton,QScrollArea,QFrame,
    QVBoxLayout,QHBoxLayout,QGridLayout,QSizePolicy)
from appearance import UI_FAMILY

TOOLS={
    "GIMP":"/usr/bin/gimp","Inkscape":"/usr/bin/inkscape","Krita":"/usr/bin/krita",
    "Blender":"/usr/bin/blender","Audacity":"/usr/bin/audacity","Kdenlive":"/usr/bin/kdenlive",
    "Godot 3":"/usr/bin/godot3","Geany":"/usr/bin/geany","Writer":"/usr/bin/libreoffice",
    "Calc":"/usr/bin/libreoffice","Impress":"/usr/bin/libreoffice","Terminal":"/usr/bin/xfce4-terminal",
}
DESKS=(("draw","Draw","Vector shapes, photos and type","Create","#ffd28a"),
       ("game","Game","Design a level and play it","Games","#92e9cb"),
       ("app","App","Build a tracker with nu_ rules","Desktop","#b1b1ff"),
       ("site","Site","Publish a portable web page","Browser","#f0b5ac"),
       ("code","Code","Edit and run portable nu_","Studio","#a5ddff"),
       ("native","Studio","Build .nub and engine source","Symbols","#ebecf4"))

class Create(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        from desktop import icon
        self.setWindowTitle("nu_ Create")
        self.setObjectName("creator")
        self.setMinimumSize(628,442)
        self.resize(min(1080,max(670,parent.width()-66)),min(785,max(460,parent.height()-78)))
        self.setStyleSheet('QDialog#creator,QWidget#collection{background:#08090b;color:#fff} '
            '* {font-family:"'+UI_FAMILY+'";color:#f9f9f9;font-size:14px} '
            'QLabel{border:none;background:transparent} QScrollArea{border:0;background:#08090b} '
            'QPushButton{border:1px solid #33363c;background:#16181b;padding:11px 16px;border-radius:11px} '
            'QPushButton#card{text-align:left;padding:0;background:#121417;border-radius:15px} '
            'QPushButton:hover,QPushButton#card:hover,QPushButton:focus{border:1px solid #d5d9de;background:#1a1e22}'
            'QPushButton:disabled{color:#96989c} QScrollBar:vertical{background:#141517;width:8px} '
            'QScrollBar::handle:vertical{background:#515459;border-radius:4px}')
        layout=QVBoxLayout(self);layout.setSpacing(14);layout.setContentsMargins(25,21,25,20)
        heading=QHBoxLayout()
        heading.addWidget(self.text("nu_ Create",27,"white",True))
        heading.addStretch()
        heading.addWidget(self.button("Files",self.files))
        heading.addWidget(self.button("Done",self.reject))
        layout.addLayout(heading)
        self.status=self.text("Start a project or open one in the offline editor.",14,"#b7b9bf")
        self.status.setWordWrap(True);layout.addWidget(self.status)
        scroll=QScrollArea();scroll.setWidgetResizable(True)
        body=QWidget();body.setObjectName("collection")
        items=QVBoxLayout(body);items.setContentsMargins(0,0,10,6);items.setSpacing(12)
        grid=QGridLayout();grid.setHorizontalSpacing(12);grid.setVerticalSpacing(12)
        for ix,(key,label,desc,name,color) in enumerate(DESKS):
            b=self.button("",lambda code=key:self.open(code));b.setObjectName("card")
            b.setAccessibleName(label);b.setToolTip(desc)
            b.setMinimumHeight(111);b.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Minimum)
            row=QHBoxLayout(b);row.setContentsMargins(18,15,14,15);row.setSpacing(16)
            badge=QLabel();badge.setFixedSize(55,55)
            badge.setStyleSheet("background:#22262a;border-radius:14px")
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter);badge.setPixmap(icon(name,color,31).pixmap(31,31))
            row.addWidget(badge)
            detail=QVBoxLayout();detail.setSpacing(6)
            detail.addWidget(self.text(label,18,"white",True))
            line=self.text(desc,13,"#bfc4ce");line.setWordWrap(True);detail.addWidget(line)
            row.addLayout(detail,1)
            for child in b.findChildren(QLabel):child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            grid.addWidget(b,ix//2,ix%2)
        items.addLayout(grid)
        if sys.platform=="linux":
            items.addSpacing(6);items.addWidget(self.text("Installed tools",16,"#f7f7f7",True))
            bar=QGridLayout();bar.setSpacing(8)
            for i,(name,path) in enumerate(TOOLS.items()):
                b=self.button(name,lambda name=name:self.external(name))
                b.setEnabled(Path(path).is_file());bar.addWidget(b,i//4,i%4)
            items.addLayout(bar)
        else:
            note=self.text("Save a .nufile project. Export a PNG, SVG, nu_ program or self-contained HTML app for sharing.",13,"#aeb2bb")
            note.setWordWrap(True);items.addWidget(note)
        items.addStretch(1)
        scroll.setWidget(body);layout.addWidget(scroll,1)
        self.host=QProcess(self)
        self.host.finished.connect(self.finished_launch)
        self.host.errorOccurred.connect(lambda _:self.status.setText("Could not start the editor. Verify your installation."))
    def button(self,title,fn):
        b=QPushButton(title);b.setAutoDefault(False);b.setDefault(False)
        b.setCursor(Qt.CursorShape.PointingHandCursor);b.clicked.connect(lambda _:fn());return b
    def text(self,title,size,color,bold=False):
        value=QLabel(title);value.setTextFormat(Qt.TextFormat.PlainText)
        value.setStyleSheet("font-size:"+str(size)+"px;color:"+color+(";font-weight:bold" if bold else ""))
        return value
    def files(self):
        from file_panel import FilePanel
        view=FilePanel(self)
        try:view.exec()
        finally:view.deleteLater()
    def open(self,mode):
        if mode=="native":
            self.parentWidget().page(1);self.accept();return
        if mode not in MODES or self.host.state()!=QProcess.ProcessState.NotRunning:return
        self.status.setText("Opening the local editor in Firefox…")
        self.host.start(sys.executable,["-IB",str(HERE/"creator.py"),mode])
    def finished_launch(self,rc,status):
        if not rc and status==QProcess.ExitStatus.NormalExit:
            self.status.setText("Editor launched. You can close this window.")
        else:self.status.setText("Could not open Firefox. Check your installation or open studio/Create/index.html.")
    def external(self,name):
        if name not in TOOLS:return
        flags={"Writer":["--writer"],"Calc":["--calc"],"Impress":["--impress"]}.get(name,[])
        result=QProcess.startDetached(TOOLS[name],flags)
        if not (result[0] if isinstance(result,tuple) else result):self.status.setText("Could not start "+name+".")
    def reject(self):
        if self.host.state()!=QProcess.ProcessState.NotRunning:
            self.status.setText("Wait for the local browser check to finish.");return
        super().reject()
