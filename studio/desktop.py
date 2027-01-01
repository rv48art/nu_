"""nu_ OS workspace and Studio for the Xfce session."""
import sys
import json
from dataclasses import replace
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT),str(ROOT.parent/'sdk')]
from actions import launch
from line_icons import PATHS
import system_info
import documents
import recipes
import os
from PySide6.QtCore import Qt, QProcess, QTimer, QSize, QRectF, QSignalBlocker
from PySide6.QtGui import (QColor, QPainter, QPainterPath, QPen, QLinearGradient,
                           QRadialGradient, QPixmap, QIcon, QFont, QShortcut, QKeySequence, QFontDatabase, QTextCursor)
from PySide6.QtWidgets import *
from PySide6.QtSvg import QSvgRenderer
import nu_language as nu

from appearance import Appearance, Palette, UI_FAMILY, config_path, mix
from PySide6.QtGui import QSyntaxHighlighter, QTextCharFormat

CENTER = Qt.AlignmentFlag.AlignCenter
ICONS = {
 **PATHS,
 'Desktop':'M8 9H28V29H8ZM36 9H56V29H36ZM8 37H28V55H8ZM36 37H56V55H36Z',
 'Create':'M10 44L43 11Q47 7 51 11L54 14Q58 18 54 22L21 55L7 58Z M37 17L48 28 M10 44L21 55 M14 13L14 25 M8 19L20 19',
 'Games':'M16 17Q9 17 7 31L4 48Q3 55 11 54L23 43H41L53 54Q61 55 60 48L57 31Q55 17 48 17Z M15 30H27 M21 24V36 M41 32H42 M48 26H49',
 'NuFiles':'M12 9H38L52 23V55H12Z M38 9V23H52 M22 34H41 M22 43H35',
 'Studio':'M24 16L7 32L24 48 M40 16L57 32L40 48 M36 9L28 55',
 'Symbols':'M32 6L58 52H6Z M32 22A15 15 0 1 1 31.99 22',
 'Library':'M6 17H25L31 23H58V52H6Z M8 31H56',
 'Run':'M17 8L55 32L17 56Z'
}
def icon(name, color, size=36):
    if name in ICONS:
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><path d="{ICONS[name]}" stroke="{color}" stroke-width="4" fill="none" stroke-linejoin="round" stroke-linecap="round"/></svg>'
    else:
        svg = nu.glyph(name).replace('black',color).replace('white','none')
    pix=QPixmap(size*2,size*2)
    pix.fill(Qt.GlobalColor.transparent)
    p=QPainter(pix)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    return QIcon(pix)

def label(text,size=15,tone='text',weight=500):
    l=QLabel(text)
    l.setTextFormat(Qt.TextFormat.PlainText)
    l.setProperty('tone',tone)
    l.setStyleSheet(f'font-weight:{weight}; font-size:{size}px')
    return l

def button(text,fn,style='',symbol=None,size=25):
    b=QPushButton(text.replace('&','&&'))
    b.setObjectName(style)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(lambda _:fn())
    if symbol:
        b.setProperty('symbol',symbol)
        b.setIconSize(QSize(size,size))
    return b

def box(vertical=True,name='',padding=0,gap=10):
    frame=QFrame()
    frame.setObjectName(name)
    layout=(QVBoxLayout if vertical else QHBoxLayout)(frame)
    layout.setContentsMargins(padding,padding,padding,padding)
    layout.setSpacing(gap)
    return frame,layout

def scroll(grid):
    area=QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(grid)
    area.viewport().setAutoFillBackground(False)
    grid.setAutoFillBackground(False)
    return area

def wallpaper(palette):
    pix=QPixmap(1600,900)
    pix.fill(QColor(palette.base))
    return pix

class ColorSource(QSyntaxHighlighter):
    def __init__(self, editor, colours):
        super().__init__(editor.document())
        self.colours = colours
        self.face = 'Nu Symbols'

    def highlightBlock(self, text):
        word = text.strip().split(maxsplit=1)
        if not word:
            return
        start = text.index(word[0])
        comment = word[0].startswith('#')
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(self.colours.muted if comment else self.colours.text))
        fmt.setFontItalic(comment)
        if word[0] in nu.CURVES:
            fmt.setFontWeight(QFont.Weight.Bold)
        if len(word[0])==1 and word[0] in nu.TOKENS and ord(word[0])>=0xe000:
            font=QFont(self.face)
            font.setPixelSize(32)
            fmt.setFont(font)
            fmt.setForeground(QColor(self.colours.ui))
        self.setFormat(start, len(text) if comment else len(word[0]), fmt)


class PreviewBanner(QWidget):
    def __init__(self, desktop):
        super().__init__()
        self.desktop = desktop
        self.setMinimumHeight(140)
        self.setMaximumHeight(215)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 10, 10)
        p.setClipPath(path)
        # Crop the desktop wallpaper around its centre without stretching it.
        pix = self.desktop.bg
        scaled = pix.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding)
        p.drawPixmap((self.width()-scaled.width())//2, (self.height()-scaled.height())//2,
                     scaled.width(), scaled.height(), pix)
        p.setPen(QColor(self.desktop.colours.text))
        font = QFont(UI_FAMILY)
        font.setPixelSize(40)
        font.setWeight(QFont.Weight.Bold)
        p.setFont(font)
        p.drawText(self.rect().adjusted(25,0,-12,0), Qt.AlignmentFlag.AlignVCenter, 'nu_ OS')
        p.end()


