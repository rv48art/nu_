# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the original handset programs with a desktop clock and local saves."""
from pathlib import Path
import hashlib, json, math, os, struct, subprocess, sys, tempfile, time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'sdk'))
import nu_language as nu

HERE=Path(__file__).resolve().parent
GAMES=HERE/'Games'
HASHES={'yolk':'fe015b61818a7696fa84cc45f8277ce6db11abe3a792ad3ea9ffd7d9a3d9e6e3',
        'globe':'8a41f7c72eee3d4adc388039c25262510b30f655cd6d0c76723d639eb673f293'}
NAMES={'yolk':'Yolk Volt', 'globe':'Paradise Globe', 'one':'One Man’s Adventure',
       'courier':'The Moonlight Courier','steward':'Paradise Globe · Steward','five':'Five Counts Brawl'}


def save_bytes(numbers):
    if not 0<=len(numbers)<=500:raise ValueError('Invalid record size')
    b=bytearray(struct.pack('>4sI',b'NUS1',len(numbers)))
    for v in numbers:
        if type(v) is int and abs(v)<=2**63-1:b.extend(struct.pack('>Bq',0,v))
        elif type(v) is float and math.isfinite(v):b.extend(struct.pack('>Bd',1,v))
        else:raise ValueError('Saves store finite numbers only')
    return bytes(b)


def decode(b):
    if not 8<=len(b)<=4508 or b[:4]!=b'NUS1':raise ValueError('Save header')
    count,=struct.unpack_from('>I',b,4)
    if len(b)!=8+9*count:raise ValueError('Save size')
    values=[]
    for i in range(8,len(b),9):
        if b[i] not in (0,1):raise ValueError('Save type')
        v=struct.unpack_from('>q' if b[i]==0 else '>d',b,i+1)[0]
        if v==-2**63 or not math.isfinite(v):raise ValueError('Save value')
        values.append(v)
    return values


def persist(path,values):
    b=save_bytes(values)
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.resolve()!=path:raise OSError('Choose a local save folder')
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(b)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)


class Scene:
    def __init__(self,key,folder=None,signal=None,day=None):
        if key not in HASHES:raise ValueError('Unknown program')
        self.key=key
        self.root=GAMES/key
        program=(self.root/'program.nub').read_bytes()
        if hashlib.sha256(program).hexdigest()!=HASHES[key]:
            raise ValueError('Unexpected game program')
        self.machine=nu.Session(program)
        self.signal=signal or (lambda *a:None)
        self.closed=False
        self.day=int(time.time()//86400) if day is None else day
        self.clock=0
        self.file=None if folder is None else Path(folder).absolute()/(key+'.nus')
        saved=[]
        if self.file and self.file.exists():
            if self.file.resolve()!=self.file or not self.file.is_file():raise OSError('Invalid save path')
            with self.file.open('rb') as f:saved=decode(f.read(4509))
        fields=[0]*510
        fields[7]=self.day
        fields[9]=len(saved)
        fields[10:10+len(saved)]=saved
        self.consume(self.machine.event(*fields))

    def event(self,kind,action=0,x=0,y=0,dt=0,detail=0,force=75):
        if self.closed:return
        dt=max(0,min(64,int(dt)))
        self.clock+=dt
        self.consume(self.machine.event(kind,action,int(x),int(y),0,dt,force,self.day,self.clock,detail))

    def tap(self,action):
        self.event(5,action)

    def consume(self,data):
        i=0
        while i<len(data):
            tag=data[i]
            i+=1
            if tag=='view':
                self.view=data[i:]
                if len(self.view)<(45 if self.key=='yolk' else 473):raise ValueError('Incomplete view')
                return
            if tag=='save':
                n=data[i]
                i+=1
                if type(n) is not int or not 0<=n<=500 or i+n>len(data):raise ValueError('Bad save request')
                if self.file:persist(self.file,data[i:i+n])
                i+=n
            elif tag in ('music','awake','note'):
                self.signal(tag,data[i])
                i+=1
            elif tag=='cue':
                self.signal(tag,data[i],data[i+1])
                i+=2
            elif tag=='exit':self.closed=True
            else:raise ValueError('Invalid output action')
        if not self.closed:raise ValueError('Missing game view')


def full_games():
    root=HERE.parent/'games-full' if sys.platform=='win32' else HERE.parent/'games'
    inventory=root/'inventory.json'
    if not inventory.is_file():return {}
    items=json.loads(inventory.read_text('utf8'))
    allowed={'win32':{'one':'One Mans Adventure.exe','courier':'The Moonlight Courier.exe','five':'Five-Counts-Brawl.exe','steward':'Paradise-Globe-Steward.exe'},
             'linux':{'one':'OneMansAdventure.x86_64','courier':'The Moonlight Courier.x86_64','steward':'paradise-globe-steward.x86_64'}}.get(sys.platform,{})
    result={}
    for item in items:
        key=item['id']
        if key not in allowed or item['entry']!=key+'/'+allowed[key] or key in result:raise ValueError('Unknown game build')
        path=root/key/allowed[key]
        if path.resolve()!=path or not path.is_file():raise OSError('Game files missing')
        result[key]=(path,item['sha256'])
    return result


def launch_game(key):
    path,wanted=full_games()[key]
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=wanted:raise OSError('Game file changed')
    return subprocess.Popen([path],cwd=path.parent,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
