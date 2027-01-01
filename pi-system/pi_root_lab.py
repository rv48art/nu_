"""Use the real, read-only OS root for the offline user namespace tests."""
from machine import check,execute,w,src,tools
import capacity,stage,lts_source_card as card
import hashlib,re,sys
def root_code(full):
    # This entire initial ramdisk is disposable. Only the guest initramfs
    # changes root. All card partitions remain attached as read-only disks.
    check(b'switch_root' in (tools/'arm64/busybox').read_bytes(),'Guest applet')
    entry=r"""
set -eu
test "$$" = 1
test "$(cat /sys/block/vda/ro)" = 1
test "$(cat /sys/block/vdb/ro)" = 1
"""
    if full:entry+='test "$(cat /sys/block/vdc/ro)" = 0\n'
    startup=stage.mount.replace(' -o noatime ',' -o ro,noload,noatime ')
    check('size=224M' in startup and 'size=440M' in startup,'Guest tmpfs sizing')
    entry+=startup.replace('size=224M','size=568M').replace('size=440M','size=688M')
    # Only a staged VM can enter the test root. The test scripts and last
    # poweroff applet live on /run in guest RAM, off the delivery medium.
    return entry+r'''
test -x /target/bin/bash
test -f /target/run/nu/pi_test.sh
grep -q '^/dev/vda2 /target ext4 ro,' /proc/mounts
cp /bin/busybox /target/run/nu/busybox
chmod 700 /target/run/nu/busybox
cat >/target/run/nu/start.sh <<'START'
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8
outcome=fail
finish(){
 sync
 echo "NU-END $outcome"
 /run/nu/busybox poweroff -f
}
trap finish EXIT
set -eu
test "$$" = 1
grep -q '^/dev/vda2 / ext4 ro,' /proc/mounts
test "$(cat /sys/block/vda/ro)" = 1
echo NU-PI-ROOT-READONLY
cd /run/nu
sha256sum --quiet -c Input.sha256
install -d -o nobody -g nogroup -m 0700 /tmp/nu-studio
runuser -u nobody -- env -i HOME=/tmp/nu-studio PATH=/usr/bin:/bin LC_ALL=C.UTF-8 nu_ run /usr/lib/nu-os/studio/Programs/Signal.nu | tee /tmp/studio.txt
grep -Ex '49([.]0)?' /tmp/studio.txt
grep -Ex '8([.]0)?' /tmp/studio.txt
echo NU-PI-REAL-SANDBOX-PASS
rc=0
/bin/bash /run/nu/pi_test.sh || rc=$?
echo "NU-PI-TEST-RESULT $rc"
test "$rc" = 0
outcome=pass
START
exec /bin/busybox switch_root /target /bin/bash /run/nu/start.sh
'''
def disk_check(disk,tag):
    check(re.fullmatch('pi-guard[34]-test[1-9][0-9]?',tag) and disk==card.image(tag.split('-test')[0]),'Known test card')
    name=tag+'-fs'
    log=execute(name,'test "$(cat /sys/block/vda/ro)" = 1\ne2fsck -fn /dev/vda2\necho NU-CARD-FS-OK\n',[(disk,True)],
                memory=980,cpus=2,minutes=140,extra=stage.utilities())
    check('NU-CARD-FS-OK' in log.read_text('utf8',errors='replace'),'Read-only file check')
if __name__=='__main__':
    check(__debug__ and len(sys.argv)==2 and re.fullmatch('9[1-9]',sys.argv[1]),'Dedicated preliminary run')
    tag='pi-guard3-test'+sys.argv[1]
    disk=card.image('pi-guard3')
    card.valid(disk)
    check(not (w/'logs'/(tag+'-console.txt')).exists(),'New trial')
    capacity.ready(1250,1800)
    script=b'set -eu\ntest "$(id -u)" = 0\ntest -r /usr/lib/nu-os/studio/Programs/Signal.nu\necho NU-ROOT-CHECK\n'
    payload=w/'inputs'/(tag+'.tar')
    stage.archive(payload,{'pi_test.sh':script,'Input.sha256':(hashlib.sha256(script).hexdigest()+'  pi_test.sh\n').encode()})
    log=execute(tag,root_code(False),[(disk,True),(payload,True)],memory=1250,cpus=3,minutes=25)
    check('NU-PI-REAL-SANDBOX-PASS' in log.read_text('utf8',errors='replace'),'Studio sandbox required')
