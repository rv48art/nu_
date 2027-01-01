"""Portable nu_ source runner and the nu_ OS build entry point.

Run .nu or .nus source and .nub bytecode on the bounded reference VM.
Use the isolated native worker inside nu_ OS for untrusted programs.
"""
import argparse
import json
import math
from pathlib import Path
import runpy
import sys
import zlib

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'sdk'),str(ROOT/'studio'),str(ROOT/'tools')]
import nu_language as nu
import recipes


def test():
    from symbol_reference import examples
    cases=examples()
    catalogue=json.loads((ROOT/'sdk/symbols/catalog.json').read_text('utf8'))
    if len(catalogue)!=84 or len({r['id'] for r in catalogue})!=59:raise ValueError('Symbol inventory')
    for row in catalogue:
        name=row['name']
        src,result=cases[name]
        binary=nu.compile_text(src)
        if nu.compile_text(nu.notation(src))!=binary:
            raise ValueError('Glyph mismatch for '+name)
        actual=nu.execute(nu.optimized(binary))
        if len(actual)!=1 or not math.isclose(float(actual[0]),result):
            raise ValueError('Example failed for '+name)
    print('All 84 examples passed with names and glyphs on the reference VM.')
    for program,expected in [('Signal',[49,8]),('Glyphs',[81,8]),('Vector',[32]),
                             ('Orbit',[5,4,3,2,1]),('Pulse',[9]*32)]:
        src=(ROOT/'studio/Programs'/(program+'.nu')).read_text('utf8')
        if nu.execute(nu.optimized(nu.compile_text(src)))!=expected:raise ValueError(program)
    print('All five Studio programs passed.')
    for name in recipes.PROGRAMS:
        if not recipes.run(name):raise ValueError(name)
    print('All',len(recipes.PROGRAMS),'OS programs returned preview results.')


