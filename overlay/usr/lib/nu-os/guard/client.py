#!/usr/bin/python3 -I
# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only Guard client. The private daemon never receives a user-supplied path."""
from pathlib import Path
import argparse,datetime as dt,json,os,re,socket,stat,subprocess,sys,time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'studio'))
import recipes
sys.path.insert(0,str(HERE))
import alerts
ENGINE=Path('/var/lib/nu-engine')
DB=Path('/var/lib/nu-definitions')
SOCKET='/run/nu-scan.sock'
LIMIT=256*1024*1024
def request(cmd,fd=None):
    if (fd is None and cmd not in (b'V',b'P')) or (fd is not None and cmd!=b'F'):
        raise ValueError('Wrong request')
    try:
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as conn:
            conn.settimeout(105 if fd is not None else 5)
            conn.connect(SOCKET)
            if fd is None:conn.sendall(cmd)
            else:socket.send_fds(conn,[cmd],[fd])
            data=b''
            while not data.endswith(b'\n'):
                block=conn.recv(256)
                if not block or len(data)>256:return 'UNAVAILABLE'
                data+=block
            text=data.decode('ascii').strip()
            if re.fullmatch(r'PONG|OK|INCOMPLETE|UNAVAILABLE|REJECTED|VERSION [0-9.]+ [0-9]+|FOUND [A-Za-z0-9_.+:-]{1,140}',text):
                return text
    except (OSError,ValueError):pass
    return 'UNAVAILABLE'
def system(*args):
    try:
        r=subprocess.run(['/usr/bin/systemctl',*args],capture_output=True,timeout=4,stdin=subprocess.DEVNULL,text=True,errors='replace')
        return r.stdout.strip() if r.returncode==0 else ''
    except (OSError,subprocess.SubprocessError):return ''
def record(path):
    try:
        if path.is_file() and not path.is_symlink() and path.stat().st_size<2048:
            value=json.loads(path.read_text())
            if type(value) is dict:return value
    except (OSError,ValueError):pass
    return {}
def stamp():
    newest=published=0
    for ext in ('cld','cvd'):
        path=DB/('daily.'+ext)
        try:
            if not path.is_file() or path.is_symlink():continue
            with path.open('rb') as f:header=f.read(512).decode('ascii').strip().split(':')
            if len(header)<9 or header[0]!='ClamAV-VDB':continue
            version,utc=int(header[2]),int(header[8])
            if version>newest and 0<utc<4102444800:newest,published=version,utc
        except (OSError,ValueError):pass
    return newest,published
def fresh(rec,now,window):
    return rec.get('ok') is True and type(rec.get('time')) is int and -300<=now-rec['time']<=window
def when(stamp):
    if type(stamp) is not int or not 0<stamp<4102444800:return 'Not confirmed'
    return dt.datetime.fromtimestamp(stamp,dt.timezone.utc).strftime('%d %b %Y %H:%M UTC')
