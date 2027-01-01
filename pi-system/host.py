from pathlib import Path
import tarfile,os,subprocess as sp,shutil,hashlib,json,re,sys
src=Path(os.environ['NU_PI'])
dev=src.parent;w=Path(os.environ['NU_PWORK']);p=Path(os.environ['NU_PDISK']);a=Path(os.environ['NU_PASSETS'])
prev=Path(os.environ['NU_PREV'])
tools=w/'tools';bin=tools/'qemu';pool=prev/'build-inputs/windows-runtime';win=prev/'Linux Desktop/runtime/qemu'
gpg=dev/'.work/tools/gpg/bin/gpgv.exe'
def sha(f):
 with f.open('rb') as r:return hashlib.file_digest(r,'sha256').hexdigest()
def get(f,out,digest):
 assert f.is_file() and f.resolve()==f and out.resolve()==out and out.is_relative_to(w)
 out.parent.mkdir(exist_ok=True,parents=True)
 if not out.exists():
  with f.open('rb') as r,out.open('xb') as t:shutil.copyfileobj(r,t,1048576)
 if sha(out)!=digest:raise ValueError('Digest '+f.name)
 return out
def signed(f,keyring,signer):
 assert sha(gpg)=='fa18faa5d476139ef4c7c87308d25cc9c16bf72bae4181e11e5d527258a32b26'
 home=w/'gph';home.mkdir(exist_ok=True)
 proc=sp.run([gpg,'--homedir',home,'--status-fd','1','--keyring',keyring,str(f)+'.sig',f],stdout=sp.PIPE,stderr=sp.STDOUT,encoding='utf8',errors='replace',timeout=120,creationflags=sp.CREATE_NO_WINDOW)
 assert not proc.returncode and any(l.startswith('[GNUPG:] VALIDSIG ') and signer in l for l in proc.stdout.splitlines()),proc.stdout[-280:]
 print('Package signature OK',f.name,flush=True)
def firmware():
 lock=json.loads((dev/'tools/windows-runtime.lock.json').read_text('utf8'))
 for k,h in lock['files'].items():
  if k.startswith('share/') and k.count('/')==1 and k.endswith('.bin'):
   get(win/k,bin/k,h)
 print('Verified system firmware',len(list((bin/'share').glob('*.bin'))),flush=True)
def main():
 lock=json.loads((dev/'tools/windows-runtime.lock.json').read_text('utf8'))
 name='mingw-w64-ucrt-x86_64-qemu-11.2.0-1-any.pkg.tar.zst'
 record=lock['packages'][name]
 arch=get(pool/name,tools/name,record['sha256'])
 key=get(pool/'keys.gpg',tools/'keys.gpg','58580032786f8daa97169936b1435e36e56427170d1e4f1fd7e6aa6987403364')
 if not (tools/(name+'.sig')).exists():shutil.copyfile(pool/(name+'.sig'),tools/(name+'.sig'))
 signed(arch,key,'5F944B027F7FE2091985AA2EFA11531AA0AA7F57')
 bin.mkdir(exist_ok=True)
 goal='qemu-system-aarch64.exe'
 with tarfile.open(arch,'r|*') as tar:
  for m in tar:
   if not m.name=='ucrt64/bin/'+goal:continue
   assert m.isfile() and m.size<100*1024**2
   data=tar.extractfile(m).read()
   out=bin/goal
   if not out.exists():
    with out.open('xb') as f:f.write(data)
   assert out.read_bytes()==data
   print('ARM64 virtual machine',len(data),sha(out),flush=True);break
  else:raise ValueError('No QEMU for arm64')
 for k,h in lock['files'].items():
  if ('/' not in k and k.endswith(('.dll','.exe'))):
   get(win/k,bin/k,h)
 firmware()
 print('Verified Windows tools',len(list(bin.iterdir())),flush=True)
 for f in (goal,'qemu-img.exe','qemu-system-x86_64.exe'):
  cmd=[bin/f,'--version']
  r=sp.run(cmd,cwd=bin,capture_output=True,creationflags=sp.CREATE_NO_WINDOW,timeout=45)
  print(f,r.returncode,r.stdout.splitlines()[:1],r.stderr[:128],flush=True);r.check_returncode()
if __name__=='__main__':main()
