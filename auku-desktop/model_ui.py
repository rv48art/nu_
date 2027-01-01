# SPDX-License-Identifier: GPL-3.0-or-later
"""Local Ollama model picker. Only an explicit Download can request a pull."""
import http.client
import json
import queue
import re
import socket
import threading
from contextlib import contextmanager

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QDialog, QListWidget, QListWidgetItem, QProgressBar, QWidget

from design import box, button, line, text

SUGGESTIONS = {
    'qwen2.5:7b-instruct': ('Qwen 2.5 · 7B', 'Everyday chat · Recommended', '4.7 GB'),
    'qwen2.5:1.5b-instruct': ('Qwen 2.5 · 1.5B', 'Quick replies', '1 GB'),
    'qwen2.5-coder:7b': ('Qwen 2.5 Coder · 7B', 'Writing and reviewing code', '4.7 GB'),
}
_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]*(?:/[A-Za-z0-9][A-Za-z0-9_.-]*)*(?::[A-Za-z0-9][A-Za-z0-9_.-]*)?')
_DIGEST = re.compile(r'[a-f0-9]{64}')


_BASE = 'qwen2.5:7b-instruct'
_BASE_PIN = '845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e'


def _label(name):
    name = _canonical(name)
    if name == 'auku_:7b':
        return 'auku_ · 7B'
    if name in SUGGESTIONS:
        return SUGGESTIONS[name][0]
    if name == 'auku_:0.6b':
        return 'auku_ · 0.6B'
    match = re.fullmatch(r'qwen([0-9.]+)(-coder)?:([0-9.]+b)(?:-instruct)?', name)
    if match:
        family, coder, size = match.groups()
        name = f"Qwen {family}{' Coder' if coder else ''} · {size.upper()}"
    return name if len(name) <= 36 else name[:35] + '…'


def _description(name, size):
    name = _canonical(name)
    if name in SUGGESTIONS:
        purpose = SUGGESTIONS[name][1]
    elif name.startswith('auku_:'):
        purpose = 'Quick replies' if name == 'auku_:0.6b' else 'Personal assistant'
    else:
        purpose = 'Programming' if 'coder' in name else 'Local chat'
    if type(size) is int and 0 < size < 10**15:
        amount = f'{size / 1e9:.1f} GB' if size >= 1e9 else f'{max(1, round(size / 1e6))} MB'
        return f'{purpose}  ·  {amount}'
    return purpose


def _local(row):
    fields = ('remote_model', 'remote_host', 'remote', 'cloud', 'is_remote', 'is_cloud')
    for section in (row, row.get('details', {})):
        if not isinstance(section, dict) or any(section.get(k) for k in fields):
            return False
        if any('cloud' in str(section.get(k, '')).lower() for k in ('name', 'model', 'format')):
            return False
    return True


def _canonical(name):
    return name.casefold().removeprefix('registry.ollama.ai/').removeprefix('library/')


class ModelError(Exception):
    pass


