"""Independent post-install review of the unchanged Pi image under read-only QEMU.
The initial REVIEW is always retained. A fresh run must repeat every remaining
check and both installed verifiers, as well as read the two models by SHA-256.
"""
import json,os,hashlib,re,sys,tarfile
from machine import check,w,src
import lts_source_card as card, lts_outputs as out
def ordered(s,values):
    after=0
    for v in values:
        pos=s.find(v,after)
        check(pos>=after,'Missing or out-of-order evidence '+v)
        after=pos+len(v)
def digest(f):
    check(f.resolve()==f and f.is_file(),'Evidence location')
    with f.open('rb') as r:return hashlib.file_digest(r,'sha256').hexdigest()
def log(label):
    f=w/'logs'/(label+'-console.txt')
    check(f.resolve()==f and f.is_file() and f.stat().st_size<13000000,'Guest log')
    return f.read_text('utf8',errors='replace').replace('\r\n','\n')
def original(s):
    ordered(s,['NU-PI-SIGNED-DAILY 28224','OK   nu-os-desktop','REVIEW   nu-auku-data','OK   Installed SHA-256 files',
               'NU-PI-ERROR at 57 result 1','NU-PI-PROFILE-RESULT 1','Pass 5: Checking group summary information','NU-END fail'])
    check(s.count('REVIEW   ')==1 and s.count('NU-PI-ERROR at')==1 and 'UNEXPECTED INCONSISTENCY' not in s,'Unexpected upgrade outcome')
def result(s,fs):
    ordered(s,['NU-PI-ROOT-READONLY','NU-PI-REAL-SANDBOX-PASS','assistant/Qwen3-0.6B-Q8_0.gguf: OK','assistant/ggml-tiny.bin: OK',
               'NU-PI-AUKU-SHA256-PASS ','NU-PI-AUKU-DPKG-PASS ','NU-PI-DESKTOP-DPKG-PASS ','OK   nu-os-desktop',
               'OK   nu-auku-data','OK   Installed SHA-256 files','NU-PI-ALL-VERIFIED','NU-SIGNAL-REFERENCE-PASS',
               'NU-PI-AFTER-READBACK','NU-PI-VIEWS-GUARD-PASS','NU-PI-TEST-RESULT 0',
               'NU-END pass'])
    ordered(fs,['Pass 1: Checking inodes','Pass 5: Checking group summary information','NU-CARD-FS-OK','NU-END pass'])
    check('UNEXPECTED INCONSISTENCY' not in fs and 'NU-END fail' not in fs,'Disk check')
    check('NU-PI-VERIFICATION-ERROR' not in s and 'REVIEW   ' not in s and
          'UNEXPECTED INCONSISTENCY' not in s and 'NU-END fail' not in s,'Post-install review failed')
    times={'auku_sha256':'AUKU-SHA256-PASS','auku_dpkg':'AUKU-DPKG-PASS','desktop_dpkg':'DESKTOP-DPKG-PASS','installed':'ALL-VERIFIED'}
    return {k:int(re.search('NU-PI-'+label+' ([0-9]+)',s)[1]) for k,label in times.items()}
def before(label):
    check(label=='pi-guard3','Recheck the single reviewed installation')
    original(log(label))
    disk=card.image(label)
    card.valid(disk)
    return list(out.regular(disk))
def proof(label,trial):
    check(re.fullmatch('pi-guard3-test[1-9][0-9]?',trial),'Read-only run')
    stamp=before(label)
    start=json.loads((w/'out'/(trial+'-start.json')).read_bytes())
    check(start['stamp']==stamp and start['tag']==trial,'Unchanged test media')
    script=src/'volt/pi_test.sh'
    with tarfile.open(w/'inputs'/(trial+'.tar'),'r:') as tar:
        member=tar.getmember('pi_test.sh')
        check(member.isfile() and member.size<20000 and tar.extractfile(member).read()==script.read_bytes(),'Control program')
    elapsed=result(log(trial),log(trial+'-fs'))
    data=json.loads((w/'out'/(label+'-desktop-check.json')).read_bytes())
    check(data['stamp']==stamp and data['files']==793 and data['package']=='4f34b5806b51f6a154a4e1f7fa13cfb06d263f57c67946fbd5d270a904904b8c','Independent installed SHA-256 review')
    data.pop('stamp')
    attempts=[]
    for number in range(1,int(trial.split('-test')[-1])):
        key=label+'-test'+str(number)
        old=log(key)
        check('NU-PI-TEST-RESULT 0' not in old and 'NU-END pass' not in old,'Preserve successful review')
        outcomes=[row for row in old.splitlines() if row.startswith(('OK   nu-', 'REVIEW   nu-', 'NU-PI-VERIFICATION-ERROR','NU-PI-TEST-RESULT'))]
        attempts.append(dict(label=key,outcomes=outcomes,console_sha256=digest(w/'logs'/(key+'-console.txt'))))
    return dict(image=label,read_only=True,comparison=data,earlier_checks=attempts,attempt=trial,initial='REVIEW   nu-auku-data',
        first_log=digest(w/'logs'/(label+'-console.txt')),readback_log=digest(w/'logs'/(trial+'-console.txt')),
        filesystem_log=digest(w/'logs'/(trial+'-fs-console.txt')),native_sandbox=True,
        checks=digest(script),profile=digest(w/'out'/(label+'.json')),seconds=elapsed,stamp=stamp,
        installed_verifier='OK',independent_models=2)
