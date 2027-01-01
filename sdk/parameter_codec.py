"""Schema-bound signed integer parameter blocks, experimental."""
import operand_extended as op

def schema(defaults):
    if not isinstance(defaults,(tuple,list)) or len(defaults)>65536: raise ValueError('schema')
    op.encode(defaults)
    return list(defaults)

def encode(values, defaults):
    d=schema(defaults)
    if not isinstance(values,(list,tuple)) or len(values)!=len(d): raise ValueError('arity')
    full=b'\x00'+op.encode(values)
    mask=bytearray((len(d)+7)//8); changed=[]
    for i,(v,x) in enumerate(zip(values,d)):
        if v!=x: mask[i//8]|=1<<(i%8); changed.append(v)
    sparse=b'\x01'+bytes(mask)+(op.encode(changed) if changed else b'')
    options=[full,sparse]
    if not changed: options.append(b'\x02')
    return min(options,key=len)

def decode(data, defaults):
    d=schema(defaults)
    if not isinstance(data,bytes) or not data or len(data)>1000000: raise ValueError('block')
    if data[0]==0: out=op.decode(data[1:])
    elif data[0]==2: out=d
    elif data[0]==1:
        n=(len(d)+7)//8; mask=data[1:1+n]
        if len(mask)!=n: raise ValueError('mask')
        ids=[i for i in range(len(d)) if mask[i//8] & (1<<(i%8))]
        vals=op.decode(data[1+n:]) if ids else []
        if len(vals)!=len(ids): raise ValueError('arity')
        out=d[:]
        for i,v in zip(ids,vals): out[i]=v
    else: raise ValueError('mode')
    if encode(out,d)!=data: raise ValueError('noncanonical block')
    return out
