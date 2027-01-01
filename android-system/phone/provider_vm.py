"""Run a private Cuttlefish companion process under ARM64 Linux.

No host device passthrough, persistent credential storage or public listeners.
Only this VM's RAM contains the virtual machine's ephemeral security state.
"""
from provider_test import inputs
from provider_files import check,Path,re,sys,os
import machine,subprocess as sp
source=Path(__file__).parent
def host_image(folder,paired):
    ndk=Path(os.environ['NU_SDK'])/'ndk/28.1.13356709/toolchains/llvm/prebuilt/windows-x86_64'
    out=folder/'nu-service'
    check(folder.resolve()==folder and folder.parent==machine.w/'machines' and not out.exists(),'Host VM input')
    sp.run([ndk/'bin/clang.exe','--target=aarch64-linux-android35','-std=c17','-D_GNU_SOURCE','-O2','-Wall','-Werror',
        '-fstack-protector-strong','-D_FORTIFY_SOURCE=2','-Wl,-z,noexecstack,-z,relro,-z,now','-static',
        source/'provider_exec.c','-o',out],check=True,cwd=folder,stdin=sp.DEVNULL,creationflags=sp.CREATE_NO_WINDOW,timeout=140)
    items=inputs()+[('bin/nu-service',0o100755,out.read_bytes())]
    cmd=r'''
cd /work
mount -t tmpfs -o nodev,nosuid,noexec,size=64m tmpfs /work
cd /
cd /work
export LD_LIBRARY_PATH=/lib64 HOME=/work
export HOME=/work ANDROID_HOST_OUT=/ ANDROID_PRODUCT_OUT=/work CUTTLEFISH_INSTANCE=1
mkdir -p logs instances/cvd-1/logs instances/cvd-1/internal
printf '%s\n' '{"root_dir":"/work","instances_dir":"/work/instances","instances":{"1":{"instance_dir":"/work/instances/cvd-1","instance_name":"cvd-1"}}}' >.cuttlefish_config.json
export CUTTLEFISH_CONFIG_FILE=/work/.cuttlefish_config.json
chown -R 12345:12345 /work
chmod 700 /work
chmod 1777 /tmp
if test @MODE@ = pair;then
  for tick in $(seq 1 24);do
    count=0
    for p in /sys/class/virtio-ports/*;do
        test -f "$p/name" || continue
        name=$(cat "$p/name")
        node=/dev/$(basename "$p")
        case "$name" in org.nu.virtual.[1-5]) test -c "$node" && count=$((count+1));; esac
    done
    if test "$count" = 5;then break;fi
    sleep 1
  done
  echo "Dedicated ports $count"
  ls -l /dev/vport* /dev/hvc* /sys/class/virtio-ports || true
  dmesg|grep -E 'virtio|serial .*port'|tail -12 || true
  test "$count" = 5
  for p in /sys/class/virtio-ports/*; do
    test -f "$p/name" || continue
    name=$(cat "$p/name")
    case "$name" in org.nu.virtual.[1-5]) ln -s /dev/$(basename "$p") "/run/$name";; esac
  done
fi
echo NU-SERVICE-START
ulimit -c 0
ulimit -f 65536
rc=0
/bin/nu-service @MODE@ || rc=$?
echo "NU-SERVICE-RESULT $rc"
if test "$rc" -ne 0;then
    # A startup-only diagnostic. No raw channel or log is exported.
    du -ah /work | sort -h | tail -10
    for f in /work/host.log /work/instances/cvd-1/logs/launcher.log;do
        test -s "$f" || continue
        echo NU-DIAGNOSTIC-CATEGORIES
        head -c 8192 "$f" | grep -Eo '[a-z_]+[.](cpp|cc|rs):[0-9]+|Bad file descriptor|Invalid argument|broken pipe|End of file|Permission denied|Operation not permitted|Input/output error|EOF|timed out|Resource temporarily unavailable|socket error|No such file or directory|read_exact|read failed|write failed|Operation would block' | sort | uniq -c | head -15 || true
    done
    exit 1
fi
'''
    return cmd.replace('@MODE@','pair' if paired else 'check'),items
def test(label):
    folder=machine.w/'machines'/label
    check(re.fullmatch('svclab[0-9]+',label) and not folder.exists(),'New VM')
    folder.mkdir()
    cmd,items=host_image(folder,False)
    log=machine.execute(label,cmd,[],memory=640,cpus=2,minutes=4,extra=items)
    check('NU-ISOLATED-PROCESS-TEST' in log.read_text('utf8',errors='replace'),'Service startup check')
if __name__=='__main__':test(sys.argv[1])
