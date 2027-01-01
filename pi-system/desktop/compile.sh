#!/bin/bash
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8 SOURCE_DATE_EPOCH=1798416000
export PYTHONDONTWRITEBYTECODE=1
cd /run/nu
arch=$(cat arch); name=$(cat name)
test "$(dpkg --print-architecture)" = "$arch"
printf 'NU-BUILD %s\n' "$arch"
uname -m
cc --version | head -n 1
dpkg-deb --version | head -n 1
cd app/usr/lib/nu-os/sdk
cc -std=c11 -O2 -Wall -Wextra -Wformat -Werror=format-security -D_FORTIFY_SOURCE=3 -fstack-protector-strong -fstack-clash-protection -fPIE -pie -Wl,-z,noexecstack,-z,relro,-z,now -o native native.c -lm -lz -lcrypto
cc -std=c11 -O2 -Wall -Wextra -Werror -D_FORTIFY_SOURCE=3 -fstack-protector-strong -fstack-clash-protection -fPIE -pie -Wl,-z,noexecstack,-z,relro,-z,now -o ../studio/workercheck ../studio/workercheck.c
for f in native ../studio/workercheck ../assistant/nu-*;do
    readelf -hW "$f" | grep Machine:
    readelf -lW "$f" | grep GNU_STACK | grep -v RWE
    readelf -lW "$f" | grep GNU_RELRO
    readelf -dW "$f" | grep NEEDED
done
readelf -dW native | grep BIND_NOW
find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum >SHA256SUMS
cd /run/nu/app
chmod 0755 usr/lib/nu-os/assistant/nu-{dictate,model} usr/lib/nu-os/sdk/*.sh usr/lib/nu-os/sdk/native usr/lib/nu-os/studio/workercheck usr/bin/*
cd usr/lib/nu-os
python3 -IB - <<'PY'
import os,sys,hashlib,json
from pathlib import Path
sys.path.insert(0,str(Path('studio').resolve()))
import recipes
t=recipes.weave()
assert len(t['bands'])==168
Path('studio/curves.json').write_text(json.dumps(t,separators=(',',':'))+'\n')
h={}
for f in sorted(Path('.').rglob('*')):
    if f.is_file():
        with f.open('rb') as r:h[f.as_posix()]=hashlib.file_digest(r,'sha256').hexdigest()
for k,v in json.loads(Path('assistant/inputs.json').read_bytes()).items():
    if k in ('ggml-tiny.bin','Qwen3-0.6B-Q8_0.gguf'):h['assistant/'+k]=v[1]
Path('manifest.json').write_text(json.dumps(h,indent=2)+'\n')
print('Internal SHA256 records',len(h))
PY
cd /run/nu/app
find usr -type f -print0 | LC_ALL=C sort -z | xargs -0 md5sum >DEBIAN/md5sums
printf 'Installed-Size: %s\n' "$(du --apparent-size -ks usr |cut -f1)" >>DEBIAN/control
find . -exec touch -d "@$SOURCE_DATE_EPOCH" {} +
cd ..
dpkg-deb --root-owner-group -Zzstd -z3 --threads-max=2 --build app "$name"
dpkg-deb --info "$name"
sha256sum "$name"
echo NU-NATIVE-DEB-PASS
