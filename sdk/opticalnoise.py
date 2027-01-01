"""Bounded local contrast preprocessing for bright radial dots."""
import cv2
import numpy as np
from PIL import Image
import frameless

def scan(image):
    if image.width*image.height>16_000_000: raise ValueError('image too large')
    gray=np.asarray(image.convert('L'))
    # Remove slowly varying illumination while retaining small bright dots.
    background=cv2.morphologyEx(gray,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(17,17)))
    contrast=cv2.subtract(gray,background)
    for threshold in (35,60):
        _,mask=cv2.threshold(contrast,threshold,255,cv2.THRESH_BINARY)
        try: return frameless.scan(Image.fromarray(mask))
        except ValueError: pass
    raise ValueError('no valid contrast-normalized credential')
