import argparse, getpass, pathlib, sys
import compact,secure,haru,language,language5,constants
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

def main():
 p=argparse.ArgumentParser(); p.add_argument('action',choices=['compile','run','encode','decode']); p.add_argument('source'); p.add_argument('destination',nargs='?'); p.add_argument('--secure',action='store_true'); p.add_argument('--poly',action='store_true'); p.add_argument('--public-key'); p.add_argument('--signature'); a=p.parse_args()
 if a.action!='run' and not a.destination: p.error('destination required')
 with open(a.source,'rb') as f: data=f.read(secure.MAX+55)
 if len(data)>secure.MAX+54: raise ValueError('input too large')
 if bool(a.public_key)!=bool(a.signature): p.error('both signature and public key required')
 if a.public_key: Ed25519PublicKey.from_public_bytes(pathlib.Path(a.public_key).read_bytes()).verify(pathlib.Path(a.signature).read_bytes(),data)
 pw=getpass.getpass('Password: ') if a.secure or a.poly else None
 if a.action in ('compile','encode'): result=secure.pack(constants.pack(language5.compile(data.decode())) if a.action=='compile' else data,int(a.action=='compile'),pw,a.poly)
 else:
  if data[:4]==b'HDD2':
   if (a.secure or a.poly) and (len(data)<10 or not data[5]&2): raise ValueError('encryption required')
   kind,result=haru.unpack(data,pw); old=True
  else: kind,result=secure.unpack(data,pw,a.secure or a.poly); old=False
  if kind!=int(a.action=='run'): raise ValueError('wrong file type')
  if a.action=='run':
   result=constants.unpack(result)
   for x in (haru.run(result) if old else (language5.run(result) if result.startswith(b"VM5") else language.run(result) if result.startswith(b"VM4") else compact.run(result))): print(x)
   return
 with open(a.destination,'xb') as f: f.write(result)
if __name__=='__main__':
 try: main()
 except Exception as e: print('HaruDots:',type(e).__name__,str(e),file=sys.stderr); sys.exit(1)