def check():
    now=int(time.time())
    reply=request(b'V')
    found=re.fullmatch(r'VERSION ([0-9.]+) ([0-9]+)',reply)
    actual=found[1] if found else ''
    ver=int(found[2]) if found else 0
    target=(ENGINE/'current').resolve().name
    daily,published=stamp()
    sig=record(Path('/var/lib/nu-signature-state/last.json'))
    engine=record(ENGINE/'check.json')
    running=bool(found and actual==target and system('is-active','nu-scanner.service')=='active')
    watcher=system('show','--property=MainPID','--value','nu-watch.service')
    watching=False
    if watcher.isdigit() and int(watcher)>1:
        try:watching=Path('/proc',watcher,'comm').read_text().strip()=='clamonacc'
        except OSError:pass
    automatic=all(system('is-active',unit)=='active' and system('is-enabled',unit)=='enabled'
                  for unit in ['nu-signatures.timer','nu-engine.timer'])
    current=bool(daily and ver==daily and -300<=now-published<=72*3600 and fresh(sig,now,24*3600))
    renewal=now>=1804949514-30*86400
    confirmed=bool(not renewal and engine.get('version')==actual and fresh(engine,now,48*3600) and not sig.get('warning'))
    flags=dict(running=running,watching=watching,automatic=automatic,current=current,engine=confirmed)
    message=recipes.run('Antivirus',mode='status',**{k:int(v) for k,v in flags.items()})[0]
    if renewal and all([running,watching,automatic,current]):message='Renew the Guard signing key with an authenticated OS update. Key expiry is 13 March 2027.'
    history={k:when(v//1_000_000_000) if v else '' for k,v in alerts.events().items()}
    return dict(last_detection=history['finding'],last_limit=history['incomplete'],
                last_unclassified=history['detected'],**flags,ok=all(flags.values()),info=message,installed=target,loaded=actual,daily=daily,
                active_database=ver,published=when(published),last_signatures=when(sig.get('time')) if sig.get('ok') else 'Not confirmed',
                last_engine=when(engine.get('time')) if engine.get('ok') else 'Not confirmed')
def scan(path):
    try:
        before=path.lstat()
        if not stat.S_ISREG(before.st_mode):return 'SKIP non-regular file'
        if not before.st_size:return 'SKIP empty'
        if before.st_size>LIMIT:return 'LIMIT file exceeds 256 MiB'
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK|os.O_NOCTTY)
        try:
            first=os.fstat(fd)
            if not stat.S_ISREG(first.st_mode) or not os.path.samestat(first,before):return 'CHANGED before scan'
            result=request(b'F',fd)
            last=os.fstat(fd)
            if first.st_size!=last.st_size or first.st_mtime_ns!=last.st_mtime_ns or not os.path.samestat(last,path.lstat()):
                return 'CHANGED during scan'
            return result
        finally:os.close(fd)
    except PermissionError:return 'DENIED blocked or insufficient permission'
    except OSError:return 'INCOMPLETE unavailable'
def entries(path):
    if path.is_symlink() or not path.is_dir():
        yield path;return
    errors=[]
    for base,dirs,files in os.walk(path,followlinks=False,onerror=errors.append):
        for leaf in sorted(files):
            yield Path(base)/leaf
        # Directory links, special files and mount boundaries are outside recursive coverage.
        dirs[:]=sorted([d for d in dirs if not (Path(base)/d).is_symlink() and not os.path.ismount(Path(base)/d)])
    for error in errors:yield Path(error.filename)
def inspect(paths):
    counts={'scanned':0,'flagged':0,'incomplete':0,'skipped':0}
    for path in paths:
        for entry in entries(path):
            result=scan(entry)
            if result=='OK':k='scanned'
            elif result.startswith('FOUND '):k='flagged'
            elif result.startswith('SKIP '):k='skipped'
            else:k='incomplete'
            counts[k]+=1
            if k!='scanned':print(result,ascii(os.fspath(entry)),flush=True)
            if result=='UNAVAILABLE':
                print('Engine not ready. Retry later.',flush=True)
                return 2
    print('  ·  '.join(f'{v} {k}' for k,v in counts.items()))
    if counts['flagged']:return 1
    if counts['incomplete'] or not counts['scanned']:return 2
    return 0
def main():
    parser=argparse.ArgumentParser(description='nu_ Guard local file scanner')
    action=parser.add_mutually_exclusive_group()
    action.add_argument('--json',action='store_true')
    action.add_argument('--status',action='store_true')
    action.add_argument('--strict',action='store_true')
    action.add_argument('--update',action='store_true')
    parser.add_argument('paths',nargs='*',type=Path)
    opt=parser.parse_args()
    if opt.paths and any((opt.update,opt.status,opt.strict,opt.json)):parser.error('Use either a status option or scan paths')
    if opt.update:
        if os.getuid()!=0:parser.error('Use sudo nu-guard --update')
        if subprocess.run(['/usr/bin/python3','-I',HERE/'online.py']).returncode:
            print('Offline. Connect to a trusted network first.');return 2
        # Check both channels even if one of them is temporarily unavailable.
        for service in ('nu-engine.service','nu-signatures.service'):
            if subprocess.run(['/usr/bin/systemctl','start',service]).returncode:
                print(service,'could not complete. Check the journal.')
        state=check()
        if state['daily'] and state['daily']!=state['active_database']:
            subprocess.run(['/usr/bin/systemctl','kill','--kill-whom=main','--signal=USR2','nu-scanner.service'])
        for _ in range(60):
            data=check()
            if data['daily'] and data['daily']==data['active_database'] and data['watching']:break
            time.sleep(2)
    if opt.paths:return inspect(opt.paths)
    data=check()
    if opt.json:print(json.dumps(data))
    else:
        print(data['info'])
        if data['last_detection']:print('Last possible threat',data['last_detection'])
        if data['last_limit']:print('Last incomplete scan event',data['last_limit'])
        if data['last_unclassified']:print('Last unclassified alert',data['last_unclassified'])
        for key in ('installed','loaded','daily','active_database','published','last_signatures','last_engine','running','watching','automatic'):
            print(f"{key.replace('_',' ').title():22} {data[key]}")
        print('On access covers /home and /media up to 100 MiB per file.')
        print('Pass a file or folder to nu-guard for a local scan up to 256 MiB per file.')
    return 0 if (not opt.strict and not opt.update) or data['ok'] else 2
if __name__=='__main__':raise SystemExit(main())
