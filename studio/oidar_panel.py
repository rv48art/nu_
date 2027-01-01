# SPDX-License-Identifier: GPL-3.0-or-later
"""Oidar desktop. The installed nu_ program decides intake, playback and seeking."""
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
from xml.etree import ElementTree

from PySide6.QtCore import QObject, QPointF, QRunnable, QSize, Qt, QThreadPool, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QPushButton,
                               QSlider, QStackedWidget, QVBoxLayout, QWidget, QSizePolicy)

import desk_web as web
import documents
from desk_rules import call

CATALOGUE = Path(__file__).resolve().parent / 'Assistant/catalogue.json'
MAX_BYTES = 2 * 1024 * 1024
KINDS = ('radio', 'podcast', 'tv')


@dataclass(frozen=True)
class Track:
    kind: str
    title: str
    by: str
    url: str


def _host(url):
    info = web.https(url)
    host = info.hostname
    if (info.fragment or re.search(r'%(?:00|0a|0d|5c)', url, re.I)
            or not re.fullmatch(r'(?:[a-z0-9][a-z0-9-]{0,62}\.)+[a-z]{2,36}', host)
            or host.endswith(('.localhost', '.local', '.internal', '.lan', '.home', '.onion'))):
        raise ValueError('Enter a public HTTPS link without a fragment.')
    return host


def _read(path):
    data = json.loads(documents.read_source(path, MAX_BYTES))
    if not isinstance(data, list) or len(data) > 200:
        raise ValueError('Invalid catalogue')
    tracks = []
    for row in data:
        if not isinstance(row, dict) or row.get('kind') not in KINDS:
            raise ValueError('Invalid source')
        url = row.get('url')
        host = _host(url)
        title, by = row.get('title'), row.get('by')
        if not isinstance(title, str) or not isinstance(by, str):
            raise ValueError('Invalid label')
        tracks.append(Track(row['kind'], web.plain(title)[:160] or host, web.plain(by)[:160] or host, url))
    return tracks


def episodes(data, show):
    """RSS, Atom and media:content with explicit media enclosures only."""
    if len(data) > MAX_BYTES or b'\x00' in data or re.search(br'<!\s*(?:DOCTYPE|ENTITY)\b', data, re.I):
        raise ValueError('Unsupported feed format.')
    root = ElementTree.fromstring(data.decode('utf-8-sig'))
    result, seen = [], set()
    for entry in root.iter():
        if entry.tag.rsplit('}', 1)[-1] not in ('entry', 'item'):
            continue
        title, address = '', ''
        for part in entry:
            key = part.tag.rsplit('}', 1)[-1]
            if key == 'title':
                title = web.plain(''.join(part.itertext()))[:180]
                continue
            if address or not (key == 'enclosure' or (key == 'link' and part.get('rel') == 'enclosure')
                               or (key == 'content' and part.get('url'))):
                continue
            mime = part.get('type', '').lower()
            if mime.startswith(('image/', 'text/')) or part.get('medium') == 'image':
                continue
            candidate = part.get('url') or part.get('href') or ''
            try:
                _host(candidate)
            except ValueError:
                continue
            address = candidate
        if address and address not in seen:
            seen.add(address)
            result.append(Track('episode', title or 'Episode ' + str(len(result) + 1), show, address))
            if len(result) == 100:
                break
    return result


class _Result(QObject):
    ready = Signal(int, object, str)


class _Feed(QRunnable):
    def __init__(self, number, item):
        super().__init__()
        self.number, self.item = number, item
        self.result = _Result()

    def run(self):
        rows = []
        try:
            _host(self.item.url)
            data = web.get_bytes(self.item.url, MAX_BYTES, 15)
            rows = episodes(data, self.item.title)
            note = '' if rows else 'No playable HTTPS episodes were found.'
        except (ElementTree.ParseError, UnicodeError):
            note = 'This link did not return a readable RSS or Atom feed.'
        except ValueError:
            note = 'Cannot load this feed. Use a direct HTTPS feed up to 2 MiB.'
        except Exception:
            note = 'The feed is unavailable. Check your connection and try again.'
        self.result.ready.emit(self.number, rows, note)


def _button(text, fn, style=''):
    button = QPushButton(text)
    button.setAutoDefault(False)
    button.setObjectName(style)
    button.clicked.connect(fn)
    return button


def _label(text, style=''):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(style)
    if style == 'muted':
        widget.setProperty('tone', 'muted')
    return widget


