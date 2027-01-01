# SPDX-License-Identifier: GPL-3.0-or-later
"""Integration checks with a real EXE, the Android reader class and the nu_ reference VM."""
from pathlib import Path
import base64, hashlib, io, os, subprocess as sub, sys, tempfile, shutil
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import reader
from reader import ROOT,HOST,nu,nu_file,nu_read
EXAMPLES=HERE/'examples'
CREATE=getattr(sub,'CREATE_NO_WINDOW',0)

def checked(*command,data=None,timeout=60):
    return sub.run(command,check=True,input=data,capture_output=True,timeout=timeout,creationflags=CREATE).stdout

def refused(action):
    try:action()
    except (ValueError,OSError):return
    raise AssertionError('Expected the invalid input to be refused')

def windows_form(exe,path,expected):
    import ctypes as c
    from ctypes import wintypes as w
    import time
    u=c.WinDLL('user32',use_last_error=True)
    cb=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    def api(name,types,ret):
        fn=getattr(u,name)
        fn.argtypes=types;fn.restype=ret
        return fn
    enum=api('EnumWindows',[cb,w.LPARAM],w.BOOL)
    owner=api('GetWindowThreadProcessId',[w.HWND,c.POINTER(w.DWORD)],w.DWORD)
    cls=api('GetClassNameW',[w.HWND,w.LPWSTR,c.c_int],c.c_int)
    control=api('GetDlgItem',[w.HWND,c.c_int],w.HWND)
    post=api('PostMessageW',[w.HWND,w.UINT,w.WPARAM,w.LPARAM],w.BOOL)
    send=api('SendMessageTimeoutW',[w.HWND,w.UINT,w.WPARAM,c.c_void_p,w.UINT,w.UINT,c.POINTER(c.c_size_t)],w.LPARAM)
    startup=sub.STARTUPINFO()
    startup.dwFlags|=sub.STARTF_USESHOWWINDOW
    startup.wShowWindow=sub.SW_HIDE
    p=sub.Popen([exe,path],startupinfo=startup,creationflags=CREATE,stdin=sub.DEVNULL,stdout=sub.DEVNULL,stderr=sub.DEVNULL)
    found=[]
    @cb
    def scan(h,_):
        pid=w.DWORD();owner(h,c.byref(pid))
        if pid.value==p.pid:
            name=c.create_unicode_buffer(256)
            if cls(h,name,256) and name.value=='NuLocalReader':found.append(h)
        return True
    buf=c.create_unicode_buffer(150002)
    try:
        until=time.monotonic()+15
        while time.monotonic()<until:
            if p.poll() is not None:raise AssertionError(('reader quit early',p.returncode))
            if not found:enum(scan,0)
            if found:
                field=control(found[0],10)
                size=c.c_size_t()
                if field and send(field,13,len(buf),buf,2,500,c.byref(size)):
                    if buf.value.replace('\r\n','\n')==expected.decode('utf8'):return
            time.sleep(.07)
        raise AssertionError(('Window output',buf.value[:120]))
    finally:
        if found:post(found[0],0x10,0,0)
        try:p.wait(2)
        except sub.TimeoutExpired:p.terminate();p.wait(3)

