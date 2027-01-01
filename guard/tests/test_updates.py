# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the two signed repository snapshots and compare both ABI payloads to the APK."""
from pathlib import Path
import bz2,sys,hashlib,tarfile,io,lzma,subprocess
import tempfile,zipfile,argparse,shutil,os
root=Path(__file__).resolve().parents[2]
opt=argparse.ArgumentParser(description=__doc__)
opt.add_argument("--gpgv",required=True,type=Path)
opt.add_argument("--jdk",required=True,type=Path)
opt.add_argument("--work",required=True,type=Path)
opt.add_argument("--kit",type=Path,default=root.parent)
args=opt.parse_args()
gv=args.gpgv.resolve()
kit=args.kit.resolve()
base=kit/"build-inputs/termux"
workhome=args.work.resolve()
workhome.mkdir(exist_ok=True,parents=True)
def run(work):
 work.mkdir()
 shutil.copyfile(kit/'reports/fixtures/Packages',work.parent/'Packages')
 for p,n in [(base/'InRelease.latest','base'),(kit/'reports/fixtures/InRelease','now')]:
     a=subprocess.run([gv,'--keyring',base/'termux-autobuilds.gpg','--status-fd','2','--output','-','-'],input=p.read_bytes(),check=True,capture_output=True)
     (work/(n+'.txt')).write_bytes(a.stdout);(work/(n+'.log')).write_bytes(a.stderr)
 for arch in ('x86_64','aarch64'):
     q=work/arch;q.mkdir(exist_ok=True)
     (q/'Packages').write_bytes(bz2.decompress((base/(arch+'.bz2')).read_bytes()))
     f=next((base/'pkg').glob('clamav*'+arch+'.deb'))
     with f.open('rb') as p:
         p.read(8)
         while h:=p.read(60):
             size=int(h[48:58]);data=p.read(size)
             if size%2:p.read(1)
             if h[:9]==b'data.tar.':
                 raw=lzma.decompress(data)
                 (q/'data.tar').write_bytes(raw)
                 print(arch,len(raw),raw[257:265],hashlib.sha256(data).hexdigest())
     (q/'data.sha256').write_text(hashlib.sha256(data).hexdigest(),'ascii')
     (q/'deb.txt').write_text(str(f),'utf8')
 native=work.parent/'native'
 tests=work.parent/'classes'
 tests.mkdir()
 with zipfile.ZipFile(kit/'apps/nu_Guard_0.3.5.apk') as z:
    for abi in ('arm64-v8a','x86_64'):
        folder=native/abi
        folder.mkdir(parents=True)
        for lib in ('libclamav.so','libfreshclam.so','libclammspack.so'):
            (folder/lib).write_bytes(z.read('assets/engine/'+abi+'/'+lib))
 src=root/'guard/src/art/nu/guard'
 ext='.exe' if os.name=='nt' else ''
 javac=args.jdk.resolve()/'bin'/('javac'+ext)
 java=args.jdk.resolve()/'bin'/('java'+ext)
 subprocess.run([javac,'--release','8','-encoding','UTF-8','-proc:none','-d',tests,src/'Catalog.java',src/'LibraryPack.java',root/'guard/tests/ReleaseCheck.java'],check=True)
 subprocess.run([java,'-Xmx224m','-cp',tests,'art.nu.guard.ReleaseCheck',work,tests,native],check=True)
with tempfile.TemporaryDirectory(prefix='nu-release-',dir=workhome) as tmp:
 run(Path(tmp)/'catalog')
