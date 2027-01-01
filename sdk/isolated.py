"""Linux resource-limited trusted execution; not a filesystem/network sandbox."""
import os, pathlib, resource, subprocess, tempfile, signal, shutil

MAX_PROGRAM=2*1024*1024
MAX_OUTPUT=1024*1024

def execute(registry, ident, payload, signature, native, password=None, *, sandbox=False):
    if len(payload)>MAX_PROGRAM: raise ValueError('program too large')
    if password is not None and (not isinstance(password,bytes) or len(password)>4096): raise ValueError('invalid password')
    policy=registry.policy()
    policy.verify(ident,'executable',payload,signature)
    binary=str(pathlib.Path(native).resolve(strict=True))
    wrapper = shutil.which("bwrap", path="/usr/bin:/bin") if sandbox else None
    if sandbox and not wrapper: raise RuntimeError("bubblewrap unavailable; refusing unsandboxed execution")
    def limits():
        for kind, value in [(resource.RLIMIT_CPU,5),(resource.RLIMIT_AS,512*1024*1024),(resource.RLIMIT_FSIZE,MAX_OUTPUT),(resource.RLIMIT_CORE,0),(resource.RLIMIT_NOFILE,32)]:
            _, hard=resource.getrlimit(kind)
            if hard!=resource.RLIM_INFINITY: value=min(value,hard)
            resource.setrlimit(kind,(value,value))
        os.umask(0o077)
    with tempfile.TemporaryDirectory() as d:
        p,s,b=[pathlib.Path(d)/x for x in ('pub','sig','program')]
        p.write_bytes(policy.public(ident)); s.write_bytes(signature); b.write_bytes(payload)
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            args=[binary,'--trusted' if password is None else '--trusted-secure',str(p),str(s),str(b)]
            if sandbox:
                args=[wrapper,"--unshare-all","--die-with-parent","--new-session","--clearenv","--setenv","LANG","C","--ro-bind","/usr","/usr"]
                for path in ("/lib","/lib64","/bin"):
                    if os.path.exists(path): args += ["--ro-bind",path,path]
                args += ["--dev","/dev","--tmpfs","/tmp","--ro-bind",binary,"/runtime","--ro-bind",d,"/input","--chdir","/tmp","--","/runtime","--trusted" if password is None else "--trusted-secure","/input/pub","/input/sig","/input/program"]
            proc=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=out,stderr=err,cwd=d,env={'LANG':'C','PATH':'/usr/bin:/bin'},start_new_session=True,preexec_fn=limits)
            try: proc.communicate(b'' if password is None else password,timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGKILL); proc.communicate(); raise
            out.seek(0); err.seek(0)
            return subprocess.CompletedProcess(proc.args,proc.returncode,out.read(MAX_OUTPUT),err.read(MAX_OUTPUT))
