# SPDX-License-Identifier: GPL-3.0-or-later
"""Local dictation and playback. No audio leaves the process except to local speech tools."""
from __future__ import annotations

import array
import io
import json
import subprocess
import sys
import threading
import wave
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, QTimer, Signal

from compute import device_key
from hardware import FLAGS, WINDOWS, tool

# Qt Multimedia is optional in the Debian installation.
def media():
    try:
        from PySide6 import QtMultimedia
        return QtMultimedia
    except (ImportError, OSError):
        raise ValueError('Install the Qt Multimedia bindings and an audio backend to use voice here.') from None


def devices(kind):
    lib = media()
    rows = (lib.QMediaDevices.audioInputs() if kind == 'input' else lib.QMediaDevices.audioOutputs())
    return [(device_key(bytes(x.id())), x) for x in rows if not x.isNull()]


def choose(kind, key):
    lib = media()
    if not key:
        result = (lib.QMediaDevices.defaultAudioInput() if kind == 'input'
                  else lib.QMediaDevices.defaultAudioOutput())
        if not result.isNull():
            return result
    for code, dev in devices(kind):
        if code == key:
            return dev
    raise ValueError('The selected audio device is unavailable. Check Voice in Compute.')


# Fixed local programs. The message and WAV travel through stdin, never as commands.
_SPEAK = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$inputBytes = [IO.MemoryStream]::new()
[Console]::OpenStandardInput().CopyTo($inputBytes)
$plain = [Text.Encoding]::UTF8.GetString($inputBytes.ToArray())
$memory = [IO.MemoryStream]::new()
$voice = [System.Speech.Synthesis.SpeechSynthesizer]::new()
try {
    $voice.SetOutputToWaveStream($memory)
    $voice.Speak($plain)
    $voice.SetOutputToNull()
    $bytes = $memory.ToArray()
    [Console]::OpenStandardOutput().Write($bytes, 0, $bytes.Length)
} finally { $voice.Dispose(); $memory.Dispose(); $inputBytes.Dispose() }
"""
_LISTEN = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$data = [IO.MemoryStream]::new()
[Console]::OpenStandardInput().CopyTo($data)
$data.Position = 0
$installed = [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers()
if ($installed.Count -eq 0) { exit 3 }
$engine = [System.Speech.Recognition.SpeechRecognitionEngine]::new($installed[0])
try {
    $engine.LoadGrammar([System.Speech.Recognition.DictationGrammar]::new())
    $engine.SetInputToWaveStream($data)
    $text = [Collections.Generic.List[string]]::new()
    for ($i=0; $i -lt 12; $i++) {
        try { $r = $engine.Recognize([TimeSpan]::FromSeconds(4)) }
        catch [System.InvalidOperationException] {
            if ($text.Count -gt 0) { break }
            throw
        }
        if ($null -eq $r) { break }
        if ($r.Text) { $text.Add($r.Text) }
    }
    $bytes = [Text.Encoding]::UTF8.GetBytes(($text -join ' '))
    [Console]::OpenStandardOutput().Write($bytes, 0, $bytes.Length)
} finally { $engine.Dispose(); $data.Dispose() }
"""


def local(command, data, error):
    if not command[0]:
        raise ValueError(error)
    try:
        p = subprocess.run(command, input=data, capture_output=True, timeout=40, creationflags=FLAGS)
        if p.returncode:
            raise ValueError(error)
        return p.stdout
    except (OSError, subprocess.SubprocessError):
        raise ValueError(error) from None


def powershell(script, data, error):
    return local([tool('powershell'), '-NoLogo', '-NoProfile', '-NonInteractive',
                  '-Command', script], data, error)


def synthesize(s):
    data = s.strip()[:2400].encode('utf8')
    if not data:
        raise ValueError('Choose a reply to read.')
    if WINDOWS:
        audio = powershell(_SPEAK, data, 'Check the installed Windows speech voices.')
    else:
        audio = local([tool('espeak-ng') or tool('espeak'), '--stdout', '--stdin'], data,
                      'Install espeak-ng for local read-aloud.')
    if len(audio) > 48*1024*1024 or not audio.startswith(b'RIFF') or audio[8:12] != b'WAVE':
        raise ValueError('The speech engine could not create playable audio.')
    return audio


