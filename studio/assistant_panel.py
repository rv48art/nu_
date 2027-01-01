# SPDX-License-Identifier: GPL-3.0-or-later
"""auku_ desktop. Only explicit user commands can open a registered destination."""
from datetime import datetime
from pathlib import Path
import sys

from PySide6.QtCore import QObject, QProcess, QRunnable, QThreadPool, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QTextCharFormat, QTextCursor, QColor
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QTextBrowser, QVBoxLayout)

import actions
import desk_rules as rules
import desk_web as web

ROOT = Path(__file__).resolve().parents[1]
if sys.platform == 'win32':
    RUNNER = ROOT / 'desktop/bin/nu-model.exe'
    MODEL = ROOT / 'desktop/bin/auku.gguf'
else:
    RUNNER = ROOT / 'assistant/nu-model'
    MODEL = ROOT / 'assistant/Qwen3-0.6B-Q8_0.gguf'

PAGES = {'desktop': 0, 'studio': 1, 'nu_ studio': 1, 'symbols': 2, 'library': 3,
         'appearance': 4, 'system': 5, 'security': 6, 'guard': 7, 'nu_ guard': 7}
# Limit voice-style shortcuts to ordinary app launches. Power, installers and
# updates remain under direct control of the desktop.
APPS = {key.casefold(): key for key in
        ('Files', 'Browser', 'Terminal', 'Writer', 'Calc', 'Music & video',
         'Calculator', 'Text editor', 'All apps', 'Settings', 'Network', 'Display',
         'Audio', 'Task manager', 'User guide', 'Symbol guide', 'Bluetooth')}
APPS.update({'file manager': 'Files', 'editor': 'Text editor', 'apps': 'All apps',
             'wifi': 'Network', 'music': 'Music & video', 'oidar': 'Music & video',
             'radio': 'Music & video', 'play': 'Music & video'})
READY = 'Local chat  ·  News uses public feeds'


class _Delivery(QObject):
    ready = Signal(int, str, object)


class _Headlines(QRunnable):
    """Fetch fixed publisher URLs only. Apply the user's filter on this computer."""
    def __init__(self, number, section, query):
        super().__init__()
        self.number, self.section, self.query = number, section, query
        self.delivery = _Delivery()

    def run(self):
        items = []
        try:
            bulletin = web.headlines(self.section)
            items = bulletin.ranked(self.section, self.query)[:6]
            if not bulletin.count:
                summary = 'The news feeds are unavailable. Check your connection and try again.'
            elif not items:
                summary = 'No recent matches. Try a broader topic.'
            else:
                summary = web.LABELS[self.section] + ' news'
                if bulletin.unavailable:
                    summary += '  ·  Some sources unavailable'
        except Exception:
            summary = 'News could not be refreshed. Try again later.'
        self.delivery.ready.emit(self.number, summary, items)


