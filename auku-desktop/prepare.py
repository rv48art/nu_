# SPDX-License-Identifier: GPL-3.0-or-later
"""Assemble the desktop source under a fresh ignored output folder."""
from pathlib import Path
import shutil,sys
here=Path(__file__).resolve().parent
repo=here.parent
if len(sys.argv)!=2 or sys.argv[1] not in ('windows','linux'):
    raise SystemExit('Run python prepare.py windows or python prepare.py linux')
platform=sys.argv[1]
out=here/'out'/'1.2'/platform
if out.exists():raise SystemExit('Keep your old work. Use a fresh checkout or rename the previous output first.')
def copy(src,rel):
    dest=out/rel
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src,dest)
for rel in ('LICENSE','NOTICE.md','FREEWARE.md','studio/desk_rules.py','studio/desk_web.py','studio/Assistant/Desktop.nu','oidar/nu/Oidar.nu','sdk/fonts/NuMono-Regular.ttf','sdk/fonts/NuSymbols.ttf','sdk/fonts/OFL.txt'):
    copy(repo/rel,rel)
for name in 'matrixops legacy compact language5 constants lexicon macros directlex geometric_commands compound_commands polymorph nu_glyph operand_extended parameter_codec nu_language'.split():
    f='sdk/'+name+'.py';copy(repo/f,f)
for f in (repo/'shared/auku').glob('*.nu'):copy(f,f.relative_to(repo))
for folder in (here,here/platform):
    for f in folder.iterdir():
        if f.is_file() and f.name!='prepare.py':copy(f,f.name)
print('Prepared',out)
