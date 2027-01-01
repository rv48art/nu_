# SPDX-License-Identifier: GPL-3.0-or-later
"""Memory and learning settings. Edits are explicit and stored in the local user profile."""
from PySide6.QtWidgets import (QDialog,QMessageBox,QInputDialog,QListWidget,
    QLineEdit,QMenu,QListWidgetItem,QAbstractItemView)
from PySide6.QtCore import Qt
from design import box,text,button,line
import engine as e

def confirm(owner,title,detail):
    return QMessageBox.question(owner,title,detail,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes

def choose_style(parent,anchor,key,callback):
    menu=QMenu(parent)
    for i,title in enumerate(e.STYLES):
        action=menu.addAction(title)
        action.triggered.connect(lambda checked=False,index=i:callback(key,index))
    menu.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))

def teach(owner,starting='',index=None):
    dialog=QInputDialog(owner);dialog.setWindowTitle('Edit memory' if index is not None else 'New memory')
    dialog.setLabelText('Save a detail or an exact reply.\nUse “Q: question => answer” for an exact reply.\nLeave out private codes and passwords.')
    dialog.setTextValue(starting);dialog.setOkButtonText('Save memory');dialog.resize(510,180)
    if not dialog.exec():return False
    try:e.remember(owner.data,dialog.textValue(),index)
    except ValueError as ex:
        QMessageBox.warning(owner,'Memory',str(ex));return False
    return owner.persist()

class Memory(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.owner=parent;self.data=parent.data
        self.setWindowTitle('auku_  /  Memory');self.resize(595,min(707,parent.screen().availableGeometry().height()-57));self.setMinimumSize(470,500)
        v=box(True,self,(25,22,25,22),9)
        h=box(False,gap=10);v.addLayout(h)
        h.addWidget(text('Memory','dialogTitle'));h.addStretch()
        self.toggle=button('',self.switch,'chip')
        h.addWidget(self.toggle)
        self.hint=text('','small',True);v.addWidget(self.hint)
        v.addWidget(line())
        h=box(False,gap=6);v.addLayout(h);self.saved=text('Saved memories');h.addWidget(self.saved);h.addStretch()
        self.add=button(' Add',self.create,'minor','new');h.addWidget(self.add)
        self.edit=button(' Edit',self.revise,'minor','edit');h.addWidget(self.edit)
        self.drop=button(' Remove',self.forget,'minor','trash');h.addWidget(self.drop)
        self.list=QListWidget();self.list.setAccessibleName('Saved memories');self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.itemDoubleClicked.connect(lambda *_:self.revise());self.list.currentRowChanged.connect(self.buttons)
        v.addWidget(self.list,1)
        v.addWidget(text('Say “Remember that I like jazz” or “Teach: My studio? => Haru”.','small',True))
        v.addWidget(line())
        h=box(False);v.addLayout(h);h.addWidget(text('Reply styles'));h.addStretch()
        h.addWidget(button('Reset styles',self.reset,'minor','refresh'))
        self.styles={}
        for key in e.TOPICS:
            row=box(False);v.addLayout(row);row.addWidget(text(key,'status'));row.addStretch()
            b=button('',lambda k=key:choose_style(self,self.styles[k],k,self.setstyle),'minor','down')
            self.styles[key]=b;row.addWidget(b)
        v.addWidget(line())
        h=box(False,gap=6);v.addLayout(h)
        h.addWidget(button('Clear learning',self.clear,'remove'));h.addStretch()
        h.addWidget(button('Done',self.accept,'light'))
        self.update_view()
    def update_view(self):
        on=self.data['learning']
        self.toggle.setText('Pause learning' if on else 'Resume learning')
        if on:
            status = 'Learning is on. Memories, ratings and recent chats are saved in your local profile. '
            if self.owner.endpoint is None:
                status += 'Local Ollama can use up to six saved details per reply. '
            else:
                status += 'Cloud requests include the approved message and focus instructions. Stored memories and chat history are left out. '
        else:
            status = 'Learning is paused. New chats are temporary. Saved memories and styles stay off until you resume. '
        self.hint.setText(status + 'Deleting a memory leaves mentions in earlier chats.')
        self.saved.setText(f"Memories  {len(self.data['facts'])}/{e.LIMIT}")
        self.add.setEnabled(on)
        self.list.clear()
        for value in self.data['facts']:
            item=QListWidgetItem(value);item.setToolTip(value.replace('<','‹'));self.list.addItem(item)
        if self.list.count():self.list.setCurrentRow(0)
        self.buttons()
        for k,b in self.styles.items():
            b.setText(e.STYLES[e.style(self.data,k)] if on else 'Paused');b.setEnabled(on)
    def buttons(self,*_):
        active=self.list.currentRow()>=0;self.drop.setEnabled(active);self.edit.setEnabled(active and self.data['learning'])
    def setstyle(self,key,index):
        self.owner.set_style(key,index);self.update_view()
    def switch(self):
        self.owner.toggle_mode();self.update_view()
    def create(self):
        if teach(self.owner):self.update_view()
    def revise(self):
        i=self.list.currentRow()
        if self.data['learning'] and i>=0 and teach(self.owner,self.data['facts'][i],i):self.update_view()
    def forget(self):
        i=self.list.currentRow()
        if i>=0 and confirm(self,'Remove memory','Remove this saved memory?'):
            del self.data['facts'][i];self.owner.persist();self.update_view()
    def reset(self):
        if confirm(self,'Reset styles','Set all topics back to balanced replies?'):
            self.data['scores'].clear();self.owner.persist();self.update_view()
    def clear(self):
        if confirm(self,'Clear learning','Remove all memories and learned styles? This keeps your chat history.'):
            self.data['facts'].clear();self.data['scores'].clear();self.owner.persist();self.update_view()
