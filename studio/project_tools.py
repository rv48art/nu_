# SPDX-License-Identifier: GPL-3.0-or-later
"""Studio's offline project reader. Opens data only and never invokes engine tools."""
from pathlib import Path
import hashlib, json, os, re, shutil, stat, sys
HERE=Path(__file__).resolve().parent
if __name__=='__main__':
    sys.path[:0]=[str(HERE.parent/'sdk'),str(HERE)]
import nu_project as core

NAME=re.compile('[a-z0-9_-]{1,63}')
MAX_PROJECTS=512
MARKER='working-copy.json'

def local(path):
    if str(path).startswith(('\\\\','//')):raise ValueError('Choose a local folder.')
    p=Path(path).absolute()
    if (p.resolve()!=p or p.is_symlink() or
        getattr(p.lstat(),'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT or not p.is_dir()):
        raise ValueError('Use a folder without shortcuts.')
    return p

def locate():
    candidates=(HERE.parent.parent/'Collection',HERE.parent/'Collection',Path.home()/'nu_'/'Collection')
    return next((d for d in candidates if (d/'projects').is_dir()),None)

def list_projects(folder):
    folder=local(folder)
    base=local(folder/'projects')
    ids=[]
    for i,entry in enumerate(base.iterdir()):
        if i>=MAX_PROJECTS:raise ValueError('Choose a smaller collection.')
        if NAME.fullmatch(entry.name) and entry.is_dir() and not entry.is_symlink() and (entry/'project.json').is_file():
            ids.append(entry.name)
    if not ids:raise ValueError('Choose a collection that contains projects.')
    return sorted(ids)

def fingerprint(folder,key):
    if not NAME.fullmatch(key):raise ValueError('Choose a project.')
    p=core.regular(folder/'projects'/key/'project.json',64<<20)
    return hashlib.sha256(p.read_bytes()).hexdigest()

def working(folder,key,digest):
    p=folder/MARKER
    if not p.is_file():return False
    saved=json.loads(core.regular(p,4096).read_bytes(),object_pairs_hook=core.object_hook)
    if not isinstance(saved,dict) or type(saved.get('version')) is not int or saved!={'version':1,'name':key,'manifest':digest}:
        raise ValueError('The working copy index has changed. Check the original or start a fresh copy.')
    return True

def read_index(folder,key):
    folder=local(folder)
    before=fingerprint(folder,key)
    data=core.load(folder,key)
    if before!=fingerprint(folder,key):raise ValueError('The project changed. Reopen it.')
    return before,data

def summary(folder,key):
    folder=local(folder)
    digest,data=read_index(folder,key)
    n=len(data['assets'])
    size=sum(row[1] for kind in ('assets','units') for row in data[kind].values())
    types=sorted(set(r[2] for r in data['units'].values()))
    return dict(name=key,manifest=digest,working=working(folder,key,digest),count=n,bytes=size,types=types,
                units=[[name,r[2],r[1]] for name,r in data['units'].items()])

def source(folder,key,rel,digest):
    folder=local(folder)
    actual,m=read_index(folder,key)
    if actual!=digest:raise ValueError('The project index changed. Reopen it first.')
    if rel not in m['units']:raise ValueError('Choose a source unit.')
    row=m['units'][rel]
    f=core.source_for(folder,key,row,False)
    base=folder/'projects'/key
    if not f.is_relative_to(base):raise ValueError('Check the unit path.')
    return f

def check_destination(source,dest):
    if str(dest).startswith(('\\\\','//')):raise ValueError('Choose a local folder.')
    dest=Path(dest)
    if dest.drive and not dest.is_absolute():raise ValueError('Choose an absolute path for this drive.')
    dest=dest.absolute()
    core.relative(dest.name)
    if os.path.lexists(dest):raise FileExistsError('Choose a new folder name.')
    parent=local(dest.parent)
    if source==parent or source in parent.parents:raise ValueError('Choose a folder outside the collection.')
    return dest

def copy_file(path,out):
    out.parent.mkdir(parents=True,exist_ok=True)
    local(out.parent)
    with path.open('rb') as src,out.open('xb') as dst:
        shutil.copyfileobj(src,dst,1<<20)

def clone(folder,key,index,digest,output):
    output.mkdir(mode=0o700)
    try:return _fill_copy(folder,key,index,digest,output)
    except BaseException:
        # Only the fresh staging folder this call succeeded in creating.
        shutil.rmtree(output)
        raise

def _fill_copy(folder,key,index,digest,output):
    new=output/'projects'/key
    new.mkdir(parents=True)
    (new/'project.json').write_bytes((folder/'projects'/key/'project.json').read_bytes())
    if fingerprint(output,key)!=digest:raise ValueError('The project changed while copying.')
    seen=set()
    for category in ('units','assets'):
        for row in index[category].values():
            asset=category=='assets'
            if asset and row[0] in seen:continue
            f=core.source_for(folder,key,row,asset)
            target=output/f.relative_to(folder)
            copy_file(f,target)
            if asset:seen.add(row[0])
    result=core.compile_project(output,key)
    (output/MARKER).write_text(json.dumps({'version':1,'name':key,'manifest':digest})+'\n','utf8')
    return result

def perform(task,folder,key,digest,dest=None,edited=False):
    """Output always goes to a private, empty staging directory owned by the UI."""
    folder=local(folder)
    before,index=read_index(folder,key)
    if before!=digest:raise ValueError('The project changed. Select it again.')
    if edited and (task!='build' or not working(folder,key,before)):
        raise ValueError('To include edits, select your local working copy.')
    if task=='check':
        if dest is not None:raise ValueError('A check does not need an output folder.')
        result=core.compile_project(folder,key)
    elif task in ('build','copy'):
        if dest is None:raise ValueError('Choose a fresh output folder.')
        dest=check_destination(folder,dest)
        if task=='copy' and working(folder,key,before):
            raise ValueError('Start a new working copy from the original collection.')
        if task=='copy':
            result=clone(folder,key,index,before,dest)
        else:
            result=core.compile_project(folder,key,dest,edited=edited)
    else:raise ValueError('Unknown project action.')
    if before!=fingerprint(folder,key):raise ValueError('The project changed during the operation.')
    return result

def main(args):
    task,root,key,*more=args
    folder=Path(root)
    if task=='inspect':
        result=summary(folder,key)
    else:
        digest,allows,*dest=more
        if allows not in ('0','1') or len(dest)>1:raise ValueError('Check project options.')
        result=perform(task,folder,key,digest,Path(dest[0]) if dest else None,allows=='1')
    print(json.dumps(result,ensure_ascii=True,separators=(',',':')))

if __name__=='__main__':
    try:main(sys.argv[1:])
    except Exception as exc:
        print(str(exc)[:570] or type(exc).__name__,file=sys.stderr)
        sys.exit(1)
