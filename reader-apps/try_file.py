# SPDX-License-Identifier: GPL-3.0-or-later
"""Test a trusted reader with a single local file, in the reference nu_ VM."""
import os,sys,time,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import reader
from reader import nu_read
LIMITS={'info':64<<20,'lines':4<<20,'bytes':1<<20}

def local(p):
    if str(p).startswith(('\\\\','//')):raise ValueError('Choose a local file.')
    p=Path(p).absolute()
    if p.resolve()!=p or not p.is_file():raise ValueError('Choose a regular file without links.')
    return p

def preview(mode,source,file):
    if mode not in LIMITS:raise ValueError('Choose the input mode.')
    program=reader.program(local(source),{})
    path=local(file)
    # This process is private to one preview. Match the limits of an exported app.
    nu_read.LIMITS.update(LIMITS)
    nu_read.MAX_EVENTS=8192
    end=time.monotonic()+15
    output=[]
    size=0
    for result in nu_read.read(program,path,mode):
        if time.monotonic()>end:raise ValueError('Stopped after 15 seconds. Try less data.')
        for item in result:
            if type(item) not in (int,float,str):raise ValueError('Print a number or a string.')
            s=str(item)+'\n'
            size+=len(s.encode())
            if '\0' in s or size>65536:raise ValueError('Use up to 64 KiB of output without NUL.')
            output.append(s)
    return ''.join(output)

if __name__=='__main__':
    try:
        if len(sys.argv)!=4:raise ValueError('Use try_file.py MODE PROGRAM INPUT')
        value=preview(*sys.argv[1:])
        print(json.dumps({'text':value},ensure_ascii=True))
    except (ValueError,OSError,ArithmeticError,RuntimeError) as error:
        print(json.dumps({'error':str(error)[:250]},ensure_ascii=True))
        sys.exit(2)
