# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the offline installation check. Never create an application or change associations."""
from pathlib import Path
import hashlib,sys,stat
HERE=Path(__file__).resolve().parent
def verify():
    files=(HERE/'SHA256SUMS').read_text('utf8').splitlines()
    if len(files)<40:raise ValueError('Missing installation index')
    for row in files:
        want,rel=row.split('  ',1)
        p=HERE/rel
        if not p.is_relative_to(HERE) or p.resolve()!=p or not p.is_file() or getattr(p.lstat(),'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise OSError('Check installation paths.')
        with p.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=want:raise OSError('Installation changed.')
    sys.path.insert(0,str(HERE))
    import builder
    app=builder.application()
    w=builder.Window()
    if w.mode!='lines' or w.suffix!='.exe':raise ValueError('Mode catalogue failed.')
    a=builder.reader.program(HERE/'examples/Count.nu',{})
    b=builder.reader.program(HERE/'examples/Count.nuapp',{})
    if a!=b:raise ValueError('Source check failed.')
    if builder.reader.digest(HERE/'host/reader-x64.exe')!=builder.reader.HOST_HASH:raise ValueError('Reader template changed.')
    out=builder.test_program(HERE/'examples/Count.nuapp',HERE/'examples/Colours.nufile','lines')
    if out.get('text')!='Lines\n11\nBlue\n5\nRed\n3\nGold\n2\nOther\n1\n':raise ValueError('Preview failed.')
    w.close()
    if sys.stdout:print('PASS',len(files),'installed files, runtime, samples, VM and template')
if __name__=='__main__':verify()
