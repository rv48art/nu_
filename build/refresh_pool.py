"""Bring the offline installation pool into line with the upgraded live system.

Called inside the private guest, after copying the original ISO's main pool.
Only the copy on NU-SCRATCH may change. The original ISO stays read-only.
"""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys


def package(file,field):
    return subprocess.check_output(['dpkg-deb','-f',str(file),field],text=True).strip()


def update(kernel):
    base=Path('/mnt/tmp-iso/files/pool/main')
    if not base.is_dir() or base.resolve()!=base or not Path('/mnt/source/edition').is_file():
        raise ValueError('Missing isolated build directory')
    if not re.fullmatch(r'[0-9][0-9a-z+.-]*-amd64',kernel):
        raise ValueError('Unexpected kernel name')
    lock={r['name']:r for r in json.loads(Path('/mnt/source/build/packages.lock.json').read_text())}
    replaced=[]
    for old in sorted(base.rglob('*.deb')):
        if not old.resolve().is_relative_to(base) or old.is_symlink():
            raise ValueError('Unexpected path inside the ISO pool')
        name=old.name.split('_')[0]
        if re.fullmatch('linux-image-[0-9].*-amd64',name):
            name='linux-image-'+kernel
        if name not in lock:continue
        row=lock[name]
        new=Path('/mnt/packages')/row['url'].rsplit('/',1)[1]
        previous=package(old,'Version')
        if previous==row['version']:continue
        subprocess.run(['dpkg','--compare-versions',row['version'],'gt',previous],check=True)
        if package(new,'Package')!=name or package(new,'Version')!=row['version']:
            raise ValueError('Package name or version mismatch')
        with new.open('rb') as binary:
            if hashlib.file_digest(binary,'sha256').hexdigest()!=row['sha256']:
                raise ValueError('Wrong package digest')
        target=old.with_name(new.name)
        if target.exists():
            raise ValueError('Duplicate replacement')
        shutil.copyfile(new,target)
        old.unlink()
        replaced.append([old.name,target.name])
    for old,new in replaced:
        print(old,'->',new)
    print('Updated',len(replaced),'packages in the offline installation pool')


if __name__=='__main__':
    update(sys.argv[1])
