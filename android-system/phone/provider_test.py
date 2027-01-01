"""Start only the original command-line help on an offline ARM64 Linux VM."""
from provider_files import *
import machine
def inputs():
    files=load()
    return [('bin/secure_env',0o100755,files.pop('bin/secure_env')),('lib64',0o40755,b'')]+[(name,0o100755,b) for name,b in sorted(files.items())]
def inspect(label):
    check(re.fullmatch('svclab[0-9]+',label) and not (machine.w/'machines'/label).exists(),'New run')
    cmd=r'''
cd /work
ls -ld /bin/secure_env /lib64/libc_musl.so
export LD_LIBRARY_PATH=/lib64
export HOME=/work ANDROID_HOST_OUT=/ ANDROID_PRODUCT_OUT=/work CUTTLEFISH_INSTANCE=1
mkdir -p logs instances/cvd-1/logs instances/cvd-1/internal
printf '%s\n' '{"root_dir":"/work","instances_dir":"/work/instances","instances":{"1":{"instance_dir":"/work/instances/cvd-1","instance_name":"cvd-1"}}}' >.cuttlefish_config.json
export CUTTLEFISH_CONFIG_FILE=/work/.cuttlefish_config.json
echo "NU-HOST-INFO"
rv=0
/bin/secure_env --help >help 2>&1 || rv=$?
echo "provider exit $rv"
head -8 help
grep -E '^[[:space:]]+-(weaver|gatekeeper|keymaster|snapshot_control|kernel_events|confui|keymint|oemlock|tpm)' help | head -32
grep -q 'keymint_fd_in' help && grep -q 'gatekeeper_fd_in' help && grep -q 'tpm_impl' help || exit 1
echo NU-PROVIDER-HELP
'''
    log=machine.execute(label,cmd,[],memory=512,cpus=2,minutes=4,extra=inputs())
    check('NU-PROVIDER-HELP' in log.read_text('utf8',errors='replace'),'Companion options')
if __name__=='__main__':inspect(sys.argv[1])
