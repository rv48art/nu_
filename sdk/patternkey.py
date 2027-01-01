"""Password-wrapped portable credentials and authenticated file encryption."""
import argparse, getpass, os, secrets, struct, hashlib
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from PIL import Image, ImageDraw

KEY_MAGIC=b'HPK1'; FILE_MAGIC=b'HPF1'; MAX=64*1024*1024

def derive(password,salt):
    if not password: raise ValueError('Password required')
    return Scrypt(salt=salt,length=32,n=2**17,r=8,p=1).derive(password.encode('utf-8'))

def wrap(key,password):
    if len(key)!=32: raise ValueError('Invalid key')
    salt=secrets.token_bytes(16); nonce=secrets.token_bytes(12); header=KEY_MAGIC+salt+nonce
    return header+AESGCM(derive(password,salt)).encrypt(nonce,key,header)

def unwrap(blob,password):
    if len(blob)!=80 or blob[:4]!=KEY_MAGIC: raise ValueError('Invalid credential')
    return AESGCM(derive(password,blob[4:20])).decrypt(blob[20:32],blob[32:],blob[:32])

def seal(data,key):
    if len(data)>MAX: raise ValueError('File too large')
    nonce=secrets.token_bytes(12); header=FILE_MAGIC+nonce
    return header+AESGCM(key).encrypt(nonce,data,header)

def open_sealed(blob,key):
    if len(blob)>MAX+32 or len(blob)<32 or blob[:4]!=FILE_MAGIC: raise ValueError('Invalid encrypted file')
    return AESGCM(key).decrypt(blob[4:16],blob[16:],blob[:16])

def image_key(blob,path):
    if len(blob)!=80: raise ValueError('Invalid credential')
    payload=blob+hashlib.sha256(blob).digest()[:8]
    im=Image.new('RGB',(336,336),'white'); d=ImageDraw.Draw(im)
    for i in range(704):
        if payload[i//8] & (128>>(i%8)):
            x=8+(i%32)*10; y=8+(i//32)*10; d.ellipse((x+2,y+2,x+7,y+7),fill='black')
    with open(path,'xb') as f: im.save(f,format='PNG')

def read_image(path):
    with Image.open(path) as im:
        if im.size!=(336,336) or im.format!='PNG': raise ValueError('Original PNG required')
        im=im.convert('L'); out=bytearray(88)
        for i in range(704):
            if im.getpixel((13+i%32*10,13+i//32*10))<128: out[i//8]|=128>>(i%8)
    blob=bytes(out[:80])
    if hashlib.sha256(blob).digest()[:8]!=out[80:]: raise ValueError('Damaged pattern')
    return blob

def write_new(path,data):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f: f.write(data)

def load(path):
    return read_image(path) if str(path).lower().endswith('.png') else Path(path).read_bytes()

def main():
    p=argparse.ArgumentParser(); s=p.add_subparsers(dest='cmd',required=True)
    for cmd,args in [('generate',['output']),('backup',['credential','output']),('image',['credential','output']),('seal',['credential','input','output']),('unlock',['credential','input','output'])]:
        q=s.add_parser(cmd)
        for a in args:q.add_argument(a)
    a=p.parse_args()
    if a.cmd=='generate':
        pw=getpass.getpass('New password: ')
        if pw!=getpass.getpass('Confirm: '): raise ValueError('Passwords differ')
        write_new(a.output,wrap(secrets.token_bytes(32),pw)); return
    blob=load(a.credential); key=unwrap(blob,getpass.getpass('Credential password: '))
    if a.cmd=='backup':
        pw=getpass.getpass('Backup password: ')
        if pw!=getpass.getpass('Confirm: '): raise ValueError('Passwords differ')
        write_new(a.output,wrap(key,pw))
    elif a.cmd=='image': image_key(blob,a.output)
    else:
        if Path(a.input).stat().st_size>MAX+32: raise ValueError('File too large')
        data=Path(a.input).read_bytes(); write_new(a.output,seal(data,key) if a.cmd=='seal' else open_sealed(data,key))
if __name__=='__main__':
    try: main()
    except Exception as e: raise SystemExit('Operation failed: '+(str(e) or type(e).__name__))
