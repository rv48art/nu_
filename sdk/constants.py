"""Lossless compact constant pool transport for VM5 bytecode (VM6)."""
import struct
from compact import varint,readvar
MAX=1048576

def uv(n):
 out=bytearray()
 while n>=128: out.append((n&127)|128); n>>=7
 out.append(n); return bytes(out)
def readuv(b,p):
 n=0
 for i in range(10):
  if p>=len(b): raise ValueError('truncated integer')
  c=b[p];p+=1;n|=(c&127)<<(7*i)
  if c<128:
   if n>=2**64 or (i and c==0): raise ValueError('invalid integer')
   return n,p
 raise ValueError('integer overflow')
def transform(b,decode=False):
 if len(b)>MAX or not b.startswith(b'VM6' if decode else b'VM5'): raise ValueError('header')
 count,p=readvar(b,3)
 if count>4096: raise ValueError('pool')
 out=bytearray((b'VM5' if decode else b'VM6')+varint(count))
 for _ in range(count):
  if p>=len(b): raise ValueError('truncated pool')
  t=b[p];p+=1
  if t==0:
   if decode:
    n,p=readuv(b,p);out.extend(b'\0'+struct.pack('<q',(n>>1)^-(n&1)))
   else:
    n=struct.unpack_from('<q',b,p)[0];p+=8;out.extend(b'\0'+uv((n<<1)^(n>>63)))
  elif t==1:
   n,q=readvar(b,p)
   if n>4096 or q+n>len(b): raise ValueError('string')
   out.extend(b'\1'+b[p:q+n]);p=q+n
  elif t==2:
   if p+8>len(b): raise ValueError('float')
   raw=b[p:p+8];p+=8;out.extend(b'\2'+raw)
  else: raise ValueError('constant type')
 out.extend(b[p:])
 if len(out)>MAX: raise ValueError('expanded limit')
 return bytes(out)
def pack(b):
 c=transform(b);return c if len(c)<len(b) else b
def unpack(b): return transform(b,True) if b.startswith(b'VM6') else b
