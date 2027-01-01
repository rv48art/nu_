"""Read a single local PDF page. Standard output carries a small header and RGB pixels."""
from pathlib import Path
import math
import sys
import struct

def page(path,index):
    import pypdfium2
    if not path.is_file() or path.is_symlink():raise ValueError("invalid input")
    doc=pypdfium2.PdfDocument(str(path))
    try:
        if index<0 or index>=len(doc) or len(doc)>1_000_000:raise ValueError("invalid page")
        pg=doc[index]
        width,height=pg.get_size()
        if not (1<=width<=100000 and 1<=height<=100000):raise ValueError("invalid dimensions")
        scale=min(1600/width,2048/height,4)
        bmp=pg.render(scale=scale,rev_byteorder=True)
        if not (1<=bmp.width<=1602 and 1<=bmp.height<=2050 and bmp.n_channels==3 and bmp.stride==bmp.width*3):
            raise ValueError("unsupported raster")
        data=bytes(bmp.buffer)
        sys.stdout.buffer.write(struct.pack(">III",len(doc),bmp.width,bmp.height)+data)
    finally:
        doc.close()

if __name__=="__main__":
    try:page(Path(sys.argv[1]),int(sys.argv[2]))
    except Exception:raise SystemExit(2)
