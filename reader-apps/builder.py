# SPDX-License-Identifier: GPL-3.0-or-later
"""nu_ File Apps. Local builder for one-file readers, bound to Modes.nu."""
from pathlib import Path
import json, os, re, sys, subprocess
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import reader
from PySide6.QtCore import Qt, QUrl, QThread
from PySide6.QtGui import QDesktopServices, QFont, QFontDatabase, QIcon, QPainter, QColor, QPen
from PySide6.QtWidgets import (QApplication,QWidget,QLabel,QLineEdit,QPushButton,QButtonGroup,QDialog,QPlainTextEdit,
    QFileDialog,QHBoxLayout,QVBoxLayout,QFrame,QSizePolicy,QScrollArea)

STYLE="""
QWidget{background:#08090a;color:#f5f5f4;font-size:14px;}
QFrame#sidebar,QFrame#sidebar QLabel{background:#101113;}
QLabel#brand{font-size:38px;font-weight:bold;}
QLabel#title{font-size:27px;font-weight:bold;}
QLabel#sub{font-size:13px;color:#b1b2b7;}
QLabel#cap{font-size:12px;letter-spacing:1px;color:#9e9fa6;}
QLabel#hint{font-size:13px;color:#dedddd;}
QLabel#status{font-size:13px;color:#c6c7ca;}
QLabel#warning{font-size:13px;color:#ffffff;background:#281f15;padding:6px;border-radius:4px;}
QFrame#bar{max-height:1px;min-height:1px;background:#28292e;}
QPushButton{border:1px solid #35363a;background:#17181b;color:#f3f4f4;border-radius:8px;
    padding:9px 14px;min-height:20px;}
QPushButton:hover{border-color:#b8bbc0;background:#222429;}
QPushButton:focus{border:1px solid #e8ebee;}
QPushButton:pressed{background:#323438;}
QPushButton:disabled{color:#838385;background:#121314;border-color:#26272a;}
QPushButton#example{padding:10px 12px;text-align:left;background:#101113;border-color:#101113;}
QPushButton#example:hover{background:#1b1c20;border-color:#434449;}
QPushButton#example:focus{border-color:#aaaaac;}
QPushButton#example:checked{background:#25262a;color:#fff;border-color:#38393e;}
QPushButton#segment{padding:9px 7px;background:#101113;color:#b1b4ba;}
QPushButton#segment:hover{color:#f5f5f5;}
QPushButton#segment:checked{background:#26272a;color:#fff;border-color:#cdd0d3;}
QPushButton#primary{font-weight:bold;background:#fafafa;color:#0a0b0c;border:1px solid #fafafa;
    min-width:154px;min-height:23px;padding:10px 17px;}
QPushButton#primary:hover{background:#dedfe0;border-color:#fff;}
QPushButton#primary:pressed{background:#c2c3c4;}
QPushButton#primary:disabled{background:#25262a;color:#a6a7a9;border-color:#303136;}
QLineEdit{border:1px solid #343539;background:#121315;border-radius:8px;
    padding:9px 11px;min-height:20px;selection-background-color:#eee;selection-color:#111;}
QLineEdit:focus{border-color:#eee;}
QLineEdit:disabled{color:#909195;}
QScrollArea{border:0;}
QPlainTextEdit{border:1px solid #2d2e33;background:#121315;color:#fafaf9;padding:12px;border-radius:8px;}
QScrollBar:vertical{background:#101113;width:10px;border:0;}
QScrollBar::handle:vertical{background:#36373b;min-height:35px;border-radius:5px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}
"""

def line(text='',style='',wrap=False):
    a=QLabel(text)
    a.setTextFormat(Qt.TextFormat.PlainText)
    if style:a.setObjectName(style)
    if wrap:
        a.setWordWrap(True)
        a.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
    return a

def rule():
    f=QFrame();f.setObjectName('bar');return f

def button(text,slot,kind=''):
    p=QPushButton(text)
    if kind:p.setObjectName(kind)
    p.setCursor(Qt.CursorShape.PointingHandCursor)
    p.clicked.connect(lambda _:slot())
    return p

def field(hint):
    x=QLineEdit()
    x.setPlaceholderText(hint);x.setAccessibleName(hint)
    return x

def row(space=9):
    q=QHBoxLayout();q.setSpacing(space);return q

