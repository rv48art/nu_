"""Shared entry point for the nu_ release rules. No executable configuration files."""
from pathlib import Path
import functools, re, sys

BASE = Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parent/'sdk'))
import nu_language as nu

def check(ok,reason):
    if not ok: raise ValueError(reason)

@functools.lru_cache(maxsize=32)
def load(name):
    check(re.fullmatch(r'[a-z]+/[A-Za-z]+',name), 'Use a built-in policy')
    path=BASE/(name+'.nu')
    coded=path.with_suffix('.nus')
    for f in (path,coded):
        check(f.is_file() and f.resolve()==f and 1<=f.stat().st_size<=32768, 'Use a trusted policy pair')
    source=path.read_text('utf-8')
    glyphs=coded.read_text('utf-8')
    check(nu.notation(source)==glyphs,'Policy symbol transcription mismatch')
    return source,glyphs

def decide(name,**facts):
    source,glyphs=load(name)
    check(all(type(q) is bool for q in facts.values()),'Use explicit boolean facts')
    inputs={k:int(v)for k,v in facts.items()}
    text=nu.compile_text(source,inputs)
    check(nu.compile_text(glyphs,inputs)==text,'Both nu_ notations must compile identically')
    result=nu.execute(text)
    check(len(result)==1 and type(result[0]) is str and re.fullmatch('[a-z][a-z-]{1,39}',result[0]),'Return a single decision')
    return result[0]
