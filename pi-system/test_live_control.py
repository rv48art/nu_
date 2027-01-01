"""Exercise the small Windows recording layout without mounting an OS or physical drive."""
import os,sys,hashlib,itertools,json,time
from pathlib import Path
import live_control as ctrl,film_assets as assets
import distro_qemu as qemu,capture_storage as store
from machine import check,w

def reader(monitor,rec):
    # Reproduce read sharing on the last completed firmware PNG. The read handle
    # closes as soon as the first QMP reply arrives. Only a fresh capture counts.
    import ctypes
    from ctypes import wintypes as W
    f=monitor.d/'screen.png'
    check(f.is_file() and f.resolve()==f and f.stat().st_nlink==1 and f.parent.drive=='C:','Trial frame')
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    openone=kernel.CreateFileW
    openone.restype=W.HANDLE
    openone.argtypes=(W.LPCWSTR,W.DWORD,W.DWORD,ctypes.c_void_p,W.DWORD,W.DWORD,W.HANDLE)
    h=openone(str(f),0x80000000,1,None,3,0,None)
    check(h not in (0,None,ctypes.c_void_p(-1).value),'Read handle')
    before=monitor.command
    def once(*args,**kwargs):
        try:return before(*args,**kwargs)
        finally:
            monitor.command=before
            check(kernel.CloseHandle(W.HANDLE(h)),'Close read handle')
    monitor.command=once
    rec.snap('firmware')
    check(getattr(monitor,'contention',0)==1,'Saw the previous reader and captured a new frame')

def test(n):
    check(n.isdigit() and 2<=int(n)<=99 and str(int(n))==n,'New firmware sample')
    trials=denied=0
    for mem,free,pc,d,e in itertools.product((4800,5500,7000),(9000,12400,13300,16500),(4000,6143,6144,9400),
                                                (511,512,1800),(2000,34816,34817,40000)):
        st=(mem,free,pc,d,76603)
        for ram in (640,3072,4608,8000):
            expected=(ram in (640,3072,4608) and mem>=ram+1900 and free>=ram+10217 and
                     pc>=6144 and d>=512 and e>34816)
            check(ctrl.enough(st,e,ram)==expected,'Linux volume and memory budget')
            trials+=1
    for x in ('film-check-bios-0','win','film-open-bios-1/f','film-open-uefi-1.','../film-open-uefi-1',
                'film-open-uefi-1:abc','film-hardware-x-4','film-check-bios-01','film-open-bios-110'):
        try:ctrl.find(x,True)
        except (ValueError,RuntimeError,AssertionError):denied+=1
        else:raise ValueError('Unsafe folder alias')
    check(not ctrl.eligible(ctrl.scratch()/'test') and not ctrl.eligible(ctrl.local().parent/'film-check-bios-2'),'Folder isolation')
    print(trials,'storage and VM choices,',denied,'rejected names',flush=True)
    tag='film-check-bios-'+n
    d=ctrl.find(tag,True)
    check(not os.path.lexists(d) and not os.path.lexists(assets.location(tag)),'New trial')
    ctrl.plan(640,8)
    cmd=qemu.machine(d,'bios')
    f=(d/'screen.png').as_posix()
    args={'filename':f,'format':'png'}
    response={'id':88,'error':{'class':'GenericError','desc':"Could not create '"+f+"': Permission denied"}}
    def transient(reply,method='screendump',opts=args):
        return qemu.temporary_conflict(d,88,reply,method,opts)
    check(transient(response),'Temporary sharing reply')
    for bad in [dict(response,id=89),dict(response,error={}),dict(response,error={'class':'GenericError','desc':'Not found'}),
                dict(response,result=0),{},dict(response,error=dict(response['error'],**{'class':'Other'}))]:
        check(not transient(bad),'Distinct error')
    check(not transient(response,'send-key') and not transient(response,opts=dict(args,filename='other.png')),'Only screenshot sharing')
    print('Rejected eight other monitor requests and errors',flush=True)
    with qemu.Display(d,cmd) as monitor:
        rec=qemu.Recording(monitor,volumes=True)
        rec.resume()
        rec.span(4,step='firmware',interval=.48)
        reader(monitor,rec)
        rec.span(3,step='firmware',interval=.48)
        check(monitor.command('query-status')['running'] and rec.samples>=2 and len(rec.known)>=1,'Running VM')
    check(ctrl.find(tag)==d and d.drive=='C:' and store.located(d)==rec.storage and rec.storage.drive=='E:','Location')
    check(monitor.proc.returncode==0,'Firmware test exit')
    journal=(d/'Frames.jsonl').read_bytes()
    receipt={'tag':tag,'index':assets.out.h(journal),'network':False,'target_disk':False,'commands':[{'key':'finish'}],
        'frames':rec.samples,'unique':len(rec.known),'firmware_only':True,'memory_mib':640}
    qemu.fresh(d/'Results.json',assets.out.jsonfile(receipt))
    assets.receipt(d)
    print('Closed without an OS disc. Original test frames on Haru Studio.')
if __name__=='__main__':test(*sys.argv[1:])
