"""Launch the installed Linux worker with a private root, a syscall filter and bounded output."""
import ctypes as ct
import errno
import os
from pathlib import Path
import subprocess
import tempfile

NATIVE = Path('/usr/lib/nu-os/sdk/native')
TEST = Path('/usr/lib/nu-os/studio/workercheck')
LIBRARIES = ('/lib64/ld-linux-x86-64.so.2',
    '/lib/x86_64-linux-gnu/libc.so.6','/lib/x86_64-linux-gnu/libm.so.6',
    '/lib/x86_64-linux-gnu/libcrypto.so.3','/lib/x86_64-linux-gnu/libz.so.1',
    '/lib/x86_64-linux-gnu/libzstd.so.1')
DENY = """socket socketpair connect bind listen accept accept4 sendto recvfrom sendmsg recvmsg
sendmmsg recvmmsg shutdown ptrace process_vm_readv process_vm_writev pidfd_getfd
clone clone3 fork vfork unshare setns mount umount2 pivot_root open_tree move_mount
fsopen fsmount fsconfig fspick mount_setattr keyctl add_key request_key perf_event_open
bpf userfaultfd io_uring_setup io_uring_register io_uring_enter kexec_load kexec_file_load
init_module finit_module delete_module reboot swapon swapoff open_by_handle_at
name_to_handle_at memfd_create execveat iopl ioperm personality""".split()
OUTPUT_LIMIT=4194304


def compile_filter(stream):
    # libseccomp compiles the ABI-specific filter. No fallback to an unsandboxed worker.
    lib=ct.CDLL('/lib/x86_64-linux-gnu/libseccomp.so.2')
    lib.seccomp_init.argtypes=[ct.c_uint32]
    lib.seccomp_init.restype=ct.c_void_p
    lib.seccomp_release.argtypes=[ct.c_void_p]
    lib.seccomp_release.restype=None
    lib.seccomp_syscall_resolve_name.argtypes=[ct.c_char_p]
    lib.seccomp_rule_add.argtypes=[ct.c_void_p,ct.c_uint32,ct.c_int,ct.c_uint]
    lib.seccomp_export_bpf.argtypes=[ct.c_void_p,ct.c_int]
    allow=0x7fff0000
    denied=0x00050000 | errno.EPERM
    ctx=lib.seccomp_init(allow)
    if not ctx:
        raise RuntimeError('Cannot initialise the worker filter')
    try:
        for name in DENY:
            nr=lib.seccomp_syscall_resolve_name(name.encode('ascii'))
            if nr<0 or lib.seccomp_rule_add(ctx,denied,nr,0)!=0:
                raise RuntimeError('Cannot set worker policy for '+name)
        if lib.seccomp_export_bpf(ctx,stream.fileno())!=0 or os.fstat(stream.fileno()).st_size<8:
            raise RuntimeError('Cannot prepare the worker filter')
        stream.seek(0)
    finally:
        lib.seccomp_release(ctx)


def command(executable, program, fd):
    if executable not in (NATIVE,TEST):
        raise ValueError('Only the installed worker and its check are supported')
    args=['/usr/bin/prlimit','--cpu=5','--as=268435456','--core=0','--nofile=64',
          '--fsize='+str(OUTPUT_LIMIT),'--','/usr/bin/bwrap','--unshare-user',
          '--unshare-ipc','--unshare-pid','--unshare-net','--unshare-uts','--unshare-cgroup-try',
          '--disable-userns','--assert-userns-disabled','--new-session','--die-with-parent',
          '--cap-drop','ALL','--clearenv','--setenv','LC_ALL','C','--hostname','nu-worker']
    for lib in LIBRARIES:
        args+=['--ro-bind',lib,lib]
    args+=['--ro-bind',str(executable),'/worker','--ro-bind',str(program),'/program',
           '--remount-ro','/','--chdir','/','--seccomp',str(fd),'--','/worker','/program']
    return args


def run(program,check=False):
    if os.getuid()==0 or os.geteuid()==0:
        raise PermissionError('Run the Studio worker as your normal user')
    exe=TEST if check else NATIVE
    if not exe.is_file() or exe.is_symlink() or exe.resolve()!=exe:
        raise ValueError('Invalid installed worker')
    with tempfile.TemporaryFile() as filt, tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        compile_filter(filt)
        proc=subprocess.run(command(exe,program,filt.fileno()),stdin=subprocess.DEVNULL,
            stdout=out,stderr=err,pass_fds=(filt.fileno(),),timeout=10,cwd='/',env={'PATH':'/usr/bin:/bin','LC_ALL':'C'})
        if proc.returncode:
            err.seek(0)
            raise ValueError(err.read(2048).decode('utf8','replace').strip() or 'Worker stopped at a safety limit')
        out.seek(0)
        data=out.read(OUTPUT_LIMIT+1)
        if len(data)>=OUTPUT_LIMIT:raise ValueError('Worker output limit reached')
        return data.decode('utf8').splitlines()


def check():
    with tempfile.TemporaryDirectory() as work:
        path=Path(work)/'fixture'
        path.write_bytes(b'nu')
        result=run(path,check=True)
    return result==['ISOLATED'], 'private root, no sockets, seccomp, private namespaces and resource limits'


if __name__=='__main__':
    ok, detail=check()
    print(detail if ok else 'Isolation check failed')
    raise SystemExit(0 if ok else 1)
