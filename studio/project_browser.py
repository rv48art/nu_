# SPDX-License-Identifier: GPL-3.0-or-later
"""Choose a nu_ collection, inspect sources, copy a project and export its engine tree."""
from pathlib import Path
import json, os, sys, tempfile
from PySide6.QtCore import QProcess, Qt, QTimer, QSize
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QProgressBar, QPushButton, QVBoxLayout, QWidget)
import nu_language as nu
import project_tools as tools
HERE=Path(__file__).resolve().parent
DATA=Qt.ItemDataRole.UserRole

def catalogue():
    text=(HERE/'Projects.nu').read_text('utf8')
    values=nu.Session(nu.unpack(nu.compile_text(text,{}))).event(0)
    names={}
    for s in values:
        key,title,desc=s.split('|')
        if not tools.NAME.fullmatch(key) or not title or not desc or key in names:raise ValueError('Check Projects.nu')
        names[key]=title,desc
    return names

def normal_size(n):
    if n>=1<<30:return f'{n/(1<<30):.2f} GiB'
    if n>=1<<20:return f'{n/(1<<20):.1f} MiB'
    if n>=1024:return f'{n/1024:.1f} KiB'
    return f'{n:,} B'

def label(text='',style=''):
    w=QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)
    if style:w.setStyleSheet(style)
    return w

def action(name,fn,primary=False):
    a=QPushButton(name)
    if primary:a.setObjectName('primary')
    a.setCursor(Qt.CursorShape.PointingHandCursor)
    a.setAutoDefault(False)
    a.clicked.connect(lambda _:fn())
    return a

