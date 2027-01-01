"""Experimental visual aliases and canonical compact command references.
Not a VM instruction stream. Existing opcode assignments are unchanged.
"""
from compact import varint, readvar
import lexicon, directlex

FAMILIES=('binary','linear','radial','matrix','connected','geometric','nested','spatial','hybrid')

def encode_id(n):
    if type(n) is not int or not 0<=n<=0xffffffff: raise ValueError('command ID')
    return varint(n)

def decode_id(data):
    n,p=readvar(data,0)
    if p!=len(data): raise ValueError('trailing bytes')
    return n

def catalog():
    rows=[dict(id=r['id'],name=r['name'],family='binary',pattern=format(r['id'],'08b')) for r in lexicon.registry()['commands']]
    for r in directlex.registry(6)['commands']:
        n=r['id']; family=FAMILIES[1+(n-256)%8]
        rows.append(dict(id=n,name=r['name'],family=family,pattern=f'{family}:{n}'))
    return rows

def resolve(pattern):
    for row in catalog():
        if row['pattern']==pattern: return encode_id(row['id'])
    raise ValueError('unknown pattern')

def encode_uints(values):
    """Choose smaller of canonical varints and fixed-width bit packing.
    Count and mode overhead included. Unsigned 32-bit operands only.
    """
    if not isinstance(values,(list,tuple)) or len(values)>65536: raise ValueError('operand count')
    raw=b''.join(encode_id(v) for v in values)
    w=max((v.bit_length() for v in values),default=0)
    acc=0; bits=0; packed=bytearray()
    for v in values:
        acc|=v<<bits; bits+=w
        while bits>=8:
            packed.append(acc&255); acc>>=8; bits-=8
    if bits: packed.append(acc)
    prefix=varint(len(values))
    a=prefix+b'\x00'+raw; b=prefix+bytes([w+1])+packed
    return b if len(b)<len(a) else a

def decode_uints(data):
    n,p=readvar(data,0)
    if n>65536 or p>=len(data): raise ValueError('operand header')
    mode=data[p]; p+=1; out=[]
    if mode==0:
        for _ in range(n):
            v,p=readvar(data,p); out.append(v)
        if p!=len(data): raise ValueError('trailing bytes')
    elif mode<=33:
        w=mode-1
        if len(data)-p!=(n*w+7)//8: raise ValueError('packed length')
        acc=bits=0
        for _ in range(n):
            while bits<w:
                acc|=data[p]<<bits; p+=1; bits+=8
            out.append(acc&((1<<w)-1)); acc>>=w; bits-=w
        if acc: raise ValueError('padding')
    else: raise ValueError('mode')
    if encode_uints(out)!=data: raise ValueError('noncanonical operands')
    return out