def pcm_wave(raw, fmt, rate, channels):
    """Downmix the hardware format to 16 kHz, 16-bit mono in memory."""
    shape = {'UInt8': ('B', 1), 'Int16': ('h', 2), 'Int32': ('i', 4), 'Float': ('f', 4)}.get(fmt)
    if not shape or not 1 <= channels <= 16 or not 8000 <= rate <= 192000:
        raise ValueError('Choose a microphone with a supported sample format.')
    code, width = shape
    frames = len(raw) // (width * channels)
    if frames < rate // 4:
        raise ValueError('Record at least a second of speech before stopping.')
    if frames > rate * 32:
        raise ValueError('This recording is too long. Try a shorter message.')
    src = array.array(code, raw[:frames*width*channels])
    pcm = array.array('h')
    scale = {'B':256, 'h':1, 'i':1/65536, 'f':32767}[code]
    bias = 128 if code == 'B' else 0
    for i in range(frames * 16000 // rate):
        lo = i * rate // 16000
        hi = min(frames, max(lo + 1, (i + 1) * rate // 16000))
        v = (sum(src[lo*channels:hi*channels]) / ((hi-lo)*channels) - bias) * scale
        pcm.append(max(-32768, min(32767, int(v))))
    if sys.byteorder == 'big':
        pcm.byteswap()
    out = io.BytesIO()
    with wave.open(out, 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(16000)
        f.writeframes(pcm.tobytes())
    return out.getvalue()


def vosk_folder():
    return Path.home()/'.local/share/nu_/speech/vosk'


def recognize(data):
    if WINDOWS:
        result = powershell(_LISTEN, data, 'Check your Windows offline speech recognition language.').decode('utf8','replace')
    else:
        try:
            import vosk
            vosk.SetLogLevel(-1)
            model = vosk.Model(str(vosk_folder()))
            engine = vosk.KaldiRecognizer(model, 16000)
            with wave.open(io.BytesIO(data), 'rb') as f:
                engine.AcceptWaveform(f.readframes(f.getnframes()))
            result = json.loads(engine.FinalResult()).get('text', '')
        except Exception:
            raise ValueError('Install Python Vosk and a local voice model for Linux dictation.') from None
    if not result.strip():
        raise ValueError('No words detected. Check the microphone and speech language.')
    return result.strip()[:4000]


def dictation_ready():
    if WINDOWS:
        return bool(tool('powershell'))
    import importlib.util
    return vosk_folder().is_dir() and importlib.util.find_spec('vosk') is not None


class Voice(QObject):
    status = Signal(str)
    words = Signal(str)
    activity = Signal(str)
    complete = Signal(int, str, object)

    def __init__(self, parent):
        super().__init__(parent)
        self.complete.connect(self.finish)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.transcribe)
        self.token = 0
        self.mode = ''
        self.source = self.stream = self.player = self.sink = self.buf = None
        self.raw = bytearray()

    def state(self, name):
        self.mode = name
        self.activity.emit(name)

    def stop(self):
        self.token += 1
        self.timer.stop()
        if self.source is not None:
            self.source.stop()
            self.source.deleteLater()
        if self.player is not None:
            self.player.stop()
            self.player.deleteLater()
        if self.sink is not None:
            self.sink.deleteLater()
        if self.buf is not None:
            self.buf.close()
            self.buf.deleteLater()
        self.source = self.stream = self.player = self.sink = self.buf = None
        self.raw.clear()
        self.state('')

    def worker(self, op, fn):
        token = self.token
        def run():
            try:
                result = fn()
            except ValueError as exc:
                result = exc
            except Exception:
                result = ValueError('Voice could not finish. Check your local audio settings.')
            try:
                self.complete.emit(token, op, result)
            except RuntimeError:
                pass
        threading.Thread(target=run, daemon=True).start()

    def read(self, text, key):
        self.stop()
        try:
            choose('output', key)
        except ValueError as exc:
            self.status.emit(str(exc))
            return
        self.output_key = key
        self.state('speaking')
        self.status.emit('Preparing local voice…')
        self.worker('play', lambda:synthesize(text))

    def fail(self, token, message):
        if token == self.token:
            self.stop()
            self.status.emit(message)

    def finish(self, token, op, data):
        if token != self.token:
            return
        if isinstance(data, ValueError):
            self.fail(token, str(data))
        elif op == 'play':
            try:
                lib = media()
                self.sink = lib.QAudioOutput(choose('output', self.output_key), self)
                self.buf = QBuffer(self)
                self.buf.setData(QByteArray(data))
                self.buf.open(QIODevice.ReadOnly)
                self.player = lib.QMediaPlayer(self)
                self.player.setAudioOutput(self.sink)
                self.player.errorOccurred.connect(lambda *_:self.fail(token, 'The audio output could not play this voice.'))
                self.player.mediaStatusChanged.connect(lambda s:self.fail(token, 'Finished reading.')
                                                       if s == lib.QMediaPlayer.EndOfMedia else None)
                self.player.setSourceDevice(self.buf)
                if self.player is not None:
                    self.player.play()
                    self.status.emit('Reading aloud · Press Esc to stop')
            except Exception:
                self.fail(token, 'The selected speaker is unavailable.')
        else:
            self.stop()
            self.words.emit(data)
            self.status.emit('Review your draft before sending.')

    def record(self, key):
        self.stop()
        try:
            if not dictation_ready():
                raise ValueError('Set up offline dictation in Compute → Voice first.')
            lib = media()
            dev = choose('input', key)
            fmt = dev.preferredFormat()
            self.fmt = (fmt.sampleFormat().name, fmt.sampleRate(), fmt.channelCount())
            self.source = lib.QAudioSource(dev, fmt, self)
            self.stream = self.source.start()
            if self.stream is None or self.source.error().value != 0:
                raise ValueError('Cannot access the microphone. Check its permissions.')
            self.stream.readyRead.connect(self.collect)
            self.timer.start(30000)
            self.state('recording')
            self.status.emit('Listening locally · Stop to transcribe · Esc discards')
        except ValueError as exc:
            self.fail(self.token, str(exc))
        except Exception:
            self.fail(self.token, 'Cannot access this microphone. Check its permissions.')

    def collect(self):
        if self.stream is not None:
            self.raw.extend(bytes(self.stream.readAll()))
            if len(self.raw) > 32*1024*1024:
                self.fail(self.token, 'Recording too large. Try a shorter message.')

    def transcribe(self):
        if self.mode != 'recording':
            return
        self.collect()
        if not self.source:
            return
        raw, fmt = bytes(self.raw), self.fmt
        self.stop()
        self.state('transcribing')
        self.status.emit('Transcribing locally…')
        self.worker('text', lambda:recognize(pcm_wave(raw, *fmt)))