class Request:
    """One user-initiated operation. Worker never calls Qt or sends conversation data."""
    def __init__(self):
        self.events = queue.SimpleQueue()
        self.stopped = threading.Event()
        self.sock = None

    def cancel(self):
        self.stopped.set()
        sock = self.sock
        if sock:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def check(self):
        if self.stopped.is_set():
            raise ModelError('Cancelled.')

    @contextmanager
    def response(self, path, body=None):
        self.check()
        conn = http.client.HTTPConnection('127.0.0.1', 11434, timeout=90 if path == '/api/pull' else 10)
        try:
            conn.connect()
            self.sock = conn.sock
            self.check()
            if body is None:
                conn.request('GET', path)
            else:
                conn.request('POST', path, json.dumps(body).encode(), {'Content-Type': 'application/json'})
            with conn.getresponse() as res:
                if res.status != 200:
                    raise ModelError(f'Ollama returned HTTP {res.status}. Refresh and try again.')
                yield res
        finally:
            self.sock = None
            conn.close()

    def info(self, path, body=None):
        with self.response(path, body) as res:
            payload = res.read(4 * 1024 * 1024 + 1)
        if len(payload) > 4 * 1024 * 1024:
            raise ModelError('Ollama returned too much data.')
        data = json.loads(payload)
        if not isinstance(data, dict) or data.get('error'):
            raise ModelError('Ollama could not read this model.')
        return data

    def tags(self):
        rows = self.info('/api/tags').get('models')
        if not isinstance(rows, list) or not all(isinstance(r, dict) and isinstance(r.get('name'), str)
                                                and r['name'] for r in rows):
            raise ModelError('Unable to verify installed models. Refresh and retry.')
        # Collapse identical rows but refuse ambiguous duplicate tags.
        by_name = {}
        for row in rows:
            key = row['name']
            if key in by_name and by_name[key] != row:
                raise ModelError('Conflicting model entries. Refresh the list.')
            by_name[key] = row
        return list(by_name.values())

    def candidate(self, row):
        name = row['name']
        digest = str(row.get('digest', '')).lower().removeprefix('sha256:')
        if (len(name) > 128 or not _NAME.fullmatch(name) or not _DIGEST.fullmatch(digest)
                or not _local(row) or row.get('model', name) != name):
            return None
        details = self.info('/api/show', {'model': name})
        caps = details.get('capabilities')
        if _local(details) and isinstance(caps, list) and 'completion' in caps:
            return name, digest, _label(name)
        return None

    def installed(self, rows):
        options, skipped = [], 0
        for row in rows:
            self.check()
            try:
                item = self.candidate(row)
            except (ModelError, ValueError):
                item = None
            if item:
                options.append(item)
            else:
                skipped += 1
        return sorted(options, key=lambda x: x[0].lower()), skipped

    def verify(self, name, digest=None):
        rows = [r for r in self.tags() if r['name'] == name]
        item = self.candidate(rows[0]) if len(rows) == 1 else None
        if not item or (digest and item[1] != digest):
            raise ModelError('Local model changed or lacks chat support. Refresh the list.')
        return item

    def pull(self, name):
        if name not in SUGGESTIONS:
            raise ModelError('Unknown download.')
        if any(_canonical(r['name']) == name or _canonical(str(r.get('model', ''))) == name
               for r in self.tags()):
            raise ModelError('Already installed. Refresh to choose the local model.')
        with self.response('/api/pull', {'model': name, 'stream': True}) as res:
            last = None
            while True:
                self.check()
                raw = res.readline(65537)
                if not raw or len(raw) > 65536:
                    raise ModelError('Incomplete download. Check disk space and try again.')
                event = json.loads(raw)
                if not isinstance(event, dict) or event.get('error'):
                    raise ModelError('Ollama could not download this model. Check network and disk space.')
                if event.get('status') == 'success':
                    break
                total, done = event.get('total'), event.get('completed')
                pct = (100 * done // total if type(total) is int and type(done) is int
                       and 0 <= done <= total and total > 0 else -1)
                if last != pct:
                    self.events.put(('progress', pct))
                    last = pct
        self.check()
        return self.verify(name)

    def run(self, action, args):
        try:
            if action == 'list':
                rows = self.tags()
                taken = {_canonical(str(r.get(k, ''))) for r in rows for k in ('name', 'model')}
                sizes = {r['name']: r.get('size') for r in rows}
                result = ('list', (*self.installed(rows), taken, sizes))
            elif action == 'pick':
                result = ('selected', self.verify(*args))
            elif action == 'pull':
                result = ('selected', self.pull(*args))
            else:
                raise ModelError('Unknown request.')
        except ModelError as error:
            result = ('error', str(error))
        except (OSError, http.client.HTTPException):
            result = ('error', 'Cannot reach local Ollama. Start Ollama, then refresh.')
        except Exception:
            result = ('error', 'Unexpected response from Ollama. Refresh and try again.')
        if not self.stopped.is_set():
            self.events.put(result)


