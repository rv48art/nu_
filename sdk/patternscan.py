"""Recover a legacy PatternKey from a manually cropped, upright square image."""
import argparse, hashlib
from PIL import Image, ImageOps
from patternkey import KEY_MAGIC, write_new

MAX_PIXELS=16_000_000

def scan(path):
    with Image.open(path) as src:
        if src.width*src.height>MAX_PIXELS or min(src.size)<168:
            raise ValueError('Unsupported image dimensions')
        im=ImageOps.exif_transpose(src).convert('L')
    if not .95 <= im.width/im.height <= 1.05:
        raise ValueError('Crop to the square credential boundary first')
    im=im.resize((336,336),Image.Resampling.LANCZOS)
    for rotation in range(4):
        vals=[sum(im.getpixel((11+i%32*10+x,11+i//32*10+y)) for x in range(5) for y in range(5))/25 for i in range(704)]
        for threshold in (64,96,128,160,192):
            out=bytearray(88)
            for i,v in enumerate(vals):
                if v<threshold: out[i//8]|=128>>(i%8)
            blob=bytes(out[:80])
            if blob.startswith(KEY_MAGIC) and hashlib.sha256(blob).digest()[:8]==out[80:]:
                return blob
        im=im.transpose(Image.Transpose.ROTATE_90)
    raise ValueError('Pattern not recovered; crop or retake image')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('image'); p.add_argument('output'); a=p.parse_args(); write_new(a.output,scan(a.image))