class Desktop(QWidget):
    def __init__(self, settings_path=None):
        super().__init__()
        self.local_session = settings_path is None
        self.settings_path = Path(settings_path) if settings_path is not None else config_path()
        self.appearance = Appearance.load(self.settings_path)
        self.menu = recipes.workspace(system_info.LIVE)
        self.session, self.caption, self.secondary = self.menu.pop('session')
        self.dock = self.menu.pop('dock')
        self.quick = self.menu.pop('quick')
        if sys.platform=='win32': self.caption='Your Windows workspace'
        self.colours = Palette(self.appearance)
        self.setWindowTitle('nu_ OS   /   Workspace')
        self.setObjectName('workspace')
        self.setMinimumSize(760,520)
        self.resize(1280,760)
        self.bg=wallpaper(self.colours)
        self.current=None
        self.reader=None
        root=QVBoxLayout(self);root.setContentsMargins(0,0,0,0);root.setSpacing(0)
        bar,b=box(False,'bar',9,8)
        b.setContentsMargins(20,9,20,9)
        b.addWidget(label('nu_',26,'ui',800))
        b.addWidget(label('OS',16,'text',700));b.addSpacing(14)
        self.tabs=[]
        for i,name in enumerate(('Desktop','Studio','Symbols','Library','Appearance','System')):
            btn=button(name,lambda i=i:self.page(i),'flat')
            btn.setAccessibleName(name);btn.setToolTip(name)
            self.tabs.append(btn);b.addWidget(btn)
        b.addStretch()
        self.session_tag=label('●   '+self.session,13,'ui',600);b.addWidget(self.session_tag)
        b.addSpacing(8)
        self.clock=label('',14,'muted',600);b.addWidget(self.clock)
        for name,fn in [('Minimize',self.showMinimized),('Close',self.close)]:
            control=button('',fn,'flat',name,22)
            control.setFixedSize(32,34)
            control.setAccessibleName(name)
            control.setToolTip(name)
            b.addWidget(control)
        root.addWidget(bar)
        self.pages=QStackedWidget()
        root.addWidget(self.pages,1)
        self.home()
        self.studio()
        self.symbols()
        self.library()
        self.appearance_page()
        self.system_page()
        self.security_page()
        from guard_panel import GuardPanel
        self.antivirus=GuardPanel(self,box,button,label,scroll)
        self.tick()
        self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(1000)
        self.load(ROOT/'Programs/Signal.nu')
        self.page(0)
        for key,fn in [('Ctrl+Return',self.run),('Ctrl+S',self.save),('Ctrl+O',self.open_file),('Escape',lambda:self.page(0)),('Ctrl+,',lambda:self.page(4)),('F1',lambda:launch(self,'User guide')),('Ctrl+N',self.new),('Ctrl+Shift+S',self.build)]:
            s=QShortcut(QKeySequence(key),self);s.activated.connect(fn)
        self.splash=QLabel('nu_ OS',self)
        self.splash.setAlignment(CENTER)
        self.splash.setObjectName('splash')
        self.apply_appearance()
        self.splash.setGeometry(self.rect())
        QTimer.singleShot(220,self.splash.hide)

    def resizeEvent(self,e):
        if hasattr(self,'dock_buttons'):
            width=self.width()
            compact=width<990
            for btn,short in zip(self.tabs,('Home','Studio','Glyphs','Library','Theme','System')):
                btn.setText(short if compact else btn.accessibleName())
            self.session_tag.setVisible(not compact)
            self.clock.setVisible(width>=880)
            for btn in self.dock_buttons:
                btn.setText('' if width<1024 else '  '+btn.accessibleName())
        if hasattr(self,'insertions'):
            self.insertions.setVisible(self.width()>=1040 and self.height()>=690)
            self.strip.setVisible(self.height()>=620)
            self.file.setMaximumWidth(185 if self.width()>=960 else 96)
        if hasattr(self,'splash'):self.splash.setGeometry(self.rect())
        if hasattr(self,'symbol_columns') and self.symbol_columns != max(2,min(5,(self.width()-88)//211)):
            self.filter(self.search.text())
        if hasattr(self, 'strip'):
            self.refresh_strip()

    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform);p.drawPixmap(self.rect(),self.bg);p.end()

    def tick(self):
        now=datetime.now()
        self.clock.setText(now.strftime('%H:%M'))
        self.date.setText(now.strftime('%A, %d %B %Y'))

    def page(self,i):
        self.pages.setCurrentIndex(i)
        if i==5:
            self.refresh_system()
        if i==6:
            self.refresh_security()
        if i==7:
            self.antivirus.refresh()
        for j,t in enumerate(self.tabs):
            t.setObjectName('active' if (5 if i in (6,7) else i)==j else 'flat')
            t.style().unpolish(t);t.style().polish(t)

    def app_button(self, name, style='', size=22):
        return button('  '+name, lambda:launch(self,name),style,name,size)

    def open_oidar(self):
        from oidar_panel import Oidar
        Oidar(self).exec()

    def files(self):
        from file_panel import FilePanel
        view=FilePanel(self)
        try:view.exec()
        finally:view.deleteLater()

    def games(self,key=None):
        from game_panel import Arcade,Game
        view=Game(self,key) if key in ('yolk','globe') else Arcade(self)
        try:view.exec()
        finally:view.deleteLater()

    def create(self):
        from creator import Create
        view=Create(self)
        try:view.exec()
        finally:view.deleteLater()

    def ask(self):
        from assistant_panel import Assistant
        Assistant(self).exec()

    def home(self):
        w,v=box()
        v.setContentsMargins(36,24,36,22)
        v.addStretch(3)
        self.date=label('',17,'muted')
        v.addWidget(self.date)
        v.addWidget(label('nu_ OS',68,'text',800))
        v.addWidget(label(self.caption,16,'muted'))
        v.addSpacing(20)
        actions={'Studio':(lambda:self.page(1),'Studio'),'Oidar':(self.open_oidar,'Music & video'),
                 'nu_ Guard':(lambda:self.page(7),'Guard'),'Games':(self.games,'Games'),
                 'Create':(self.create,'Create'),'nu_ Files':(self.files,'NuFiles'),
                 'Firefox':(lambda:launch(self,'Browser'),'Browser')}
        for start in range(0,len(self.quick),4):
            line,h=box(False,gap=9)
            for name in self.quick[start:start+4]:
                fn,symbol=actions[name]
                b=button('  '+name,fn,'',symbol,22)
                b.setAccessibleName(name)
                h.addWidget(b)
            if start and self.secondary!='Browse symbols':
                h.addWidget(self.app_button(self.secondary,'primary',22))
            h.addStretch()
            v.addWidget(line)
        v.addStretch(4)
        line,h=box(False,gap=7)
        h.addWidget(button('Ask auku_',self.ask,'primary'))
        self.dock_buttons=[]
        for name in self.dock:
            b=self.app_button(name,'dock',21)
            self.dock_buttons.append(b)
            b.setAccessibleName(name)
            b.setToolTip(name)
            b.setMinimumWidth(54)
            b.setSizePolicy(QSizePolicy.Policy.Preferred,QSizePolicy.Policy.Fixed)
            h.addWidget(b)
        h.addStretch()
        v.addWidget(line)
        v.addSpacing(14)
        line,h=box(False)
        edition=system_info.read(system_info.RELEASE,'Open')
        platform='WINDOWS' if sys.platform=='win32' else edition.upper()+'    /    LINUX'
        h.addWidget(label(f'2.0 RC4    /    {platform} x86_64',12,'muted',600))
        h.addStretch()
        h.addWidget(label('F1   User guide',13,'muted'))
        v.addWidget(line)
        self.pages.addWidget(w)

    def system_page(self):
        v,h = self.panel('System','Windows tools and status' if sys.platform=='win32' else 'Linux tools and status')
        h.addWidget(button('Guard',lambda:self.page(7),'','Guard',20))
        h.addWidget(button('Security',lambda:self.page(6),'primary'))
        h.addWidget(self.app_button('User guide'))
        h.addWidget(self.app_button('Power'))
        region,cols=box(False,gap=18)
        side,stack=box(True,'inner',18,12)
        head,top=box(False)
        top.addWidget(label('THIS DEVICE',12,'muted',700))
        top.addStretch()
        top.addWidget(button('Refresh',self.refresh_system,'flat'))
        stack.addWidget(head)
        self.status_grid=QGridLayout()
        self.status_grid.setVerticalSpacing(15)
        self.status_grid.setHorizontalSpacing(18)
        stack.addLayout(self.status_grid)
        stack.addStretch()
        self.system_note=label('',13,'muted')
        self.system_note.setWordWrap(True)
        stack.addWidget(self.system_note)
        if system_info.LIVE:
            stack.addWidget(self.app_button('Install nu_ OS','primary'))
        cols.addWidget(side,5)
        tools,right=box(True,'',4,10)
        for title,items in self.menu.items():
            right.addWidget(label(title.upper(),12,'muted',700))
            grid=QGridLayout()
            grid.setSpacing(8)
            for i,name in enumerate(items):
                grid.addWidget(self.app_button(name,'tool',20),i//3,i%3)
            right.addLayout(grid)
        right.addWidget(label('DEVELOPMENT',12,'muted',700))
        line,bar=box(False)
        bar.addWidget(button('  SDK source',lambda:launch(self,'Tools'),'tool','Tools',20))
        bar.addWidget(button('  Symbol guide',lambda:launch(self,'Symbol guide'),'tool','Symbols',20))
        bar.addWidget(self.app_button('All apps','tool',20))
        right.addWidget(line)
        right.addStretch()
        cols.addWidget(tools,7)
        v.addWidget(scroll(region),1)

    def security_page(self):
        v,h=self.panel('Security','Local checks')
        h.addWidget(button('System',lambda:self.page(5),'flat'))
        h.addWidget(button('Guard',lambda:self.page(7),'','Guard',20))
        if not system_info.LIVE:
            h.addWidget(self.app_button('Updates'))
        self.guard_refresh=button('Refresh',self.refresh_security,'primary')
        h.addWidget(self.guard_refresh)
        self.guard=QProcess(self)
        self.guard.finished.connect(self.show_results)
        self.guard.errorOccurred.connect(self.guard_error)
        content,stack=box(True,'inner',22,14)
        top,title=box(False)
        title.addWidget(label('GUARD.NU',12,'ui',700))
        title.addStretch()
        self.guard_time=label('',13,'muted')
        title.addWidget(self.guard_time)
        stack.addWidget(top)
        self.guard_title=label('',21,'text',650)
        self.guard_title.setWordWrap(True)
        stack.addWidget(self.guard_title)
        stack.addSpacing(6)
        self.guard_grid=QGridLayout()
        self.guard_grid.setHorizontalSpacing(28)
        self.guard_grid.setVerticalSpacing(14)
        self.guard_grid.setColumnStretch(1,4)
        self.guard_grid.setColumnStretch(2,5)
        stack.addLayout(self.guard_grid)
        stack.addStretch()
        note=label('Use Windows Security to review protection and run a scan.' if sys.platform=='win32' else 'Run nu-verify in Terminal for a local check. On an installed system, run sudo nu-verify --strict for administrator checks.',14,'muted')
        note.setWordWrap(True)
        stack.addWidget(note)
        v.addWidget(scroll(content),1)

    def refresh_security(self):
        if self.guard.state()!=QProcess.ProcessState.NotRunning:return
        while self.guard_grid.count():
            old=self.guard_grid.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        self.guard_refresh.setEnabled(False)
        self.guard_time.setText('Reading local settings')
        self.guard_title.setText('Checking this session…')
        self.guard.start(sys.executable,['-IB',str(ROOT/'protection.py')])

    def guard_error(self,*_):
        self.guard_refresh.setEnabled(True)
        self.guard_time.setText('No result')
        self.guard_title.setText('Could not read the security settings.')

    def show_results(self,rc,status):
        if rc or status!=QProcess.ExitStatus.NormalExit:
            return self.guard_error()
        try:
            title,rows=json.loads(bytes(self.guard.readAllStandardOutput()))
            if not isinstance(title,str) or len(rows)!=9 or not all(
                isinstance(name,str) and type(ok)==bool and isinstance(detail,str)
                for name,ok,detail in rows):
                return self.guard_error()
        except (ValueError,TypeError):
            return self.guard_error()
        self.guard_refresh.setEnabled(True)
        self.guard_title.setText(title)
        self.guard_time.setText('Checked at '+datetime.now().strftime('%H:%M:%S'))
        for i,(name,ok,detail) in enumerate(rows):
            self.guard_grid.addWidget(label('PASS' if ok else 'REVIEW',13,'muted' if ok else 'ui',700),i,0)
            self.guard_grid.addWidget(label(name,15,'text',600),i,1)
            cell=label(detail,15,'muted')
            cell.setWordWrap(True)
            self.guard_grid.addWidget(cell,i,2)

    def refresh_system(self):
        while self.status_grid.count():
            old=self.status_grid.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        info=system_info.snapshot()
        self.system_note.setText(recipes.advice(system_info.LIVE,info))
        for i,(name,value) in enumerate(info.items()):
            self.status_grid.addWidget(label(name,14,'muted'),i,0)
            field=label(value,14,'text',600)
            field.setWordWrap(True)
            self.status_grid.addWidget(field,i,1)

    def panel(self,title,subtitle):
        w,outer=box(True,'',18)
        panel,v=box(True,'panel',18,12)
        outer.addWidget(panel)
        top,h=box(False)
        h.addWidget(label(title,26,'text',700));h.addSpacing(8)
        h.addWidget(label(subtitle,14,'muted'));h.addStretch()
        v.addWidget(top);self.pages.addWidget(w)
        return v,h

    def appearance_page(self):
        v, h = self.panel('Appearance', 'Colours for this session' if system_info.LIVE else 'Colours for this PC')
        h.addWidget(button('Restore defaults', self.restore_defaults))
        area, columns = box(False, gap=28)
        controls, left = box(padding=10, gap=12)
        left.addWidget(label('Background', 19, weight=600))
        modes, row = box(False)
        self.modes = {}
        for mode in ('black','white'):
            b = button(mode.title(), lambda mode=mode: self.set_mode(mode))
            b.setCheckable(True)
            b.setMinimumHeight(44)
            self.modes[mode] = b
            row.addWidget(b)
        left.addWidget(modes)
        self.swatches, self.fields = {}, {}
        for key, title, detail in [('text', 'Text colour', 'Labels, source code and output'),
                                   ('ui', 'UI colour', 'Buttons, icons, glyphs and selection')]:
            left.addSpacing(10)
            left.addWidget(label(title, 19, weight=600))
            left.addWidget(label(detail, 14, 'muted'))
            line, row = box(False)
            swatch = button('  Choose…', lambda key=key: self.pick_colour(key))
            swatch.setAccessibleName('Choose ' + title.lower())
            swatch.setIconSize(QSize(26,22))
            row.addWidget(swatch, 1)
            field = QLineEdit()
            field.setProperty('hex', True)
            field.setMaxLength(16)
            field.setAccessibleName(title + ' hex value')
            field.setToolTip('Enter six hex digits and press Enter')
            field.editingFinished.connect(lambda key=key: self.commit_hex(key))
            row.addWidget(field, 1)
            left.addWidget(line)
            self.swatches[key] = swatch
            self.fields[key] = field
        left.addStretch()
        self.notice = label('', 14, 'muted')
        self.notice.setWordWrap(True)
        self.notice.setMinimumHeight(44)
        left.addWidget(self.notice)
        columns.addWidget(controls, 5)
        preview, right = box(True, 'inner', 20, 15)
        right.addWidget(label('LIVE PREVIEW', 12, 'muted', 700))
        self.banner = PreviewBanner(self)
        right.addWidget(self.banner, 2)
        row, line = box(False)
        line.addWidget(label('Signal.nu', 18, weight=600))
        line.addStretch()
        line.addWidget(button('  Open Studio', lambda: self.page(1), 'primary', 'Studio'))
        right.addWidget(row)
        sample, code = box(False, gap=14)
        code.addWidget(label('push 7\narc:relu-square\nprint\nhalt', 16))
        code.addStretch()
        code.addWidget(label('→', 21, 'muted'))
        code.addWidget(label('49', 26, weight=600))
        right.addWidget(sample)
        glyphs, strip = box(False, gap=12)
        self.preview_icons = []
        for name in nu.CURVES:
            tile = QLabel()
            tile.setToolTip(name)
            strip.addWidget(tile)
            self.preview_icons.append((tile, name))
        strip.addStretch()
        right.addWidget(glyphs)
        columns.addWidget(preview, 6)
        v.addWidget(scroll(area), 1)

    def set_mode(self, mode):
        self.change_appearance(self.appearance.with_mode(mode))

    def set_colour(self, key, value):
        if key not in ('ui', 'text'):
            raise ValueError('Unknown colour')
        self.change_appearance(replace(self.appearance, **{key: value}))

    def restore_defaults(self):
        self.change_appearance(Appearance())

    def commit_hex(self, key):
        field = self.fields[key]
        if not field.isModified():
            return
        try:
            self.set_colour(key, field.text())
        except ValueError as exc:
            field.setText(getattr(self.appearance, key))
            self.notice.setText(str(exc))

    def pick_colour(self, key):
        colour = QColorDialog.getColor(QColor(getattr(self.appearance, key)), self,
                                       'Choose text colour' if key == 'text' else 'Choose UI colour')
        if colour.isValid():
            self.set_colour(key, colour.name())

    def change_appearance(self, value):
        before = self.appearance
        self.appearance = value
        self.colours = Palette(value)
        if value.mode != before.mode:
            self.bg = wallpaper(self.colours)
        self.apply_appearance()
        try:
            value.save(self.settings_path)
            if self.local_session and sys.platform == 'linux':
                from PySide6.QtCore import QProcess
                QProcess.startDetached('/usr/local/bin/nu-theme',[value.mode])
        except OSError:
            self.notice.setText('Could not save your colours. They apply to this window only.')

    def apply_appearance(self):
        c = self.colours
        self.setUpdatesEnabled(False)
        block_editor = QSignalBlocker(self.editor)
        try:
            for mode, b in self.modes.items():
                active = self.appearance.mode == mode
                b.setObjectName('active' if active else '')
                b.setChecked(active)
                b.setText(('✓   ' if active else '') + mode.title())
            for key, field in self.fields.items():
                value = getattr(self.appearance, key)
                field.setText(value)
                swatch = QPixmap(52, 44)
                swatch.fill(Qt.GlobalColor.transparent)
                painter = QPainter(swatch)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.setBrush(QColor(value))
                painter.setPen(QPen(QColor(c.handle), 2))
                painter.drawRoundedRect(QRectF(1,1,50,42), 9, 9)
                painter.end()
                self.swatches[key].setIcon(QIcon(swatch))
            self.setStyleSheet(c.stylesheet())
            self.setWindowIcon(icon('Symbols', c.ui))
            for b in self.findChildren(QPushButton):
                name = b.property('symbol')
                if name:
                    tint = c.on_ui if b.objectName() == 'primary' else c.ui
                    b.setIcon(icon(name, tint, b.iconSize().width()))
            for tile, name in self.preview_icons:
                tile.setPixmap(icon(name, c.ui).pixmap(38,38))
            self.highlight.colours = c
            self.highlight.rehighlight()
            self.refresh_strip()
            self.banner.update()
            adjusted = self.appearance.text != c.text or self.appearance.ui != c.ui
            self.notice.setText('Colours save automatically. Low contrast is adjusted for readability.'
                                if adjusted else 'Live changes last until shutdown.' if system_info.LIVE else 'Changes save automatically on this PC.')
        finally:
            block_editor.unblock()
            self.setUpdatesEnabled(True)

    def studio(self):
        v,h=self.panel('Studio','nu_ source')
        self.file=label('Signal.nu',15,'text',600);self.file.setMaximumWidth(185);h.addWidget(self.file)
        h.addSpacing(10)
        h.addWidget(button('Open',self.open_file))
        h.addWidget(button('Save',self.save))
        self.notation_menu=QMenu(self)
        self.notation_menu.addAction('Convert commands to glyphs',lambda:self.convert(True))
        self.notation_menu.addAction('Convert glyphs to names',lambda:self.convert(False))
        self.notation_menu.addSeparator()
        self.geometric_face=self.notation_menu.addAction('Geometric glyph shapes')
        self.geometric_face.setCheckable(True)
        self.geometric_face.toggled.connect(self.change_face)
        self.show_notation=button('Glyphs',lambda:None)
        self.show_notation.setMenu(self.notation_menu)
        self.show_notation.setToolTip('Convert notation or switch symbol shapes')
        h.addWidget(self.show_notation)
        h.addWidget(button('Build',self.build))
        h.addWidget(button('  Run',self.run,'primary','Run',20))
        area,cols=box(False,'',0,17)
        left,l=box()
        l.addWidget(label('SOURCE',12,'muted',700))
        self.editor=QPlainTextEdit()
        self.highlight=ColorSource(self.editor, self.colours)
        self.editor.setPlaceholderText('push 7\nsquare\nprint\nhalt')
        self.editor.textChanged.connect(self.edited)
        l.addWidget(self.editor)
        cols.addWidget(left,10)
        center,c=box()
        self.insertions=center
        c.addWidget(label('INSERT A SYMBOL',12,'muted',700))
        for name in nu.CURVES:
            btn=button('  '+name,lambda name=name:self.insert(name),'symbol',name,37)
            c.addWidget(btn)
        c.addStretch()
        c.addWidget(button('All 84 symbols   →',lambda:self.page(2)))
        cols.addWidget(center,6)
        right,r=box()
        output_line,output_row=box(False,gap=5)
        output_row.addWidget(label('OUTPUT',12,'muted',700))
        output_row.addStretch()
        self.file_btn=button('Read file',lambda:None)
        self.file_menu=QMenu(self)
        self.file_menu.addAction('File details',lambda:self.read_file('info'))
        self.file_menu.addAction('Text lines',lambda:self.read_file('lines'))
        self.file_menu.addAction('Binary bytes',lambda:self.read_file('bytes'))
        self.file_menu.addSeparator()
        self.file_menu.addAction('Open Read.nu example',lambda:self.load(ROOT.parent/'sdk/examples/Read.nu'))
        self.file_btn.setMenu(self.file_menu)
        self.file_btn.setToolTip('Run the current nu_ program on one selected file')
        output_row.addWidget(self.file_btn)
        r.addWidget(output_line)
        self.output=QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setObjectName('output')
        r.addWidget(self.output,1)
        stats,s=box(True,'inner',16,9)
        s.addWidget(label('PROGRAM SIZE',12,'muted',700))
        self.measure=label('—',22,'text',600);s.addWidget(self.measure)
        self.format=label('Ready',14,'text');s.addWidget(self.format)
        r.addWidget(stats);cols.addWidget(right,7)
        v.addWidget(area,1)
        self.strip,self.icons=box(False,'inner',8,7)
        self.strip.setFixedHeight(52)
        v.addWidget(self.strip)
        self.status=label('',13,'muted')
        v.addWidget(self.status)

    def change_face(self,alternate):
        self.highlight.face='Nu Geometry' if alternate else 'Nu Symbols'
        self.highlight.rehighlight()
        self.refresh_strip()

    def convert(self,glyphs):
        before=self.editor.toPlainText()
        text=nu.notation(before,glyphs)
        if text!=before:
            cursor=self.editor.textCursor()
            cursor.beginEditBlock()
            cursor.select(QTextCursor.SelectionType.Document)
            cursor.insertText(text)
            cursor.endEditBlock()
            cursor.movePosition(QTextCursor.MoveOperation.Start)
            self.editor.setTextCursor(cursor)
            self.status.setText('Notation converted   /   Ctrl + Z to undo   /   Ctrl + Enter to run')
        self.editor.setFocus()

    def refresh_strip(self):
        while self.icons.count():
            item=self.icons.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        self.icons.addWidget(label('GLYPHS   ',12,'muted',700))
        symbols=[line.split()[0] for line in self.editor.toPlainText().splitlines() if line.strip() and line.split()[0] in nu.TOKENS]
        count=min(24,max(5,(self.width()-250)//40))
        for name in symbols[:count]:
            if len(name)==1 and self.highlight.face=='Nu Geometry':
                name=next((k for k,v in nu.geo.PATTERNS.items() if v==nu.TOKENS[name]),name)
            tile=QLabel()
            tile.setPixmap(icon(name,self.colours.ui).pixmap(32,32))
            tile.setToolTip(name)
            self.icons.addWidget(tile)
        self.icons.addStretch()
        if len(symbols)>count:self.icons.addWidget(label(f'+{len(symbols)-count}',14,'muted'))

    def edited(self):
        self.refresh_strip()
        self.status.setText('Changes pending   ·   Ctrl + Enter to run')
        self.output.clear();self.measure.setText('—');self.format.setText('Ready')
        self.file.setText((self.current.name if self.current else 'Untitled.nu')+'  •')

    def symbols(self):
        v,h=self.panel('Symbols','59 commands  /  25 geometric aliases')
        self.search=QLineEdit();self.search.setPlaceholderText('Find a symbol')
        self.search.setMaximumWidth(245);h.addWidget(self.search)
        grid=QWidget();self.tiles=QGridLayout(grid);self.tiles.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.items=[]
        order=list(nu.CURVES)+list(nu.geo.PATTERNS)[::5]+list(nu.NAMES)[29:39]+list(nu.geo.PATTERNS)+list(nu.NAMES)
        for name in dict.fromkeys(order):
            b=button('  '+name,lambda name=name:self.insert(name),'symbol',name,38)
            b.setToolTip(f'Insert {name}   /   ID {nu.TOKENS[name]}')
            self.items.append((name,b))
        self.search.textChanged.connect(self.filter)
        self.filter('')
        v.addWidget(scroll(grid),1)
        v.addWidget(label('Select a symbol to insert it in Studio. Hover over a symbol to see its command ID.',14,'muted'))

    def filter(self,query):
        columns=max(2,min(5,(self.width()-88)//211))
        self.symbol_columns=columns
        for _,b in self.items:self.tiles.removeWidget(b);b.hide()
        i=0
        for name,b in self.items:
            if query.lower() in name.lower():
                self.tiles.addWidget(b,i//columns,i%columns);b.show();i+=1
        for col in range(5):self.tiles.setColumnStretch(col,1 if col<columns else 0)

    def insert(self,name):
        self.page(1)
        cursor=self.editor.textCursor()
        if not cursor.hasSelection() and cursor.positionInBlock():
            cursor.movePosition(cursor.MoveOperation.EndOfBlock)
            cursor.insertText('\n')
        op=nu.TOKENS[name]
        arg=' 0' if op in nu.vm.ARG else ''
        if op in (12,13,14):arg=' target'
        cursor.insertText(name+arg+('\n' if not cursor.atBlockEnd() else ''))
        self.editor.setTextCursor(cursor);self.editor.setFocus()

    def library(self):
        v,h=self.panel('Library','Programs written in nu_')
        h.addWidget(button('New program',self.new,'primary'))
        h.addWidget(button('Open file',self.open_file))
        h.addWidget(button('Projects',self.project_library))
        modes,bar=box(False,gap=8)
        self.groups=QStackedWidget()
        self.starter_button=button('Examples',lambda:self.show_group(0),'active')
        self.source_button=button('OS source',lambda:self.show_group(1),'flat')
        bar.addWidget(self.starter_button)
        bar.addWidget(self.source_button)
        bar.addStretch()
        self.group_note=label('Seven starter programs',13,'muted')
        bar.addWidget(self.group_note)
        v.addWidget(modes)
        v.addWidget(self.groups,1)
        examples={'Signal':('Square and average two sets of inputs','arc:relu-square'),
                  'Glyphs':('Run symbol code and convert it to names','triangle:horizontal'),
                  'Vector':('Calculate a three-dimensional dot product','wave:dot3-relu'),
                  'Orbit':('Count down with labels and a loop','ring:mean-relu'),
                  'Pulse':('Inspect compression across 32 repetitions','wave:sum3-relu'),
                  'Read':('Choose Read file to inspect a file or count its lines','index'),
                  'Bonus':('Preview and build a JavaScript game rule','add')}
        for folder,files in [(ROOT/'Programs',examples),(recipes.SYSTEM,recipes.PROGRAMS)]:
            layout,rows=box(gap=8)
            for name,(desc,sym) in files.items():
                path=(ROOT.parent/'sdk/examples' if name in ('Read','Bonus') else folder)/(name+'.nu')
                row,l=box(False,'inner',11)
                tile=button('  '+path.name,lambda p=path:self.load(p),'symbol',sym,34)
                tile.setMinimumWidth(204)
                l.addWidget(tile)
                l.addSpacing(8)
                note=label(desc,15,'muted')
                note.setWordWrap(True)
                l.addWidget(note,1)
                l.addWidget(button('Open in Studio',lambda p=path:self.load(p)))
                rows.addWidget(row)
            rows.addStretch()
            self.groups.addWidget(scroll(layout))

    def show_group(self,index):
        self.groups.setCurrentIndex(index)
        for i,b in enumerate((self.starter_button,self.source_button)):
            b.setObjectName('active' if i==index else 'flat')
            b.style().unpolish(b);b.style().polish(b)
        self.group_note.setText('Preview the OS code. Saving creates a personal copy.' if index else 'Seven starter programs')

    def confirm(self):
        if not self.editor.document().isModified():return True
        return QMessageBox.question(self,'Unsaved source','Discard unsaved edits?')==QMessageBox.StandardButton.Yes

    def closeEvent(self,event):
        if not self.confirm():event.ignore();return
        if self.reader is not None:
            self.reader.kill();self.reader.waitForFinished(2000)

    def new(self):
        if self.confirm():
            self.current=None;self.editor.clear();self.file.setText('Untitled.nu');self.page(1)

    def load(self,path,preview=False):
        if not self.confirm():return
        try:
            text=documents.read_source(path,2*nu.LIMIT)
            self.current=None if preview else path;self.editor.setPlainText(text)
            self.editor.document().setModified(False)
            self.file.setText(path.name);self.output.setPlaceholderText('Run to see output')
            self.status.setText('Preview   ·   Save writes a personal copy. Use Projects for a complete working copy.' if preview else 'Ctrl + Enter   Run        Ctrl + S   Save        Esc   Desktop')
            self.page(1)
        except Exception as e:self.error(e)

    def project_library(self):
        try:
            from project_browser import Projects
            win=Projects(self,getattr(self,'collection_location',None))
            try:
                win.exec()
                self.collection_location=win.folder
                if win.file:
                    self.load(win.file,preview=not win.meta['working'])
            finally:win.deleteLater()
        except Exception as e:self.error(e)

    def open_file(self):
        path,_=QFileDialog.getOpenFileName(self,'Open nu_ source',str(self.user_folder()),'nu_ source (*.nu *.nus)')
        if path:self.load(Path(path))

    def user_folder(self):
        directory = Path.home() / 'nu_'
        try:
            directory.mkdir(exist_ok=True,mode=0o700)
            return directory
        except OSError:
            return Path.home()

    def save(self):
        path,_=QFileDialog.getSaveFileName(self,'Save nu_ source',str(self.current if self.current and self.current.parent not in (ROOT/'Programs',recipes.SYSTEM,ROOT.parent/'sdk/examples') else self.user_folder()/self.file.text().split('  ')[0]),'nu_ source (*.nu *.nus)')
        if path:
            try:
                documents.replace_document(path,self.editor.toPlainText().encode('utf-8'))
                self.current=Path(path);self.file.setText(self.current.name)
                self.editor.document().setModified(False);self.status.setText('Source saved')
            except Exception as e:self.error(e)

    def read_file(self,mode,path=None):
        """Pass the selected document to a separate, bounded nu_ process."""
        if self.reader is not None:return
        source=self.editor.toPlainText()
        if source.startswith(('# @unit ','# @asset ')):
            self.status.setText('Use a nu_ event program to read a file. Choose the Read.nu example.');return
        if not path:path,_=QFileDialog.getOpenFileName(self,'Read one file with this nu_ program','','All files (*)')
        if not path:return
        if str(path).startswith(('\\\\','//')):
            self.status.setText('Select a local file.');return
        import tempfile
        work=tempfile.TemporaryDirectory(prefix='nu-event-')
        try:
            src=Path(work.name)/'Program.nu'
            src.write_text(source,'utf-8')
            proc=QProcess(self)
            self.reader=proc;self.file_btn.setEnabled(False)
            self.status.setText('Reading one file   ·   '+mode)
            self.output.clear()
            timer=QTimer(proc);timer.setSingleShot(True)
            def complete(code):
                if self.reader is not proc:return
                self.reader=None;timer.stop()
                msg=bytes(proc.readAllStandardError() if code else proc.readAllStandardOutput()).decode('utf8','replace')
                self.file_btn.setEnabled(True)
                work.cleanup();proc.deleteLater()
                if self.editor.toPlainText()!=source:return
                self.output.setPlainText(msg[:131072]+('\n… Output shortened' if len(msg)>131072 else '') or ('Read failed or timed out' if code else 'No printed values'))
                self.status.setText('Read stopped' if code else 'Read complete   /   '+mode+'   ·   '+Path(path).name)
            timer.timeout.connect(proc.kill)
            proc.finished.connect(lambda code,status:complete(code or int(status==QProcess.ExitStatus.CrashExit)))
            proc.errorOccurred.connect(lambda e:complete(1) if e==QProcess.ProcessError.FailedToStart else None)
            proc.start(sys.executable,['-IB','-X','utf8',str(ROOT.parent/'tools/nu.py'),'read',str(src),str(Path(path).absolute()),'--mode',mode])
            timer.start(90000)
        except Exception as e:
            self.reader=None;work.cleanup();self.file_btn.setEnabled(True);self.error(e)

    def engine_output(self):
        text=self.editor.toPlainText()
        if not text.startswith(('# @unit ','# @asset ')):return None
        import nu_unit,nu_asset,io
        from file_reader import ENGINE_EXT,ASSET_EXT
        if text.startswith('# @unit '):
            data=nu_unit.emit(text)
            target=text.split(None,4)[3]
            ext=ENGINE_EXT[target]
            preview=data[:65536].decode('utf-8-sig','replace')
        else:
            sink=io.BytesIO()
            target,length,digest=nu_asset.compile_stream(io.BytesIO(text.encode('utf8')),sink,limit=8<<20)
            data=sink.getvalue();ext=ASSET_EXT.get(target,'bin')
            preview='Resource   /   '+target+'\nSHA-256\n'+digest
        self.measure.setText(f'{len(data):,} B')
        self.format.setText('Target   /   '+target)
        self.output.setPlainText(preview)
        return data,ext

    def compile(self):
        raw=nu.compile_text(self.editor.toPlainText())
        blob=nu.optimized(raw)
        self.measure.setText(f'{len(raw)} → {len(blob)} B')
        self.format.setText(blob[:3].decode()+f'   ·   {100*(1-len(blob)/len(raw)):.0f}% smaller' if len(blob)<len(raw) else 'VM   ·   Original size')
        return blob

    def build(self):
        try:
            artifact=self.engine_output()
            if artifact is not None:
                data,ext=artifact
                file,_=QFileDialog.getSaveFileName(self,'Build engine source or asset',str(self.user_folder()/((self.current.stem if self.current else 'output')+'.'+ext)),f'Engine target (*.{ext})')
                if file:
                    if Path(file).suffix.lower()!='.'+ext:raise ValueError('Choose a .'+ext+' file')
                    from nu_file import output_file
                    with output_file(file) as out:out.write(data)
                    self.status.setText('Built .'+ext+'   /   No target code was run')
                return
            data=self.compile()
            file,_=QFileDialog.getSaveFileName(self,'Build nu_ program',str(self.user_folder()/((self.current.stem if self.current else 'program')+'.nub')),'nu_ executable (*.nub)')
            if file:
                documents.replace_document(file,data);self.status.setText('Program built')
        except Exception as e:self.error(e)

    def error(self,e):
        self.page(1);self.output.setPlainText(str(e) or type(e).__name__);self.status.setText('Check your program')

    def run(self):
        self.page(1)
        try:
            if self.engine_output() is not None:
                self.status.setText('Preview   ·   Build saves the target   ·   No target code was run');return
            if self.current==ROOT.parent/'sdk/examples/Read.nu':
                self.file_btn.showMenu();return
            blob=self.compile()
            values=nu.execute(blob,True)
            self.output.setPlainText('\n'.join(values) or 'No printed values')
            self.status.setText(f'Completed    /    Native C VM    /    {len(values)} outputs    ·    Ctrl + Enter to run again')
        except Exception as e:self.error(e)

def create_app():
    # Keep antialiasing neutral even on Windows displays configured for RGB subpixels.
    args = [sys.argv[0]]
    if sys.platform == 'win32' and not os.environ.get('QT_QPA_PLATFORM'):
        args.extend(['-platform', 'windows:fontengine=freetype'])
    app = QApplication(args)
    app.setStyle('Fusion')
    # Load the same bundled face on every platform, including portable Windows.
    mono = ROOT.parent / 'sdk/fonts/NuMono-Regular.ttf'
    face_id = QFontDatabase.addApplicationFont(str(mono))
    if face_id < 0 or UI_FAMILY not in QFontDatabase.applicationFontFamilies(face_id):
        raise RuntimeError(f'Could not load {UI_FAMILY} from {mono}')
    ui_font = QFont(UI_FAMILY)
    ui_font.setPixelSize(15)
    app.setFont(ui_font)
    for family in ('NuSymbols','NuGeometry'):
        QFontDatabase.addApplicationFont(str(ROOT.parent/'sdk/fonts'/(family+'.ttf')))
    return app


if __name__=='__main__':
    app=create_app()
    app.setApplicationName('nu_ OS')
    app.setDesktopFileName('nu-studio')
    window=Desktop()
    if len(sys.argv)>1:
        target=sys.argv[1]
        if target in ('--studio','--symbols','--library','--appearance','--system'):
            window.page(('--studio','--symbols','--library','--appearance','--system').index(target)+1)
        elif target in ('--oidar','--assistant'):
            QTimer.singleShot(240,window.open_oidar if target=='--oidar' else window.ask)
        elif target in ('--games','--yolk','--globe','--files','--create'):
            QTimer.singleShot(240,{'--games':window.games,'--yolk':lambda:window.games('yolk'),
                '--globe':lambda:window.games('globe'),'--files':window.files,'--create':window.create}[target])
        elif target=='--guard':
            window.page(7)
        elif not target.startswith('-'):
            window.load(Path(target))
    window.showMaximized()
    sys.exit(app.exec())
