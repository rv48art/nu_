# SPDX-License-Identifier: GPL-3.0-or-later
"""Native controls shared by the Windows and Linux builds."""
from __future__ import annotations

import threading

from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QKeySequence, QShortcut, QPainter
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QDialog, QFrame, QLineEdit,
                               QPlainTextEdit, QProgressBar, QScrollArea, QSizePolicy,
                               QStackedWidget, QWidget)
import compute as c
import hardware
import voice
from design import box, button, icon, line, text, Mark

STYLE = """
QComboBox, QSpinBox { background:#1b1b1d; color:#f2f2f3; border:1px solid #39393e;
   border-radius:9px; padding:8px 11px; selection-background-color:#39393e; selection-color:white }
QComboBox:hover,QSpinBox:hover,QComboBox:focus,QSpinBox:focus { border-color:#73737a }
QComboBox::drop-down{border:none;width:24px}
QComboBox QLineEdit { padding:0; border:none; background:transparent }
QComboBox QAbstractItemView {background:#171719;color:#f0f0f2;border:1px solid #414145;outline:0;
   selection-color:white; selection-background-color:#38383d;padding:5px}
QComboBox QAbstractItemView::item {padding:7px;min-height:21px}
QSpinBox:disabled,QComboBox:disabled{color:#88888e;border-color:#26262a}
QFrame#switch {background:#171719;border:1px solid #29292d;border-radius:13px}
QPushButton#section {background:transparent;color:#aaaab1;border-radius:9px;padding:8px 12px;font-size:13px}
QPushButton#section:hover {color:#eeeeef;background:#232326}
QPushButton#section:checked {background:#343438;color:white}
QPushButton#section:focus {border:1px solid #85858b}
QFrame#card {background:#161618;border:1px solid #29292e;border-radius:14px}
QLabel#value {font-size:15px;color:white}
QLabel#caption {font-size:12px;color:#b8b8bf}
QProgressBar {background:#343439;border:none;border-radius:3px;max-height:6px;min-height:6px}
QProgressBar::chunk{border:none;background:#dedee2;border-radius:3px}
QPlainTextEdit#review {background:#171719;border:1px solid #343438;border-radius:12px;
   font-family:"nu_ Mono";font-size:13px;padding:12px}
"""

