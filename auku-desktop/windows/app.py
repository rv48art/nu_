# SPDX-License-Identifier: GPL-3.0-or-later
"""auku_ Desktop for Windows x64."""
import os,sys,threading,ctypes,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from PySide6.QtCore import Qt,Signal,QTimer,QUrl,QLockFile,QEvent,QSize,QPoint
from PySide6.QtGui import QDesktopServices,QShortcut,QKeySequence,QPalette,QColor
from PySide6.QtWidgets import (QApplication,QWidget,QFrame,QScrollArea,QStackedWidget,
    QMenu,QMessageBox,QFileDialog,QListWidget,QListWidgetItem,QSizePolicy,QLineEdit)
from design import box,button,text,line,icon,setup,Mark,Composer
from memory_ui import Memory,confirm,teach,choose_style
import engine as e
import profile_store
import compute
from voice import Voice

def readable(value):
    # No HTML or Markdown loader. Keep code, strip simple emphasis in prose.
    blocks=value.split('```')
    for i in range(0,len(blocks),2):
        blocks[i]=re.sub(r'\*\*([^*\n]+)\*\*',r'\1',blocks[i])
    return '```'.join(blocks)

def plain(label):
    label.setTextInteractionFlags(Qt.TextSelectableByMouse|Qt.TextSelectableByKeyboard)
    label.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    return label

def dark_title(widget):
    try:
        arg=ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(int(widget.winId())),20,ctypes.byref(arg),4)
    except Exception:pass