class Assistant(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle('Ask auku_')
        self.resize(750, 550)
        self.colours = parent.colours
        self.setObjectName('assistant')
        c = self.colours
        self.setStyleSheet(
            f'QDialog#assistant {{background:{c.base}}}'
            f'QLabel#name {{font-size:27px;font-weight:700;color:{c.ui}}}'
            f'QTextBrowser {{background:{c.well};color:{c.text};border:1px solid {c.edge};'
            f'border-radius:14px;padding:12px;selection-background-color:{c.ui};'
            f'selection-color:{c.on_ui}}}')
        self.job = 0
        self.history = []
        self.pending = ''
        self.worker = None
        self.busy = False
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self._expired)

        body = QVBoxLayout(self)
        body.setContentsMargins(22, 17, 22, 20)
        body.setSpacing(13)
        header = QHBoxLayout()
        name = QLabel('auku_')
        name.setObjectName('name')
        header.addWidget(name)
        header.addStretch()
        header.addWidget(self._button('Clear', self.clear, 'flat'))
        header.addWidget(self._button('Close', self.reject, 'flat'))
        body.addLayout(header)

        self.output = QTextBrowser()
        self.output.setAccessibleName('Conversation')
        self.output.setOpenLinks(False)
        self.output.setOpenExternalLinks(False)
        self.output.anchorClicked.connect(self._open_link)
        self.output.document().setMaximumBlockCount(400)
        body.addWidget(self.output, 1)
        shortcuts = QHBoxLayout()
        self.options = []
        for label, request in [('News', 'World news'), ('Write nu_', 'Write code for Fibonacci 10'),
                               ('Oidar', 'Open Oidar'), ('Guard', 'Open nu_ Guard'),
                               ('Studio', 'Open Studio')]:
            button = self._button(label, lambda checked=False, q=request: self.ask(q))
            button.setToolTip(request)
            shortcuts.addWidget(button)
            self.options.append(button)
        body.addLayout(shortcuts)
        composer = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setAccessibleName('Ask auku_')
        self.input.setPlaceholderText('Ask a question or open an app')
        self.input.setMaxLength(4096)
        self.input.returnPressed.connect(self._submit)
        composer.addWidget(self.input, 1)
        self.send = self._button('Ask', self._submit, 'primary')
        composer.addWidget(self.send)
        body.addLayout(composer)
        self.status = QLabel(READY)
        self.status.setProperty('tone', 'muted')
        self.status.setWordWrap(True)
        body.addWidget(self.status)
        self.clear()
        self.input.setFocus()

    @staticmethod
    def _button(text, callback, style=''):
        button = QPushButton(text)
        button.setAutoDefault(False)
        button.setObjectName(style)
        button.clicked.connect(callback)
        return button

    def _write(self, sender, text, links=()):
        # Insert plain text. Model output, news titles and user text cannot
        # create HTML, links, images, file accesses or commands.
        cursor = self.output.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        normal = QTextCharFormat()
        normal.setForeground(QColor(self.colours.text))
        title = QTextCharFormat(normal)
        title.setForeground(QColor(self.colours.muted))
        title.setFontWeight(600)
        if not self.output.document().isEmpty():
            cursor.insertText('\n\n', normal)
        cursor.insertText(sender + '\n', title)
        cursor.insertText(text, normal)
        for label, address in links:
            link = QTextCharFormat(normal)
            link.setForeground(QColor(self.colours.ui))
            link.setAnchor(True)
            link.setAnchorHref(address)
            link.setFontUnderline(True)
            cursor.insertText('\n\n', normal)
            cursor.insertText(label, link)
        self.output.setTextCursor(cursor)
        self.output.ensureCursorVisible()

    def _open_link(self, url):
        try:
            web.https(url.toString(QUrl.ComponentFormattingOption.FullyEncoded))
        except ValueError:
            return
        if not QDesktopServices.openUrl(url):
            self.status.setText('Could not open your browser.')

    def _state(self, busy, message=READY):
        self.busy = busy
        self.send.setText('Stop' if busy else 'Ask')
        self.status.setText(message)
        self.input.setEnabled(not busy)
        for button in self.options:
            button.setEnabled(not busy)
        if not busy:
            self.input.setFocus()

    def _stop(self):
        self.job += 1
        self.timeout.stop()
        self.pending = ''
        if self.worker is not None:
            process, self.worker = self.worker, None
            process.kill()
            process.waitForFinished(1000)
            process.deleteLater()
        self._state(False)

    def clear(self):
        self._stop()
        self.history.clear()
        self.output.clear()
        self.input.clear()
        self._write('auku_', 'What can I help with?\n\nTry “Open calculator”, “Technology news” or “Write code for a countdown”.')

    def done(self, result):
        self._stop()
        self.history.clear()
        self.output.clear()
        self.input.clear()
        super().done(result)

    def _submit(self):
        if self.busy:
            self._stop()
            self.status.setText('Stopped')
        else:
            self.ask(self.input.text())

    def ask(self, message):
        message = message.strip()
        if self.busy or not message:
            return
        if len(message.encode()) > 4096:
            self.status.setText('Shorten the message to 4,096 bytes.')
            return
        self.input.clear()
        self._write('You', message)
        self.job += 1
        self._state(False)
        try:
            action, argument, section, query = rules.route(message)
            if action == 'clock':
                self._write('auku_', datetime.now().astimezone().strftime('%A, %d %B %Y  ·  %H:%M %Z'))
            elif action == 'news':
                self._state(True, 'Checking news feeds…')
                task = _Headlines(self.job, section, query)
                task.delivery.ready.connect(self._headlines)
                QThreadPool.globalInstance().start(task)
            elif action == 'web':
                url = web.lookup_url('search', argument)
                self._write('auku_', 'This link sends the search to DuckDuckGo when you open it.',
                            [(argument, url)])
            elif action in PAGES or action in APPS or action == 'open':
                self._open(argument if action == 'open' else action)
            elif action == 'song' and argument in ('oidar', 'music', 'radio'):
                self._open('oidar')
            elif action == 'code':
                self._write('auku_', 'Ask me to write nu_ code for one of these examples.\n\n' +
                            '  ·  '.join(rules.call('Write', 1)))
            elif action == 'write-code' and 'python' not in rules.normalize(message).split():
                title, code, help_text = rules.code_example(message)
                self._write('auku_  /  nu_  ·  ' + title, help_text + '\n\n' + code.rstrip())
            elif action in ('chat', 'knowledge', 'summary', 'translate', 'explain-code', 'write-code', 'fix-code'):
                self._chat(message, action)
            elif action == 'convert-code':
                self._write('auku_', 'Open Studio to convert between nu_ text and symbols. Use the Symbols page to explore individual instructions.')
            else:
                self._write('auku_', 'That action is unavailable here. I can open apps, draft nu_ code or check the news.')
        except ValueError as exc:
            self._state(False)
            self._write('auku_', str(exc))
        except Exception:
            self._state(False)
            self._write('auku_', 'Could not complete the request. Check the installed assistant files.')

    def _open(self, key):
        parent = self.parentWidget()
        if key in PAGES:
            parent.page(PAGES[key])
            self.accept()
        elif key in APPS and APPS[key] in actions.APPS:
            actions.launch(parent, APPS[key])
        else:
            self._write('auku_', 'I could not find that app. Try Files, Calculator, Oidar or Studio.')

    @Slot(int, str, object)
    def _headlines(self, job, summary, articles):
        if job != self.job:
            return
        self._state(False)
        links = [(f'{item.name}  ·  {item.date}\n{item.title}', item.url) for item in articles]
        self._write('auku_  /  News', summary, links)

    def _chat(self, message, action):
        if not RUNNER.is_file() or not MODEL.is_file():
            self._write('auku_', 'The local model is missing. App shortcuts, news and nu_ examples are still available.')
            return
        code_mode = {'write-code': 2, 'explain-code': 3, 'fix-code': 4}.get(action)
        if code_mode:
            system = rules.call('Write', code_mode)[0]
        else:
            system = rules.call('Desktop', 1, 'Keep the answer concise.')[0]
        data = rules.prompt(system, message, self.history if action in ('chat', 'knowledge') else ())
        process = QProcess(self)
        self.pending = message
        self.worker = process
        self._state(True, 'Thinking on this computer…')
        process.finished.connect(self._answered)
        process.errorOccurred.connect(self._failed)
        self.timeout.start(160000)
        process.start(str(RUNNER), [str(MODEL), '320', '3'])
        process.write(data)
        process.closeWriteChannel()

    def _expired(self):
        self._stop()
        self._write('auku_', 'The local model timed out. Try a shorter question.')

    def _failed(self, error):
        if self.sender() is self.worker and error == QProcess.ProcessError.FailedToStart:
            self._stop()
            self._write('auku_', 'Could not start the local model.')

    def _answered(self, code, status):
        process = self.sender()
        if process is not self.worker:
            return
        self.timeout.stop()
        self.worker = None
        answer = rules.visible(bytes(process.readAllStandardOutput()).decode('utf8', 'replace'))
        process.deleteLater()
        self._state(False)
        if code == 0 and status == QProcess.ExitStatus.NormalExit and answer:
            self.history = (self.history + [(self.pending, answer)])[-2:]
            self._write('auku_  /  Local model', answer)
        else:
            self._write('auku_', 'The local model could not finish. Clear the chat or shorten your question.')
        self.pending = ''
