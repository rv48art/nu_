# SPDX-License-Identifier: GPL-3.0-or-later
"""Make a self-contained, windowed CPython/Qt runtime from pinned inputs."""
import argparse,hashlib,json,shutil,zipfile,os
from pathlib import Path,PurePosixPath

def needed(name,addons=False):
    parts=PurePosixPath(name).parts
    if addons and parts[0]=='PySide6':
        return len(parts)==2 and (
            parts[1] in ('Qt6TextToSpeech.dll','QtTextToSpeech.pyd','Qt6Multimedia.dll','Qt6MultimediaWidgets.dll','QtMultimedia.pyd','QtMultimediaWidgets.pyd')
            or parts[1].startswith(('avcodec-','avformat-','avutil-','swresample-','swscale-')) and parts[1].endswith('.dll')
        ) or len(parts)==4 and (parts[2]=='multimedia' or parts[2]=='texttospeech' and '_mock' not in parts[3]) and parts[3].endswith('.dll')
    if len(parts)<2 or parts[0]!='PySide6':
        return len(parts)==1 or parts[0].endswith('.dist-info') or (
            parts[0]=='shiboken6' and len(parts)==2 and name.endswith(('.dll','.py','.pyd')))
    if len(parts)==2:
        if parts[-1].endswith(('.dll','.pyd')):
            if not parts[-1].startswith('Qt'):return True
            return parts[-1].replace('Qt6','Qt').split('.')[0] in {
                'QtCore','QtGui','QtWidgets','QtSvg','QtSvgWidgets','QtTest','QtNetwork','QtPrintSupport'}
        return parts[-1].endswith(('.py','.conf'))
    if len(parts)==4 and parts[1]=='plugins':
        return parts[2] in ('platforms','styles','iconengines','imageformats','tls','networkinformation','platforminputcontexts') and parts[3].endswith('.dll')
    return parts[1]=='support' and name.endswith('.py')

def prepare(inputs,out):
    inputs=inputs.resolve(strict=True)
    if out.exists():raise ValueError('Use an empty, new runtime directory')
    files=json.loads(Path(__file__).with_name('python.json').read_text('utf8'))
    out.mkdir(parents=True)
    for name,(_,sha,size) in files.items():
        p=inputs/name
        if p.parent!=inputs or p.stat().st_size!=size:raise ValueError(name)
        with p.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=sha:raise ValueError(name)
        with zipfile.ZipFile(p) as z:
            for info in z.infolist():
                n=info.filename
                if info.is_dir():continue
                parts=PurePosixPath(n).parts
                if not n or n.startswith('/') or ':' in n or '\\' in n or any(v in ('.','..','') or v!=v.rstrip(' .') for v in parts):raise ValueError(n)
                if name.endswith('.whl') and not needed(n,name.startswith('pyside6_addons')):continue
                f=out.joinpath(*parts)
                f.parent.mkdir(exist_ok=True,parents=True)
                with f.open('xb') as target,z.open(info) as src:
                    shutil.copyfileobj(src,target)
    pth=out/'python314._pth'
    if set(x.strip() for x in pth.read_text('utf8').splitlines() if x.strip() and not x.startswith('#')) != {'python314.zip','.'}:
        raise ValueError('Unsupported embedding configuration')
    print('Prepared isolated Python runtime',len(list(out.rglob('*'))),'files and directories')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('inputs',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    prepare(args.inputs,args.out)
