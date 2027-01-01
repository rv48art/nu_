"""Choose an approved controller folder for Debian live-session tests on Windows."""
import os,re,shutil,time
from pathlib import Path
from machine import check,w

M=1024**2
def local():
    check(w.resolve()==w and w.drive=='D:' and (w/'machines').resolve()==w/'machines','Main test directory')
    return w/'machines'
def scratch():
    import live_scratch as s
    s.check_paths()
    root=s.scratch/'nu_-Live-QEMU'
    check(s.scratch.is_dir() and s.scratch.drive=='C:' and root.resolve()==root and
         not root.is_symlink() and not root.is_junction(),'Linux controller scratch only')
    return root
def eligible(d):
    if not d.name or d.resolve()!=d:return False
    if d.parent==local():return True
    return (re.fullmatch(r'film-(open|hardware|check|buffer)-(bios|uefi)-[1-9][0-9]?',d.name) is not None
           and d.parent==scratch() and not d.is_symlink() and not d.is_junction())
def find(tag,small=False):
    check(re.fullmatch('film-(open|hardware|check|buffer)-(bios|uefi)-[1-9][0-9]?',tag),'VM label')
    a=local()/tag
    b=scratch()/tag
    check(eligible(a) and eligible(b) and not (os.path.lexists(a) and os.path.lexists(b)),'One control directory')
    if small:check(not os.path.lexists(a),'Do not shadow a primary test')
    return b if small or os.path.lexists(b) else a
def windows_space():
    return shutil.disk_usage(scratch().parent).free//M
def enough(state,available,ram):
    import film_assets,capacity
    physical,commit,windows,project,limit=state
    # Temp console, QMP and copied firmware live on the Windows scratch
    # volume. Only text from the external test runner is recorded on D.
    return (ram in (640,3072,4608) and project>=512 and
            film_assets.candidate(windows,windows,available) and
            capacity.fits(ram,6144,physical,commit,windows,windows,limit))
def plan(ram,minutes):
    import capacity,film_assets
    check(ram in (640,3072,4608) and 1<=minutes<=250,'Linux live test limits')
    end=time.monotonic()+minutes*60
    prev=tick=0
    film_assets.volume()
    while time.monotonic()<end:
        st=capacity.host_state()
        free=shutil.disk_usage(film_assets.base).free//M
        fit=enough(st,free,ram)
        # When a bigger VM is about to start, let it commit memory first.
        other=any(capacity.fits(m,b,*st) for m,b in ((5120,2280),(6200,1940)))
        if other and prev==0:
            time.sleep(22)
            st=capacity.host_state()
            free=shutil.disk_usage(film_assets.base).free//M
            fit=enough(st,free,ram)
        prev=prev+1 if fit else 0
        if prev>=6:
            print('Linux controller capacity MiB',*st[:4],free,flush=True)
            scratch().mkdir(exist_ok=True)
            check(scratch().is_dir() and windows_space()>=6144,'Approved temporary files')
            return
        if not fit and tick%8==0:print('Waiting for Linux recording space',*st[:4],free,flush=True)
        tick+=1
        time.sleep(2 if fit else 12)
    raise RuntimeError('No room for isolated Linux session')