class Projects(QDialog):
    def __init__(self,parent,folder=None):
        super().__init__(parent)
        self.setWindowTitle('Projects · nu_ Studio')
        self.resize(1000,676)
        self.setMinimumSize(820,525)
        self.names=catalogue()
        self.folder=None
        self.meta=None
        self.keys=[]
        self.file=None
        self.last_output=None
        self.job=None
        self.stage=None
        self.cancelled=False
        self.key=''
        self.setStyleSheet("""
            QDialog,QWidget{background:#070809;color:#f5f6f7;font-size:14px}
            QLabel{border:0;background:transparent}
            QPushButton,QLineEdit{padding:9px 13px;border:1px solid #424549;border-radius:9px}
            QPushButton:hover,QPushButton:focus,QLineEdit:focus{border-color:white;background:#15191c}
            QPushButton#primary{background:white;color:black;border:1px solid white;font-weight:bold}
            QPushButton:disabled,QPushButton#primary:disabled{background:#121416;color:#777;border-color:#26282a}
            QListWidget{background:#0d0f11;outline:0;border:1px solid #272b30;border-radius:10px;padding:4px}
            QListWidget::item{border-radius:7px;padding:5px 9px;margin:2px 0}
            QListWidget::item:selected{background:#f1f3f5;color:#0b0c0e}
            QListWidget::item:!selected:hover{background:#1d2125}
            QProgressBar{border:0;background:#393d42}QProgressBar::chunk{background:#fff}
            QCheckBox{font-size:13px;border:none;padding:0}
        """)
        root=QVBoxLayout(self)
        root.setContentsMargins(23,21,23,19)
        root.setSpacing(14)
        top=QHBoxLayout()
        top.addWidget(label('Projects','font-size:27px;font-weight:bold'))
        top.addStretch()
        self.open=action('Choose collection…',self.choose)
        self.os=action('OS source',self.switch)
        self.done=action('Done',self.reject)
        for w in self.open,self.os,self.done:top.addWidget(w)
        root.addLayout(top)
        content=QHBoxLayout()
        content.setSpacing(21)
        left=QVBoxLayout()
        self.filter=QLineEdit()
        self.filter.setPlaceholderText('Find a project')
        self.filter.setAccessibleName('Filter projects')
        self.filter.setClearButtonEnabled(True)
        self.list=QListWidget()
        self.list.setAccessibleName('Projects')
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.counter=label('No collection','color:#a7aeb6;font-size:13px')
        left.addWidget(self.filter)
        left.addWidget(self.list,1)
        left.addWidget(self.counter)
        content.addLayout(left,34)
        detail=QVBoxLayout()
        detail.setSpacing(9)
        self.title=label('Open a collection','font-size:20px;font-weight:bold')
        self.ident=label('Choose Collection or OS Source in your release.','font-size:13px;color:#c0c6ce')
        self.ident.setWordWrap(True)
        self.totals=label('','font-size:13px;color:#dfe3e8')
        self.totals.setWordWrap(True)
        self.units=QListWidget()
        self.units.setAccessibleName('Source units')
        self.units.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.units.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.query=QLineEdit()
        self.query.setAccessibleName('Filter source units')
        self.query.setPlaceholderText('Find a source file or language')
        self.query.setClearButtonEnabled(True)
        for w in self.title,self.ident,self.totals,self.query:detail.addWidget(w)
        detail.addWidget(self.units,1)
        self.edit=action('Open unit',self.edit_unit)
        self.check=action('Check',lambda:self.run('check'))
        self.copy=action('Make a copy…',lambda:self.export('copy'))
        self.build=action('Build folder…',lambda:self.export('build'),True)
        buttons=QHBoxLayout()
        buttons.setSpacing(7)
        for btn in (self.edit,self.check,self.copy,self.build):buttons.addWidget(btn)
        self.edits=QCheckBox('Include intentional edits when building')
        self.edits.setToolTip('Verify file structure and report how many files differ from the original.')
        detail.addWidget(self.edits)
        detail.addLayout(buttons)
        content.addLayout(detail,66)
        root.addLayout(content,1)
        self.bar=QProgressBar()
        self.bar.setRange(0,0)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(4)
        self.bar.hide()
        root.addWidget(self.bar)
        self.status=label('Build writes to a new folder. It never runs the generated files.','font-size:13px;color:#c4cbd2')
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(36)
        root.addWidget(self.status)
        self.list.currentItemChanged.connect(self.selected)
        self.units.itemDoubleClicked.connect(lambda _item:self.edit_unit())
        self.filter.textChanged.connect(self.filter_items)
        self.query.textChanged.connect(self.filter_units)
        self.units.currentItemChanged.connect(lambda *_:self.edit.setEnabled(bool(self.units.currentItem() and not self.job)))
        self.active(False)
        path=folder or tools.locate()
        if path:self.select(path)
        self.filter.setFocus()

    def active(self,busy):
        present=bool(self.meta)
        for item in (self.open,self.filter,self.list):item.setEnabled(not busy)
        for item in (self.edits,self.check,self.query,self.units,self.build):
            item.setEnabled(present and not busy)
        self.copy.setEnabled(present and not busy and not self.meta['working'])
        self.edit.setEnabled(present and not busy and bool(self.units.currentItem()))
        self.edits.setVisible(present and self.meta['working'])
        self.os.setVisible(bool(self.folder and self.folder.name in ('Collection','OS Source') and self.other().is_dir()))
        self.os.setText('All projects' if self.folder and self.folder.name=='OS Source' else 'OS source')
        self.os.setEnabled(not busy)
        self.bar.setVisible(busy)
        self.done.setText('Cancel' if busy else 'Done')
    def other(self):
        return self.folder.parent/('OS Source' if self.folder.name=='Collection' else 'Collection')
    def switch(self):
        if not self.job:self.select(self.other())
    def choose(self):
        if self.job:return
        target=QFileDialog.getExistingDirectory(self,'Choose Collection, OS Source or a working copy',str(self.folder or Path.home()))
        if target:self.select(Path(target))
    def select(self,folder,key=None):
        if self.job:return
        try:
            path=tools.local(folder)
            keys=tools.list_projects(path)
        except Exception as e:
            self.status.setText(str(e)[:320]);return
        self.folder=path
        self.open.setToolTip(str(path))
        self.keys=[k for k in self.names if k in keys]+[k for k in keys if k not in self.names]
        self.filter.blockSignals(True)
        self.filter.clear()
        self.filter.blockSignals(False)
        self.list.blockSignals(True)
        self.list.clear()
        for k in self.keys:
            title,desc=self.names.get(k,(k,'nu_ project'))
            item=QListWidgetItem(title+'\n'+k)
            item.setSizeHint(QSize(0,58))
            item.setToolTip(title+'   /   '+desc)
            item.setData(DATA,k)
            self.list.addItem(item)
        self.list.blockSignals(False)
        self.counter.setText(f'{len(keys)} projects' if len(keys)>1 else '1 project')
        self.list.setCurrentRow(self.keys.index(key) if key in keys else 0)
    def filter_items(self,text):
        words=text.casefold().split()
        count=0
        for i,k in enumerate(self.keys):
            search=' '.join((k,*self.names.get(k,()))).casefold()
            match=all(w in search for w in words)
            self.list.item(i).setHidden(not match)
            count+=int(match)
        self.counter.setText(f'{count} of {len(self.keys)} projects')
        if self.list.currentItem() and self.list.currentItem().isHidden():
            self.list.setCurrentRow(-1)
        if not count:self.status.setText('No matches. Try a shorter project name.')
        elif not self.list.currentItem():self.status.setText('Choose a matching project on the left.')
    def selected(self,item,_old):
        if self.job:return
        self.meta=None
        self.status.clear()
        self.query.clear()
        self.units.clear()
        self.edits.setChecked(False)
        self.key=item.data(DATA) if item else ''
        title,desc=self.names.get(self.key,(self.key,'nu_ project'))
        self.title.setText(title if item else 'Select a project')
        self.ident.setText(desc if item else 'Choose a matching project on the left.')
        self.totals.clear()
        self.active(False)
        if item:self.run('inspect')
    def received(self,m):
        if m['name']!=self.key:raise ValueError('The selected project changed. Select it again.')
        self.meta=m
        self.totals.setText(f'{len(m["units"]):,} source units   ·   {m["count"]:,} resources   ·   {normal_size(m["bytes"])}')
        if m['working']:self.ident.setText('Working copy   /   '+self.key)
        self.units.clear()
        self.query.blockSignals(True)
        self.query.clear()
        self.query.blockSignals(False)
        for i,(name,kind,n) in enumerate(m['units']):
            row=QListWidgetItem(name)
            row.setSizeHint(QSize(0,32))
            row.setData(DATA,i)
            row.setToolTip(name+'   /   '+kind+'   /   '+normal_size(n))
            self.units.addItem(row)
        if self.units.count():self.units.setCurrentRow(0)
        self.status.setText('Save changes in your copy. Tick Include intentional edits to build changed files.' if m['working'] else
                            'Open unit previews source in Studio. Make a copy to edit a project. Build recreates the original engine files.')
        if not self.units.count():self.status.setText('Resource collection. Build folder restores the original files.')
    def filter_units(self,text):
        if not self.meta:return
        first=None
        for i,(name,kind,_n) in enumerate(self.meta['units']):
            match=all(w in (name+' '+kind).casefold() for w in text.casefold().split())
            self.units.item(i).setHidden(not match)
            if match and first is None:first=i
        self.units.setCurrentRow(-1 if first is None else first)
    def edit_unit(self):
        if not self.meta or self.job or not self.units.currentItem():return
        try:
            name=self.meta['units'][self.units.currentItem().data(DATA)][0]
            p=tools.source(self.folder,self.key,name,self.meta['manifest'])
            if p.stat().st_size>2<<20:raise ValueError('Over 2 MiB. Use a working copy and a large-file editor.')
            self.file=p
            self.accept()
        except Exception as e:self.status.setText(str(e)[:390])
    def export(self,task):
        if self.job or not self.meta:return
        suffix='-source' if task=='copy' else '-build'
        where=QFileDialog.getExistingDirectory(self,'Choose a parent folder for '+self.key+suffix,str(Path.home()))
        if not where:return
        parent=Path(where)
        target=parent/(self.key+suffix)
        for i in range(2,1000):
            if not os.path.lexists(target):break
            target=parent/(self.key+suffix+'-'+str(i))
        self.run(task,target)
    def run(self,task,target=None):
        if self.job:return
        self.cancelled=False
        self.stage=None
        args=['-IB','-X','utf8',str(HERE/'project_tools.py'),task,str(self.folder),self.key]
        if task!='inspect':args.extend([self.meta['manifest'],'1' if task=='build' and self.edits.isChecked() else '0'])
        try:
            if target:
                target=tools.check_destination(self.folder,target)
                self.stage=tempfile.TemporaryDirectory(prefix='.nu-stage-',dir=target.parent)
                args.append(str(Path(self.stage.name)/'out'))
            self.job=proc=QProcess(self)
            self.active(True)
            self.status.setText(dict(inspect='Reading the project index…',copy='Copying and verifying the source and resources…',
                                     build='Building into a new folder…',check='Checking source and resources…')[task])
            self.timer=QTimer(proc)
            self.timer.setSingleShot(True)
            self.timer.timeout.connect(self.reject)
            proc.setWorkingDirectory(str(HERE))
            proc.finished.connect(lambda code,status:self.completed(proc,task,target,code or int(status==QProcess.ExitStatus.CrashExit)))
            proc.errorOccurred.connect(lambda e:self.completed(proc,task,target,1) if e==QProcess.ProcessError.FailedToStart else None)
            self.timer.start(120000 if task=='inspect' else 10800000)
            proc.start(sys.executable,args)
        except Exception as e:
            self.finish()
            self.status.setText(str(e)[:420])
    def finish(self):
        if self.job:
            self.timer.stop()
            self.job.deleteLater()
        self.job=None
        if self.stage is not None:
            self.stage.cleanup()
            self.stage=None
        self.active(False)
    def completed(self,proc,task,target,code):
        if self.job is not proc:return
        new_copy=None
        try:
            if self.cancelled:raise ValueError('Stopped. The original source is unchanged.')
            if code:raise ValueError(bytes(proc.readAllStandardError()).decode('utf8','replace')[-420:].strip() or 'Worker stopped.')
            result=json.loads(bytes(proc.readAllStandardOutput()))
            if task=='inspect':self.received(result)
            else:
                if target:
                    fresh=tools.local(Path(self.stage.name)/'out')
                    tools.check_destination(self.folder,target)
                    fresh.rename(target)
                    self.last_output=target
                    if task=='copy':new_copy=target
                total=result['units']+result['assets']
                note=f'{total:,} files   ·   {result["verified"]:,} matched   ·   {result["changed"]:,} edited'
                if target:note+='   /   '+str(target)
                self.status.setText(note)
        except Exception as e:
            self.status.setText(str(e)[:520])
        finally:self.finish()
        if new_copy:self.select(new_copy)
    def reject(self):
        if self.job:
            self.cancelled=True
            self.status.setText('Stopping…')
            self.job.kill()
        else:super().reject()
    def closeEvent(self,event):
        if self.job:
            self.reject()
            event.ignore()
        else:super().closeEvent(event)
