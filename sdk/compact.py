"""HDD3 compact bytecode: low nibble opcode, high nibble inline operand.
Operands 0..14 inline; 15 escape followed by canonical unsigned LEB128.
Signed constants use zigzag. Branches address instruction indices.
"""
import struct
from legacy import compile_source

def varint(n):
    if not 0<=n<=0xffffffff: raise ValueError('operand range')
    b=bytearray()
    while n>=128: b.append((n&127)|128); n>>=7
    b.append(n); return b

def readvar(data,p):
    start=p; n=0
    for i in range(5):
        if p>=len(data): raise ValueError('truncated operand')
        x=data[p]; p+=1; n|=(x&127)<<(7*i)
        if x<128:
            if data[start:p]!=varint(n): raise ValueError('noncanonical operand')
            return n,p
    raise ValueError('operand overflow')

def encode(code):
    import haru
    rows=[]; p=0
    while p<len(code):
        start=p; op=code[p]; p+=1; a=None
        if not 1<=op<=14: raise ValueError('opcode')
        if op in haru.ARGS:
            if p+4>len(code): raise ValueError('truncated')
            a=struct.unpack_from('<i',code,p)[0]; p+=4
        rows.append((start,op,a))
    offsets={r[0]:i for i,r in enumerate(rows)}; out=bytearray()
    for _,op,a in rows:
        if op in (11,12): a=offsets[a]
        if op==1: a=(a<<1)^(a>>31)
        if a is None: out.append(op)
        elif 0<=a<15: out.append(op|(a<<4))
        else: out.append(op|240); out.extend(varint(a))
    return bytes(out)

def decode(data):
    import haru
    rows=[]; offsets=[]; p=0; size=0
    while p<len(data):
        if len(rows)>=100000: raise ValueError('instruction limit')
        x=data[p]; p+=1; op=x&15; a=x>>4
        if not 1<=op<=14: raise ValueError('opcode')
        offsets.append(size); size+=1
        if op in haru.ARGS:
            if a==15:
                a,p=readvar(data,p)
                if a<15: raise ValueError('noncanonical inline operand')
            if op==1: a=(a>>1)^-(a&1)
            if op in (2,3) and a>=4096: raise ValueError('slot')
            size+=4
        elif a: raise ValueError('unexpected operand')
        else: a=None
        rows.append((op,a))
    out=bytearray()
    for op,a in rows:
        out.append(op)
        if op in (11,12):
            if a>=len(offsets): raise ValueError('jump')
            a=offsets[a]
        if a is not None: out.extend(struct.pack('<i',a))
    return bytes(out)

def compile(src): return encode(compile_source(src))
def run(data,limit=100000):
    import haru
    return haru.run(decode(data),limit)
