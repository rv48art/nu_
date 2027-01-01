#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Build the two text-only workers without a network or elevated compiler process.
set -Eeuo pipefail
trap 'echo "Assistant build failed at $LINENO" >&2' ERR
cd /mnt
test "$(blkid -s LABEL -o value /dev/vda)" = NU-SCRATCH
test "$(cat /sys/block/vdb/serial)" = NU-RETURN
test -d /mnt/source/models
mkdir -p root/nu-compile root/{dev,proc,sys,tmp} reports
job=$(mktemp -d /mnt/workers.XXXXXX)
mount --bind "$job" root/nu-compile
mount --bind /dev root/dev
mount -t proc proc root/proc
mount -t sysfs -o ro sysfs root/sys
mount -t tmpfs -o size=448M,mode=1777 tmpfs root/tmp
cleanup(){
 cd /mnt
 for mp in tmp sys proc dev nu-compile;do
   if mountpoint -q "root/$mp"; then umount "root/$mp"; fi
 done
}
trap cleanup EXIT
cp -r source/desktop source/models "$job"/
mkdir -p "$job/home" "$job/out"
cat > "$job/build" <<'STAGE'
#!/bin/bash
set -Eeuo pipefail
cd /nu-compile
export HOME=$PWD/home PATH=/usr/bin:/bin LC_ALL=C.UTF-8 SOURCE_DATE_EPOCH=1797811200 PYTHONDONTWRITEBYTECODE=1
ulimit -c 0
python3 -ISB desktop/prepare.py models vendor
cm=$PWD/vendor/cmake/bin/cmake
"$cm" --version
build(){
 echo "Compiling $1"
 "$cm" -G 'Unix Makefiles' -S "desktop/$1" -B "$1" -DCMAKE_BUILD_TYPE=Release "-D$2_SOURCE=$PWD/vendor/$3"
 "$cm" --build "$1" --target "$4" --parallel 3
 install -m755 "$1/$4" "out/$4"
 readelf -hW "out/$4"|grep 'Type:.*DYN'
 readelf -dW "out/$4"|grep BIND_NOW
 readelf -lW "out/$4"|grep -E 'RELRO|GNU_STACK'
}
build speech WHISPER whisper nu-dictate
build model LLAMA llama nu-model
install -m644 models/{ggml-tiny.bin,Qwen3-0.6B-Q8_0.gguf} out/
python3 -ISB - <<'PY'
from pathlib import Path
import subprocess,wave
with wave.open('vendor/whisper/samples/jfk.wav','rb') as f:
    data=f.readframes(f.getnframes())
test=subprocess.run(['out/nu-dictate','out/ggml-tiny.bin','en'],input=data,capture_output=True,timeout=60,check=True)
assert b'country' in test.stdout.lower()
print('Dictation sample passed.')
test=subprocess.run(['out/nu-model','out/Qwen3-0.6B-Q8_0.gguf','64','3'],input=b'<|im_start|>system\nAnswer in one sentence.<|im_end|>\n<|im_start|>user\nName the capital of France. /no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n',capture_output=True,timeout=160,check=True)
assert b'paris' in test.stdout.lower(),test.stdout[:160]
print('Offline model sample passed.')
PY
cd out
sha256sum nu-model nu-dictate ggml-tiny.bin Qwen3-0.6B-Q8_0.gguf >SHA256SUMS
cat SHA256SUMS
STAGE
chown -R 65534:65534 "$job"
chmod 0755 "$job"
if ! chroot --userspec=65534:65534 root /usr/bin/timeout 3900 /bin/bash /nu-compile/build >reports/model-build.log 2>&1;then
 tail -40 reports/model-build.log
 exit 1
fi
tail -10 reports/model-build.log
install -d -m0755 /mnt/assistant-ready
install -m0755 "$job"/out/{nu-model,nu-dictate} /mnt/assistant-ready/
install -m0644 "$job"/out/{ggml-tiny.bin,Qwen3-0.6B-Q8_0.gguf,SHA256SUMS} /mnt/assistant-ready/
(cd /mnt/assistant-ready && sha256sum -c SHA256SUMS)
cp /mnt/assistant-ready/SHA256SUMS reports/model-digests.txt
(cd reports && tar -cf /dev/vdb model-build.log model-digests.txt)
echo 'auku_ Linux inference and dictation accepted'
