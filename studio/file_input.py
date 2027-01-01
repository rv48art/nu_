# SPDX-License-Identifier: GPL-3.0-or-later
"""One explicitly selected reader and one input. Runs in a separate process."""
from pathlib import Path
import json
import sys
import os

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'sdk'),str(ROOT/'tools')]
import nu_file
import apphost
import nu_read

def evaluate(source,data,mode,expected,program_hash):
    reader=nu_file.check_file(Path(source))
    program=apphost.program(reader,{})
    import hashlib
    if hashlib.sha256(program).hexdigest()!=program_hash:
        raise ValueError('The selected program changed. Choose it again.')
    lines=[]
    n=0
    for result in nu_read.read(program,Path(data),mode,expected=expected):
        if result:
            text=json.dumps(result,ensure_ascii=False,allow_nan=False)
            n+=len(text.encode('utf8'))+1
            if n>131072:raise ValueError('The output exceeds 128 KiB. Try a summary or a smaller input.')
            lines.append(text)
    return '\n'.join(lines) or 'Program completed without printed output.'

if __name__=='__main__':
    try:
        if len(sys.argv)!=6:raise ValueError('Select a program and a file')
        answer=evaluate(*sys.argv[1:])
        sys.stdout.buffer.write(answer.encode('utf8'))
    except (OSError,ValueError,TypeError,KeyError,IndexError,RuntimeError,MemoryError,ArithmeticError) as err:
        note='Could not read the file.' if isinstance(err,OSError) else str(err)[:300]
        sys.stderr.buffer.write(note.encode('utf8','replace'))
        raise SystemExit(1)
