"""Record only the virtual machine created here. No host screen or audio capture."""
import hashlib, json, os, queue, re, shutil, struct, subprocess, threading, time
from pathlib import Path
from machine import bin as programs, w, check
from pc import game_cpu
import distro_disc as disc
import live_control as ctrl
qemu=programs/'qemu-system-x86_64.exe'
pin='35b741d707d4b2ab7a1d8323491d2980fec3eef36addb693f7000f6edc50463c'
code='OVMF_CODE_4M.fd'
varsfile='OVMF_VARS_4M.fd'
pins={code:'624e06de18b4fa535e90db7160d00d3d07d206422b89999bf1e27d920264e4e0',
      varsfile:'5d2ac383371b408398accee7ec27c8c09ea5b74a0de0ceea6513388b15be5d1e'}
firmware=disc.base.parent/'runtime/firmware'
def h(data):return hashlib.sha256(data).hexdigest()
def filehash(f):
    check(f.is_file() and f.resolve()==f,'Regular file required')
    with f.open('rb',buffering=2**20) as r:return hashlib.file_digest(r,'sha256').hexdigest()
def fresh(path,data):
    check(path.resolve()==path and ctrl.eligible(path.parent) and not os.path.lexists(path),'Fresh file')
    with path.open('xb') as f:f.write(data)
def machine(d,bios,media=None,ram=640):
    check(os.name=='nt' and bios in ('bios','uefi'),'Firmware choice')
    check(w.resolve()==w and w.drive=='D:' and ctrl.eligible(d) and
          re.fullmatch('film-(open|hardware|check)-(bios|uefi)-[1-9][0-9]?',d.name),'Private lab')
    check(not os.path.lexists(d) and filehash(qemu)==pin and ',' not in str(d),'Fresh local machine and verified emulator')
    d.mkdir()
    cmd=[str(qemu),'-L',str(programs/'share'),'-no-user-config','-name','nu_ OS 2.1 Linux',
       '-machine','q35','-accel','whpx',*game_cpu(),'-smp','3','-m',str(ram),'-no-reboot',
       '-display','none','-vga','none','-device','VGA,xres=1280,yres=800,vgamem_mb=32',
       '-device','qemu-xhci','-device','usb-tablet','-nic','none','-monitor','none',
       '-serial','file:'+(d/'console.log').as_posix(),'-rtc','base=utc','-qmp','stdio','-S']
    if bios=='uefi':
        for name,value in pins.items():
            f=firmware/name
            check(f.resolve()==f and f.is_file() and 0<f.stat().st_size<=4*1024**2,'Firmware file')
            data=f.read_bytes()
            check(h(data)==value,'Firmware template')
            fresh(d/name,data)
        cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file='+(d/code).as_posix(),
              '-drive','if=pflash,unit=1,format=raw,file='+(d/varsfile).as_posix()]
    if media is not None:
        check(media.parent==disc.release/'Images' and media.resolve()==media and media.is_file()
              and media.stat().st_nlink==1 and media.name in ['nu_OS_2.1-RC3_'+k+'_amd64.iso' for k in disc.originals]
              and ',' not in str(media) and ram in (3072,4096,4608,5120,6144),'Checked optical boot source')
        cmd+=['-drive','file='+media.as_posix()+',format=raw,media=cdrom,if=ide,index=2,readonly=on,id=livecd','-boot','order=d']
    else:check(ram==640 and d.name.startswith('film-check-'),'Empty firmware test')
    return cmd
class BusyDisplayFile(OSError):
    """The reader of the previous Windows display frame may have it open."""

def temporary_conflict(d,seq,ans,name,args):
    f=(d/'screen.png').as_posix()
    return (name=='screendump' and args=={'filename':f,'format':'png'}
            and ans=={'id':seq,'error':{'class':'GenericError','desc':"Could not create '"+f+"': Permission denied"}})

