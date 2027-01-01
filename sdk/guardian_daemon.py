"""Foreground Guardian lifecycle runner; no remote API or privileged actions."""
import argparse, json, os, re, signal, stat, threading
from pathlib import Path
from guardian_service import guardian
from security_config import SecurityConfig
from session_guard import SessionGate, SessionLocked
from recovery_tpm_store import StoredTPMProvider
from storage_identity import canonical

def read_private(path, limit):
    with os.fdopen(os.open(path, os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
        s=os.fstat(f.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077: raise PermissionError('unsafe input')
        data=f.read(limit+1)
    if not data or len(data)>limit: raise ValueError('invalid input size')
    return data

def run(config, credentials, stop):
    required={'mount','registry','digest','uuid','recovery_state','recovery_parent'}
    if type(config) is not dict or not required<=config.keys() or config.keys()-required-{'security'}: raise ValueError('invalid configuration')
    for k in required-{'digest','uuid'}:
        if not isinstance(config[k],str) or not os.path.isabs(config[k]): raise ValueError('absolute path required')
    if not re.fullmatch('[0-9a-f]{64}',config['digest']): raise ValueError('invalid digest')
    uid=canonical(config['uuid'])
    policy=SecurityConfig.parse(json.dumps(config.get('security',{})))
    if os.path.samefile(config['recovery_state'],config['recovery_parent']): raise ValueError('separate recovery directories required')
    password=read_private(Path(credentials)/'vault-password',4096).decode('utf-8')
    admin=read_private(Path(credentials)/'administrator-secret',32)
    if len(admin)!=32: raise ValueError('invalid administrator secret')
    previous=SessionGate(lambda:None); previous.lock()
    if stop.is_set(): return
    with guardian(previous,config['mount'],password,config['registry'],admin,config['digest'],expected_uuid=uid,recovery_provider=StoredTPMProvider(config['recovery_state']),recovery_parent=config['recovery_parent'],config=policy) as (gate,_):
        while not stop.is_set():
            try: gate.check()
            except SessionLocked: break
            stop.wait(policy.interval)

def main():
    p=argparse.ArgumentParser(); p.add_argument('config'); args=p.parse_args()
    stop=threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT): signal.signal(sig,lambda *_:stop.set())
    try:
        run(json.loads(read_private(args.config,8192)),os.environ['CREDENTIALS_DIRECTORY'],stop)
    except Exception:
        print('Guardian startup or monitoring failed',file=__import__('sys').stderr); return 1
    return 0
if __name__=='__main__': raise SystemExit(main())
