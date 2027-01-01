"""Independently check the two unmodified offline model files from a Pi candidate.
Read extents in order with bounded memory. Never mount, execute or modify the image.
"""
import hashlib,json,sys
from machine import check,w
from card import Card,num
import lts_source_card as stock
from capacity import available
files={'Qwen3-0.6B-Q8_0.gguf':'9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031',
       'ggml-tiny.bin':'be07e048e1e599ad46341c8d2a135645097a538221678b7acdd1b1919c6e1b21'}
def read(c,name):
    inode=c.inode(c.locate('/usr/lib/nu-os/assistant/'+name))
    size=num(inode,4)+(num(inode,108)<<32)
    check(num(inode,0,2)&0xf000==0x8000 and 64*2**20<size<730*2**20,'Installed model regular file')
    h=hashlib.sha256()
    pos=runs=0
    for start,length,block in c.blocks(inode[40:100]):
        at=block*c.bs
        count=min(size-pos,length*c.bs)
        check(start*c.bs==pos and 0<count and block>0 and at+count<=c.maxlen,'Contiguous model offsets')
        runs+=1
        while count:
            n=min(8*2**20,count)
            h.update(c.read(c.ext+at,n))
            at+=n
            pos+=n
            count-=n
    check(pos==size and h.hexdigest()==files[name],'Model length or digest')
    print('Passed',name,pos,'bytes',runs,'extents',flush=True)
    return dict(bytes=pos,sha256=files[name],extents=runs)
def run(label):
    import lts_outputs as out
    check(__debug__ and label in ('pi-guard3','pi-guard4') and available()[0]>=2500,'Card, RAM')
    disk=stock.image(label)
    stock.valid(disk)
    stamp=out.regular(disk)
    c=Card(disk)
    try:proof={k:read(c,k) for k in files}
    finally:c.close()
    check(out.regular(disk)==stamp,'Unmodified disk')
    doc=out.jsonfile(dict(image=label,stamp=stamp,contents=proof))
    target=w/'out'/(label+'-models.json')
    check(target.resolve()==target,'Verification path')
    if not target.exists():
        with target.open('xb') as f:f.write(doc)
    check(target.read_bytes()==doc,'Readback differs')
if __name__=='__main__':run(*sys.argv[1:])