class Display:
    """QMP travels on the private child's pipes. No management server or shared folder."""
    def __init__(self,d,cmd):
        self.d=d; self.log=(d/'guest.log').open('xb')
        self.answer=queue.Queue(256)
        self.seq=0
        self.proc=subprocess.Popen(cmd,cwd=d,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.log,
           creationflags=subprocess.CREATE_NO_WINDOW,bufsize=0)
        try:
            self.pipe=threading.Thread(target=self._read,daemon=True)
            self.pipe.start()
            greet=self.next(90)
            check('QMP' in greet,'QMP greeting')
            self.command('qmp_capabilities')
            self.engine=self.command('query-version')['qemu']
            check(self.command('query-status')['running'] is False,'Paused setup')
        except BaseException:
            self.close()
            raise
    def _read(self):
        import io
        try:
            r=io.BufferedReader(self.proc.stdout,65536)
            while b:=r.readline(1024**2):
                v=json.loads(b)
                if 'event' not in v:self.answer.put(v,timeout=10)
        except Exception as e:self.answer.put({'stop':str(e)})
        finally:self.answer.put({'stop':'End of QEMU display'})
    def next(self,timeout):
        try:a=self.answer.get(timeout=timeout)
        except queue.Empty:raise TimeoutError('No QEMU acknowledgement')
        if a.get('stop'):raise RuntimeError('QEMU stopped '+str(a['stop'])[:150])
        return a
    def command(self,name,**args):
        check(name in ('qmp_capabilities','query-status','cont','query-version','screendump','quit','send-key',
            'system_powerdown','query-block','input-send-event'),'Private console command')
        self.seq+=1
        line=json.dumps(dict(execute=name,arguments=args,id=self.seq)).encode()+b'\r\n'
        check(self.proc.stdin.write(line)==len(line),'Complete QMP request')
        ans=self.next(90)
        if temporary_conflict(self.d,self.seq,ans,name,args):raise BusyDisplayFile('Windows guest display is in use')
        check(ans.get('id')==self.seq and 'return' in ans,'Monitor '+str(ans)[:215])
        return ans['return']
    def press(self,keys):
        check(all(re.fullmatch('[a-z0-9]+',k) for k in keys),'Keyboard code')
        self.command('send-key',keys=[dict(type='qcode',data=k) for k in keys],**{'hold-time':80})
    def image(self):
        f=self.d/'screen.png'
        for i in range(7):
            check(f.resolve()==f and ctrl.eligible(self.d) and not f.is_symlink(),'Frame location')
            if os.path.lexists(f):check(f.is_file() and f.stat().st_nlink==1 and not f.is_junction(),'Existing frame')
            try:
                self.command('screendump',filename=f.as_posix(),format='png')
                break
            except BusyDisplayFile:
                if i>=6:raise
                self.contention=getattr(self,'contention',0)+1
                print('Waiting for current screenshot reader',self.contention,flush=True)
                time.sleep(.15*(i+1))
        check(f.is_file() and f.stat().st_size<=16*1024**2,'QEMU screenshot')
        data=f.read_bytes()
        check(data.startswith(b'\x89PNG\r\n\x1a\n') and data[-8:]==b'IEND\xaeB\x60\x82','Complete PNG')
        a,b=struct.unpack_from('>2I',data,16)
        check(100<=a<=4096 and 100<=b<=2160,'QEMU display bounds')
        return data,a,b
    def close(self):
        if self.proc.poll() is None:
            try:self.command('quit')
            except Exception:pass
            try:self.proc.wait(40)
            except subprocess.TimeoutExpired:
                self.proc.terminate()
                self.proc.wait(25)
        self.log.close()
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
class Recording:
    def __init__(self,q,volumes=False):
        self.q=q; self.d=q.d
        self.storage=self.d
        if volumes:
            import capture_storage
            self.storage=capture_storage.open_new(self.d)
        self.known={}
        self.samples=0;self.size=0;self.start=None
        self.path=self.d/'Frames.jsonl'
        check(not self.path.exists(),'New capture')
    def resume(self):
        self.start=time.monotonic()
        self.q.command('cont')
    def snap(self,step='boot'):
        when=round(time.monotonic()-self.start,4)
        blob,a,b=self.q.image()
        key=h(blob)
        changed=key not in self.known
        if changed:
            import capture_storage
            name='F%06d.png'%self.samples
            capture_storage.put(self.d,self.storage,name,blob,self.size)
            self.size+=len(blob)
            self.known[key]=name
        entry=dict(t=when,source=self.known[key],sha256=key,step=step,width=a,height=b)
        with self.path.open('a',encoding='utf-8',newline='\n') as f:f.write(json.dumps(entry)+'\n')
        self.samples+=1
        if changed and (self.samples<80 or len(self.known)%12==0):print(self.d.name,entry['source'],when,a,b,flush=True)
        return entry
    def span(self,duration,step='boot',interval=.33):
        stop=time.monotonic()+duration
        while time.monotonic()<stop:
            t=time.monotonic()
            self.snap(step)
            time.sleep(max(.01,interval-(time.monotonic()-t)))
def test(tag):
    from capacity import ready
    check(re.fullmatch('[1-9][0-9]?',tag),'New test')
    ready(900,2450)
    for bios in ('bios','uefi'):
        d=w/'machines'/('film-check-'+bios+'-'+tag)
        cmd=machine(d,bios)
        with Display(d,cmd) as q:
            rec=Recording(q)
            rec.resume()
            rec.span(11,step='firmware',interval=.7)
            check(q.command('query-status')['running'] and rec.samples>=2 and len(rec.known)>=1,'Running VM')
        print('Checked private',bios,'no attached OS or network',q.engine,rec.samples,len(rec.known),flush=True)
if __name__=='__main__':
    import sys
    check(__debug__ and sys.argv[1:2]==['test'] and len(sys.argv)==3,'Choose test and a number')
    test(sys.argv[2])
