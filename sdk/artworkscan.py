"""Locate a radial credential with an explicit square registration frame."""
import cv2
import numpy as np
from PIL import Image, ImageDraw
import artistic

def marker(blob):
    im=Image.new('L',(1104,1104),0)
    ImageDraw.Draw(im).rectangle((4,4,1099,1099),outline=255,width=8)
    im.paste(artistic.render(blob),(40,40))
    return im

def scan(image):
    if image.width*image.height>16_000_000: raise ValueError('image too large')
    gray=np.asarray(image.convert('L'))
    _,bw=cv2.threshold(gray,0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU)
    contours,_=cv2.findContours(bw,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
    for contour in sorted(contours,key=cv2.contourArea,reverse=True)[:32]:
        if cv2.contourArea(contour)<40000: continue
        p=cv2.approxPolyDP(contour,.02*cv2.arcLength(contour,True),True)
        if len(p)!=4 or not cv2.isContourConvex(p): continue
        p=p.reshape(4,2).astype('float32'); center=p.mean(axis=0)
        p=p[np.argsort(np.arctan2(p[:,1]-center[1],p[:,0]-center[0]))]
        target=np.float32([[4,4],[1099,4],[1099,1099],[4,1099]])
        warped=cv2.warpPerspective(gray,cv2.getPerspectiveTransform(p,target),(1104,1104))
        try: return artistic.scan(Image.fromarray(warped[40:1064,40:1064]))
        except ValueError: pass
    raise ValueError('no framed radial credential found')