class Choice(QComboBox):
    def paintEvent(self, ev):
        super().paintEvent(ev)
        p = QPainter(self)
        icon('down', '#b9b9bd' if self.isEnabled() else '#636365', 16).paint(
            p, self.width()-26, (self.height()-16)//2, 16, 16)
        p.end()


def combo(label):
    w = Choice()
    w.setAccessibleName(label)
    w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    w.setMinimumContentsLength(8)
    w.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    w.setMaxVisibleItems(10)
    return w


def select(w, value):
    w.setCurrentIndex(max(0, w.findData(value)))


def row(layout, caption, field, extra=None):
    line = box(False, gap=10)
    title = text(caption, 'status')
    title.setMinimumWidth(132)
    title.setBuddy(field)
    line.addWidget(title)
    line.addWidget(field, 1)
    if extra is not None:
        line.addWidget(extra)
    layout.addLayout(line)


def card(layout):
    shell = QFrame()
    shell.setObjectName('card')
    layout.addWidget(shell)
    return box(True, shell, (16,13,16,14), 7)


def meter(layout, name, free, total):
    desc = box(False)
    desc.addWidget(text(name, 'caption'))
    desc.addStretch()
    desc.addWidget(text(f'{free/1024:.1f} of {total/1024:.1f} GiB free', 'small'))
    layout.addLayout(desc)
    progress = QProgressBar()
    progress.setAccessibleName(name + ' used')
    progress.setRange(0, total)
    progress.setValue(max(0, total-free))
    progress.setTextVisible(False)
    layout.addWidget(progress)


def switch(layout, items, selected, callback):
    holder = QFrame()
    holder.setObjectName('switch')
    group = QButtonGroup(holder)
    strip = box(False, holder, (4,4,4,4), 4)
    for i, label in enumerate(items):
        b = button(label, None, 'section')
        b.setCheckable(True)
        group.addButton(b, i)
        b.setChecked(i == selected)
        strip.addWidget(b, 1)
    group.idClicked.connect(callback)
    layout.addWidget(holder)
    return group


def dimensions(dialog, width=660, height=660):
    dialog.setStyleSheet(STYLE)
    geo = (dialog.screen() or QApplication.primaryScreen()).availableGeometry()
    dialog.setMinimumSize(min(540, geo.width()-30), min(442, geo.height()-40))
    dialog.resize(min(width, geo.width()-34), min(height, geo.height()-58))


class Review(QDialog):
    def __init__(self, parent, outbound):
        super().__init__(parent)
        self.setWindowTitle('Review outgoing message')
        dimensions(self, 670, 590)
        layout = box(True, self, (25,23,25,22), 14)
        layout.addWidget(text('Review before sending', 'dialogTitle'))
        endpoint = outbound.endpoint
        details = card(layout)
        details.addWidget(text(endpoint.title + '   ·   ' + endpoint.model, 'value', True))
        dest = text('POST  ' + endpoint.chat_url, 'caption', True)
        dest.setTextInteractionFlags(Qt.TextSelectableByMouse)
        details.addWidget(dest)
        layout.addWidget(text('The provider receives this request and your session key if set. '
                              'Usage may cost money. No saved memories or earlier messages are included.', 'status', True))
        self.preview = QPlainTextEdit()
        self.preview.setAccessibleName('Exact JSON request body')
        self.preview.setObjectName('review')
        self.preview.setReadOnly(True)
        self.preview.setPlainText(outbound.body.decode('utf8'))
        layout.addWidget(self.preview, 1)
        bottom = box(False, gap=10)
        layout.addLayout(bottom)
        bottom.addWidget(text(f'{len(outbound.body):,} bytes  ·  This turn only', 'small'))
        bottom.addStretch()
        self.back = button('Keep editing', self.reject, 'model')
        self.send = button('Send once', self.accept, 'light', 'send')
        bottom.addWidget(self.back)
        bottom.addWidget(self.send)
        self.back.setFocus()


class Settings(QDialog):
    discovered = Signal(object)
    listed = Signal(int, object)

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle('Compute & devices')
        dimensions(self, 674, 715)
        self.prefs = c.local_settings(parent.data.get('compute'))
        self.endpoint = session = parent.endpoint
        self.last = getattr(parent, 'last_run', None)
        self.info = None
        self.net = None
        self.tick = 0
        self.tester = voice.Voice(self)
        layout = box(True, self, (24,20,24,18), 13)
        title = box(False, gap=12)
        layout.addLayout(title)
        title.addWidget(Mark(37))
        title.addWidget(text('Compute & devices', 'dialogTitle'))
        title.addStretch()
        self.refresh = button(' Refresh', self.scan, 'minor', 'refresh', 'Refresh hardware information')
        title.addWidget(self.refresh)
        self.tabs = switch(layout, ['Compute', 'Voice', 'Hardware'], 0, self.tab)
        self.pages = QStackedWidget()
        layout.addWidget(self.pages, 1)
        self.note = text('', 'status', True)
        self.note.setMinimumHeight(20)
        layout.addWidget(self.note)
        layout.addWidget(line())
        bottom = box(False, gap=10)
        layout.addLayout(bottom)
        self.reset = button('Use local defaults', self.defaults, 'minor')
        bottom.addWidget(self.reset)
        bottom.addStretch()
        self.back = button('Cancel', self.reject, 'model')
        self.apply = button('Apply', self.save, 'light')
        self.apply.setMinimumWidth(94)
        bottom.addWidget(self.back)
        bottom.addWidget(self.apply)
        general = self.page()
        self.route = switch(general, ['This computer', 'Cloud service', 'My server'], 0, self.route_changed)
        self.local_box = QWidget()
        self.remote_box = QWidget()
        general.addWidget(self.local_box)
        general.addWidget(self.remote_box)
        general.addStretch()
        self.local_ui(box(True, self.local_box, gap=12))
        self.remote_ui(box(True, self.remote_box, gap=11))
        self.voice_ui(self.page())
        self.details = self.page()
        self.discovered.connect(self.show_devices)
        self.listed.connect(self.show_models)
        self.tester.status.connect(self.note.setText)
        self.tester.activity.connect(lambda mode:self.play.setText(' Stop' if mode else ' Test speaker'))
        if session:
            self.route.button(1 if session.title in c.PROVIDERS else 2).setChecked(True)
        self.route_changed(self.route.checkedId())
        if session:
            if session.title in c.PROVIDERS:
                self.provider.setCurrentText(session.title)
            else:
                select(self.provider, session.protocol)
            self.server.setText(session.url)
            self.remote_model.setEditText(session.model)
            self.key.setText(session.key)
        self.scan()
        for i in range(3):
            QShortcut(QKeySequence('Alt+' + str(i+1)), self, activated=lambda j=i:self.tabs.button(j).click())

    def page(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        pad = QWidget()
        scroll.setWidget(pad)
        self.pages.addWidget(scroll)
        return box(True, pad, (1,4,10,5), 13)

    def tab(self, index):
        self.tester.stop()
        self.pages.setCurrentIndex(index)
        self.note.setText('')
        if index == 1:
            self.audio_list()

    def local_ui(self, area):
        self.summary = text('Checking this computer…', 'value', True)
        first = card(area)
        first.addWidget(self.summary)
        self.stats = text('', 'caption', True)
        first.addWidget(self.stats)
        self.device = combo('Processing device')
        for mode in range(3):
            self.device.addItem(c.policy(0, mode)[0], (mode, ''))
        select(self.device, (self.prefs['device'], ''))
        row(area, 'Processor', self.device)
        self.threads = combo('CPU threads')
        self.threads.addItem('Automatic', 0)
        for n in range(1, c.THREADS+1):
            self.threads.addItem(str(n), n)
        select(self.threads, self.prefs['threads'])
        row(area, 'CPU threads', self.threads, text('of ' + str(c.THREADS), 'small'))
        self.context = combo('Context budget')
        for size, name in zip(c.CONTEXTS, ['Light', 'Balanced', 'Extended']):
            self.context.addItem(f'{name}   ·   {size:,} tokens', size)
        select(self.context, self.prefs['context'])
        row(area, 'Context', self.context)
        self.keep = combo('Model retention in memory')
        for seconds in c.RETENTION:
            self.keep.addItem(f'{seconds // 60} minutes' if seconds else 'Unload after a reply', seconds)
        select(self.keep, self.prefs['keep'])
        row(area, 'Keep loaded', self.keep)
        self.hint = text('', 'small', True)
        area.addWidget(self.hint)
        self.device.currentIndexChanged.connect(self.device_hint)
        self.device_hint()

    def device_hint(self, *_):
        mode, key = self.device.currentData() or (0, '')
        self.keep.setEnabled(not key)
        if key:
            s = 'A separate local Ollama process uses this GPU and closes after each reply. A large model can also use system memory.'
        elif mode == 2:
            s = 'Request GPU offload from Ollama. The runtime can split the work or use CPU. Check the last result in Hardware.'
        elif mode == 1:
            s = 'Run on CPU. More context uses more memory. Choose a smaller model for quicker answers.'
        else:
            s = 'Ollama chooses local hardware. Smaller contexts use less memory. The token budget covers input and output.'
        if getattr(self.parent(), 'data', {}).get('model') == 'auku_:0.6b':
            s += ' The native Linux 0.6B runner uses CPU and its own context. GPU mode requires an Ollama copy.'
        self.hint.setText(s)

    def remote_ui(self, area):
        self.provider = combo('Provider or API protocol')
        row(area, 'Provider', self.provider)
        self.provider.currentIndexChanged.connect(self.provider_changed)
        self.server = QLineEdit()
        self.server.setAccessibleName('Server HTTPS address')
        self.server.setPlaceholderText('https://inference.example.org/v1')
        self.server.setMaxLength(280)
        row(area, 'Server', self.server)
        self.key = QLineEdit()
        self.key.setAccessibleName('Session API key')
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setMaxLength(2048)
        row(area, 'Session key', self.key)
        self.remote_model = combo('Remote model')
        self.remote_model.setEditable(True)
        self.remote_model.setInsertPolicy(QComboBox.NoInsert)
        self.remote_model.lineEdit().setMaxLength(150)
        self.remote_model.lineEdit().setPlaceholderText('Enter model name')
        self.fetch = button(' Get models', self.get_models, 'model', 'refresh')
        row(area, 'Model', self.remote_model, self.fetch)
        info = card(area)
        info.addWidget(text('Review every message', 'value'))
        self.explain = text('', 'caption', True)
        info.addWidget(self.explain)
        info.addWidget(text('Only the current prompt and focus instructions go to the server. '
                            'The provider may charge for use. Closing auku_ clears this connection.', 'small', True))
        self.server.textChanged.connect(self.host_changed)
        self.key.textChanged.connect(self.invalidate)

    def invalidate(self, *_):
        self.tick += 1
        if self.net:
            self.net.stop()
            self.net = None
        self.fetch.setEnabled(True)

    def host_changed(self, *_):
        self.key.clear()
        self.remote_model.clear()
        self.invalidate()

    def route_changed(self, index):
        if getattr(self, 'active_route', None) == index:
            return
        self.active_route = index
        self.invalidate()
        self.note.setText('')
        self.local_box.setVisible(index == 0)
        self.remote_box.setVisible(index != 0)
        self.provider.blockSignals(True)
        self.provider.clear()
        if index == 1:
            for name, (_, proto) in c.PROVIDERS.items():
                self.provider.addItem(name, proto)
        elif index == 2:
            for name, proto in c.PROTOCOLS.items():
                self.provider.addItem(name, proto)
        self.provider.blockSignals(False)
        self.provider_changed()

    def provider_changed(self, *_):
        self.host_changed()
        hosted = self.route.checkedId() == 1
        self.server.setReadOnly(hosted)
        name = self.provider.currentText()
        base = c.PROVIDERS[name][0] if hosted and name in c.PROVIDERS else ''
        self.server.setText(base)
        self.key.setPlaceholderText('Required · kept in memory' if hosted else 'Optional · kept in memory')
        self.remote_model.setEditText(c.DEFAULT_REMOTE if name == 'Ollama Cloud' else '')
        if name == 'Ollama Cloud':
            msg = 'Use a key from ollama.com/settings/keys. Get models reads the public catalogue without your key.'
        elif hosted:
            msg = 'Enter your ' + name + ' key. Get models sends it to the address shown. Choose a chat model supported by your account.'
        else:
            self.server.setPlaceholderText('https://server.example.org' + ('' if self.provider.currentData() == 'ollama' else '/v1'))
            msg = 'Use an HTTPS server you trust. Get models sends your key, if set, to the address above. You can also type a model name.'
        self.explain.setText(msg)

    def destination(self, listing=False):
        if self.route.checkedId() == 1:
            url, proto = c.PROVIDERS[self.provider.currentText()]
        else:
            url, proto = self.server.text().strip(), self.provider.currentData()
        key = '' if listing and url == c.CLOUD else self.key.text()
        model = c.DEFAULT_REMOTE if listing else self.remote_model.currentText().strip()
        dest = c.Endpoint(url, model, key, proto)
        if listing and dest.url == c.CLOUD:
            return dest
        return dest.ready()

    def get_models(self):
        self.invalidate()
        try:
            endpoint = self.destination(listing=True)
        except ValueError as exc:
            self.note.setText(str(exc))
            return
        self.fetch.setEnabled(False)
        self.note.setText('Requesting available models…')
        self.net = request = c.RemoteRequest()
        tick = self.tick
        def run():
            try:
                result = request.models(endpoint)
            except Exception as exc:
                result = c.failure(exc)
            try:
                self.listed.emit(tick, result)
            except RuntimeError:
                pass
        threading.Thread(target=run, daemon=True).start()

    def show_models(self, tick, result):
        if tick != self.tick:
            return
        self.fetch.setEnabled(True)
        self.net = None
        if isinstance(result, str) or not result:
            self.note.setText(result or 'No chat models were listed. Enter a model manually.')
            return
        current = self.remote_model.currentText()
        self.remote_model.clear()
        self.remote_model.addItems(result)
        if current in result:
            self.remote_model.setCurrentText(current)
        self.note.setText(f'{len(result)} models listed. Select a model or type its exact name.')

    def voice_ui(self, area):
        intro = card(area)
        intro.addWidget(text('Local voice', 'value'))
        intro.addWidget(text('Use the microphone beside the composer to dictate up to 30 seconds. '
                             'Text goes into a draft for you to review. Press Esc to discard it.', 'caption', True))
        self.audio = {}
        for direction, title in [('input', 'Microphone'), ('output', 'Speakers')]:
            field = self.audio[direction] = combo(title)
            row(area, title, field)
        self.play = button(' Test speaker', self.test_sound, 'model', 'sound')
        area.addWidget(self.play, 0, Qt.AlignLeft)
        area.addWidget(text('Use the speaker button under a reply to hear the first 2,400 characters. '
                            'Audio stays on this computer.', 'small', True))
        area.addWidget(text('Dictation uses the first installed Windows offline speech language.'
                            if hardware.WINDOWS else
                            'Linux uses espeak-ng for read-aloud. For dictation, install Python Vosk and put an unpacked voice model in ~/.local/share/nu_/speech/vosk.',
                            'small', True))
        self.audio_error = text('', 'small', True)
        area.addWidget(self.audio_error)
        area.addStretch()

    def audio_list(self):
        self.audio_error.clear()
        for direction, field in self.audio.items():
            previous = field.currentData() if field.count() else self.prefs[direction]
            field.clear()
            field.addItem('System default', '')
            try:
                for key, dev in voice.devices(direction):
                    field.addItem(dev.description(), key)
            except ValueError as exc:
                self.audio_error.setText(str(exc))
            if previous and field.findData(previous) == -1:
                field.addItem('Unavailable · choose another', previous)
            select(field, previous)

    def test_sound(self):
        if self.tester.mode:
            self.tester.stop()
            self.note.setText('Stopped.')
        else:
            self.tester.read('Hello. This is your selected speaker.', self.audio['output'].currentData())

    def scan(self):
        self.refresh.setEnabled(False)
        if self.tabs.checkedId() == 1:
            self.audio_list()
        model = self.parent().data['model']
        def run():
            try:
                result = hardware.inspect(model)
            except Exception:
                result = {}
            try:
                self.discovered.emit(result)
            except RuntimeError:
                pass
        threading.Thread(target=run, daemon=True).start()

    def show_devices(self, info):
        self.refresh.setEnabled(True)
        if not info:
            self.summary.setText('Device details unavailable')
            return
        current = self.device.currentData()
        if self.info is None and self.prefs['gpu'] and current == (2, ''):
            current = (2, self.prefs['gpu'])
        self.info = info
        self.device.blockSignals(True)
        while self.device.count() > 3:
            self.device.removeItem(3)
        if info['runnable']:
            for gpu in info['gpus']:
                self.device.addItem('GPU ' + gpu.name, (2, gpu.key))
        if current and current[1] and self.device.findData(current) == -1:
            self.device.addItem('Unavailable · choose another GPU', current)
        select(self.device, current)
        self.device.blockSignals(False)
        self.device_hint()
        total, free = info['memory']
        self.summary.setText(info['cpu'])
        pieces = [str(info['threads']) + ' threads']
        if total:
            pieces.append(f'{total/1024:.1f} GiB RAM')
        if info['gpus']:
            pieces.append(str(len(info['gpus'])) + (' NVIDIA GPU' if len(info['gpus'])==1 else ' NVIDIA GPUs'))
        self.stats.setText('   ·   '.join(pieces))
        while self.details.count():
            old = self.details.takeAt(0)
            if old.widget():
                old.widget().deleteLater()
        host = card(self.details)
        host.addWidget(text(info['cpu'], 'value', True))
        host.addWidget(text(info['system'] + '   ·   ' + pieces[0], 'caption'))
        if total:
            meter(host, 'RAM', free, total)
        for gpu in info['gpus']:
            panel = card(self.details)
            panel.addWidget(text('GPU ' + gpu.name, 'value', True))
            panel.addWidget(text('NVIDIA driver ' + gpu.driver, 'caption'))
            meter(panel, 'Video memory', gpu.free, gpu.total)
        displays = [name for name in info.get('displays', [])
                    if not any(name.casefold() in gpu.name.casefold() for gpu in info['gpus'])]
        if displays:
            host.addWidget(text('Other display adapters   ·   ' + ', '.join(displays), 'small', True))
        space, available = info.get('storage', (0, 0))
        if space:
            meter(host, 'Profile disk', available, space)
        if not info['gpus']:
            self.details.addWidget(text('No NVIDIA adapter was discovered. Automatic mode can use other accelerators supported by your local Ollama installation.', 'small', True))
        measured = card(self.details)
        measured.addWidget(text('Last local reply', 'value'))
        measured.addWidget(text(self.last or 'No measured reply in this session.', 'caption', True))
        if info['loaded']:
            used, vram, ctx = info['loaded']
            measured.addWidget(text(f'Loaded now   ·   {used}   ·   {vram:,} MiB in VRAM   ·   {ctx or "?"} tokens', 'small', True))
        self.details.addWidget(text('This snapshot stays here. Choose Refresh for current memory use. Named GPU selection requires NVIDIA and a local Ollama executable.', 'small', True))
        self.details.addStretch()

    def defaults(self):
        self.route.button(0).click()
        self.tabs.button(0).click()
        self.prefs = c.local_settings()
        self.device.setCurrentIndex(0)
        self.threads.setCurrentIndex(0)
        select(self.context, 4096)
        select(self.keep, 600)
        for field in self.audio.values():
            if field.count():
                field.setCurrentIndex(0)
        self.note.setText('Select Apply to restore local processing and system audio.')

    def save(self):
        index = self.route.checkedId()
        try:
            dest = None
            if index:
                dest = self.destination()
            mode, gpu = self.device.currentData()
            if not index and mode == 2 and self.prefs['gpu'] and self.info is None:
                raise ValueError('Wait for the GPU check or select Automatic.')
            if not index and gpu and (not self.info or not self.info['runnable'] or
                                      not any(a.key == gpu for a in self.info['gpus'])):
                raise ValueError('Choose an available GPU or Automatic.')
            audio = {k:v.currentData() if v.count() else self.prefs[k] for k,v in self.audio.items()}
            self.prefs = c.local_settings(dict(device=mode, gpu=gpu, threads=self.threads.currentData(),
                                               context=self.context.currentData(), keep=self.keep.currentData(), **audio))
            self.endpoint = dest
        except ValueError as exc:
            self.note.setText(str(exc))
            return
        self.accept()

    def done(self, result):
        self.invalidate()
        self.tester.stop()
        self.key.clear()
        if result != QDialog.Accepted:
            self.endpoint = None
        super().done(result)
