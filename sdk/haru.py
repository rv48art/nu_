import argparse, os, struct, zlib, hashlib, hmac, operator
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from getpass import getpass
from legacy import compile_source
MAX=16*1024*1024
MAGIC=b'HDD2'
ARGS={1,2,3,11,12}
def pack(data,kind=0,password=None):
 if len(data)>MAX: raise ValueError('size limit')
 c=zlib.compress(data,9); compressed=len(c)<len(data); payload=c if compressed else data
 header=MAGIC+bytes([kind,int(compressed)|(2 if password is not None else 0)])+struct.pack('<I',len(data))
 if password is not None:
  salt=os.urandom(16); nonce=os.urandom(12); header+=salt+nonce
  payload=AESGCM(key(password,salt)).encrypt(nonce,payload,header)
 return header+payload
def key(password,salt):
 return Scrypt(salt=salt,length=32,n=2**15,r=8,p=1).derive(password.encode())
def unpack(blob,password=None):
 if len(blob)<10 or len(blob)>MAX+100 or blob[:4]!=MAGIC: raise ValueError('invalid container')
 kind,flags=blob[4:6]; size=struct.unpack_from('<I',blob,6)[0]
 if kind not in (0,1) or flags>3 or size>MAX: raise ValueError('invalid header')
 if flags&2:
  if password is None or len(blob)<54: raise ValueError('password required or truncated')
  data=AESGCM(key(password,blob[10:26])).decrypt(blob[26:38],blob[38:],blob[:38])
 else: data=blob[10:]
 if flags&1:
  d=zlib.decompressobj(); data=d.decompress(data,size+1)
  if not d.eof or d.unused_data or d.unconsumed_tail: raise ValueError('invalid compressed stream')
 if len(data)!=size: raise ValueError('length mismatch')
 return kind,data
def run(code,limit=100000):
 ins={}; p=0
 while p<len(code):
  if len(ins)>=100000: raise ValueError('program too large')
  start=p; op=code[p]; p+=1
  if not 1<=op<=14: raise ValueError('unknown opcode')
  arg=None
  if op in ARGS:
   if p+4>len(code): raise ValueError('truncated operand')
   arg=struct.unpack_from('<i',code,p)[0]; p+=4
  if op in (2,3) and not 0<=arg<4096: raise ValueError('invalid slot')
  ins[start]=(op,arg,p)
 for op,arg,p in ins.values():
  if op in (11,12) and arg not in ins: raise ValueError('invalid jump')
 stack=[]; mem={}; out=[]; pc=0
 ops={4:operator.add,5:operator.sub,6:operator.mul,7:operator.floordiv,10:operator.lt,13:operator.eq,14:operator.mod}
 for _ in range(limit):
  op,a,pc=ins[pc]
  if op==1: stack.append(a)
  elif op==2: stack.append(mem[a])
  elif op==3: mem[a]=stack.pop()
  elif op in ops:
   b=stack.pop(); v=ops[op](stack.pop(),b)
   if abs(v)>2**63-1: raise ValueError('integer limit')
   stack.append(int(v))
  elif op==8: out.append(stack.pop())
  elif op==9: return out
  elif op==11: pc=a
  elif op==12 and not stack.pop(): pc=a
  if len(stack)>4096 or len(out)>4096: raise ValueError('resource limit')
 raise ValueError('instruction limit')
def mapping(seed):
 return sorted(range(256),key=lambda x:hmac.digest(seed,bytes([x]),'sha256'))
def glyphs(data,mode='original',seed=b''):
 m=mapping(seed) if mode=='poly' else list(range(256)); return ''.join(chr(0xe000+m[b]) for b in data)
def unglyphs(text,mode='original',seed=b''):
 m=mapping(seed) if mode=='poly' else list(range(256)); inv={chr(0xe000+x):i for i,x in enumerate(m)}; return bytes(inv[c] for c in text)
def xy(data): return [(b%16,b//16) for b in data]
def xyz(data):
 if len(data)%3: raise ValueError('XYZ requires complete triples')
 return list(zip(data[::3],data[1::3],data[2::3]))
def main():
 p=argparse.ArgumentParser(); p.add_argument('action',choices=['encode','decode','compile','run','glyphs','unglyphs','keygen','sign','verify']); p.add_argument('source'); p.add_argument('destination',nargs='?'); p.add_argument('--secure',action='store_true'); p.add_argument('--key'); p.add_argument('--poly',action='store_true'); a=p.parse_args(); pw=getpass('Password: ') if a.secure or a.poly else None
 if a.action=='keygen':
  k=Ed25519PrivateKey.generate(); fd=os.open(a.source,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
  with os.fdopen(fd,'wb') as f: f.write(k.private_bytes_raw())
  Path(a.destination).write_bytes(k.public_key().public_bytes_raw()); return
 data=Path(a.source).read_bytes()
 if a.action=='verify': Ed25519PublicKey.from_public_bytes(Path(a.key).read_bytes()).verify(Path(a.destination).read_bytes(),data); print('Verified'); return
 if a.action=='sign': result=Ed25519PrivateKey.from_private_bytes(Path(a.key).read_bytes()).sign(data)
 elif a.action=='encode': result=pack(data,password=pw)
 elif a.action=='compile': result=pack(compile_source(data.decode()),1,pw)
 elif a.action in ('decode','run'):
  kind,result=unpack(data,pw)
  if kind!=(a.action=='run'): raise ValueError('wrong file type')
  if a.action=='run':
   for x in run(result): print(x)
   return
 elif a.action=='glyphs': result=glyphs(data,'poly' if a.poly else 'original',(pw or '').encode()).encode()
 else: result=unglyphs(data.decode(),'poly' if a.poly else 'original',(pw or '').encode())
 Path(a.destination).write_bytes(result)
if __name__=='__main__': main()
