"""Verify the additional source archives and upstream signatures for the Windows bootstrap tools.

Use only after independently authenticating the release manifest. A self-bundled
keyring cannot establish the identity of the project or its publisher.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import msys_runtime as runtime

SEVEN='7z2606-src.tar.xz'
GPG='gnupg-2.5.24.tar.bz2'
GPG_WIN='gnupg-w32-2.5.24_20260923.tar.xz'
GPG_BIN='gnupg-w32-2.5.24_20260923.exe'
MSYS='msys2-keyring-1~20261203-1.src.tar.zst'
MSYS_BIN='msys2-keyring-1~20261203-1-any.pkg.tar.zst'
WER='6DAA6E64A76D2840571B4902528897B826403ADA'
NIIBE='AC8E115BF73E2D8D47FA9908E98E9B2D19C6C8BD'
KEY='29f3d75bf9bbe132724fde19b69198c4997540b85b6f04d4ac2eb67d26a59da1'
HASHES={
    SEVEN:'a4e374c8f864f51df48c2cfd0e1413ec3b2ea030deae852d6a655402ebb61ac4',
    GPG:'bf149d01a2b9fcc0e4589b8ae8697d3d5c557ea48ed95a3fa55dd3b1187e6039',
    GPG_WIN:'4d18ae79e3a787ceab011f27c1557f407f6ba45e467d483c01434f0dd5fa115a',
    MSYS:'ad6de5d9896aa50a866b0a570af4c3af35de77fe512350a134130ece58e8246e',
    MSYS_BIN:'6a06d25ea320bb9626aec103f63383c975e12434b56f3846cc88f665a3cac431',
    GPG_BIN:'ea6f9dee2cccd83287432625b8b399173805add81d27067fcaf019c0c4da1ad8',
    '7z2606-x64.exe':'9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec',
}

def signature(key,detached,file,expected):
    result=subprocess.run([runtime.GPGV,'--homedir',runtime.WORK/'gph','--status-fd','1',
            '--keyring',key,detached,file],capture_output=True,check=True,timeout=60)
    status=result.stdout.decode('utf8')
    ids=[line.split()[-1] for line in status.splitlines() if line.startswith('[GNUPG:] VALIDSIG ')]
    runtime.require(set(ids)==expected and len(ids)==len(expected) and not any(
            x in status for x in ('EXPKEYSIG','REVKEYSIG','BADSIG','ERRSIG')),file.name)
    print('PASS  Signed',file.name,' '.join(sorted(expected)))

def verify(src,inputs):
    runtime.require(runtime.digest(runtime.GPGV)==runtime.GPGV_SHA,'Untrusted local verification tool')
    gpg=src/'gnupg-signers.gpg'
    msys=inputs/'windows-native/keys.gpg'
    runtime.require(runtime.digest(gpg)==KEY and runtime.digest(msys)==runtime.KEY_SHA,'Keyrings')
    files={GPG_BIN:inputs/'downloads/gpg.exe','7z2606-x64.exe':inputs/'downloads/7.exe',
           MSYS_BIN:inputs/'windows-native'/MSYS_BIN}
    files.update({name:src/name for name in (GPG,GPG_WIN,MSYS,SEVEN)})
    for name,p in files.items():
        runtime.require(p.is_file() and not p.is_symlink() and runtime.digest(p)==HASHES[name],name)
    record=json.loads((src/'7zip-release.json').read_text('utf8'))
    for name in (SEVEN,'7z2606-x64.exe'):
        item=record[name]
        runtime.require(item['url']=='https://github.com/ip7z/7zip/releases/download/26.06/'+name
               and item['digest']=='sha256:'+HASHES[name] and item['size']==files[name].stat().st_size,name)
    print('PASS  7-Zip source and Windows installer matched the upstream download hashes')
    for name in (GPG,GPG_WIN,GPG_BIN):
        signature(gpg,src/(name+'.sig'),files[name],{WER,NIIBE} if name==GPG else {WER})
    for name in (MSYS,MSYS_BIN):
        signature(msys,src/(name+'.sig'),files[name],{runtime.SIGNER})
    print('PASS  Four additional source archives and three bootstrap inputs matched')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kit',type=Path)
    folder=parser.parse_args().kit.resolve(strict=True)
    verify(folder/'windows-sources/bootstrap',folder/'build-inputs')
