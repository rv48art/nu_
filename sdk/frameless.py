"""Experimental borderless radial locator for isolated bright dots on dark backgrounds."""
import cv2
import numpy as np
from PIL import Image
import artistic

def scan(image):
    if image.width*image.height>16_000_000: raise ValueError('image too large')
    gray=np.asarray(image.convert('L'))
    _,bw=cv2.threshold(gray,0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU)
    n,_,stats,centers=cv2.connectedComponentsWithStats(bw)
    if n>20000: raise ValueError('too many components')
    s=stats[1:]; c=centers[1:]
    mask=(s[:,4]>=4)&(s[:,4]<=300)&(s[:,2]<=25)&(s[:,3]<=25)
    p=c[mask].astype(np.float32)
    if not 200<=len(p)<=2112: raise ValueError('unsupported dot field')
    (x,y),radius=cv2.minEnclosingCircle(p)
    if radius<100: raise ValueError('pattern too small')
    # Outer ring radius is 451 pixels in the original 1024 canvas.
    scale=451/radius
    for dx,dy in [(0,0),(-1,0),(1,0),(0,-1),(0,1)]:
        mat=np.float32([[scale,0,512-scale*x+dx],[0,scale,512-scale*y+dy]])
        crop=cv2.warpAffine(gray,mat,(1024,1024))
        try: return artistic.scan(Image.fromarray(crop))
        except ValueError: pass
    # Fit the outer envelope rather than the distribution of interior dots.
    hull=cv2.convexHull(p)
    if len(hull)>=5:
        (ex,ey),(a,b),angle=cv2.fitEllipse(hull)
        # A hull can include second-ring points where the outer ring has
        # gaps. Fit the outer ring again using only its inliers. The
        # original image decoder remains responsible for validation.
        for attempt in range(3):
            if not np.isfinite([ex,ey,a,b,angle]).all() or min(a,b)<180 or max(a,b)>2*min(a,b): break
            t=np.deg2rad(angle)
            rot=np.array([[np.cos(t),-np.sin(t)],[np.sin(t),np.cos(t)]])
            transform=rot@np.diag([902/a,902/b])@rot.T
            offset=np.array([512,512])-transform@np.array([ex,ey])
            crop=cv2.warpAffine(gray,np.column_stack((transform,offset)),(1024,1024))
            try: return artistic.scan(Image.fromarray(crop))
            except ValueError: pass
            if attempt==2: break
            coords=(p.astype(float)-np.array([ex,ey]))@rot
            radii=np.hypot(coords[:,0]*(2/a),coords[:,1]*(2/b))
            rim=p[(radii>=.983)&(radii<=1.038)]
            if not 16<=len(rim)<=100: break
            (nx,ny),(aa,bb),theta=cv2.fitEllipse(rim)
            if abs(nx-ex)+abs(ny-ey)>max(a,b)*.025: break
            ex,ey,a,b,angle=nx,ny,aa,bb,theta
    raise ValueError('no valid frameless credential')