def choose_folder(parent,holder,name):
    base=holder.text() or str(Path.home())
    result=QFileDialog.getExistingDirectory(parent,name,base)
    if result:holder.setText(str(Path(result)))

def selector(parent,values,change):
    group=QButtonGroup(parent)
    w=row(8)
    for i,name in enumerate(values):
        b=button(name,lambda:None,'segment');b.setCheckable(True)
        group.addButton(b,i);w.addWidget(b,1)
    group.idClicked.connect(change)
    return w,group

def key_for(name):
    safe=re.sub('[^0-9a-z]+','',name.lower())[:52] or 'sample'
    return 'local.reader.'+('app' if safe[0].isdigit() else '')+safe

class Mark(QWidget):
    """A simple page symbol for the current input mode."""
    def __init__(self):
        super().__init__()
        self.setFixedSize(46,50)
        self.mode=1
    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor('#f2f2f2'),1.7))
        for a,b,c,d in [(6,4,27,4),(27,4,39,16),(39,16,39,46),(39,46,6,46),(6,46,6,4),(27,4,27,16),(27,16,39,16)]:p.drawLine(a,b,c,d)
        if self.mode==1:
            for y,end in [(23,32),(29,32),(35,25)]:p.drawLine(13,y,end,y)
        elif self.mode==0:
            p.drawPoint(22,21);p.drawLine(19,27,22,27);p.drawLine(22,27,22,36);p.drawLine(18,36,26,36)
        else:
            for x in (14,22,30):
                for y in (23,29,35):
                    if x+y not in (43,57):p.drawRect(x-1,y-1,2,2)
        p.end()

class Output(QDialog):
    def __init__(self,parent,program,path,mode,text):
        super().__init__(parent)
        self.setWindowTitle('Test result · nu_ File Apps')
        self.resize(614,520);self.setMinimumSize(420,360)
        layout=QVBoxLayout(self);layout.setContentsMargins(25,23,25,22);layout.setSpacing(13)
        layout.addWidget(line('REFERENCE VM   /   '+mode.upper(),'cap'))
        layout.addWidget(line(program.name,'title',True))
        layout.addWidget(line('Input   /   '+path.name,'sub',True))
        self.output=QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlainText(text or 'Program completed without printed output.')
        self.output.setAccessibleName('Program output')
        layout.addWidget(self.output,1)
        footer=row()
        footer.addWidget(line(f'{len(text.encode()):,} output bytes','sub'),1)
        footer.addWidget(button('Done',self.accept,'primary'))
        layout.addLayout(footer)

