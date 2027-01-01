"""Connect local QEMU virtual serial ports as transparent, private byte streams.

No network transport, persistent buffers, protocol handling or traffic dumps.
Every local Windows pipe must be owned by the expected new QEMU process.
"""
import ctypes as c
from ctypes import wintypes as t
import threading,re,time,secrets,os
from contextlib import ExitStack
from provider_files import check
class Overlap(c.Structure):
    _fields_=[('internal',c.c_size_t),('high',c.c_size_t),('offset',t.DWORD),('extra',t.DWORD),('event',t.HANDLE)]
kernel=c.WinDLL('kernel32',use_last_error=True)
def method(proc,result,params):
    f=getattr(kernel,proc)
    f.restype=result;f.argtypes=params
    return f
hp=c.POINTER(t.DWORD);op=c.POINTER(Overlap)
connect=method('CreateFileW',t.HANDLE,[t.LPCWSTR,t.DWORD,t.DWORD,t.LPVOID,t.DWORD,t.DWORD,t.HANDLE])
available=method('WaitNamedPipeW',t.BOOL,[t.LPCWSTR,t.DWORD])
server=method('GetNamedPipeServerProcessId',t.BOOL,[t.HANDLE,hp])
close=method('CloseHandle',t.BOOL,[t.HANDLE])
event=method('CreateEventW',t.HANDLE,[t.LPVOID,t.BOOL,t.BOOL,t.LPCWSTR])
reset=method('ResetEvent',t.BOOL,[t.HANDLE])
wait=method('WaitForSingleObject',t.DWORD,[t.HANDLE,t.DWORD])
read=method('ReadFile',t.BOOL,[t.HANDLE,t.LPVOID,t.DWORD,hp,op])
write=method('WriteFile',t.BOOL,[t.HANDLE,t.LPVOID,t.DWORD,hp,op])
finish=method('GetOverlappedResult',t.BOOL,[t.HANDLE,op,hp,t.BOOL])
cancel=method('CancelIoEx',t.BOOL,[t.HANDLE,op])
null=c.c_void_p(-1).value
# Correspondence in the matching Cuttlefish qemu_manager.cpp.
order=(3,4,10,11,13)
def identity():return 'nuprivate'+secrets.token_hex(18)
def local_name(prefix,port):
    check(re.fullmatch(r'nuprivate[0-9a-f]{36}',prefix) and port in order,'Private endpoints')
    return prefix+'v'+str(port)
def acquire(prefix,port,child):
    name='\\\\.\\pipe\\'+local_name(prefix,port)
    check(child.poll() is None,'QEMU exited while opening virtual ports')
    # Local-only client, deny impersonation and require an existing pipe.
    # Wait until QEMU really is waiting in ConnectNamedPipe rather than
    # racing its creation of the next virtual endpoint.
    if not available(name,300):
        e=c.get_last_error()
        if e not in (2,121,231):raise OSError(e,'Checking private port')
        return None
    time.sleep(.095)
    h=connect(name,0xc0000000,0,None,3,0x40100000,None)
    if h not in (0,None,null):
        p=t.DWORD()
        if server(h,c.byref(p)) and p.value==child.pid and child.poll() is None:return h
        close(h)
        raise RuntimeError('Unexpected named pipe owner')
    e=c.get_last_error()
    if e not in (2,231):raise OSError(e,'Waiting for QEMU')
    return None
class Wires:
    def __init__(self):
        self.done=threading.Event()
        self.processes=[]
        self.ends=[]
        self.threads=[]
        self.finish=ExitStack()
        self.failures=[]
        self.connected={str(i):[False,False] for i in order}
    def attach(self,prefix,child):
        self.processes.append(child)
        ready={};until=time.monotonic()+42
        while len(ready)<len(order):
            check(time.monotonic()<until,'Timed out waiting for QEMU endpoints. Connected '+str(list(ready)))
            for number in order:
                if number in ready:continue
                h=acquire(prefix,number,child)
                if h is None:continue
                self.finish.callback(close,h)
                ready[number]=h
                time.sleep(.09)
                print('Attached local virtual console',number,flush=True)
            if len(ready)<len(order):time.sleep(.035)
        self.ends.append([ready[k] for k in order])
    def __enter__(self):return self
    def __exit__(self,*args):
        self.done.set()
        for thread in self.threads:thread.join(2)
        self.finish.close()
    def link(self):
        check(len(self.ends)==2 and len(self.threads)==0,'Two local processes')
        for index,(src,dst) in enumerate(zip(*self.ends)):
            for k,(a,b) in enumerate([(src,dst),(dst,src)]):
                t=threading.Thread(target=self.forward,args=(a,b,self.connected[str(order[index])],k),daemon=True)
                self.threads.append(t)
                t.start()
    def forward(self,start,end,activity,direction):
        signals=event(None,True,False,None)
        data=c.create_string_buffer(4096)
        try:
            check(bool(signals),'Local event')
            def transfer(method,h,n,offset=0):
                check(reset(signals),'Reset virtual port')
                o=Overlap();o.event=signals
                size=t.DWORD()
                if not method(h,c.byref(data,offset),n,c.byref(size),c.byref(o)):
                    status=c.get_last_error()
                    if status!=997:raise OSError(status,'Virtual serial connection')
                    while not self.done.is_set() and wait(signals,180)==258:pass
                    if self.done.is_set():
                        cancel(h,c.byref(o))
                        finish(h,c.byref(o),c.byref(size),True)
                        return 0
                    if not finish(h,c.byref(o),c.byref(size),False):raise OSError(c.get_last_error(),'Local port')
                return size.value
            while not self.done.is_set():
                n=transfer(read,start,len(data))
                if n==0:
                    if not self.done.is_set():raise EOFError('Channel closed')
                    break
                j=0
                while j<n and not self.done.is_set():
                    count=transfer(write,end,n-j,j)
                    if count==0:raise EOFError('Local communication stopped')
                    j+=count
                c.memset(c.addressof(data),0,n)
                if j==n:activity[direction]=True
        except Exception as e:
            if not self.done.is_set():
                self.failures.append(str(e)[:110])
                self.done.set()
        finally:
            c.memset(c.addressof(data),0,len(data))
            if signals:close(signals)
