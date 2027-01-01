# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a blank Windows application template from a verified offline toolchain."""
from pathlib import Path
import argparse,hashlib,os,shutil,subprocess,sys,tempfile,re
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
import unicodedata
if (HERE.parent/'support/sdk').is_dir():ROOT=HERE.parent/'support'
sys.path.insert(0,str(ROOT/'tools'))
import native_windows as cc
import json

def make_table():
    names=['0'];entries=[]
    types=ROOT/'sdk/Files/types.tsv'
    cc.require(cc.digest(types)=='f4a8b7c231121963d41df61e0d5e89dd20a6330345f05ae4dada479b5865469d','type list')
    for line in types.read_text('utf8').splitlines():
        ident,kind,_,list_=line.split('\t')
        cc.require(int(ident)==len(names),'family number')
        names.append(kind)
        for ext in list_.split():
            cc.require(re.fullmatch('[a-z0-9]{1,16}',ext),'extension')
            entries.append('{"'+ext+'",'+ident+'}')
    spans=[]
    for n in range(0x110000):
        if unicodedata.category(chr(n))[0] not in 'LMN':continue
        if spans and n==spans[-1][1]+1:spans[-1][1]=n
        else:spans.append([n,n])
    return ('static const char *suffixes[]={'+','.join(json.dumps(s) for s in names)+'};\n'
            'static const struct {const char *ext; unsigned kind;} extensions[]={'+',\n'.join(entries)+'};\n'
            'static const unsigned ranges[][2]={'+',\n'.join('{%d,%d}'%tuple(x) for x in spans)+'};\n')


def build(stage,kit):
    if stage.exists() or stage.absolute()!=stage.resolve() or stage.suffix.lower()!='.exe':
        raise ValueError('Choose a new EXE path without links')
    stage.parent.mkdir(parents=True,exist_ok=True)
    windows=Path(os.environ['SystemRoot'])
    bindir=kit/'ucrt64/bin'
    with tempfile.TemporaryDirectory(dir=stage.parent,prefix='nu-app-') as name:
        d=Path(name)
        env={'SystemRoot':str(windows),'WINDIR':str(windows),
             'PATH':os.pathsep.join(map(str,[bindir,windows/'System32',windows])),
             'TMP':str(d),'TEMP':str(d)}
        def tool(app,*args):
            return subprocess.run([bindir/(app+'.exe'),*args],check=True,cwd=d,env=env,
                                  stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,timeout=240).stdout.decode('utf8')
        print(tool('cc','--version').splitlines()[0])
        for file in (ROOT/'launcher/nu.ico',ROOT/'typography/fonts/NuMono-Regular.ttf',ROOT/'typography/fonts/OFL.txt',ROOT/'LICENSE'):
            shutil.copyfile(file,d/file.name)
        cc.require(cc.digest(ROOT/'sdk/native.c')=='8f0ad988cb6021e6ad047bda4754ba98250aa5e7d62c775eb9df7982de83e1fd','VM source')
        shutil.copyfile(kit/'ucrt64/share/licenses/zlib/LICENSE',d/'zlib-license.txt')
        (d/'table.h').write_text(make_table(),'ascii',newline='\n')
        (d/'app.rc').write_text('LANGUAGE 0,0\n1 ICON "nu.ico"\n303 RCDATA "NuMono-Regular.ttf"\n304 RCDATA "OFL.txt"\n305 RCDATA "LICENSE"\n307 RCDATA "zlib-license.txt"\n',encoding='ascii')
        tool('windres','--input-format=rc','--output-format=coff','app.rc','-o','assets.o')
        tool('cc',*cc.FLAGS,'-municode','-mwindows','-I',d,'-I',ROOT/'sdk',HERE/'main.c',HERE/'file.c',HERE/'vm.c','assets.o',
             '-o','app.exe','-lgdi32','-luser32','-lshell32','-lnormaliz','-lcomdlg32','-lbcrypt','-lz','-lm')
        report=tool('objdump','-p','app.exe')
        for label in ('HIGH_ENTROPY_VA','DYNAMIC_BASE','NX_COMPAT'):cc.require(label in report,label)
        deps=re.findall(r'DLL Name:\s*(\S+)',report)
        cc.require(deps and all(re.fullmatch(r'(?:api-ms-win-crt-[a-z0-9-]+|gdi32|kernel32|user32|shell32|normaliz|comdlg32|bcrypt|advapi32)\.dll',s,re.I) for s in deps),'Unexpected imports '+repr(deps))
        print('System DLLs',', '.join(deps))
        with (d/'app.exe').open('rb') as src,stage.open('xb') as out:shutil.copyfileobj(src,out)
        print('Application host',stage.stat().st_size,cc.digest(stage))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('inputs',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    if not cc.TOOL.is_file():
        raise SystemExit('Rebuild inside the OS source tree after bootstrapping its pinned Windows tools.')
    (cc.WORK/'tmp').mkdir(exist_ok=True,parents=True)
    (cc.WORK/'gph').mkdir(exist_ok=True,parents=True)
    packages=cc.verified(a.inputs.resolve(strict=True)/'windows-native')
    with tempfile.TemporaryDirectory(dir=cc.WORK/'tmp',prefix='win-app-') as name:
        root=Path(name)
        cc.expand(packages,root)
        build(a.output.absolute(),root)

if __name__=='__main__':main()
