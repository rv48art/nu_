# nu_ Round and nu_ Mono

[Try the editable specimen](Specimen.html) · [Font licence](fonts/OFL.txt)

nu_ is freeware. The type family ships in Portal 0.2.2, with no system font change required. The four TrueType files work independently of the app.

- **nu_ Mono Regular** is the default across Portal, Home, the app picker, code and Terminal. Source characters keep fixed advances. Contextual programming ligatures are disabled.
- **Apps → Appearance → nu_ Round** switches the Linux interface to the proportional family. Code and the Android picker keep nu_ Mono. Choose nu_ Mono to return to the default.
- The n and u share a mirrored shoulder. A rounded underscore, dotted zero and barred capital I keep the language mark and small coding details recognizable.

## Install on another computer

Extract the full folder before opening Specimen.html. Windows users can select the four TTFs in fonts, right-click and choose Install. On Linux, place the TTFs inside `~/.local/share/fonts/nu` and run `fc-cache -f` if needed. Restart the application in which you want to use the fonts. Select nu_ Round or nu_ Mono. No desktop-wide system setting is changed by Portal.

## Language coverage

All four faces carry 59 private-use instruction characters in U+E000 through U+E01C and U+E100 through U+E11D. The first group encodes each instruction number in an eight-position dot matrix. The next 25 use geometric spellings, and the final five use arcs, waves and a ring. Multiple spellings can share a code point. The font does not change compiled programs. Keep the fonts with symbol-based documents or supply a plain-word version for other readers.

## Build and attribution

`build.py` reads the included unmodified font sources, rounds the terminals, draws the custom characters and instructions, and writes four fonts. Rebuild in a working copy with Python and fontTools 4.69.1. Run `python build.py`, followed by `python test_fonts.py`. The UI outlines derive from Inter 4.1 and the coding face from JetBrains Mono 2.304. The upstream files were extracted from the Debian packages in this release. Source notices are in sources. The font families are provided under the SIL Open Font License 1.1. The nu_ typefaces are independent modifications.
