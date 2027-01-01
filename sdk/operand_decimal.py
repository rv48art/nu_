"""Exact finite decimal tuples, bounded to signed 32-bit coefficients and exponents."""
from decimal import Decimal
from compact import varint, readvar
from operand_extended import encode as ints, decode as unints

def encode(values):
    if not isinstance(values,(list,tuple)) or len(values)>65536: raise ValueError('count')
    signs=[]; coeff=[]; exps=[]
    for v in values:
        if not isinstance(v,Decimal) or not v.is_finite(): raise ValueError('finite Decimal required')
        s,d,e=v.as_tuple()
        if len(d)>10 or not -1000000<=e<=1000000: raise ValueError('decimal range')
        c=int(''.join(map(str,d)))
        if c>=2**31: raise ValueError('coefficient range')
        signs.append(s); coeff.append(c); exps.append(e)
    blocks=[ints(x) for x in (signs,coeff,exps)]
    return b''.join(varint(len(b))+b for b in blocks)

def decode(data):
    if not isinstance(data,bytes) or len(data)>3000000: raise ValueError('block')
    p=0; blocks=[]
    for _ in range(3):
        n,p=readvar(data,p)
        if n<1 or p+n>len(data): raise ValueError('length')
        blocks.append(unints(data[p:p+n])); p+=n
    s,c,e=blocks
    if p!=len(data) or not len(s)==len(c)==len(e) or any(x not in (0,1) for x in s) or any(x<0 for x in c): raise ValueError('decimal tuple')
    out=[Decimal((a,tuple(map(int,str(b))),d)) for a,b,d in zip(s,c,e)]
    if encode(out)!=data: raise ValueError('noncanonical block')
    return out
