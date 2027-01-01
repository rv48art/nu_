"""Trusted Python container loader; native scalar VM subprocess."""
import argparse, getpass, pathlib, subprocess, tempfile
import secure, constants
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
p=argparse.ArgumentParser(); p.add_argument('file'); p.add_argument('--secure',action='store_true'); p.add_argument('--public-key'); p.add_argument('--signature'); a=p.parse_args()
with open(a.file,'rb') as f: blob=f.read(secure.MAX+55)
if bool(a.public_key)!=bool(a.signature): p.error('both signature and key required')
if a.public_key: Ed25519PublicKey.from_public_bytes(pathlib.Path(a.public_key).read_bytes()).verify(pathlib.Path(a.signature).read_bytes(),blob)
kind,raw=secure.unpack(blob,getpass.getpass('Password: ') if a.secure else None,a.secure)
if kind!=1: raise ValueError('not executable')
with tempfile.TemporaryDirectory() as d:
 f=pathlib.Path(d)/'program'; f.write_bytes(raw)
 subprocess.run([str(pathlib.Path(__file__).resolve().parent/'native'),str(f)],check=True,timeout=10)