def main():
    if sys.argv[1:2]==['app']:
        import apphost
        return apphost.cli(sys.argv[2:])
    if sys.argv[1:2]==['project']:
        import nu_project
        return nu_project.cli(sys.argv[2:])
    if sys.argv[1:2]==['file']:
        import nu_file
        return nu_file.cli(sys.argv[2:])
    parser=argparse.ArgumentParser(prog='nu_',description=__doc__)
    parser.add_argument('--version',action='version',version='nu_ 1.0.90   /   nu_ OS tools 2.1 RC4')
    commands=parser.add_subparsers(dest='operation',required=True)
    def add_inputs(cmd):
        cmd.add_argument('--arg',action='append',default=[],metavar='NAME=VALUE')
        cmd.add_argument('--read',action='append',default=[],metavar='NAME=FILE',help='bind up to 4096 UTF-8 bytes from a selected local file')
    cmd=commands.add_parser('read',help='let a trusted nu_ program read one file as metadata, lines or bytes')
    cmd.add_argument('source',type=Path)
    cmd.add_argument('file',type=Path)
    cmd.add_argument('--mode',choices=('info','lines','bytes'),default='info')
    add_inputs(cmd)
    for name in ('run','build','glyphs','names'):
        cmd=commands.add_parser(name)
        cmd.add_argument('source',type=Path)
        if name in ('build','glyphs','names'):cmd.add_argument('destination',type=Path)
        if name in ('run','build'):add_inputs(cmd)
        if name=='run':cmd.add_argument('--native',action='store_true',help='use a local native build for trusted input only')
    cmd=commands.add_parser('check',help='validate a program and measure its bytecode without running it')
    cmd.add_argument('source',type=Path)
    add_inputs(cmd)
    cmd=commands.add_parser('events',help='run a trusted stateful program on a JSON array of events')
    cmd.add_argument('source',type=Path)
    cmd.add_argument('inputs',type=Path)
    add_inputs(cmd)
    cmd=commands.add_parser('system',help='show the OS programs or run a preview')
    cmd.add_argument('name',choices=sorted(recipes.PROGRAMS),nargs='?')
    cmd.add_argument('--arg',action='append',default=[],metavar='NAME=VALUE')
    cmd.add_argument('--source',action='store_true')
    commands.add_parser('project',help='verify a collection or compile nu_ units to a fresh engine project')
    commands.add_parser('app',help='build a Windows EXE or Android APK from nu_ VM source')
    commands.add_parser('file',help='encode, verify or decode nu_ media and programs')
    commands.add_parser('test',help='run all symbol examples and previews without third-party modules')
    cmd=commands.add_parser('os',help='display the plan or build the complete distribution on Windows')
    cmd.add_argument('mode',choices=('plan','build'))
    cmd.add_argument('args',nargs=argparse.REMAINDER)
    args=parser.parse_args()
    action=args.operation
    if action=='test':
        test()
        return
    if action=='os':
        if args.mode=='build' and not (ROOT/'build/prepare.sh').is_file():
            parser.error('Use the full distribution source and build-inputs to create images.')
        script=ROOT/'tools/rebuild.py'
        sys.argv=[str(script),*args.args]
        if args.mode=='plan':sys.argv.append('--plan')
        runpy.run_path(str(script),run_name='__main__')
        return
    if action=='system':
        if not args.name:
            for name,(desc,_) in recipes.PROGRAMS.items():print(f'{name:<12} {desc}')
        elif args.source:
            print(recipes.source(args.name),end='')
        else:
            for item in recipes.run(args.name,**nu.arguments(args.arg)):print(item)
        return
    with args.source.open('rb') as f:
        header=f.readline(160)
        if header.startswith((b"# @unit ",b"# @asset ")):
            if action not in ("build","check") or args.arg or args.read:
                raise ValueError("Use check or build for an engine unit or asset. No target code will run.")
            import nu_project
            kind,size,digest=nu_project.one(args.source,args.destination if action=='build' else None)
            print(f"{kind} · {size} bytes · SHA-256 {digest}")
            return
        f.seek(0)
        data=f.read(2*nu.LIMIT+1)
    if len(data)>2*nu.LIMIT:raise ValueError('File exceeds the source limit')
    source=args.source.suffix.lower() in nu.SOURCE_SUFFIXES
    if action in ('glyphs','names'):
        if not source:raise ValueError('Conversion needs .nu or .nus source')
        text=nu.source_text(data)
        converted=nu.notation(text,action=='glyphs')
        if nu.compile_text(text)!=nu.compile_text(converted):
            raise ValueError('Conversion changed the compiled program')
        with args.destination.open('x',encoding='utf8',newline='\n') as f:
            f.write(converted)
        print(args.destination)
        return
    if source:
        values=nu.arguments(args.arg)
        if args.read:
            import nu_read
            values=nu_read.bind(args.read,values)
        data=nu.optimized(nu.compile_text(nu.source_text(data),values))
    elif args.arg or args.read:
        raise ValueError('Pass inputs when compiling .nu or .nus source')
    if action=='read':
        import nu_read
        return nu_read.run(data,args.file,args.mode)
    if action=='check':
        raw=nu.unpack(data)
        pool,rows=nu.vm.prepare(nu.constants.unpack(raw))
        if not rows:raise ValueError('empty program')
        print(f'{len(rows)} instructions · {len(pool)} constants · {len(raw)} bytes · {len(data)} packed')
        return
    if action=='events':
        with args.inputs.open('rb') as f:raw=f.read(nu.LIMIT+1)
        if len(raw)>nu.LIMIT:raise ValueError('event file exceeds 1 MiB')
        events=json.loads(raw)
        if type(events) is not list or len(events)>1000:raise ValueError('expected at most 1000 events')
        program=nu.Session(data)
        for event in events:
            if type(event) is not list:raise ValueError('each event must be an array')
            print(json.dumps(program.event(*event),ensure_ascii=False))
        return
    if action=='build':
        if not source:raise ValueError('Build needs .nu or .nus source')
        with args.destination.open('xb') as f:f.write(data)
        print(args.destination,len(data),'bytes')
        return
    if args.native:
        worker=ROOT/'sdk'/('native.exe' if sys.platform=='win32' else 'native')
        if not worker.is_file() or worker.is_symlink() or worker.resolve()!=worker:
            raise ValueError('Install the separate native developer kit or omit --native to use the reference VM.')
    for value in nu.execute(data,args.native):print(value)


if __name__=='__main__':
    try:main()
    except (OSError,ValueError,TypeError,KeyError,IndexError,RecursionError,ArithmeticError,zlib.error) as err:
        raise SystemExit('nu_   /   '+str(err))
