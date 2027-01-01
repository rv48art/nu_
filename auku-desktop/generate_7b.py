# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'studio'))
import desk_rules as r
src=(root/'auku_7B.nu').read_text('utf8')
tag,base,name,ctx,limit,temp=r.evaluate(src,0)
assert tag=='auku_:7b' and base=='qwen2.5:7b-instruct' and name=='auku_ 7B'
assert (ctx,limit,temp)==(4096,1024,0.4)
for a,b,res in [(1,1,tag),(0,1,base),(0,0,'')]:
    assert r.evaluate(src,2,a,b)==[res]
system,=r.evaluate(src,1,r.call('Mind',1,0)[0],'General','')
assert 'auku_' in system and '7B' in system
for mode in ('Code','Knowledge','How-to','Creative'):
    assert 'demo-data' in r.evaluate(src,1,'Answer concisely.',mode,'demo-data')[0]
model=f'FROM {base}\nPARAMETER temperature {temp}\nPARAMETER num_ctx {ctx}\nPARAMETER num_predict {limit}\nSYSTEM """{system}"""\n'
(root/'Modelfile.7b').write_text(model,encoding='utf8',newline='\n')
symbols=r.nu.notation(src,True)
assert r.evaluate(r.nu.notation(symbols,False),0)==r.evaluate(src,0)
(root/'auku_7B.nus').write_text(symbols,encoding='utf8',newline='\n')
print('auku_ 7B program verified. Generated nu_ symbols and Ollama settings.')

for name in ('Focus','Compute'):
    program=(root/(name+'.nu')).read_text('utf8')
    symbols=r.nu.notation(program,True)
    restored=r.nu.notation(symbols,False)
    tests=[(mode,'General') for mode in range(5)] if name=='Focus' else [(0,0),(0,1),(0,2),(1,2048),(1,4096),(1,8192),(2,0)]
    for arguments in tests:
        assert r.evaluate(restored,*arguments)==r.evaluate(program,*arguments)
    (root/(name+'.nus')).write_text(symbols,encoding='utf8',newline='\n')
    print(name+' symbol round trip passed.')
