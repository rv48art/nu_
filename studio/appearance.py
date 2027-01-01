"""Per-user appearance choices and the display colours derived from them."""
from dataclasses import asdict, dataclass, replace
import json
import os
from pathlib import Path
import re
import tempfile


UI_FAMILY = 'nu_ Mono'


def normalise(value):
    if not isinstance(value, str) or not re.fullmatch(r'#?[0-9a-fA-F]{6}', value.strip()):
        raise ValueError('Enter six hex digits, such as #B0B0B0.')
    return '#' + value.strip().lstrip('#').upper()


def config_path():
    root = os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config'
    return Path(root) / 'nu-os' / 'appearance.json'


@dataclass(frozen=True)
class Appearance:
    mode: str = 'black'
    text: str = '#FFFFFF'
    ui: str = '#FFFFFF'

    def __post_init__(self):
        if self.mode not in ('black', 'white'):
            raise ValueError('Unknown background')
        for field in ('text', 'ui'):
            object.__setattr__(self, field, normalise(getattr(self, field)))

    def with_mode(self, mode):
        if mode == self.mode:
            return self
        # The default ink follows the background. Preserve user-selected hues.
        old, new = ('#FFFFFF', '#000000') if mode == 'white' else ('#000000', '#FFFFFF')
        return replace(self, mode=mode, **{k: new for k in ('text', 'ui') if getattr(self, k) == old})

    @classmethod
    def load(cls, path):
        try:
            with path.open('rb') as f:
                obj = json.loads(f.read(4097))
            if set(obj) != {'mode', 'text', 'ui'}:
                return cls()
            return cls(**obj)
        except (OSError, ValueError, TypeError, RecursionError):
            return cls()

    def save(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
            temp = Path(f.name)
        try:
            temp.write_text(json.dumps(asdict(self)), encoding='utf-8')
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def rgb(colour):
    return tuple(int(colour[i:i+2], 16) for i in (1, 3, 5))


def mix(a, b, amount):
    return '#' + ''.join(f'{round(x+(y-x)*amount):02X}' for x, y in zip(rgb(a), rgb(b)))


def luminance(colour):
    def linear(channel):
        v = channel / 255
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    r, g, b = map(linear, rgb(colour))
    return .2126*r + .7152*g + .0722*b


def contrast(a, b):
    x, y = sorted([luminance(a), luminance(b)])
    return (y+.05)/(x+.05)


def readable(colour, surface, ink, minimum=4.5):
    """Move towards contrasting ink only as far as legibility requires."""
    for fraction in range(101):
        test = mix(colour, ink, fraction/100)
        if contrast(test, surface) >= minimum:
            return test
    return ink


class Palette:
    def __init__(self, a):
        black, white = '#000000', '#FFFFFF'
        self.base, self.ink = (black, white) if a.mode == 'black' else (white, black)
        self.panel = mix(self.base, self.ink, .052)
        self.well = mix(self.base, self.ink, .016)
        self.control = mix(self.base, self.ink, .096)
        self.edge = mix(self.base, self.ink, .21)
        self.handle = mix(self.base, self.ink, .32)
        self.ui = readable(a.ui, self.control, self.ink)
        self.hover = mix(self.control, self.ui, .09)
        # Calculate against the most demanding possible active tab. Changing the
        # UI tint must not silently change a separately chosen text colour.
        self.text = readable(a.text, mix(self.control, self.ink, .14), self.ink)
        self.muted = readable(mix(self.base, self.text, .68), self.control, self.ink)
        self.on_ui = max((black, white), key=lambda c: contrast(c, self.ui))
        self.selected = mix(self.control, self.ui, .14)
        self.primary_hover = mix(self.ui, self.ink, .28)
        if self.primary_hover == self.ui:
            self.primary_hover = mix(self.ui, self.base, .13)
        self.on_hover = max((black, white), key=lambda c: contrast(c, self.primary_hover))

    def stylesheet(self):
        return SHEET % dict(vars(self), family=UI_FAMILY)


SHEET = """
QWidget {color:%(text)s; font:15px "%(family)s"; background:transparent;}
QFrame#bar {background:%(base)s; border-bottom:1px solid %(edge)s}
QFrame#panel {background:%(panel)s; border:1px solid %(edge)s; border-radius:18px}
QFrame#inner {background:%(well)s; border:1px solid %(edge)s; border-radius:12px}
QLabel[tone="muted"] {color:%(muted)s}
QLabel[tone="ui"] {color:%(ui)s}
QLabel#splash {background:%(base)s; color:%(text)s; font-weight:800; font-size:66px}
QPushButton {text-align:center; padding:9px 11px; border:1px solid %(edge)s;
 background:%(control)s; border-radius:9px; font-weight:600;}
QPushButton#tool {text-align:left; font-size:14px; padding:9px 10px}
QPushButton#dock {font-size:14px; padding:11px 12px; border-radius:11px; background:%(panel)s}
QPushButton#dock:hover {background:%(hover)s; border-color:%(ui)s}
QPushButton#flat {padding:8px 7px; border:1px solid transparent; background:transparent;}
QPushButton#symbol {font-size:14px; text-align:left; padding:8px;}
QPushButton:hover, QPushButton#flat:hover, QPushButton#symbol:hover {
 background:%(hover)s; border-color:%(ui)s}
QPushButton#active {background:%(selected)s; border:1px solid %(ui)s}
QPushButton#primary {background:%(ui)s; color:%(on_ui)s; border:1px solid %(ui)s;}
QPushButton#primary:hover {background:%(primary_hover)s; color:%(on_hover)s;}
QPushButton:pressed, QPushButton#flat:pressed, QPushButton#symbol:pressed {background:%(selected)s}
QPushButton:focus, QPushButton#flat:focus, QPushButton#symbol:focus,
QPushButton#active:focus, QLineEdit:focus, QPlainTextEdit:focus {border:1px solid %(ui)s}
QPushButton#primary:focus {border:1px dashed %(on_ui)s}
QPlainTextEdit, QLineEdit {background:%(well)s; color:%(text)s; border:1px solid %(edge)s;
 selection-background-color:%(ui)s; selection-color:%(on_ui)s; placeholder-text-color:%(muted)s}
QPlainTextEdit {border-radius:12px; font-size:17px; padding:14px}
QPlainTextEdit#output {font-size:21px;}
QLineEdit {padding:9px 13px; border-radius:9px}
QLineEdit[hex="true"] {font-size:16px; letter-spacing:1px;}
QScrollArea {border:0}
QScrollBar:vertical {width:9px; background:%(panel)s}
QScrollBar:horizontal {height:8px; background:%(panel)s}
QScrollBar::handle {background:%(handle)s; min-height:26px; min-width:26px; border-radius:4px}
QScrollBar::handle:hover {background:%(ui)s}
QScrollBar::add-page, QScrollBar::sub-page {background:%(panel)s}
QScrollBar::add-line, QScrollBar::sub-line {height:0; width:0}
QToolTip, QMenu, QMessageBox {background:%(panel)s; color:%(text)s; border:1px solid %(edge)s}
QMenu::item:selected {background:%(ui)s; color:%(on_ui)s}
"""