class Chat(QWidget):
    part=Signal(int,str)
    done=Signal(int,object)
    online=Signal(object)
    def __init__(self,path,probe=True):
        super().__init__()
        self.path=path;self.data=e.check(profile_store.load(path))
        self.endpoint=None;self.last_run=None
        self.voice=Voice(self)
        self.voice.words.connect(self.insert_words)
        self.voice.activity.connect(self.voice_mode)
        self.voice.status.connect(self.voice_status)
        self.rows=[];self.chat=None;self.busy=False;self.serial=0;self.request=None;self.tags=None
        self.setWindowTitle('auku_');self.setObjectName('root');self.setAttribute(Qt.WA_StyledBackground,True)
        self.resize(1100,754);self.setMinimumSize(720,520)
        self.root=box(False,self)
        self.rail=QFrame();self.rail.setObjectName('rail');self.rail.setFixedWidth(235)
        self.root.addWidget(self.rail)
        side=box(True,self.rail,(15,18,15,16),10)
        brand=box(False,gap=8);side.addLayout(brand);brand.addSpacing(4);brand.addWidget(Mark(36));brand.addWidget(text('auku_','word'))
        brand.addStretch();brand.addWidget(button('',self.collapse,'tiny','side','Hide sidebar'))
        side.addSpacing(12);self.new_btn=button('  New chat',self.new_chat,'light','new','New chat   Ctrl+N')
        side.addWidget(self.new_btn)
        self.search=QLineEdit();self.search.setPlaceholderText('Find a chat');self.search.setClearButtonEnabled(True)
        self.search.addAction(icon('find','#9a9aa0',15),QLineEdit.LeadingPosition);self.search.textChanged.connect(self.refresh_list)
        side.addWidget(self.search);side.addSpacing(11)
        h=box(False);side.addLayout(h);h.addSpacing(7);h.addWidget(text('Recent chats','small'));h.addStretch()
        h.addWidget(button('',self.history_menu,'tiny','more','Chat history options'))
        self.empty=text('No saved chats yet','faint',True);self.empty.setContentsMargins(8,3,4,0);side.addWidget(self.empty)
        self.recent=QListWidget();self.recent.setAccessibleName('Recent chats');self.recent.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.recent.itemClicked.connect(self.reopen);self.recent.itemActivated.connect(self.reopen)
        self.recent.setContextMenuPolicy(Qt.CustomContextMenu);self.recent.customContextMenuRequested.connect(self.chat_menu)
        side.addWidget(self.recent,1);side.addWidget(line())
        self.mem=button('  Memory',self.memory,'flat','memory');side.addWidget(self.mem)
        self.learn=button('',self.toggle_mode,'flat','star');side.addWidget(self.learn)
        side.addWidget(line())
        self.connection=button(' Checking Ollama',self.check_ollama,'minor','local','Refresh local Ollama status')
        side.addWidget(self.connection,0,Qt.AlignLeft)
        content=box();self.root.addLayout(content,1)
        top=box(False,margins=(20,15,20,10),gap=8);content.addLayout(top)
        self.expand=button('',self.collapse,'tiny','side','Show sidebar');self.expand.hide();top.addWidget(self.expand)
        self.new_small=button('',self.new_chat,'tiny','new','New chat');self.new_small.hide();top.addWidget(self.new_small)
        self.title=text('','status');self.title.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);top.addWidget(self.title,1)
        self.compute_btn=button('',self.devices,'model','compute','Compute and devices   Ctrl+D');top.addWidget(self.compute_btn)
        self.model=button('',self.pick_model,'model','down','Local Ollama model');top.addWidget(self.model)
        self.plus_model=button('',self.add_model,'tiny','new','Add model');top.addWidget(self.plus_model)
        self.delete=button('',self.delete_current,'tiny','trash','Delete this chat');top.addWidget(self.delete)
        centre=box(False);content.addLayout(centre,1);centre.addStretch()
        self.body=QWidget();self.body.setMaximumWidth(860);self.body.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
        centre.addWidget(self.body,100);centre.addStretch()
        v=box(True,self.body,(27,0,27,0))
        self.top_space=QWidget();v.addWidget(self.top_space,9)
        self.hero=QWidget();hv=box(True,self.hero,gap=12)
        self.mark=Mark(158);hv.addWidget(self.mark,0,Qt.AlignHCenter)
        self.head=text('What’s on your mind?','heading');hv.addWidget(self.head,0,Qt.AlignHCenter);hv.addSpacing(18)
        v.addWidget(self.hero)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.stream=QWidget();self.feed=box(True,self.stream,(0,8,12,16),20);self.feed.addStretch()
        self.scroll.setWidget(self.stream);v.addWidget(self.scroll,100)
        self.panel=QFrame();self.panel.setObjectName('compose')
        panel=box(True,self.panel,(15,12,12,11),3)
        self.input=Composer();self.input.send.connect(self.submit);self.input.textChanged.connect(self.activate)
        panel.addWidget(self.input)
        toolbar=box(False,gap=6);panel.addLayout(toolbar)
        self.attach=button('',self.attach_text,'tiny','attach','Insert a UTF-8 text file');toolbar.addWidget(self.attach)
        self.mic=button('',self.dictate,'tiny','mic','Dictate locally   Ctrl+Shift+M');toolbar.addWidget(self.mic)
        self.focus_mode=0
        self.mode=button('',self.pick_focus,'minor','down','Choose how auku_ should answer')
        toolbar.addWidget(self.mode)
        self.hint=text('','small');self.hint.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);toolbar.addWidget(self.hint,1)
        self.submit_button=button('',self.send_stop,'submit','send','Send message   Enter')
        self.submit_button.setFixedSize(36,36);self.submit_button.setIconSize(QSize(21,21));toolbar.addWidget(self.submit_button)
        v.addWidget(self.panel)
        self.suggestions=QWidget();chips=box(False,self.suggestions,(0,15,0,0),9);chips.addStretch()
        for title,key,q in [('Write nu_ code','code','Write nu_ code for a countdown from 5'),
                            ('Summarize','text','Summarize this text in three points.\n\n'),
                            ('Remember','memory','Remember that ')]:
            chips.addWidget(button(' '+title,lambda s=q:self.fill(s),'chip',key))
        chips.addStretch();v.addWidget(self.suggestions)
        self.low_space=QWidget();v.addWidget(self.low_space,13)
        self.notice=text('','small',True);self.notice.setAlignment(Qt.AlignCenter);self.notice.setContentsMargins(4,11,4,15)
        v.addWidget(self.notice)
        self.ticker=QTimer(self);self.ticker.setSingleShot(True);self.ticker.timeout.connect(self.footer)
        self.part.connect(self.update_reply);self.done.connect(self.finish);self.online.connect(self.status)
        for key,fn in [('Ctrl+D',self.devices),('Ctrl+Shift+M',self.dictate),('Ctrl+N',self.new_chat),('Ctrl+L',self.input.setFocus),('Ctrl+M',self.memory),('Ctrl+B',self.collapse),('Esc',self.cancel)]:
            QShortcut(QKeySequence(key),self,activated=fn)
        self.new_chat()
        if probe:self.check_ollama()
        if self.width()<860:self.collapse()
    def resizeEvent(self,ev):
        super().resizeEvent(ev)
        if hasattr(self,'rail') and ev.size().width()<835 and not self.rail.isHidden():self.collapse()
        if hasattr(self,'mark'):
            small=ev.size().height()<625
            self.mark.setFixedSize(100 if small else 158,100 if small else 158)
            self.head.setStyleSheet('font-size:24px' if small else '')
    def collapse(self):
        visible=self.rail.isHidden();self.rail.setVisible(visible);self.expand.setVisible(not visible);self.new_small.setVisible(not visible)
        if visible and self.width()<835:self.resize(850,self.height())
    def devices(self):
        if self.busy:return
        self.voice.stop()
        from compute_ui import Settings
        dlg=Settings(self)
        dark_title(dlg)
        if dlg.exec():
            self.endpoint=dlg.endpoint
            self.data['compute']=compute.local_settings(dlg.prefs)
            self.controls()
            self.footer()
            self.persist()
        dlg.endpoint=None
        dlg.deleteLater()
        self.input.setFocus()
    def voice_status(self,message):
        if self.voice.mode:
            self.ticker.stop()
            self.notice.setText(message)
        else:self.flash(message)
    def voice_mode(self,mode):
        if not hasattr(self,'mic'):return
        active=bool(mode)
        self.mic.setIcon(icon('stop' if active else 'mic'))
        hint={'recording':'Stop recording and transcribe','transcribing':'Cancel transcription','speaking':'Stop reading aloud'}.get(mode,'Dictate locally   Ctrl+Shift+M')
        self.mic.setToolTip(hint);self.mic.setAccessibleName(hint)
        self.activate()
    def dictate(self):
        if self.busy:return
        if self.voice.mode=='recording':self.voice.transcribe()
        elif self.voice.mode:self.voice.stop();self.footer()
        else:self.voice.record(compute.local_settings(self.data.get('compute'))['input'])
    def insert_words(self,words):
        old=self.input.toPlainText()
        self.fill(old+(' ' if old and not old[-1].isspace() else '')+words)
    def read_aloud(self,value):
        if self.busy:return
        if self.voice.mode:self.voice.stop();self.footer()
        else:self.voice.read(value,compute.local_settings(self.data.get('compute'))['output'])
    def review(self,query):
        from compute_ui import Review
        if e.secret(query):
            raise ValueError('This may contain a private detail. Remove it or use local processing.')
        outbound=compute.draft(self.endpoint,query,e.focus(self.focus_mode)[2])
        dialog=Review(self,outbound)
        dark_title(dialog)
        approved=dialog.exec()
        dialog.deleteLater()
        return outbound if approved else None
    def check_ollama(self):
        def probe():
            try:found=e.Request().tags()
            except Exception:found=None
            try:self.online.emit(found)
            except RuntimeError:pass
        self.connection.setText(' Checking Ollama');threading.Thread(target=probe,daemon=True).start()
    def status(self,found):
        self.tags=found
        if self.endpoint:
            self.connection.setText(' Local Ollama off' if found is None else ' Local Ollama on')
            self.footer();return
        if found is None:
            self.connection.setText(' Ollama offline');self.flash('Open Ollama, then click “Ollama offline” to reconnect. nu_ tools still work.',10000)
        elif self.data['model'] not in found:
            self.connection.setText(' Check model');self.flash('Choose an available local model in the top bar.',9000)
        else:
            self.connection.setText(' Ollama connected');self.footer()
    def pick_model(self):
        if self.endpoint:self.devices();return
        menu=QMenu(self)
        for name,(label,_) in e.MODELS.items():
            a=menu.addAction(label+('   ·   unavailable' if self.tags is not None and name not in self.tags else ''))
            a.setCheckable(True);a.setChecked(self.data['model']==name)
            a.setEnabled(self.tags is None or name in self.tags)
            a.triggered.connect(lambda _,key=name:self.set_model(key))
        menu.addSeparator();menu.addAction('＋  Add model…',self.add_model)
        menu.addAction('Refresh models',self.check_ollama)
        menu.exec(self.model.mapToGlobal(self.model.rect().bottomLeft()))
    def add_model(self):
        from model_ui import AddModel
        dlg=AddModel(self);dark_title(dlg)
        if dlg.exec() and dlg.selected:
            try:self.set_model(e.add_model(self.data,*dlg.selected))
            except ValueError as ex:self.flash(str(ex),8000)
    def set_model(self,key):
        self.data['model']=key;self.persist();self.controls();self.check_ollama()
    def persist(self):
        try:profile_store.save(self.path,self.data);return True
        except Exception:
            QMessageBox.warning(self,'Could not save changes','Your changes are only in this window. Check free space or delete old chats before closing.');return False
    def footer(self):
        if self.voice.mode:return
        if self.endpoint:
            save='Chat saved locally.' if self.data['learning'] else 'Temporary chat.'
            self.notice.setText(self.endpoint.title+' · Review each prompt before sending. '+save)
        elif self.data['learning']:
            self.notice.setText('Chats and learning stay on this PC. News uses public feeds.')
        else:self.notice.setText('Temporary chat. Saved memories and styles are paused.')
    def flash(self,msg,delay=4500):
        self.notice.setText(msg);self.ticker.start(delay)
    def controls(self):
        self.learn.setText('  Learning '+('on' if self.data['learning'] else 'paused'))
        self.learn.setToolTip('Pause learning and use temporary chat' if self.data['learning'] else 'Resume learning and chat history')
        target=compute.local_settings(self.data.get('compute'))
        label=self.endpoint.title if self.endpoint else compute.policy(0,target['device'])[2]
        self.compute_btn.setIcon(icon('globe' if self.endpoint else 'compute'))
        self.compute_btn.setText('  '+(label if self.endpoint else 'Compute · '+label))
        self.compute_btn.setAccessibleName('Compute and devices · '+label)
        title=self.endpoint.model if self.endpoint else e.MODELS[self.data['model']][0]
        self.model.setText('  '+(title[:20]+'…' if len(title)>21 else title).replace('&','&&'))
        self.model.setToolTip(title+' · '+label)
        self.model.setAccessibleName('Choose model · '+title)
        self.plus_model.setVisible(not self.endpoint)
        self.delete.setVisible(self.chat is not None)
        title=e.clean(self.chat[0]['q']) if self.chat else ''
        self.title.setText('Temporary chat' if not self.data['learning'] else title[:38].rstrip()+'…' if len(title)>38 else title)
        self.hint.setText('Shift + Enter for a new line' if not self.busy else 'Replying…')
        for widget in (self.mem,self.learn,self.compute_btn,self.mic,self.model,self.plus_model,self.mode,self.delete,self.recent,self.attach):widget.setEnabled(not self.busy)
        self.submit_button.setIcon(icon('stop' if self.busy else 'send','#111111',21))
        self.submit_button.setToolTip('Stop reply' if self.busy else 'Send message   Enter')
        self.submit_button.setAccessibleName('Stop reply' if self.busy else 'Send message')
        self.activate()
    def activate(self):
        self.submit_button.setEnabled(self.busy or (self.voice.mode not in ('recording','transcribing') and bool(self.input.toPlainText().strip())))
    def attach_text(self):
        file,_=QFileDialog.getOpenFileName(self,'Insert text','','Text (*.txt *.nu *.md *.csv *.py *.json *.js *.html *.css);;All files (*)')
        if not file:return
        try:
            with Path(file).open('rb') as f:raw=f.read(6001)
            if len(raw)>6000 or b'\0' in raw:raise ValueError()
            value=raw.decode('utf-8-sig')
            self.input.insertPlainText(('\n' if self.input.toPlainText() else '')+value);self.input.setFocus()
        except (ValueError,OSError):self.flash('Choose a UTF-8 text file up to 6,000 bytes.')
    def choose_focus(self,mode):
        if type(mode)!=int or mode not in range(5):mode=0
        self.focus_mode=mode
        title,_,_,hint=e.focus(mode)
        self.mode.setText(title)
        self.input.setPlaceholderText(hint)
        self.input.setFocus()
    def pick_focus(self):
        menu=QMenu(self)
        for index,detail in enumerate(('Adapt to each message','Make a topic easier to understand','Draft or edit text','Build and check a solution','Turn a goal into steps')):
            action=menu.addAction(e.focus(index)[0]+'    '+detail)
            action.setCheckable(True);action.setChecked(self.focus_mode==index)
            action.triggered.connect(lambda _,i=index:self.choose_focus(i))
        menu.exec(self.mode.mapToGlobal(self.mode.rect().topLeft()))
    def fill(self,q):
        self.input.setPlainText(q);cur=self.input.textCursor();cur.movePosition(cur.MoveOperation.End)
        self.input.setTextCursor(cur);self.input.setFocus()
    def memory(self):
        if self.busy:return
        dlg=Memory(self);dark_title(dlg);dlg.exec();self.controls();self.input.setFocus()
    def toggle_mode(self):
        if self.busy:return
        if self.rows and not self.data['learning'] and not confirm(self,'Resume learning','Close this temporary chat and resume learning?'):return
        self.data['learning']=not self.data['learning'];self.persist();self.new_chat()
    def set_style(self,key,index):
        if not self.data['learning']:return
        self.data['scores'].pop(key,None);e.vote(self.data,key,index);self.persist()
        self.flash(key+' replies will use “'+e.STYLES[index]+'”.')
    def vote(self,row,index,event):
        if not self.data['learning'] or row.get('voted'):return
        e.vote(self.data,row['topic'],index,event);row['voted']=True
        self.persist();self.flash('Feedback saved for '+row['topic']+'. Preferred style · '+e.STYLES[e.style(self.data,row['topic'])])
    def refresh_list(self,*_):
        self.recent.clear();q=self.search.text().casefold()
        on=self.data['learning']
        if on:
            for n,chat in enumerate(self.data['chats']):
                if not chat or q and not any(q in (row['q']+' '+row['a']).casefold() for row in chat):continue
                name=e.clean(chat[0]['q'])
                item=QListWidgetItem(name[:65]);item.setToolTip(name[:150].replace('<','‹'));item.setData(Qt.UserRole,n)
                self.recent.addItem(item)
                if self.chat is chat:self.recent.setCurrentItem(item)
        self.empty.setText('History paused' if not on else 'No results' if q else 'No saved chats yet')
        self.empty.setVisible(self.recent.count()==0);self.search.setEnabled(on)
    def history_menu(self):
        if self.busy:return
        menu=QMenu(self)
        a=menu.addAction('Delete all chats');a.setEnabled(bool(self.data['chats']))
        a.triggered.connect(self.clear_chats)
        menu.exec(self.rail.mapToGlobal(QPoint(29,190)))
    def clear_chats(self):
        if confirm(self,'Delete chats','Delete all saved chats? Memories and reply styles are kept.'):
            self.data['chats'].clear();self.persist();self.new_chat()
    def chat_menu(self,pos):
        item=self.recent.itemAt(pos)
        if not item or self.busy:return
        self.voice.stop();self.footer()
        chat=self.data['chats'][item.data(Qt.UserRole)]
        menu=QMenu(self);menu.addAction('Delete chat',lambda:self.delete_chat(chat))
        menu.exec(self.recent.mapToGlobal(pos))
    def delete_current(self):
        if self.chat is not None:self.delete_chat(self.chat)
    def delete_chat(self,chat):
        if confirm(self,'Delete chat','Delete this chat from this PC? Saved memories are kept.'):
            self.data['chats']=[c for c in self.data['chats'] if c is not chat]
            self.persist()
            if self.chat is chat:self.new_chat()
            else:self.refresh_list()
    def clear_screen(self):
        while self.feed.count()>1:
            w=self.feed.takeAt(0).widget();w.hide();w.deleteLater()
        self.rows=[];self.chat=None;self.input.clear();self.ticker.stop();self.footer()
    def landing(self,on):
        for w in (self.hero,self.top_space,self.low_space,self.suggestions):w.setVisible(on)
        self.scroll.setVisible(not on)
    def new_chat(self):
        self.cancel();self.clear_screen();self.choose_focus(0);self.landing(True);self.search.clear()
        self.controls();self.refresh_list();self.input.setFocus()
    def reopen(self,item):
        if self.busy or not self.data['learning']:return
        chat=self.data['chats'][item.data(Qt.UserRole)]
        self.clear_screen();self.chat=chat;self.rows=list(chat);self.choose_focus(chat[-1].get('focus',0));self.landing(False)
        for row in self.rows:self.render(row)
        self.controls();self.bottom();self.input.setFocus()
    def bottom(self):
        def go():
            scroll=self.scroll.verticalScrollBar();scroll.setValue(scroll.maximum())
        QTimer.singleShot(0,go)
    def render(self,row):
        card=QWidget();layout=box(True,card,gap=11)
        h=box(False);layout.addLayout(h);h.addStretch(1)
        mine=plain(text(row['q'],'mine',True))
        mine.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Preferred)
        width=max((mine.fontMetrics().horizontalAdvance(s) for s in row['q'].splitlines()),default=0)+39
        mine.setFixedWidth(min(width,490))
        h.addWidget(mine);layout.addSpacing(2)
        h=box(False,gap=6);layout.addLayout(h);h.addWidget(Mark(25));h.addWidget(text('auku_'));h.addSpacing(4);h.addWidget(text(row['label'],'small'));h.addStretch()
        msg=plain(text(readable(row.get('a','Thinking…')),'message',True));layout.addWidget(msg)
        self.feed.insertWidget(self.feed.count()-1,card)
        if 'a' in row:self.actions(layout,row)
        return card,msg,layout
    def actions(self,layout,row):
        for title,link in row.get('links',[]):
            b=button(title.replace('&','&&')[:120],lambda s=link:self.open_link(s),'flat','globe',link)
            b.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
            layout.addWidget(b)
        tools=box(False,gap=3);layout.addLayout(tools)
        def copy():
            QApplication.clipboard().setText(row['a']);self.flash('Copied')
        tools.addWidget(button('',copy,'tiny','copy','Copy reply'))
        tools.addWidget(button('',lambda:self.read_aloud(row['a']),'tiny','sound','Read aloud on selected speaker'))
        if self.data['learning'] and row.get('topic'):
            idx=row['style'];key=row['topic']
            up=button('',None,'tiny','up','More replies in this style')
            down=button('',None,'tiny','bad','Fewer replies in this style')
            def rate(v):
                self.vote(row,idx,v);up.setEnabled(False);down.setEnabled(False)
            for i,b in enumerate((up,down)):
                b.clicked.connect(lambda _,event=i+1:rate(event))
                b.setEnabled(not row.get('voted'));tools.addWidget(b)
            tools.addWidget(button('',lambda:teach(self,row['a'][:320]),'tiny','save','Save part of this reply to memory'))
            style=button(key+' · '+e.STYLES[idx],None,'minor','down','Choose a preferred style for this topic')
            style.clicked.connect(lambda:choose_style(self,style,key,self.set_style));tools.addWidget(style)
        tools.addStretch()
    def open_link(self,url):
        try:
            e.web.https(url)
            if not QDesktopServices.openUrl(QUrl(url)):self.flash('Could not open your browser.')
        except ValueError:self.flash('That link is unavailable.')
    def send_stop(self):
        if self.busy:self.cancel()
        else:self.submit()
    def submit(self):
        if self.busy or self.voice.mode in ('recording','transcribing'):return
        if self.voice.mode:self.voice.stop();self.footer()
        q=self.input.toPlainText().strip()
        if not q:return
        if self.endpoint and self.endpoint.key and self.endpoint.key in q:
            self.flash('Remove the session key from the message.',8000);return
        try:
            job=e.local(self.data,q,self.focus_mode)
            if self.endpoint and e.norm(q) in ('what model are you','what model are you using','who are you','name and size'):
                job={'a':'I’m auku_. The selected provider is '+self.endpoint.title+' and the model is '+self.endpoint.model+'. I ask before sending each message.', 'label':'auku_'}
            if job.get('job')=='chat':
                if self.endpoint:
                    reviewed=self.review(q)
                    if reviewed is None:self.input.setFocus();return
                    job=dict(job='remote',outbound=reviewed,label=self.endpoint.title+' · '+self.endpoint.model[:29])
                else:job['turns']=e.messages(job,q,self.rows)
        except ValueError as ex:self.flash(str(ex));return
        except Exception:self.flash('Could not process that message. Try shorter text.');return
        self.landing(False);self.input.clear()
        self.pending={'q':q,'label':job['label'],'focus':self.focus_mode}
        if job.get('topic'):self.pending.update(topic=job['topic'],style=job['style'])
        if job.get('private') or e.secret(q):self.pending['private']=True
        self.card,self.message,self.layout_now=self.render(self.pending)
        self.bottom()
        self.serial+=1;number=self.serial;self.busy=True;self.controls()
        if 'a' in job:
            self.finish(number,job);return
        self.request=req=compute.RemoteRequest() if job['job']=='remote' else e.Request()
        if job['job']=='news':self.message.setText('Checking public news feeds…')
        def work():
            try:
                if job['job']=='news':
                    answer,links=e.read_news(job)
                elif job['job']=='remote':
                    try:answer=req.chat(job['outbound'],lambda s:self.part.emit(number,s));links=[]
                    except Exception as exc:raise ValueError(compute.failure(exc)) from None
                else:
                    answer=req.chat(job,job['turns'],lambda s:self.part.emit(number,s));links=[]
                outcome={'a':answer,'links':links}
                if job['job']=='chat':
                    outcome['requested']=job['compute']['device']
                    outcome['measured']=getattr(req,'placement',None)
            except (OSError,ConnectionError):
                outcome={'error':'Could not reach Ollama. Open Ollama and try again.' if job['job']=='chat' else 'News feeds are unavailable.'}
            except ValueError as exc:outcome={'error':str(exc)}
            except Exception:outcome={'error':'Could not finish the local request. Try again.'}
            if not req.stopped.is_set():
                try:self.done.emit(number,outcome)
                except RuntimeError:pass
        threading.Thread(target=work,daemon=True).start()
    def update_reply(self,number,s):
        if self.busy and number==self.serial and s:
            bar=self.scroll.verticalScrollBar();follow=bar.maximum()-bar.value()<60
            self.message.setText(readable(s))
            if follow:self.bottom()
    def finish(self,number,out):
        if number!=self.serial or not self.busy:return
        self.busy=False;self.request=None
        if 'error' in out:
            self.message.setText(out['error']);self.pending['private']=True
            if not self.input.toPlainText():self.fill(self.pending['q'])
            self.controls();self.bottom();self.input.setFocus();return
        row=self.pending;row['a']=out['a']
        if 'requested' in out:
            actual=out['measured']
            chosen=compute.policy(0,out['requested'])[2]
            self.last_run='Automatic placement. Refresh Hardware to see the loaded model.' if chosen=='Auto' else 'Requested '+chosen+'. Placement was unavailable.'
            if actual:
                used,mb,ctx=actual
                self.last_run=f'{used}   ·   {mb:,} MiB in VRAM'+(f'   ·   {ctx:,} tokens' if type(ctx) is int else '   ·   native runtime')
                self.flash(self.last_run,6000)
                if (chosen=='GPU' and used=='CPU') or (chosen=='CPU' and used!='CPU'):
                    self.flash('Requested '+chosen+', Ollama reported '+used+'. See Hardware in Compute.',12000)
            elif chosen!='Auto':self.flash(self.last_run,7000)
        if out.get('links'):row['links']=out['links']
        self.message.setText(readable(row['a']));self.actions(self.layout_now,row)
        self.rows.append(row)
        if self.data['learning']:
            if not row.get('private'):
                if self.chat is None:self.chat=[]
                self.chat.append(row)
                self.data['chats']=[self.chat]+[c for c in self.data['chats'] if c is not self.chat]
            self.persist()
        self.controls();self.refresh_list();self.bottom();self.input.setFocus()
    def cancel(self):
        if self.voice.mode:self.voice.stop();self.footer()
        if not self.busy:return
        self.serial+=1;self.busy=False
        if self.request:self.request.stop();self.request=None
        self.message.setText('Stopped. This reply was not saved.')
        if not self.input.toPlainText():self.fill(self.pending['q'])
        self.controls();self.input.setFocus()
    def closeEvent(self,ev):
        self.cancel();self.endpoint=None;super().closeEvent(ev)

