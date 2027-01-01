from pathlib import Path
import sys,json,base64,shutil,hashlib,math
base=Path(__file__).resolve().parents[1]
import argparse
parser=argparse.ArgumentParser(description='Regenerate the Home language assets from the desktop sources')
parser.add_argument('--system',type=Path,default=base.parent,help='nu_ OS RC3 source folder with sdk, android and studio')
proj=parser.parse_args().system.resolve()
sys.path.insert(0,str(proj/'sdk'))
import nu_language as nu
import symbol_reference
v=json.loads((proj/'android/vectors.json').read_text('utf8'))
dest=base/'assets'
dest.mkdir(exist_ok=True)
for f,sha in v['fonts'].items():
    raw=(proj/'sdk/fonts'/f).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError(f)
    (dest/f).write_bytes(raw)
words=sorted(nu.TOKENS.items())
assert all('\n' not in s and '\t' not in s and ' ' not in s for s,vv in words)
(dest/'tokens.txt').write_text(''.join(f'{s}\t{i}\n' for s,i in words),encoding='utf8',newline='\n')
suite=[]
def b64(s):
    if type(s)==str:s=s.encode('utf8')
    return base64.b64encode(s).decode()
def encode(items):
    return ';'.join(('i'+str(x)) if type(x)==int else ('d'+str(x)) if type(x)==float else 's'+b64(x) for x in items)
examples=symbol_reference.examples()
for item in v['symbols']+v['programs']:
    raw=nu.compile_text(item['source'])
    assert raw==nu.compile_text(item['glyphs'])
    assert item['expected']==nu.execute(raw)
    item['raw']=b64(raw)
    suite.append('\t'.join([item['name'],b64(item['source']),b64(item['glyphs']),item['nub_base64'],b64(raw),encode(item['expected'])]))
ops=[]
for f in sorted((proj/'studio/System').glob('*.nu')):
    text=f.read_text('utf8')
    raw=nu.compile_text(text)
    result=nu.execute(raw)
    ops.append(dict(name=f.name,source=text,count=len(result)))
    suite.append('\t'.join([f.name,b64(text),b64(nu.notation(text)),b64(raw),b64(raw),encode(result)]))
if len(ops)!=13:raise ValueError('Expected the 13 nu_ OS RC3 programs')
v['policies']=ops
(dest/'examples.json').write_text(json.dumps(v,ensure_ascii=False,indent=1)+'\n',encoding='utf8',newline='\n')
tests=base/'tests'
tests.mkdir(exist_ok=True)
(tests/'reference.tsv').write_text('\n'.join(suite)+'\n',encoding='utf8',newline='\n')
import struct
sys.path.insert(0,str(proj/'studio'))
import recipes
bands=recipes.weave()['bands']
assert len(bands)==168
with (dest/'weave.bin').open('wb') as f:
    for band in bands:f.write(struct.pack('>243f',*band))
print('Prepared',len(words),'tokens,',len(v['symbols']),'symbols,',len(v['programs']),'examples,',len(ops),'system programs')
