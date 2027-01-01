"""Optical carrier for existing password-wrapped PatternKeys (QR-H)."""
import argparse, base64, hashlib, io, re
from PIL import Image, ImageOps
import qrcode
import cv2
import numpy as np
from patternkey import KEY_MAGIC, write_new, load

PREFIX='HDK1:'
MAX_PIXELS=16_000_000

def payload(blob):
    if len(blob)!=80 or not blob.startswith(KEY_MAGIC): raise ValueError('Invalid credential')
    return PREFIX+base64.urlsafe_b64encode(blob+hashlib.sha256(blob).digest()[:8]).decode('ascii')

def parse(text):
    if not re.fullmatch(r'HDK1:[A-Za-z0-9_-]{118}==',text):
        # 88 bytes encode to 120 characters with two padding characters
        raise ValueError('Invalid optical payload')
    raw=base64.b64decode(text[len(PREFIX):],altchars=b'-_',validate=True)
    if len(raw)!=88 or payload(raw[:80])!=text: raise ValueError('Damaged credential')
    return raw[:80]

def render(blob, artwork=None, position=None):
    qr=qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H,box_size=8,border=4)
    qr.add_data(payload(blob)); qr.make(fit=True)
    mark=qr.make_image(fill_color='black',back_color='white').convert('RGB')
    if artwork is None: return mark
    with Image.open(artwork) as src:
        if src.width*src.height>MAX_PIXELS: raise ValueError('Image too large')
        im=ImageOps.exif_transpose(src).convert('RGB')
    x,y=position if position is not None else (im.width-mark.width,im.height-mark.height)
    if x<0 or y<0 or x+mark.width>im.width or y+mark.height>im.height: raise ValueError('Marker does not fit')
    im.paste(mark,(x,y)); return im

def scan(path):
    with Image.open(path) as src:
        if src.width*src.height>MAX_PIXELS: raise ValueError('Image too large')
        im=np.asarray(ImageOps.exif_transpose(src).convert('L'))
    detector=cv2.QRCodeDetector()
    found=set()
    # Retry rotated and thresholded images for detector sensitivity.
    for rotation in range(4):
        view=np.ascontiguousarray(np.rot90(im,rotation))
        for variant in (view,cv2.threshold(view,0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU)[1]):
            candidates=[]
            try:
                ok,texts,_,_=detector.detectAndDecodeMulti(variant)
                if ok: candidates.extend(texts)
                text,_,_=detector.detectAndDecode(variant)
                if text: candidates.append(text)
            except cv2.error:
                continue
            for text in candidates:
                try: found.add(parse(text))
                except ValueError: pass
    if len(found)!=1: raise ValueError('Expected exactly one valid optical credential')
    return found.pop()

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('embed'); a.add_argument('credential'); a.add_argument('output'); a.add_argument('--artwork')
    a=sub.add_parser('scan'); a.add_argument('image'); a.add_argument('output')
    a=p.parse_args()
    if a.cmd=='scan': write_new(a.output,scan(a.image))
    else:
        out=io.BytesIO(); render(load(a.credential),a.artwork).save(out,format='PNG'); write_new(a.output,out.getvalue())
if __name__=='__main__': main()
