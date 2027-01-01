# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare the local Home build from the six archived, pinned build inputs."""
from pathlib import Path
import hashlib, os, shutil, sys, tarfile, zipfile

SPEECH={
    'vosk-android-0.3.75.aar':'ab2f8b91ac8051561aa325546b35fed9a68b36b8121bac5c6fb927525c4adfad',
    'vosk-model-small-en-us-0.15.zip':'30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498',
}
PIN={
    'llama-source.tar.gz':'f9de435f3b356d0be32198a3db551c100dcf2f6a4c85afb9c0f69a986a422fc0',
    'cmake-3.31.6-py3-none-win_amd64.whl':'bbaed969cef3c427f4f17591feb28db4ae595e3a4bbd45cb35522cee14df6a32',
    'ninja-1.13.0-py3-none-win_amd64.whl':'fb8ee8719f8af47fed145cced4a85f0755dd55d45b2bddaf7431fa89803c5f3e',
    'Qwen3-0.6B-Q8_0.gguf':'9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031'
}

def require(ok,detail):
    if not ok: raise ValueError(detail)

def digest(file):
    with file.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def extract(root,archive):
    seen=set()
    def target(folder,name):
        require(bool(name) and not any(s in name for s in (':','\\','\0')) and name.casefold() not in seen,name)
        seen.add(name.casefold())
        dst=folder/name
        require(dst==dst.resolve() and dst.resolve().is_relative_to(folder) and not dst.is_symlink(),name)
        dst.parent.mkdir(exist_ok=True,parents=True)
        return dst
    if archive.suffix=='.whl':
        with zipfile.ZipFile(archive) as z:
            for i in z.infolist():
                if i.is_dir(): continue
                dst=target(root/'tools',i.filename)
                with z.open(i) as fr, dst.open('wb') as out: shutil.copyfileobj(fr,out)
    elif archive.suffix=='.gguf':
        dst=target(root/'vendor',archive.name)
        if not dst.is_file() or digest(dst)!=PIN[archive.name]:shutil.copyfile(archive,dst)
        require(digest(dst)==PIN[archive.name],'Local model copy')
    else:
        with tarfile.open(archive,'r:gz') as tar:
            for m in tar:
                f=m.name.partition('/')[2]
                if not m.isfile() or not f or f.startswith(('models/','examples/','tools/','tests/','scripts/','docs/','media/','.github/','.devops/','.vscode/')):continue
                dst=target(root/'llama',f)
                with tar.extractfile(m) as fr, dst.open('wb') as out: shutil.copyfileobj(fr,out)

if __name__=='__main__':
    source=Path(sys.argv[1]).resolve(strict=True)
    root=Path(sys.argv[2]).resolve(strict=True)
    require(source!=root and not root.is_relative_to(source),'Keep inputs separate from build output')
    for name,pin in PIN.items():
        f=source/name
        require(digest(f)==pin,'Unexpected source archive '+name)
        extract(root,f)
        print('Ready',name)
    folder=root/'vendor/speech'
    require(folder==folder.resolve(),'Local speech input destination')
    folder.mkdir(exist_ok=True,parents=True)
    for name,pin in SPEECH.items():
        src=source/'speech'/name
        dst=folder/name
        require(digest(src)==pin and dst==dst.resolve() and not dst.is_symlink(),'Unexpected speech archive '+name)
        if not dst.is_file() or digest(dst)!=pin:
            shutil.copyfile(src,dst)
        require(digest(dst)==pin,'Local speech copy')
        print('Ready',name)
