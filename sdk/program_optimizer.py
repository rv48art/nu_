"""Conservative pair fusion and shortest complete transport selection."""
import executable_parameters as ep
import schema_executable as se
from compact import varint
from language5 import ARG
PAIRS={(146,128):153,(128,25):154,(130,146):155,(145,146):156,(141,146):157}
BRANCH={12,13,14}

def fuse(raw):
    prefix,ops,args=ep.split(raw)
    it=iter(args); rows=[(o,next(it) if o in ARG else None) for o in ops]
    targets={a for o,a in rows if o in BRANCH}
    if any(a>=len(rows) for a in targets): raise ValueError('branch target')
    mapping={}; result=[]; i=0
    while i<len(rows):
        mapping[i]=len(result)
        pair=tuple(ops[i:i+2])
        if pair in PAIRS and i+1 not in targets:
            result.append((PAIRS[pair],None)); i+=2
        else:
            result.append(rows[i]); i+=1
    return prefix+b''.join(bytes([o])+(varint(mapping[a] if o in BRANCH else a) if o in ARG else b'') for o,a in result)

def optimize(program,registry,identities=()):
    identities=tuple(identities)
    raw=se.decode(program,registry)
    candidates=[program,se.encode(raw,registry,identities),se.encode(fuse(raw),registry,identities)]
    return min(candidates,key=lambda b:(len(b),b))