def test_program(source,path,mode):
    exe=Path(sys.executable)
    if os.name=='nt' and exe.name.lower()=='pythonw.exe':exe=exe.with_name('python.exe')
    proc=subprocess.run([exe,'-IB','-X','utf8',HERE/'try_file.py',mode,source,path],stdin=subprocess.DEVNULL,
                        capture_output=True,timeout=22,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:out=json.loads(proc.stdout)
    except ValueError:raise ValueError('Check your program, file and input mode.') from None
    if proc.returncode or 'text' not in out:raise ValueError(out.get('error','Program stopped.'))
    return out

class Job(QThread):
    def __init__(self,*args,preview=False,**kwargs):
        super().__init__()
        self.preview=preview;self.args=args;self.kwargs=kwargs
    def run(self):
        try:
            self.data=(test_program if self.preview else reader.build)(*self.args,**self.kwargs)
        except (ValueError,OSError,EOFError,subprocess.SubprocessError) as e:
            self.data=str(e).replace('\r',' ').replace('\n',' ')[:255]
        except Exception:
            self.data='Build stopped. Check the program and the installed build tools.'

class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('nu_ File Apps')
        self.setMinimumSize(825,570);self.resize(958,715)
        self.setAcceptDrops(True)
        self.setStyleSheet(STYLE)
        self.setWindowIcon(QIcon(str(reader.ROOT/'launcher/nu.ico')))
        self.sheet=reader.nu.Session(reader.nu.unpack(reader.nu.compile_text((HERE/'Modes.nu').read_text('utf8'),{})))
        self.program=None;self.job=None;self.result=None;self.digest=None;self.popup=None
        self.last_folder=Path.home()/'Documents'
        if not self.last_folder.is_dir():self.last_folder=Path.home()
        self.samples=[self.sheet.event(mode,0) for mode in range(3)]
        self.targets=[self.sheet.event(0,t)[6] for t in range(2)]
        base=row(0);base.setContentsMargins(0,0,0,0);self.setLayout(base)
        self.side=QFrame();self.side.setObjectName('sidebar');self.side.setFixedWidth(236)
        side=QVBoxLayout(self.side);side.setContentsMargins(22,22,22,23);side.setSpacing(6)
        side.addWidget(line('nu_','brand'));side.addWidget(line('File Apps'))
        side.addSpacing(25);side.addWidget(rule());side.addSpacing(20)
        side.addWidget(line('EXAMPLES','cap'));side.addSpacing(5)
        self.sample_buttons=[]
        for i,sample in enumerate(self.samples):
            b=button(sample[4]+'.nu',lambda i=i:self.example(i),'example')
            b.setCheckable(True);b.setToolTip(sample[2])
            self.sample_buttons.append(b);side.addWidget(b)
        side.addSpacing(12)
        self.open_examples=button('Examples folder',lambda:self.show_folder(HERE/'examples'))
        side.addWidget(self.open_examples)
        side.addSpacing(15)
        side.addWidget(rule());side.addSpacing(12)
        side.addWidget(line('PREVIEW','cap'));side.addSpacing(3)
        side.addWidget(line('Run a trusted program on one local file before you export.','sub',True))
        side.addSpacing(6)
        self.preview=button('Try a file…',self.pick_sample)
        side.addWidget(self.preview)
        side.addStretch(1)
        self.extra=QFrame();self.extra.setObjectName('sidebar')
        tips=QVBoxLayout(self.extra);tips.setContentsMargins(0,0,0,0);tips.setSpacing(6)
        tips.addWidget(rule());tips.addSpacing(13)
        tips.addWidget(line('ONE FILE AT A TIME','cap'));tips.addSpacing(3)
        tips.addWidget(line('Read ordinary files or verified nu_ copies. Originals stay unchanged.','sub',True))
        side.addWidget(self.extra)
        base.addWidget(self.side)
        area=QScrollArea();area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        base.addWidget(area,1)
        self.form=QWidget();area.setWidget(self.form)
        v=QVBoxLayout(self.form);v.setContentsMargins(34,30,34,27);v.setSpacing(9)
        top=row(18);top.addWidget(line('Build a reader','title'),1)
        self.mark=Mark();top.addWidget(self.mark)
        v.addLayout(top);v.addSpacing(5)
        v.addWidget(line('PROGRAM','cap'))
        src=row()
        self.name=field('Choose a program or drop it here')
        self.name.setReadOnly(True)
        self.browse=button('Browse…',self.pick)
        src.addWidget(self.name,1);src.addWidget(self.browse)
        v.addLayout(src)
        self.title=field('Application title');self.title.setMaxLength(52)
        names=row();names.addWidget(line('App name','sub'));names.addWidget(self.title,1)
        v.addLayout(names);v.addSpacing(9)
        mid=row();mid.addWidget(line('READ AS','cap'),1);self.ceiling=line('','sub');mid.addWidget(self.ceiling);v.addLayout(mid)
        modes,self.modes=selector(self,[s[1] for s in self.samples],lambda _:self.refresh())
        v.addLayout(modes)
        self.mode_copy=line('','sub',True)
        self.mode_copy.setMinimumHeight(36);v.addWidget(self.mode_copy)
        v.addSpacing(7)
        v.addWidget(line('EXPORT TO','cap'))
        targets,self.systems=selector(self,self.targets,lambda _:self.refresh())
        v.addLayout(targets)
        self.android=QWidget()
        opt=QVBoxLayout(self.android);opt.setContentsMargins(0,0,0,0);opt.setSpacing(7)
        self.identifier=field('com.example.reader')
        self.sdk=field('Android SDK folder')
        self.sdk.setText(os.environ.get('ANDROID_HOME') or os.environ.get('ANDROID_SDK_ROOT') or '')
        self.jdk=field('JDK 17 folder');self.jdk.setText(os.environ.get('JAVA_HOME') or '')
        for desc,item in [('App ID',self.identifier),('SDK 35',self.sdk),('JDK 17',self.jdk)]:
            l=row();label=line(desc,'sub');label.setFixedWidth(70);l.addWidget(label);l.addWidget(item,1)
            if item!=self.identifier:
                l.addWidget(button('Browse…',lambda item=item:choose_folder(self,item,item.placeholderText())))
            opt.addLayout(l)
        v.addWidget(self.android)
        self.target_copy=line('','sub',True);self.target_copy.setMinimumHeight(36);v.addWidget(self.target_copy)
        v.addStretch(1);v.addSpacing(6);v.addWidget(rule());v.addSpacing(6)
        self.resultline=line('','hint',True);self.resultline.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(self.resultline)
        actions=row()
        self.status=line('','status',True)
        self.reveal=button('Show folder',lambda:self.show_folder(self.result.parent))
        self.clip=button('Copy hash',self.copy)
        self.go=button('Build',self.build,'primary')
        actions.addWidget(self.status,1);actions.addWidget(self.clip);actions.addWidget(self.reveal);actions.addWidget(self.go)
        v.addLayout(actions)
        self.title.textEdited.connect(self.edited)
        for f in [self.jdk,self.sdk,self.identifier]:f.textChanged.connect(self.refresh)
        self.systems.button(0 if sys.platform=='win32' else 1).setChecked(True)
        if sys.platform!='win32':self.systems.button(0).setEnabled(False)
        self.example(1)
        self.sample_buttons[1].setFocus()

    def resizeEvent(self,event):
        if hasattr(self,'extra'):self.extra.setVisible(self.height()>=690)
        super().resizeEvent(event)

    def example(self,key):
        self.modes.button(key).setChecked(True)
        self.open_source(HERE/'examples'/(self.samples[key][4]+'.nu'))

    def open_source(self,path):
        if self.job is not None:return
        if str(path).startswith(('\\\\','//')):
            self.notice('Choose a local program.',True);return
        if path.suffix.lower() not in reader.EXTENSIONS:
            self.notice('Choose .nu, .nub or .nuapp.',True);return
        self.program=path
        self.name.setText(path.name);self.name.setToolTip(str(path))
        clean=''.join(c if c.isalnum() or c in ' ._-+' else '_' for c in path.stem)[:52]
        self.title.setText(clean)
        self.identifier.setText(key_for(clean))
        for i,b in enumerate(self.sample_buttons):
            b.setChecked(path==HERE/'examples'/b.text())
        self.refresh()

    def pick(self):
        chosen,_=QFileDialog.getOpenFileName(self,'Choose a nu_ program',str(self.last_folder),
                                             'nu_ program (*.nu *.nub *.nuapp)')
        if chosen:
            p=Path(chosen);self.last_folder=p.parent
            self.open_source(p)

    def dragEnterEvent(self,e):
        if self.job is not None:return
        urls=e.mimeData().urls()
        if len(urls)==1 and urls[0].isLocalFile() and Path(urls[0].toLocalFile()).suffix.lower() in reader.EXTENSIONS:
            e.acceptProposedAction()

    def dropEvent(self,e):
        if self.job is not None:return
        urls=e.mimeData().urls()
        if len(urls)==1 and urls[0].isLocalFile():
            self.open_source(Path(urls[0].toLocalFile()));e.acceptProposedAction()

    def edited(self,name):
        if not self.identifier.isModified():self.identifier.setText(key_for(name))
        self.refresh()

    def notice(self,word,warn=False):
        self.resultline.setText(word)
        self.resultline.setToolTip('')
        self.resultline.setObjectName('warning' if warn else 'hint')
        self.resultline.style().unpolish(self.resultline)
        self.resultline.style().polish(self.resultline)
        self.resultline.setVisible(bool(word))

    def refresh(self,*_):
        if self.job is not None:return
        mode=self.modes.checkedId();android=self.systems.checkedId()
        if mode<0 or android<0:return
        data=self.sheet.event(mode,android)
        self.mode,self.suffix=data[0],data[5]
        self.mode_copy.setText(data[2]);self.ceiling.setText('Up to '+data[3])
        self.android.setVisible(bool(android))
        self.target_copy.setText(data[8])
        self.go.setText(data[7])
        self.mark.mode=mode;self.mark.update()
        self.result=None;self.digest=None
        self.reveal.hide();self.clip.hide();self.notice('')
        self.go.setEnabled(False)
        self.preview.setEnabled(False)
        if self.program is None:self.status.setText('Choose a program.');return
        for i,sample in enumerate(self.samples):
            if self.program==HERE/'examples'/(sample[4]+'.nu') and i!=mode:
                self.status.setText('Select '+sample[1]+' for '+sample[4]+'.nu.');return
        self.preview.setEnabled(True)
        try:reader.label(self.title.text())
        except ValueError:
            self.status.setText('Use a name with letters or numbers.');return
        if android and not (self.sdk.text().strip() and self.jdk.text().strip()):
            self.status.setText('Choose the Android SDK and JDK folders.');return
        if android and (not re.fullmatch(r'[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*){2,7}',self.identifier.text().strip()) or
                        self.identifier.text().strip().startswith(('art.nu.','android.','com.android.'))):
            self.status.setText('Use your own ID, such as com.example.reader.');return
        self.status.setText('Ready to export  ·  '+self.title.text().strip()+self.suffix)
        self.go.setEnabled(True)

    def pick_sample(self):
        if self.job is not None or not self.preview.isEnabled():return
        base=HERE/'examples' if self.program.parent==HERE/'examples' else self.last_folder
        f,_=QFileDialog.getOpenFileName(self,'Choose test input for '+self.program.name,str(base),'All files (*)')
        if f:self.test(Path(f))

    def test(self,path):
        if self.job is not None or not self.preview.isEnabled():return
        self.notice('');self.status.setText('Reading one file locally…')
        self.form.setEnabled(False);self.side.setEnabled(False)
        self.job=Job(self.program,path,mode=self.mode,preview=True)
        self.job.finished.connect(self.finished)
        self.job.start()

    def build(self):
        if self.job is not None or not self.go.isEnabled():return
        name=self.title.text().strip()+self.suffix
        kind='Windows application (*.exe)' if self.suffix=='.exe' else 'Android application (*.apk)'
        target,_=QFileDialog.getSaveFileName(self,'Save as a new application',str(self.last_folder/name),kind,
                       options=QFileDialog.Option.DontConfirmOverwrite)
        if target:
            dest=Path(target)
            if not dest.suffix:dest=dest.with_name(dest.name+self.suffix)
            self.export(dest)

    def export(self,dest):
        if self.job is not None or not self.go.isEnabled():return
        if dest.suffix.lower()!=self.suffix:
            self.notice('Choose a new '+self.suffix+' file.',True);return
        if os.path.lexists(dest):
            self.notice('This file already exists. Choose a new name.',True);return
        self.last_folder=dest.parent
        self.status.setText('Building and checking the output…')
        self.notice('');self.reveal.hide();self.clip.hide()
        self.result=None;self.digest=None
        self.form.setEnabled(False);self.side.setEnabled(False)
        options={}
        if self.suffix=='.apk':
            options=dict(identifier=self.identifier.text().strip(),version=1,test=True,
                         android_sdk=self.sdk.text().strip(),jdk=self.jdk.text().strip())
        self.job=Job(self.program,dest,mode=self.mode,title=self.title.text(),**options)
        self.job.finished.connect(self.finished)
        self.job.start()

    def finished(self):
        worker=self.job
        self.job=None;self.form.setEnabled(True);self.side.setEnabled(True)
        worker.deleteLater()
        data=worker.data
        if worker.preview:
            if isinstance(data,str):
                self.status.setText('Test stopped.')
                self.notice(data,True);return
            self.status.setText('Test complete.')
            if self.popup is not None:self.popup.deleteLater()
            self.popup=Output(self,*worker.args,self.mode,data['text'])
            self.popup.open()
            return
        if isinstance(data,str):
            self.status.setText('No app exported.')
            self.notice(data,True);return
        self.result=worker.args[1]
        self.digest=data['sha256']
        self.status.setText('Verified')
        self.notice(f'{self.result.name}   /   {data["size"]:,} bytes')
        self.resultline.setToolTip(str(self.result))
        self.reveal.show();self.clip.show()

    def copy(self):
        if self.digest:
            QApplication.clipboard().setText(self.digest)
            self.status.setText('SHA-256 copied')

    def show_folder(self,path):
        if not path.is_dir() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.notice('Folder unavailable.',True)

    def closeEvent(self,e):
        if self.job is None:return super().closeEvent(e)
        e.ignore()
        self.status.setText('Wait for the current task before closing.')

def application():
    app=QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName('nu_ File Apps')
    app.setStyle('Fusion')
    fid=QFontDatabase.addApplicationFont(str(reader.ROOT/'sdk/fonts/NuMono-Regular.ttf'))
    names=QFontDatabase.applicationFontFamilies(fid)
    if names:app.setFont(QFont(names[0]))
    return app

if __name__=='__main__':
    app=application()
    window=Window()
    window.show()
    sys.exit(app.exec())
