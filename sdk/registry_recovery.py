"""Two-phase snapshot staging. External pin must be durably updated by caller."""
import os, re
from pathlib import Path
from credential_guard import locked, checked, digest
from credential_store import save

def syncdir(p):
    fd=os.open(Path(p).parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

def pending(p): return Path(str(p)+'.pending')

def prepare(path,secret,key,expected,mutate):
    with locked(path):
        q=pending(path)
        if os.path.lexists(q): raise ValueError('pending update exists')
        r=checked(path,secret,key,expected); before=dict(r.entries)
        mutate(r)
        if any(r.entries.get(k) not in ('active','revoked') or (v=='revoked' and r.entries[k]!='revoked') for k,v in before.items()): raise ValueError('invalid transition')
        if 'active' not in r.entries.values() or any(not re.fullmatch('[0-9a-f]{64}',k) or v not in ('active','revoked') for k,v in r.entries.items()): raise ValueError('invalid entries')
        save(r,q,secret); syncdir(q)
        return digest(q)

def recover(path,secret,key,trusted_pin):
    """Only publish a snapshot matching the independently committed pin."""
    with locked(path):
        q=pending(path)
        if digest(path)==trusted_pin:
            r=checked(path,secret,key,trusted_pin)
            if os.path.lexists(q): q.unlink(); syncdir(path)
            return r
        r=checked(q,secret,key,trusted_pin)
        os.replace(q,path); syncdir(path)
        return r
