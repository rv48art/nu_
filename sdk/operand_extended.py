"""Versioned experimental operand blocks; independent of VM bytecode."""
from compact import varint, readvar
from polymorph import encode_uints, decode_uints

def encode(values):
    if not isinstance(values,(list,tuple)) or len(values)>65536: raise ValueError('count')
    if any(type(v) is not int or not -(2**31)<=v<2**31 for v in values): raise ValueError('signed range')
    z=[(v<<1)^(v>>31) for v in values]
    candidates=[b'\x00'+encode_uints(z)]
    if z and all(v==z[0] for v in z): candidates.append(b'\x01'+varint(len(z))+varint(z[0]))
    if z:
        d=sorted(set(z)); index={v:i for i,v in enumerate(d)}
        table=encode_uints(d)
        candidates.append(b'\x02'+varint(len(table))+table+encode_uints([index[v] for v in z]))
    return bytes(min(candidates,key=len))

def decode(data):
    if not isinstance(data,bytes) or not data or len(data)>1000000: raise ValueError('block')
    mode=data[0]
    if mode==0: z=decode_uints(data[1:])
    elif mode==1:
        n,p=readvar(data,1); v,p=readvar(data,p)
        if not 1<=n<=65536 or p!=len(data): raise ValueError('repeat')
        z=[v]*n
    elif mode==2:
        n,p=readvar(data,1)
        if not n or p+n>=len(data): raise ValueError('dictionary length')
        d=decode_uints(data[p:p+n]); ids=decode_uints(data[p+n:])
        if not d or any(i>=len(d) for i in ids): raise ValueError('dictionary index')
        z=[d[i] for i in ids]
    else: raise ValueError('mode')
    out=[(v>>1)^-(v&1) for v in z]
    if encode(out)!=data: raise ValueError('noncanonical block')
    return out