def suite(work):
    assert reader.digest(HOST/'reader-x64.exe')==reader.HOST_HASH
    assert (EXAMPLES/'Count.nu').read_bytes()==_original(EXAMPLES/'Count.nuapp')
    java=os.environ.get('JAVA_HOME')
    java=Path(java)/'bin' if java else Path(shutil.which('javac') or '').parent
    javac=java/('javac.exe' if os.name=='nt' else 'javac')
    jvm=java/('java.exe' if os.name=='nt' else 'java')
    runtime=HOST if (HOST/'Machine.java').is_file() else ROOT/'mobile/src/art/nu/home'
    codec=HOST/'Container.java' if (HOST/'Container.java').is_file() else ROOT/'files/android/src/art/nu/files/Container.java'
    checked(javac,'--release','8','-proc:none','-g:none','-encoding','UTF-8','-d',work,
            HERE/'test/ReaderChecks.java',HOST/'Reader.java',runtime/'Machine.java',runtime/'Nu.java',codec)
    cases=[]
    def example(name,mode,source=None):
        src=EXAMPLES/(source or name+'.nu')
        code=reader.program(src,{})
        nub=work/(name+'.nub');nub.write_bytes(code)
        exe=work/(name+'.exe')
        if os.name=='nt':
            product=reader.build(src,exe,mode=mode,title=name)
            assert product['program']==reader.digest(nub)
            refused(lambda:reader.build(src,exe,mode=mode,title=name))
            assert reader.digest(exe)==product['sha256']
        def add(file,valid=True,manual=None):
            if manual is not None:expected=manual
            elif valid:
                expected=''.join(str(item)+'\n' for out in nu_read.read(code,file,mode) for item in out).encode()
            else:expected=None
            cases.append((reader.MODES[mode],nub,exe,file,expected))
        return add
    count=example('Count','lines','Count.nuapp')
    details=example('Details','info')
    binary=example('Bytes','bytes')
    def file(name,raw):
        path=work/name
        with path.open('xb') as f:f.write(raw)
        return path
    def wrap(p,name):
        out=work/name
        nu_file.pack(p,out,generic=True)
        return out
    golden=b'Lines\n11\nBlue\n5\nRed\n3\nGold\n2\nOther\n1\n'
    for name in ('Colours.txt','Colours.nufile'):
        source=EXAMPLES/name
        count(source,manual=golden)
        details(source);binary(source)
    if os.name=='nt':
        windows_form(work/'Count.exe',EXAMPLES/'Colours.txt',golden)
        windows_form(work/'Count.exe',EXAMPLES/'Colours.nufile',golden)
        print('PASS 2 hidden GUI control readbacks')
    for i,b in enumerate((b'',b'\n',b'Blue\rRed\r\nGold\n\n',b'\xef\xbb\xbf',b'\xef\xbb\xbfBlue',
                         b'Blue\nRed\nGold','音楽 🐈\r\n\nBlue'.encode(),b'x'*4096,b'\n'*8192,
                         b'Blue\nGold\rRed\n'*1600,(b'B'*4096+b'\n')*700)):
        path=file('Test'+str(i)+'.txt',b)
        count(path);count(wrap(path,path.stem+'.nufile'))
    for i,b in enumerate((b'\x00',b'ok\n\xc0\xaf',b'\xed\xa0\x80',b'\xff',b'A'*4097,b'\n'*8193,b'\n'*((4<<20)+1))):
        path=file('Bad'+str(i)+'.txt',b)
        count(path,False);count(wrap(path,path.stem+'.nufile'),False)
    for i,n in enumerate((0,1,127,128,129,255,262143,262144,262145,1048576,1048577)):
        raw=(bytes(range(255,-1,-1))*((n+255)//256))[:n]
        path=file('Raw'+str(i)+'.custom',raw)
        pkg=wrap(path,path.stem+'.nufile')
        for f in (path,pkg):
            last=n%128 or (128 if n else 0)
            wanted=(f'Bytes\n{n}\nBlocks\n{(n+127)//128}\nLast block size\n{last}\n'+('First byte\n255\n' if n else '')).encode()
            binary(f,n<=1048576,wanted if n<=1048576 else None)
            details(f)
    for name,suffix in [('photo.PNG','nuimg'),('voice.wav','nuaud'),('movie.mp4','nuvid'),('source.py','nuapp'),
                        ('設計.1.xml','nufile'),('école🦜.xyz','nufile'),('Report.docx','nufile'),('Untyped','nufile'),
                        ('Ελλάδα.zip','nufile'),('levels.gd','nuapp'),('proposal.PDF','nufile')]:
        # These dummy bytes exercise format routing only. No media or external applications run.
        path=file(name,b'This is test input.\r\n')
        pkg=wrap(path,'Check'+str(len(cases))+'.'+suffix)
        for f in (path,pkg):details(f);binary(f)
    src=(EXAMPLES/'Colours.nufile').read_bytes()
    for name in ('Detected.bin','Detected'):count(file(name,src),manual=golden)
    for name in ('Wrong.nuaud','Wrong.nuapp','Wrong.txt','Wrong.nuvid','Wrong.nuimg'):
        count(file(name,src),False)
    def seal(data):return data[:-32]+hashlib.sha256(data[:-32]).digest()
    def change(data,index):return data[:index]+bytes([data[index]^1])+data[index+1:]
    for i,raw in enumerate([src[:-1],src[:5],src+b'\0',b'',change(src,len(src)-1),seal(change(src,len(src)-63)),
                           seal(change(src,9)),seal(change(src,24)),seal(change(src,14)),seal(change(src,18)),
                           seal(src[:-67]+src[-64:]),seal(src[:-64]+b'\0'+src[-64:])]):
        path=file('Incomplete'+str(i)+'.nufile',raw)
        details(path,False);count(path,False);binary(path,False)
    big=work/'Large.bin'
    with big.open('xb') as f:f.truncate((64<<20)+1)
    details(big,False)
    echo=example('Echo','lines',file('Echo.nu',b'load 0\npush 1\neq\njz done\nload 8\nprint\ndone:\nhalt\n'))
    echo(file('unicode.md','\ufeffÉtude\r\nテスト\n🙂\n'.encode()))
    echo(file('overflow.md',(b'x'*4096+b'\n')*16),False)
    payload=file('data.exe',b'just data')
    wrapped=wrap(payload,'data.nuapp')
    refused(lambda:reader.program(wrapped,{}))
    refused(lambda:reader.build(EXAMPLES/'Count.nu',work/'bad.exe',mode='wrong'))
    refused(lambda:reader.build(EXAMPLES/'Count.nu',work/'bad.exe',title='invalid/title'))
    refused(lambda:reader.build(EXAMPLES/'Count.nu',work/'bad.exe',test=True))
    refused(lambda:reader.build(EXAMPLES/'Count.nu',work/'bad.apk',identifier='art.nu.fake',version=1,test=True))
    refused(lambda:reader.build(EXAMPLES/'Count.nu',work/'bad.apk',identifier='example.local.fake',version=1))
    refused(lambda:reader.build(EXAMPLES/'Count.nu',work/'bad.apk',identifier='example.local.fake',version=1,keystore='unused',test=True))
    assert not list(work.glob('bad.*'))
    reports=checked(jvm,'-Xmx300m','-cp',work,'art.nu.home.ReaderChecks',ROOT/'sdk/Files/types.tsv',
                    data=''.join(f'{mode}\t{code}\t{p}\n' for mode,code,_,p,_ in cases).encode(),timeout=150).splitlines()
    assert len(reports)==len(cases)
    errors=[]
    for row,(mode,code,exe,path,expected) in zip(reports,cases):
        out=base64.b64decode(row[3:]) if row.startswith(b'OK ') else None
        if out!=expected:errors.append(('Java',exe.name,path.name,row[:110],str(expected)[:100]))
    print('Java',len(cases),'checked',len(errors),'differences')
    if os.name=='nt':
        for mode,code,exe,path,expected in cases:
            p=sub.run([exe,'--stdout',path],creationflags=CREATE,capture_output=True,timeout=27)
            if (expected is None and (p.returncode not in (2,3) or p.stdout)) or (expected is not None and (p.returncode!=0 or p.stdout!=expected)):
                errors.append(('Windows',exe.name,path.name,p.returncode,p.stdout[:110],str(expected)[:100]))
        print('Windows',len(cases),'checked')
    if errors:raise AssertionError(errors[:10])
    print(f'PASS {len(cases)} cases each, {sum(x[-1] is None for x in cases)} refused per reader. No partial output.')

def _original(path):
    out=io.BytesIO()
    with path.open('rb') as f:nu_file.decode(f,out,suffix='nuapp')
    return out.getvalue()

if __name__=='__main__':
    if not __debug__:raise SystemExit('Run tests without -O')
    with tempfile.TemporaryDirectory(prefix='nu-reader-check-') as name:suite(Path(name))