def main():
    app=QApplication([]);app.setApplicationName('auku_');setup(app)
    try:ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('nuOS.auku.Desktop')
    except Exception:pass
    folder=Path(os.environ['LOCALAPPDATA'])/'nu_'/'auku_'
    folder.mkdir(exist_ok=True,parents=True)
    guard=QLockFile(str(folder/'session.lock'));guard.setStaleLockTime(0)
    if not guard.tryLock(150):
        user=ctypes.windll.user32
        user.FindWindowW.restype=ctypes.c_void_p
        win=user.FindWindowW(None,'auku_')
        if win:
            user.ShowWindow(ctypes.c_void_p(win),9);user.SetForegroundWindow(ctypes.c_void_p(win))
        else:QMessageBox.information(None,'auku_','auku_ is already open or the profile is locked.')
        return 0
    try:
        try:view=Chat(folder/'memory.dat')
        except Exception:
            QMessageBox.critical(None,'auku_','Could not open auku_. Your saved profile was left untouched. Check that you are using the same Windows account and app files.');return 1
        dark_title(view)
        screen=app.primaryScreen().availableGeometry()
        view.resize(min(1100,screen.width()-48),min(754,screen.height()-55));view.show();view.input.setFocus()
        return app.exec()
    finally:guard.unlock()

if __name__=='__main__':sys.exit(main())
