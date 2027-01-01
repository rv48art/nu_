# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import shutil,json,sys
src=Path('sdk')
dest=Path('.work/portal43/sdk')
dest.mkdir(parents=True,exist_ok=True)
for path in list(src.glob('*.py'))+[src/'native.c',src/'np1_native.h',src/'container_native.h',src/'fonts/NuSymbols.ttf']:
    if path.name.startswith('test_'):continue
    out=dest/path.relative_to(src)
    out.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(path,out)
for name in ('NuRound-Regular.ttf','NuRound-SemiBold.ttf','NuRound-Bold.ttf','NuMono-Regular.ttf','OFL.txt'):
    shutil.copyfile(Path('typography/fonts')/name,dest/'fonts'/name)
sys.path.insert(0,str(src.resolve()))
import nu_language as nu
out=Path('.work/portal43/programs')
out.mkdir(parents=True,exist_ok=True)
for s in Path('portal/programs').glob('*.nu'):
    name=s.stem
    words=s.read_text('utf8')
    sym=nu.notation(words,True)
    code=nu.compile_text(words)
    assert nu.compile_text(sym)==code
    (out/(name+'.nu')).write_bytes(words.encode())
    (out/(name+'.nus')).write_bytes(sym.encode())
    (out/(name+'.nub')).write_bytes(code)
    print(name,len(words.encode()),len(sym.encode()),len(code))

def quote(s):
    # Use portable octal escapes so a Windows compiler sees the same UTF-8 bytes.
    return '"'+''.join('\\%03o'%b for b in s.encode('utf8'))+'"'
spec=nu.directlex.registry(nu.cc.schema()['version'])
mapping={c['id']:c['opcode'] for c in spec['commands']}
defs=['/* Generated from the canonical nu_ SDK, do not edit. */',
      'static const Token tokens[]={']
for spelling,i in sorted(nu.TOKENS.items()):
    op=mapping.get(i,i)
    assert 0<=op<=255 and not any(ch.isspace() for ch in spelling)
    defs.append('{%s,%s,%s,%d},'%(quote(spelling),quote(nu.notation(spelling,True)),quote(nu.notation(spelling,False)),op))
defs.extend(['};','static const Combine combos[]={'])
for (a,b),c in sorted(nu.cc._PAIRS.items()):
    defs.append('{%d,%d,%d},'%(mapping.get(a,a),mapping.get(b,b),mapping[c]))
defs.extend(['};',''])
(dest/'nu_commands.h').write_bytes('\n'.join(defs).encode())
print('Compiled guest vocabulary',len(nu.TOKENS),'spellings',len(nu.BY_ID),'operations')