def witness(d,tag,phase):
    f=w/'out'/(tag+'-'+phase+'.json')
    check(f.resolve()==f and re.fullmatch('pi-guard3-test[1-9][0-9]?',tag),'New receipt')
    with f.open('xb') as h:
        h.write(out.jsonfile(d));h.flush();os.fsync(h.fileno())
def certify(label,trial=None):
    if label!='pi-guard3':
        check(label=='pi-guard4','Only known card revisions')
        s=log(label)
        ordered(s,['NU-PI-SIGNED-DAILY 28224','ConditionFileIsExecutable=/usr/bin/python3',
            'NU-PI-NEW-SERVICE-VERIFIED','NU-SIGNAL-REFERENCE-PASS','NU-PI-GUARD-UPGRADE-PASS',
            'NU-PI-PROFILE-RESULT 0','Pass 5: Checking group summary information','NU-END pass'])
        check(not any(b in s for b in ('NU-PI-ERROR at','REVIEW   ','UNEXPECTED INCONSISTENCY',
            'NU-END fail','Unknown key')),'Upgrade log')
        if trial:
            check(re.fullmatch('pi-guard4-test[1-9][0-9]?',trial),'New revision test')
            return result(log(trial),log(trial+'-fs'))
        return
    receipt=w/'out'/(label+'-postcheck.json')
    check(receipt.resolve()==receipt and receipt.is_file(),'Read-only post-install review required')
    d=json.loads(receipt.read_bytes())
    check((not trial or d['attempt']==trial) and proof(label,d['attempt'])==d,'All post-install evidence')
def service_record(label,trial):
    """Match the installed bytes, independent model check, VM and released ARM package."""
    import guard_service as patch,card_models as models
    check(label=='pi-guard4','Current revision')
    elapsed=certify(label,trial)
    check(elapsed and len(elapsed)==4,'Four readback tests')
    def data(suffix):
        f=w/'out'/(suffix+'.json')
        check(f.resolve()==f and f.is_file() and f.stat().st_nlink==1 and f.stat().st_size<2**20,'Private receipt')
        return json.loads(f.read_bytes())
    stamp=list(out.regular(card.image(label)))
    descriptor=digest(w/'out'/(label+'.json'))
    check(data(label+'-installed')==dict(stamp=stamp,profile=descriptor,arm64=patch.ed) and
        data(trial+'-start')==dict(stamp=stamp,tag=trial),'All tests used the installed disk')
    desk=data(label+'-desktop-check')
    model=data(label+'-models')
    check(desk.pop('stamp')==model['stamp']==stamp and desk['files']==793 and desk['package']==patch.pinned['arm64'] and
        model['image']==label and {k:v['sha256'] for k,v in model['contents'].items()}==models.files and
        sorted(v['bytes'] for v in model['contents'].values())==[77691713,639446688],'Desktop and both model reads')
    script=(src/'volt/pi_test.sh').read_bytes().replace(patch.old.encode(),patch.ed.encode())
    check(script.count(patch.ed.encode())>0 and b'nu_ verify' in script,'Reviewed test program')
    with tarfile.open(w/'inputs'/(trial+'.tar'),'r:') as tar:
        f=tar.getmember('pi_test.sh')
        check(f.isfile() and f.size==len(script) and tar.extractfile(f).read()==script,'Script executed')
    return dict(image=label,read_only=True,comparison=desk,attempt=trial,models=model['contents'],service=patch.pinned['unit'],
        first_log=digest(w/'logs'/(label+'-console.txt')),readback_log=digest(w/'logs'/(trial+'-console.txt')),
        filesystem_log=digest(w/'logs'/(trial+'-fs-console.txt')),native_sandbox=True,checks=out.h(script),
        profile=descriptor,seconds=elapsed,stamp=stamp,installed_verifier='OK',independent_models=2)
def verify(label,test):
    import volt_card
    check(re.fullmatch('test[1-9][0-9]?',test),'Check tag')
    tag=label+'-'+test
    entry=before(label)
    witness(dict(stamp=entry,tag=tag),tag,'start')
    volt_card.verify(label,test)
    r=proof(label,tag)
    f=w/'out'/(label+'-postcheck.json')
    check(f.resolve()==f and not f.exists(),'Retain the first successful post-install review')
    with f.open('xb') as s:s.write(out.jsonfile(r))
    certify(label,tag)
    print('Independent review of both models and installed verification passed',r['seconds'],flush=True)
if __name__=='__main__':
    check(__debug__ and sys.argv[1:2]==['verify'] and len(sys.argv)==4,'Choose verify, image and test')
    verify(*sys.argv[2:])
