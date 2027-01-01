"""Reference vectors for Android. Generates the desktop side of the comparison."""
import argparse
import base64
import hashlib
import json
import math
from pathlib import Path
import sys
import itertools

HERE = Path(__file__).resolve().parent
SDK = HERE.parent / 'sdk'
sys.path.insert(0,str(SDK))
import nu_language as nu
import symbol_reference

def close(a,b):
    if len(a)!=len(b):return False
    return all(math.isclose(float(i),float(j),rel_tol=1e-10,abs_tol=1e-12)
               if type(i)==float or type(j)==float else i==j for i,j in zip(a,b))

def record(name,source,expected):
    glyphs=nu.notation(source)
    raw=nu.compile_text(source)
    compiled=nu.optimized(raw)
    if nu.compile_text(glyphs)!=raw:raise ValueError('notation '+name)
    vals=[nu.execute(p) for p in (raw,compiled)]
    if not all(close(v,expected) for v in vals):raise ValueError('result '+name)
    return dict(name=name,source=source,glyphs=glyphs,expected=vals[0],
                nub_base64=base64.b64encode(compiled).decode('ascii'),
                nub_sha256=hashlib.sha256(compiled).hexdigest())

def vectors():
    samples=symbol_reference.examples()
    items=json.loads((SDK/'symbols/catalog.json').read_text('utf8'))
    values=[]
    for row in items:
        name=row['name']
        src,result=samples[name]
        code=nu.TOKENS[name]
        if code!=row['id'] or row['codepoint']!=f'U+{0xe000+code:04X}':raise ValueError(name)
        values.append(dict(record(name,src,[result]),id=code,codepoint=row['codepoint'],
                           canonical=nu.BY_ID[code],geometry=name in nu.geo.PATTERNS))
    if (len(values),len({x['id'] for x in values}),len({x['name'] for x in values}),sum(x['geometry'] for x in values))!=(84,59,84,25):
        raise ValueError('wrong symbol inventory')
    programs=[]
    for name,want in [('Signal',[49,8]),('Glyphs',[81,8]),('Vector',[32]),
                      ('Orbit',[5,4,3,2,1]),('Pulse',[9]*32)]:
        path=HERE.parent/'studio'/'Programs'/(name+'.nu')
        programs.append(record(path.name,path.read_text('utf8'),want))
    fonts={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (SDK/'fonts'/k for k in ('NuGeometry.ttf','NuSymbols.ttf'))}
    # Version 1 inventories glyph fonts. Validate the matching UI face separately.
    mono=hashlib.sha256((SDK/'fonts/NuMono-Regular.ttf').read_bytes()).hexdigest()
    if mono!='18bc1f897c3a28b3be67df79a05a1c8a1348b38ba2160d21a1596810ef8ee958':
        raise ValueError('Unexpected nu_ Mono')
    return dict(format=1,language='nu_ 1.0.89',origin='desktop reference',tested_on_android=False,
                fonts=fonts,symbols=values,programs=programs)

def test_plan():
    source=(HERE/'Readiness.nu').read_text('utf8')
    gates=json.loads((HERE/'milestones.json').read_text('utf8'))
    if len(gates)!=8 or len({x[0] for x in gates})!=8:raise ValueError('milestone inventory')
    for mask in itertools.product((0,1),repeat=len(gates)):
        flags=dict(zip([x[0] for x in gates],mask))
        result=nu.execute(nu.compile_text(source,flags))
        if 0 in mask:
            i=mask.index(0)
            target=f'Next {i+1}/8  {gates[i][1]}'
        else:
            target='All eight milestones have recorded evidence. Conduct final release review.'
        if result!=[target]:raise ValueError((mask,result))
    print('PASS 256 combinations of evidence flags in Readiness.nu')

def compare(archive,current):
    # zlib can select different encodings. Require the exact public schema and
    # source/expectations, then verify every stored executable independently.
    for key in ('symbols','programs'):
        for old,row in zip(archive[key],current[key],strict=True):
            data=base64.b64decode(old.pop('nub_base64'),validate=True)
            if hashlib.sha256(data).hexdigest()!=old.pop('nub_sha256'):raise ValueError('digest')
            row.pop('nub_base64')
            row.pop('nub_sha256')
            if not close(nu.execute(data),row['expected']):raise ValueError('stored output '+row['name'])
    if archive!=current:raise ValueError('reference mismatch')

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--export',type=Path,help='write a new JSON file, refusing to overwrite')
    args=cli.parse_args()
    test_plan()
    data=vectors()
    if args.export:
        with args.export.open('x',encoding='utf8',newline='\n') as f:
            json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)
            f.write('\n')
        dest=args.export
    else:
        dest=HERE/'vectors.json'
    compare(json.loads(dest.read_text('utf8')),data)
    print('PASS 84 symbols, 59 IDs, 25 aliases and five programs with names, glyphs and .nub')
    print('Desktop reference only. Run RuntimeChecks on Android for the device result.')
