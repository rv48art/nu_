"""NP1 executable transport: zero-default operand stream, decoded before VM dispatch."""
import constants, language5, parameter_codec
from compact import varint, readvar
MAX=1048576

def split(raw):
    if not raw.startswith(b'VM5') or len(raw)>MAX: raise ValueError('header')
    n,p=readvar(raw,3)
    if n>4096: raise ValueError('pool')
    for _ in range(n):
        if p>=len(raw): raise ValueError('pool')
        t=raw[p]; p+=1
        if t==1:
            k,p=readvar(raw,p)
            if k>4096: raise ValueError('string')
            p+=k
        elif t in (0,2): p+=8
        else: raise ValueError('type')
        if p>len(raw): raise ValueError('pool')
    prefix=raw[:p]; ops=bytearray(); args=[]
    while p<len(raw):
        o=raw[p]; p+=1
        if o>=len(language5.OPS) and not 128<=o<=157: raise ValueError('opcode')
        ops.append(o)
        if o in language5.ARG:
            a,p=readvar(raw,p); args.append(a)
        if len(ops)>65536: raise ValueError('instruction limit')
    return prefix,bytes(ops),args

def encode(program):
    raw=constants.unpack(program); prefix,ops,args=split(raw)
    base=constants.pack(raw)
    if any(a>=2**31 for a in args): return base
    candidate=b'NP1'+varint(len(prefix))+prefix+varint(len(ops))+ops+parameter_codec.encode(args,[0]*len(args))
    return candidate if len(candidate)<len(base) else base

def decode(program):
    if not isinstance(program,bytes) or len(program)>MAX: raise ValueError('program')
    if not program.startswith(b'NP1'): return constants.unpack(program)
    n,p=readvar(program,3)
    if p+n>len(program): raise ValueError('prefix')
    prefix=program[p:p+n]; p+=n
    if split(prefix)!=(prefix,b'',[]): raise ValueError('prefix')
    n,p=readvar(program,p)
    if n>65536 or p+n>=len(program): raise ValueError('instructions')
    ops=program[p:p+n]; p+=n
    args=iter(parameter_codec.decode(program[p:],[0]*sum(o in language5.ARG for o in ops)))
    raw=bytearray(prefix)
    for o in ops:
        raw.append(o)
        if o in language5.ARG: raw.extend(varint(next(args)))
    raw=bytes(raw)
    if encode(raw)!=program: raise ValueError('noncanonical program')
    return raw

def run(program,limit=100000):
    return language5.run(decode(program),limit=limit)
