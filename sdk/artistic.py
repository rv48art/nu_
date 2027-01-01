"""Circular dot carrier with threefold repetition and exact payload validation."""
import math, hashlib
import numpy as np
from PIL import Image, ImageDraw, ImageOps
from patternkey import KEY_MAGIC
N=704
SIZE=1024

def points():
    for ring in range(24):
        radius=60+ring*17
        for j in range(88):
            a=2*math.pi*(j+0.5*(ring%2))/88
            yield (round(512+radius*math.cos(a)),round(512+radius*math.sin(a)))

def render(blob):
    if len(blob)!=80 or not blob.startswith(KEY_MAGIC): raise ValueError('invalid credential')
    data=blob+hashlib.sha256(blob).digest()[:8]
    bits=[(b>>i)&1 for b in data for i in range(7,-1,-1)]
    im=Image.new('L',(SIZE,SIZE),0); d=ImageDraw.Draw(im)
    for k,(x,y) in enumerate(points()):
        if bits[k%N]: d.ellipse((x-2,y-2,x+2,y+2),fill=255)
    return im

def scan(im):
    if im.width*im.height>16_000_000 or im.width!=im.height: raise ValueError('expected bounded square crop')
    im=ImageOps.grayscale(im).resize((SIZE,SIZE))
    pixels=np.asarray(im)
    coords=np.asarray(list(points()),dtype=float)-511.5
    # Search orientation in quarter-degree increments; bounded vectorized sampling.
    for angle in list(range(0,360,90))+[i/4 for i in range(1440) if i%360]:
        theta=math.radians(angle); c=math.cos(theta); s=math.sin(theta)
        x=np.rint(coords[:,0]*c-coords[:,1]*s+511.5).astype(int)
        y=np.rint(coords[:,0]*s+coords[:,1]*c+511.5).astype(int)
        bits=(pixels[y,x].reshape(3,N)>127).sum(axis=0)>=2
        raw=np.packbits(bits).tobytes()
        if raw.startswith(KEY_MAGIC) and hashlib.sha256(raw[:80]).digest()[:8]==raw[80:]: return raw[:80]
    raise ValueError('invalid artistic pattern')
