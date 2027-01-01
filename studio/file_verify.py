"""Noninteractive verification of an installed reader. No network or user files."""
from pathlib import Path
import io
import sys
import os
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parent/"sdk")]
import nu_file as codec
import file_panel
import file_reader
import nu_language
if sys.platform=="win32":
    import pypdfium2
    file_reader.media_program()
if codec.decision(4,0)!=3:raise ValueError("Program policy failed")
for name in ("Test.png","Test.wav","Test.mov","Test.nu","Test.txt"):
    buf=io.BytesIO()
    raw=b"nu_ Files self-check"
    first=codec.encode(io.BytesIO(raw),buf,name,len(raw))
    result=io.BytesIO();buf.seek(0)
    if first!=codec.decode(buf,result) or result.getvalue()!=raw:raise ValueError(name)
