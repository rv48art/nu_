"""HD3 v1: bounded triangular meshes, exact binary64 or quantized XYZ."""
import struct, math, json, argparse, pathlib, getpass
import secure
MAX=100000

def encode(vertices, faces, bits=0):
    n,m=len(vertices),len(faces)
    if not 0<n<=MAX or m>MAX or bits not in (0,8,16,24): raise ValueError('mesh limits')
    if any(len(v)!=3 or any(not math.isfinite(x) or abs(x)>1e100 for x in v) for v in vertices): raise ValueError('vertices')
    if any(len(f)!=3 or any(type(i)!=int or not 0<=i<n for i in f) for f in faces): raise ValueError('faces')
    out=bytearray(struct.pack('<4sBII',b'HD31',bits,n,m))
    if bits:
        lo=[min(v[j] for v in vertices) for j in range(3)]; hi=[max(v[j] for v in vertices) for j in range(3)]
        out.extend(struct.pack('<6d',*lo,*hi)); q=(1<<bits)-1
        for v in vertices:
            for j in range(3): out.extend(round((v[j]-lo[j])/(hi[j]-lo[j])*q if hi[j]!=lo[j] else 0).to_bytes(bits//8,'little'))
    else:
        for v in vertices: out.extend(struct.pack('<3d',*v))
    width=2 if n<=65536 else 4
    for f in faces:
        for i in f: out.extend(i.to_bytes(width,'little'))
    return bytes(out)

def decode(data):
    if len(data)<13: raise ValueError('header')
    magic,bits,n,m=struct.unpack_from('<4sBII',data)
    if magic!=b'HD31' or bits not in (0,8,16,24) or not 0<n<=MAX or m>MAX: raise ValueError('header')
    w=2 if n<=65536 else 4; stride=bits//8*3 if bits else 24; p=61 if bits else 13
    if len(data)!=p+n*stride+m*3*w: raise ValueError('length')
    if bits:
        lohi=struct.unpack_from('<6d',data,13); lo,hi=lohi[:3],lohi[3:]
        if any(not math.isfinite(x) or abs(x)>1e100 for x in lohi) or any(a>b for a,b in zip(lo,hi)): raise ValueError('bounds')
        q=(1<<bits)-1; s=bits//8
        vertices=[tuple(lo[j]+(hi[j]-lo[j])*int.from_bytes(data[p+i*stride+j*s:p+i*stride+(j+1)*s],'little')/q for j in range(3)) for i in range(n)]
    else: vertices=list(struct.iter_unpack('<3d',data[p:p+n*stride]))
    p+=n*stride; faces=[tuple(int.from_bytes(data[p+(i*3+j)*w:p+(i*3+j+1)*w],'little') for j in range(3)) for i in range(m)]
    if any(i>=n for f in faces for i in f) or any(not math.isfinite(x) or abs(x)>1e100 for v in vertices for x in v): raise ValueError('mesh')
    return vertices,faces

def main():
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['encode','decode']); p.add_argument('source'); p.add_argument('destination'); p.add_argument('--bits',type=int,default=0); p.add_argument('--secure',action='store_true'); a=p.parse_args(); pw=getpass.getpass() if a.secure else None
    with open(a.source,'rb') as f: data=f.read(secure.MAX+55)
    if len(data)>secure.MAX+54: raise ValueError('input limit')
    if a.action=='encode':
        obj=json.loads(data); result=secure.pack(encode(obj['vertices'],obj['faces'],a.bits),password=pw,poly=a.secure)
    else:
        kind,raw=secure.unpack(data,pw,a.secure)
        if kind!=0: raise ValueError('not data')
        v,f=decode(raw); result=json.dumps(dict(vertices=v,faces=f)).encode()
    with open(a.destination,'xb') as f: f.write(result)
if __name__=='__main__': main()
