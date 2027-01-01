"""Recheck physical memory and commit headroom immediately before starting QEMU."""
import ctypes as C,time,shutil,os
class Status(C.Structure):
    _fields_=[('size',C.c_uint32),('load',C.c_uint32)]+[(s,C.c_uint64) for s in
      ('phys','physical','page','commit','total','available','extra')]
def host_state():
    check=C.WinDLL('kernel32',use_last_error=True).GlobalMemoryStatusEx
    check.argtypes=[C.POINTER(Status)];check.restype=C.c_int
    s=Status()
    s.size=C.sizeof(s)
    if not check(C.byref(s)):raise C.WinError(C.get_last_error())
    return (s.physical//2**20,s.commit//2**20,shutil.disk_usage('C:/').free//2**20,shutil.disk_usage('D:/').free//2**20,s.page//2**20)

def available():
    return host_state()[:4]

def fits(ram,minimum,physical,commit,windows,local,limit):
    """Check proposed guest memory against the current commit limit in MiB.

    These tests place no writable volumes, recordings or temporary files on C.
    Reserve more RAM and virtual memory if the Windows drive has limited room.
    The limit is sampled again before each start. The pagefile never changes
    under the control of this program.
    """
    numbers=(ram,minimum,physical,commit,windows,local,limit)
    if any(type(n)!=int or n<0 or n>2**36 for n in numbers):return False
    if not (128<=ram<=7168 and 1600<=minimum<=32000 and 0<commit<=limit):return False
    if windows<1024 or local<minimum:return False
    # Stay below the Windows system-managed growth region after reserving
    # the entire VM, including additional memory for device emulation.
    # https://learn.microsoft.com/en-us/troubleshoot/windows-client/performance/how-to-determine-the-appropriate-page-file-size-for-64-bit-versions-of-windows
    threshold=19 if windows<2304 else 14 if windows<4096 else 12
    margin=max(5200,1024+(limit*threshold+99)//100)
    reserve=4096 if windows<2304 else 2500 if windows<4096 else 1900
    return physical>=ram+reserve and commit>=ram+margin

def ready(ram,minimum=1800,minutes=120):
    assert os.name=='nt' and 128<=ram<=7168 and 1600<=minimum<=32000
    end=time.monotonic()+minutes*60
    ok=tick=0
    while time.monotonic()<end:
        phys,commit,c,d,limit=host_state()
        enough=fits(ram,minimum,phys,commit,c,d,limit)
        ok=ok+1 if enough else 0
        if ok>=(7 if c<2304 else 4):
            print('VM host available MiB',phys,commit,c,d,flush=True)
            return
        if not enough and tick%6==0:print('Reserving memory or disk space',phys,commit,c,d,flush=True)
        tick+=1
        time.sleep(2 if enough else 15)
    raise RuntimeError('Host capacity is reserved for other work')
if __name__=='__main__':print('Available MiB',*available())