class _Disc(QWidget):
    """Scalable record face for the audio view."""
    def __init__(self, colours):
        super().__init__()
        self.c = colours

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = min(self.width(), self.height()) * .405
        center = QPointF(self.width() / 2, self.height() / 2)
        p.fillRect(self.rect(), QColor(self.c.well))
        for fraction, ink, fill in ((1, self.c.handle, self.c.panel), (.93, self.c.edge, self.c.panel),
                                    (.85, self.c.edge, self.c.panel), (.77, self.c.edge, self.c.panel),
                                    (.69, self.c.edge, self.c.panel), (.43, self.c.ui, self.c.ui),
                                    (.10, self.c.base, self.c.base)):
            p.setPen(QPen(QColor(ink), 1.3))
            p.setBrush(QColor(fill))
            p.drawEllipse(center, r * fraction, r * fraction)
        p.end()


def _clock(ms):
    minutes, seconds = divmod(max(0, ms) // 1000, 60)
    if minutes < 60:
        return f'{minutes}:{seconds:02}'
    return f'{minutes // 60}:{minutes % 60:02}:{seconds:02}'


class Oidar(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle('Oidar')
        self.resize(930, 598)
        self.setObjectName('oidar')
        self.colours = c = parent.colours
        self.setStyleSheet(f"""
            QDialog#oidar, QDialog#source {{background:{c.base}}}
            QLabel#logo {{font-size:27px;font-weight:700;color:{c.ui}}}
            QLabel#title {{font-size:18px;font-weight:600}}
            QWidget#emptySource, QListWidget, QComboBox, QComboBox QAbstractItemView {{
                background:{c.well};color:{c.text};border:1px solid {c.edge};border-radius:11px;padding:5px}}
            QListWidget::item {{border-radius:7px;padding:7px;font-size:14px}}
            QListWidget::item:hover {{background:{c.hover}}}
            QListWidget::item:selected {{background:{c.selected};color:{c.ui}}}
            QSlider::groove:horizontal {{background:{c.edge};height:4px;border-radius:2px}}
            QSlider::sub-page:horizontal {{background:{c.ui};border-radius:2px}}
            QSlider::handle:horizontal {{width:14px;background:{c.ui};margin:-5px 0;border-radius:7px}}
        """)
        self.labels = call('Oidar', 0)
        self.saved_path = Path(parent.settings_path).with_name('oidar.json')
        self.saved, self.picks = [], []
        self.feedback = ''
        self.locked = False
        try:
            # Radio and TV belong to the listener, even with an older installed catalogue.
            self.picks = [t for t in _read(CATALOGUE) if t.kind == 'podcast']
        except (ValueError, OSError):
            self.feedback = 'Podcast directory unavailable. You can still add a link or open a file.'
        try:
            self.saved = _read(self.saved_path)
        except FileNotFoundError:
            pass
        except (ValueError, OSError):
            self.locked = True
            self.feedback = 'Saved links could not be read. The original file has been preserved.'
        self.current = None
        self.job = 0
        self.rows = []
        self.tab = 'podcast'
        self._layout()
        self.player = QMediaPlayer(self)
        self.sound = QAudioOutput(self)
        self.sound.setVolume(.65)
        self.player.setAudioOutput(self.sound)
        self.player.setVideoOutput(self.video)
        self.player.hasVideoChanged.connect(lambda on: self.screen.setCurrentIndex(int(on)))
        self.player.positionChanged.connect(self._progress)
        self.player.durationChanged.connect(self._progress)
        self.player.seekableChanged.connect(self._progress)
        self.player.playbackStateChanged.connect(self._state)
        self.player.mediaStatusChanged.connect(self._status)
        self.player.errorOccurred.connect(self._error)
        self._browse('podcast')
        self.note.setText(self.feedback or 'Choose a show to see its episodes.')
        self._state()
        self._progress()

    def _layout(self):
        body = QVBoxLayout(self)
        body.setContentsMargins(22, 16, 22, 16)
        body.setSpacing(13)
        header = QHBoxLayout()
        header.addWidget(_label('Oidar', 'logo'))
        header.addStretch()
        header.addWidget(_button('Open file', self.open_file))
        self.add = _button('+ Add link', self._form)
        self.add.setEnabled(not self.locked)
        header.addWidget(self.add)
        header.addWidget(_button('Close', self.reject, 'flat'))
        body.addLayout(header)

        columns = QHBoxLayout()
        columns.setSpacing(20)
        body.addLayout(columns, 1)
        library = QVBoxLayout()
        tabs = QHBoxLayout()
        self.tabs = {}
        for key, name in [('podcast', self.labels[3]), ('tv', self.labels[4]), ('radio', self.labels[2]), ('saved', 'Saved')]:
            button = _button(name, lambda checked=False, k=key: self._browse(k), 'flat')
            self.tabs[key] = button
            tabs.addWidget(button)
        library.addLayout(tabs)
        self.back = _button('‹  Podcasts', lambda: self._browse(self.tab), 'flat')
        library.addWidget(self.back)
        self.list = QListWidget()
        self.list.setAccessibleName('Media library')
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.itemClicked.connect(self._clicked)
        self.list.itemActivated.connect(self._selected)
        self.library = QStackedWidget()
        self.library.addWidget(self.list)
        empty = QWidget()
        empty.setObjectName('emptySource')
        block = QVBoxLayout(empty)
        block.setContentsMargins(22, 18, 22, 18)
        block.setSpacing(14)
        block.addStretch()
        self.empty_title = _label('', 'title')
        self.empty_title.setWordWrap(True)
        self.empty_help = _label('', 'muted')
        self.empty_help.setWordWrap(True)
        self.empty_add = _button('', self._form, 'primary')
        self.empty_add.setEnabled(not self.locked)
        for field in (self.empty_title, self.empty_help):
            field.setAlignment(Qt.AlignmentFlag.AlignCenter)
            block.addWidget(field)
        block.addWidget(self.empty_add, 0, Qt.AlignmentFlag.AlignHCenter)
        block.addStretch()
        self.library.addWidget(empty)
        library.addWidget(self.library, 1)
        links = QHBoxLayout()
        self.open_saved = _button('Open', lambda: self._selected(self.list.currentItem()), 'primary')
        self.remove = _button('Remove link', self._remove)
        links.addWidget(self.open_saved)
        links.addWidget(self.remove)
        library.addLayout(links)
        columns.addLayout(library, 4)

        deck = QVBoxLayout()
        self.screen = QStackedWidget()
        self.screen.addWidget(_Disc(self.colours))
        self.video = QVideoWidget()
        self.screen.addWidget(self.video)
        self.screen.setMinimumSize(250, 140)
        deck.addWidget(self.screen, 1)
        self.title = _label('Ready to play', 'title')
        self.by = _label('Local media  ·  Radio  ·  Podcasts  ·  TV', 'muted')
        for field in (self.title, self.by):
            field.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        deck.addWidget(self.title)
        deck.addWidget(self.by)

        timebar = QHBoxLayout()
        self.elapsed = _label('0:00', 'muted')
        self.length = _label('0:00', 'muted')
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setAccessibleName('Seek')
        self.seek.setRange(0, 1000)
        self.seek.sliderReleased.connect(self._seek)
        self.seek.actionTriggered.connect(self._seek_key)
        timebar.addWidget(self.elapsed)
        timebar.addWidget(self.seek, 1)
        timebar.addWidget(self.length)
        deck.addLayout(timebar)
        controls = QHBoxLayout()
        self.before = _button('−10s', lambda: self._skip(False))
        self.after = _button('+10s', lambda: self._skip(True))
        self.play = _button('Play', self._toggle, 'primary')
        self.stop = _button('Stop', self._stop)
        for button in (self.before, self.play, self.stop, self.after):
            controls.addWidget(button)
        deck.addLayout(controls)
        volume = QHBoxLayout()
        volume.addWidget(_label('Volume', 'muted'))
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setAccessibleName('Oidar volume')
        self.volume.setRange(0, 100)
        self.volume.setValue(65)
        self.volume.valueChanged.connect(lambda v: self.sound.setVolume(v / 100))
        volume.addWidget(self.volume, 1)
        deck.addLayout(volume)
        columns.addLayout(deck, 6)
        self.note = _label('', 'muted')
        self.note.setWordWrap(True)
        body.addWidget(self.note)

    def _browse(self, tab):
        self.job += 1
        self.tab = tab
        self.back.hide()
        own = tab == 'saved' and bool(self.saved)
        self.remove.setVisible(own)
        self.open_saved.setVisible(own)
        for key, button in self.tabs.items():
            button.setObjectName('active' if tab == key else 'flat')
            button.style().unpolish(button)
            button.style().polish(button)
        rows = self.saved if tab == 'saved' else [t for t in self.picks + self.saved if t.kind == tab]
        self._show(rows)
        if own:
            self.list.setCurrentRow(0)
        if not rows and tab in ('tv', 'radio'):
            tv = tab == 'tv'
            self.empty_title.setText('No TV channels yet' if tv else 'No web radios yet')
            self.empty_help.setText('Add a direct HTTPS video or HLS link.' if tv else
                                    'Add a direct HTTPS audio or HLS link.')
            self.empty_add.setText('+ Add TV link' if tv else '+ Add web radio')
            self.library.setCurrentIndex(1)
            self.note.setText(self.feedback if self.locked else 'Saved on this computer. Select a link to connect.')
        else:
            self.note.setText('' if rows else 'Choose Add link to save a radio station, TV channel or podcast feed.')

    def _show(self, rows):
        self.library.setCurrentIndex(0)
        self.rows = rows
        self.list.clear()
        for row in rows:
            text = row.title + '\n' + row.by
            item = QListWidgetItem(text)
            item.setSizeHint(QSize(0, 62))
            self.list.addItem(item)
        self.list.scrollToTop()

    def _clicked(self, item):
        if self.rows is not self.saved:
            self._selected(item)

    def _selected(self, item):
        if item is None:
            return
        index = self.list.row(item)
        if not 0 <= index < len(self.rows):
            return
        track = self.rows[index]
        if track.kind != 'podcast':
            self.start(track)
            return
        self.job += 1
        self._show([])
        self.remove.hide()
        self.open_saved.hide()
        self.back.setText('‹  Back to ' + ('Saved' if self.tab == 'saved' else 'Podcasts'))
        self.back.show()
        self.note.setText('Loading episodes…')
        request = _Feed(self.job, track)
        request.result.ready.connect(self._loaded)
        QThreadPool.globalInstance().start(request)

    @Slot(int, object, str)
    def _loaded(self, number, rows, message):
        if self.job != number:
            return
        self._show(rows)
        self.note.setText(message or 'Choose an episode to play.')

    def _form(self):
        dialog = QDialog(self)
        dialog.setObjectName('source')
        dialog.setWindowTitle('Add to Oidar')
        dialog.resize(510, 310)
        form = QVBoxLayout(dialog)
        form.setContentsMargins(18, 18, 18, 18)
        kind = QComboBox()
        kind.addItems(self.labels[6:9])
        kind.setCurrentIndex(KINDS.index(self.tab) if self.tab in KINDS else 0)
        kind.setAccessibleName('Source type')
        form.addWidget(kind)
        title, link = QLineEdit(), QLineEdit()
        for field, name in [(title, 'Name'), (link, 'HTTPS link')]:
            field.setAccessibleName(name)
            field.setPlaceholderText(name)
            form.addWidget(field)
        note = _label('Saved links stay on this computer. Use a public address without a sign-in token.', 'muted')
        note.setWordWrap(True)
        form.addWidget(note)
        def submit():
            try:
                self.save_source(KINDS[kind.currentIndex()], title.text(), link.text().strip())
                dialog.accept()
            except ValueError as exc:
                note.setText(str(exc))
            except OSError:
                note.setText('Could not write saved links. Check your storage.')
        footer = QHBoxLayout()
        footer.addWidget(_button('Cancel', dialog.reject))
        footer.addWidget(_button('Save link', submit, 'primary'))
        form.addLayout(footer)
        dialog.exec()
        dialog.deleteLater()

    def save_source(self, kind, title, url):
        host = _host(url)
        title = web.plain(title) or host
        index = next((i for i, t in enumerate(self.saved) if t.url == url), -1)
        result = call('Oidar', 5, KINDS.index(kind) + 1, len(title), 1, len(url),
                      len(self.saved), int(index >= 0), 0)[0]
        if result == 'limit':
            raise ValueError('Remove a saved link before adding another.')
        if result not in ('feed', 'stream'):
            raise ValueError('Enter a name up to 80 characters and a valid HTTPS link.')
        track = Track(kind, title, host, url)
        rows = list(self.saved)
        if index < 0:
            rows.insert(0, track)
        else:
            rows[index] = track
        self._store(rows)
        self._browse(kind if kind in ('tv', 'radio') else 'saved')
        self.note.setText('Link saved. Select it to connect.')

    def _store(self, rows):
        if self.locked:
            raise ValueError('The original saved links could not be read.')
        self.saved_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        data = json.dumps([asdict(t) for t in rows], ensure_ascii=False).encode('utf-8')
        documents.replace_document(self.saved_path, data)
        self.saved = rows

    def _remove(self):
        index = self.list.currentRow()
        if self.rows is not self.saved or index < 0:
            self.note.setText('Select a saved link first.')
            return
        try:
            self._store(self.saved[:index] + self.saved[index + 1:])
            self._browse('saved')
        except (ValueError, OSError):
            self.note.setText('Could not remove the saved link.')

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Open audio or video', '',
            'Audio and video (*.mp3 *.m4a *.aac *.flac *.ogg *.opus *.wav *.mp4 *.mkv *.mov *.webm *.avi);;All files (*)')
        if path:
            self.start(Track('local', Path(path).name, 'Local file', path))

    def start(self, track):
        if track.kind == 'local':
            source = QUrl.fromLocalFile(track.url)
        else:
            try:
                _host(track.url)
            except ValueError:
                self.note.setText('Only direct HTTPS media links can play.')
                return
            source = QUrl(track.url, QUrl.ParsingMode.StrictMode)
            if not source.isValid():
                self.note.setText('Check the media link.')
                return
        self.player.stop()
        self.current = track
        self._caption()
        self.note.setText('Opening media…')
        self.player.setSource(source)
        self.player.play()
        self._state()
        self._progress()

    def _caption(self):
        if self.current is not None:
            for field, text in ((self.title, self.current.title), (self.by, self.current.by)):
                field.setAccessibleName(text)
                field.setText(field.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, field.width()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'title'):
            self._caption()

    def _state(self):
        active = self.current is not None
        self.play.setEnabled(active)
        self.stop.setEnabled(active)
        self.play.setText('Pause' if self.player.isPlaying() else 'Play')
        if active:
            self._status(self.player.mediaStatus())

    def _status(self, status):
        state = QMediaPlayer.MediaStatus
        code = {state.LoadingMedia: 1, state.BufferingMedia: 2, state.StalledMedia: 2,
                state.LoadedMedia: 3, state.BufferedMedia: 3,
                state.EndOfMedia: 4, state.InvalidMedia: 5}.get(status)
        if code is None or self.current is None:
            return
        phase = {QMediaPlayer.PlaybackState.PlayingState: 2,
                 QMediaPlayer.PlaybackState.PausedState: 3}.get(self.player.playbackState(), 0)
        self.note.setText(call('Oidar', 13, phase, code)[0])

    def _error(self):
        self.note.setText(call('Oidar', 13, 0, 5)[0])

    def _toggle(self):
        if self.current is None:
            return
        state = self.player.playbackState()
        phase = {QMediaPlayer.PlaybackState.PlayingState: 2,
                 QMediaPlayer.PlaybackState.PausedState: 3}.get(state, 0)
        command = call('Oidar', 6, phase, 0, 1)[0]
        if command == 'pause':
            self.player.pause()
        elif command == 'resume':
            self.player.play()
        elif command == 'prepare':
            self.start(self.current)

    def _stop(self):
        self.player.stop()
        self.player.setSource(QUrl())
        self.note.setText('Stopped.')

    def _progress(self):
        duration, now = self.player.duration(), self.player.position()
        live = bool(self.current and self.current.kind in ('radio', 'tv'))
        can_seek = self.player.isSeekable() and duration > 0 and not live
        self.elapsed.setText(_clock(now))
        self.length.setText('Live' if live else _clock(duration))
        for control in (self.seek, self.before, self.after):
            control.setEnabled(can_seek)
        podcast = self.current and self.current.kind == 'episode'
        self.before.setText('−15s' if podcast else '−10s')
        self.after.setText('+30s' if podcast else '+10s')
        if not self.seek.isSliderDown():
            self.seek.setValue(1000 * now // duration if can_seek else 0)

    def _seek_key(self, action):
        if not self.seek.isSliderDown():
            self._seek()

    def _seek(self):
        if self.seek.isEnabled():
            self.player.setPosition(self.player.duration() * self.seek.sliderPosition() // 1000)

    def _skip(self, forward):
        if not self.seek.isEnabled():
            return
        fields = call('Oidar', 9, self.player.hasVideo(), self.current.kind == 'episode', 1)
        delta = fields[2] if forward else -fields[1]
        self.player.setPosition(call('Oidar', 2, self.player.position(), self.player.duration(), delta)[0])

    def done(self, result):
        self.job += 1
        self._stop()
        self.player.setVideoOutput(None)
        super().done(result)
