"""NP2: shared schema for a complete executable operand vector (Python adapter)."""
import executable_parameters as ep
import parameter_codec as codec
from compact import varint, readvar
import language5


def encode(program, registry, identities=()):
    raw=ep.decode(program)
    prefix,ops,args=ep.split(raw)
    best=ep.encode(raw)
    if any(a>=2**31 for a in args): return best
    for sid,version in sorted(set(identities)):
        defaults=registry._resolve(sid,version)
        if len(defaults)!=len(args): continue
        candidate=(b'NP2'+varint(sid)+varint(version)+registry.fingerprint(sid,version)
                   +varint(len(prefix))+prefix+varint(len(ops))+ops+codec.encode(args,defaults))
        if len(candidate)<len(best): best=candidate
    return best


def decode(program, registry):
    if not isinstance(program,bytes) or len(program)>ep.MAX: raise ValueError('program')
    if not program.startswith(b'NP2'): return ep.decode(program)
    sid,p=readvar(program,3); version,p=readvar(program,p)
    defaults=registry._resolve(sid,version)
    if program[p:p+32]!=registry.fingerprint(sid,version): raise ValueError('schema mismatch')
    p+=32
    n,p=readvar(program,p); prefix=program[p:p+n]; p+=n
    if ep.split(prefix)!=(prefix,b'',[]): raise ValueError('prefix')
    n,p=readvar(program,p)
    if n>65536 or p+n>=len(program): raise ValueError('instructions')
    ops=program[p:p+n]; p+=n
    if sum(o in language5.ARG for o in ops)!=len(defaults): raise ValueError('arity')
    args=iter(codec.decode(program[p:],defaults)); raw=bytearray(prefix)
    for o in ops:
        raw.append(o)
        if o in language5.ARG: raw.extend(varint(next(args)))
    raw=bytes(raw)
    if encode(raw,registry,[(sid,version)])!=program: raise ValueError('noncanonical executable')
    return raw


def run(program,registry,limit=100000):
    return language5.run(decode(program,registry),limit=limit)