class AddModel(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle('Choose a model · auku_')
        self.resize(540, 560)
        self.current = getattr(parent, 'data', {}).get('model', '')
        self.preferred = self.current
        self.refresh_key = QShortcut(QKeySequence('F5'), self)
        self.refresh_key.activated.connect(self.reload)
        self.selected = None
        self.taken = None
        self.job = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.finished.connect(self.stop)
        main = box(True, self, (22, 18, 22, 18), 10)
        head = box(False, gap=8)
        head.addWidget(text('Choose a model', 'dialogTitle'))
        head.addStretch()
        self.refresh = button('Refresh', self.reload, 'model', 'refresh')
        head.addWidget(self.refresh)
        main.addLayout(head)
        self.refresh.setToolTip('Refresh local models (F5)')
        self.heading = text('On this device', 'message')
        main.addWidget(self.heading)
        self.list = QListWidget()
        self.list.setAccessibleName('Installed Ollama chat models')
        self.list.setAccessibleDescription('Use the arrow keys to select a model. Press Enter to use it.')
        self.list.setStyleSheet('QListWidget:focus {border:1px solid #656568;border-radius:10px}'
                                'QListWidget {border:1px solid transparent}')
        self.list.setMinimumHeight(115)
        self.list.currentRowChanged.connect(self.update_buttons)
        self.list.itemActivated.connect(self.choose)
        main.addWidget(self.list, 1)
        self.downloads = QWidget()
        downloads = box(True, self.downloads, gap=9)
        downloads.addWidget(line())
        downloads.addWidget(text('Download from Ollama', 'message'))
        downloads.addWidget(text('Estimated disk space is shown below. Downloads need internet. '
                                 'Chats run locally.', 'small', True))
        self.buttons = {}
        self.offers = {}
        for name, (label, role, size) in SUGGESTIONS.items():
            self.offers[name] = QWidget()
            row = box(False, self.offers[name], gap=8)
            caption = box(True, gap=1)
            caption.addWidget(text(label))
            caption.addWidget(text(f'{role}  ·  ~{size}', 'small'))
            row.addLayout(caption)
            row.addStretch()
            b = button('Download', lambda n=name: self.start('pull', n), 'model', 'down', 'Download ' + name)
            b.setAccessibleName(f'Download {label}, approximately {size}, {role}')
            b.setToolTip(f'Download {name} and use it in auku_')
            row.addWidget(b)
            self.buttons[name] = b
            downloads.addWidget(self.offers[name])
        main.addWidget(self.downloads)
        main.addWidget(line())
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setAccessibleName('Download progress for the current model layer')
        self.bar.setFixedHeight(5)
        self.bar.setStyleSheet('QProgressBar {background:#303033;border:0;border-radius:2px}'
                               'QProgressBar::chunk {background:white;border-radius:2px}')
        self.bar.hide()
        main.addWidget(self.bar)
        self.status = text('', 'status', True)
        main.addWidget(self.status)
        foot = box(False, gap=10)
        foot.addStretch()
        self.cancel = button('Cancel', self.reject)
        self.cancel.setToolTip('Close or cancel the download (Esc)')
        self.use = button('Use model', self.choose, 'light', 'check')
        foot.addWidget(self.cancel)
        foot.addWidget(self.use)
        main.addLayout(foot)
        self.reload()

    def reload(self):
        if self.job:
            return
        if self.list.currentItem():
            self.preferred = self.list.currentItem().data(Qt.UserRole)[0]
        self.list.clear()
        self.heading.setText('On this device')
        self.taken = None
        self.start('list')

    def update_buttons(self, *_):
        idle = self.job is None
        self.list.setEnabled(idle)
        self.refresh.setEnabled(idle)
        self.use.setEnabled(idle and self.list.currentItem() is not None)
        if self.list.currentItem():
            self.use.setAccessibleName('Use ' + self.list.currentItem().data(Qt.UserRole)[2])
        self.downloads.setVisible(self.taken is not None and bool(SUGGESTIONS.keys() - self.taken))
        for name, b in self.buttons.items():
            available = self.taken is not None and name not in self.taken
            self.offers[name].setVisible(available)
            b.setEnabled(idle and available)

    def populate(self, rows, sizes):
        # The desktop maps the pinned 7B base to the same assistant as its Ollama profile.
        def identity(row):
            name, digest, _ = row
            if name == _BASE and digest == _BASE_PIN:
                return 'auku_:7b'
            return _canonical(name)

        seen, digests = set(), set()
        focus = 0
        for row in sorted(rows, key=lambda r: (identity(r) != _canonical(self.current),
                                               r[0] != self.current, r[0] != identity(r), r[0])):
            name, digest, label = row
            key = identity(row)
            if key in seen or digest in digests:
                continue
            seen.add(key)
            digests.add(digest)
            active = key == _canonical(self.current)
            if name == self.preferred:
                focus = self.list.count()
            title = _label(key) if key == 'auku_:7b' else label
            if active:
                title += '   ·   Current'
            description = _description(key, sizes.get(name))
            item = QListWidgetItem(title + '\n' + description)
            item.setData(Qt.UserRole, row)
            item.setData(Qt.AccessibleTextRole, f'{title}, {description}')
            item.setToolTip(name + '\nSHA-256  ' + digest)
            self.list.addItem(item)
        self.heading.setText(f'On this device  ·  {self.list.count()}')
        if self.list.count():
            self.list.setCurrentRow(focus)

    def choose(self, *_):
        item = self.list.currentItem()
        if item and not self.job:
            name, digest, _ = item.data(Qt.UserRole)
            self.start('pick', name, digest)

    def start(self, action, *args):
        if self.job:
            return
        self.job = Request()
        self.update_buttons()
        if action == 'pull':
            self.cancel.setText('Cancel download')
            self.status.setText('Downloading ' + _label(args[0]) + '…')
            self.bar.setRange(0, 0)
            self.bar.show()
        else:
            self.status.setText('Checking local models…')
        self.timer.start(65)
        threading.Thread(target=self.job.run, args=(action, args), daemon=True).start()

    def stop(self, *_):
        self.timer.stop()
        if self.job:
            self.job.cancel()
            self.job = None

    def poll(self):
        while self.job:
            try:
                kind, data = self.job.events.get_nowait()
            except queue.Empty:
                return
            if kind == 'progress':
                self.bar.setRange(0, 100 if data >= 0 else 0)
                if data >= 0:
                    self.bar.setValue(data)
                self.status.setText(f'Downloading layer · {data}%' if data >= 0 else 'Preparing model…')
                continue
            self.stop()
            self.cancel.setText('Cancel')
            self.bar.hide()
            if kind == 'selected':
                self.selected = data
                self.accept()
                return
            if kind == 'list':
                rows, skipped, self.taken, sizes = data
                self.populate(rows, sizes)
                if self.list.count():
                    self.status.setText('Use ↑ and ↓ to choose, then press Enter.')
                else:
                    self.status.setText('No local chat models found. Download a model below.'
                                        if SUGGESTIONS.keys() - self.taken else 'No compatible local chat models found.')
            else:
                self.status.setText(data)
            self.update_buttons()
            if kind == 'list' and self.list.count():
                self.list.setFocus()
            elif kind == 'error':
                self.refresh.setFocus()
