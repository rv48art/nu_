"""Bounded local camera scanning; never unlocks or persists credentials."""
import time
import math
import numpy as np
import cv2
from PIL import Image
import artworkscan
import frameless
import opticalnoise

def scan_image(image):
    """Try framed then isolated frameless credentials; never authenticate."""
    try: return artworkscan.scan(image)
    except ValueError: pass
    try: return frameless.scan(image)
    except ValueError: return opticalnoise.scan(image)

def scan_frames(frames, max_frames=30, timeout=30, clock=time.monotonic):
    if type(max_frames) is not int or not 1<=max_frames<=120 or not isinstance(timeout,(int,float)) or not math.isfinite(timeout) or not 0<timeout<=120: raise ValueError('invalid scan limits')
    start=clock()
    iterator=iter(frames)
    for _ in range(max_frames):
        if clock()-start>=timeout: break
        try: frame=next(iterator)
        except StopIteration: break
        if clock()-start>=timeout: break
        if not isinstance(frame,np.ndarray) or frame.dtype!=np.uint8: continue
        if frame.ndim not in (2,3) or not 0<frame.shape[0]*frame.shape[1]<=16_000_000: continue
        if frame.ndim==3 and frame.shape[2] not in (3,4): continue
        try:
            gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY) if frame.ndim==3 else frame
            blob=scan_image(Image.fromarray(gray))
            if clock()-start<timeout: return blob
            break
        except (ValueError,cv2.error): pass
    raise ValueError('no credential within scan budget')

def scan_camera(index=0,max_frames=30,timeout=30):
    cap=cv2.VideoCapture(index)
    try:
        if not cap.isOpened(): raise RuntimeError('camera unavailable')
        def frames():
            for _ in range(max_frames):
                ok,frame=cap.read()
                if not ok: break
                yield frame
        return scan_frames(frames(),max_frames,timeout)
    finally: cap.release()
