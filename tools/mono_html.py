# SPDX-License-Identifier: GPL-3.0-or-later
"""Keep the shipped offline HTML usable without installing a font."""
import base64
from pathlib import Path

FONTS = Path(__file__).resolve().parents[1] / 'sdk/fonts'


def embed_mono(html):
    token = '@MONO_FACE@'
    if html.count(token) != 1:
        raise ValueError('Missing or duplicated nu_ Mono placeholder')
    encoded = base64.b64encode((FONTS / 'NuMono-Regular.ttf').read_bytes()).decode('ascii')
    licence = (FONTS / 'OFL.txt').read_text('utf8')
    if '*/' in licence or '</style' in licence.lower():
        raise ValueError('Invalid font licence text')
    return html.replace(token, f'/* {licence} */\n@font-face{{font-family:"nu_ Mono";'
                         f'src:url(data:font/ttf;base64,{encoded}) format("truetype")}}')
