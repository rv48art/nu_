"""Reproduce the two production ARM64 helpers, then build lab-only timeout variants.

The test-only pair never enters a package, image or upgrade. It runs in a VM
from tmpfs. The deadlines and hashes of the shipped programs stay unchanged.
"""
from workers import *
pins={
 'arm64-nu-dictate':'136e2b39bc43a764c2a5d56dd1f820d534d789c0e27b2a3f255c5c4da2dcb4e2',
 'arm64-nu-model':'6d0b9f9e8d3c53a2b3fa5e6d5d5c2f3266f22094f628ae3c79ebf5cf248eb8c2'}
def compile_lab():
    head=compile_code.split('for arch in arm64 amd64;do')[0]
    head+=r'''
build arm64 speech WHISPER whisper nu-dictate
build arm64 model LLAMA llama nu-model
(cd out && sha256sum * && sha256sum -c ../expected)
echo NU-ORIGINALS-REPRODUCED
python3 -IB - <<'PY'
from pathlib import Path
for unit,seconds,limit in [('speech',46,7000),('model',150,10000)]:
 f=Path('desktop')/unit/'worker.cpp'
 b=f.read_bytes()
 original=('std::chrono::seconds('+str(seconds)+')').encode()
 replacement=('std::chrono::seconds('+str(limit)+')').encode()
 assert b.count(original)==1 and replacement not in b
 f.write_bytes(b.replace(original,replacement))
 assert f.read_bytes().replace(replacement,original)==b
 print('NU-QA-ONLY',unit,'wall deadline',seconds,'to',limit)
PY
build arm64 speech WHISPER whisper nu-dictate
build arm64 model LLAMA llama nu-model
cd out
mv arm64-nu-dictate lab-nu-dictate
mv arm64-nu-model lab-nu-model
sha256sum lab-* >SHA256SUMS
cat SHA256SUMS
'''
    return head
test=r'''
mkdir -p /tmp/build
mount -t tmpfs -o size=1260M tmpfs /tmp/build
cp -r desktop models compile.sh expected /tmp/build/
chown -R 65534:65534 /tmp/build
cd /tmp/build
runuser -u nobody -- /usr/bin/timeout 7400 /bin/bash ./compile.sh
cd out
sha256sum -c SHA256SUMS
tar -cf /dev/vda SHA256SUMS lab-nu-model lab-nu-dictate
echo "NU-LAB-WORKERS-PASS"
'''
def lab(label):
    files=sources()
    files['compile.sh']=compile_lab().encode()
    files['expected']=''.join(h+'  '+n+'\n' for n,h in pins.items()).encode()
    ret=pc_layer(label,'workers',test,files,mb=36,memory=4950,cpus=4,timeout=7900)
    names=['SHA256SUMS','lab-nu-model','lab-nu-dictate']
    target=w/'tools'/label
    pull(ret,target,names)
    sums={n:h for h,n in (line.split() for line in (target/'SHA256SUMS').read_text().splitlines())}
    assert set(sums)==set(names[1:])
    for name in names[1:]:
        assert sums[name]==sha(target/name) and sums[name]!=pins[name.replace('lab-','arm64-')]
        with (target/name).open('rb') as f:header=f.read(20)
        assert header[:5]==b'\x7fELF\x02' and header[18:]==b'\xb7\x00'
        print('Lab only',name,sums[name])
if __name__=='__main__':
    assert re.fullmatch('ai-lab[0-9]+',sys.argv[1])
    lab(sys.argv[1])
