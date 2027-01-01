# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a blank Windows application template from a verified offline toolchain."""
from pathlib import Path
import argparse,hashlib,os,shutil,subprocess,sys,tempfile,re
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import native_windows as cc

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
        (d/'app.rc').write_text('LANGUAGE 0,0\n1 ICON "nu.ico"\n303 RCDATA "NuMono-Regular.ttf"\n304 RCDATA "OFL.txt"\n305 RCDATA "LICENSE"\n',encoding='ascii')
        tool('windres','--input-format=rc','--output-format=coff','app.rc','-o','assets.o')
        tool('cc',*cc.FLAGS,'-municode','-mwindows',HERE/'app.c',HERE/'windows_vm.c','assets.o',
             '-o','app.exe','-lgdi32','-luser32','-lm')
        report=tool('objdump','-p','app.exe')
        for label in ('HIGH_ENTROPY_VA','DYNAMIC_BASE','NX_COMPAT'):cc.require(label in report,label)
        deps=re.findall(r'DLL Name:\s*(\S+)',report)
        cc.require(deps and all(re.fullmatch(r'(?:api-ms-win-crt-[a-z0-9-]+|gdi32|kernel32|user32|shell32)\.dll',s,re.I) for s in deps),'Unexpected imports '+repr(deps))
        with (d/'app.exe').open('rb') as src,stage.open('xb') as out:shutil.copyfileobj(src,out)
        print('Application host',stage.stat().st_size,cc.digest(stage))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('inputs',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    packages=cc.verified(a.inputs.resolve(strict=True)/'windows-native')
    with tempfile.TemporaryDirectory(dir=cc.WORK/'tmp',prefix='win-app-') as name:
        root=Path(name)
        cc.expand(packages,root)
        build(a.output.absolute(),root)

if __name__=='__main__':main()
