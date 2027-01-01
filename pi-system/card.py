"""Read the MBR, VFAT boot directory and selected EXT4 files, without mounting the card."""
import os,struct,re,hashlib
from pathlib import Path
def num(b,i=0,n=4):return int.from_bytes(b[i:i+n],'little')
class Card:
 def __init__(self,img):
  self.img=img
  self.f=img.open('rb')
  m=self.read(0,512)
  if m[-2:]!=b'\x55\xaa':raise ValueError('MBR signature')
  self.parts=[struct.unpack_from('<4xB3xII',m,446+i*16) for i in range(4)]
  (t,s,n),(e,b,l),extra,unused=self.parts
  if t!=12 or e!=131 or (s+n)>b or n<1024 or s==0 or (b+l)*512>img.stat().st_size or any((*extra,*unused)):raise ValueError('Unexpected partition table')
  self.ptid=m[440:444][::-1].hex()
  self.fat=s*512;self.ext=b*512;self.maxlen=l*512
  fat=self.read(self.fat,512)
  if fat[82:90]!=b'FAT32   ' or num(fat,11,2)!=512:raise ValueError('Expected FAT32 boot volume')
  self.cluster=fat[13]*512
  self.ftab=self.fat+num(fat,14,2)*512
  self.fatsize=num(fat,36)*512
  self.endfat=self.fat+n*512
  self.fdata=self.ftab+fat[16]*self.fatsize
  if self.cluster not in (512,1024,2048,4096,8192,16384,32768,65536) or fat[16] not in (1,2):raise ValueError('FAT geometry')
  if not (512<=self.fatsize<=16*1024**2 and self.fat+512<=self.ftab<self.fdata<self.endfat<=self.ext):raise ValueError('FAT bounds')
  self.allocation=None
  self.first=num(fat,44)
  sb=self.read(self.ext+1024,1024)
  if num(sb,56,2)!=0xef53:raise ValueError('Expected EXT4 root')
  self.bs=1024<<num(sb,24);self.ipg=num(sb,40);self.isize=num(sb,88,2);self.desc=max(32,num(sb,254,2))
  self.extid=sb[104:120].hex()
  self.efree=num(sb,12)*self.bs;self.esize=num(sb,4)*self.bs
  if self.bs!=4096 or self.ipg<1 or self.isize<128 or self.esize>self.maxlen:raise ValueError('Check root geometry')
 def read(self,off,n):
  if off<0 or n<0 or n>384*1024**2:raise ValueError('Unexpected read')
  self.f.seek(off);data=self.f.read(n)
  if len(data)!=n:raise EOFError
  return data
 def fat_data(self,cluster,n=0):
  # Read the first allocation table once per offline disk, then coalesce
  # adjacent clusters. A cluster is followed only after validation.
  if type(n) is not int or not 0<=n<=256*1024**2:raise ValueError('Invalid VFAT file size')
  if self.allocation is None:self.allocation=self.read(self.ftab,self.fatsize)
  table=self.allocation
  out=bytearray();seen=set()
  start=span=0
  while True:
   if type(cluster) is not int or not 2<=cluster<0xffffff0 or cluster*4+4>len(table) or cluster in seen:raise ValueError('Invalid VFAT chain')
   off=self.fdata+(cluster-2)*self.cluster
   if off+self.cluster>self.endfat:raise ValueError('Invalid VFAT location')
   seen.add(cluster)
   if len(seen)*self.cluster>256*1024**2:raise ValueError('Excessive VFAT extent')
   if span and (off!=start+span or span>=4*1024**2):
    out+=self.read(start,span)
    span=0
   if not span:start=off
   span+=self.cluster
   following=num(table,cluster*4,4)&0xfffffff
   if n and len(out)+span>=n:
    if following<0xffffff8:raise ValueError('Unterminated VFAT file')
    break
   if following>=0xffffff8:
    if n:raise ValueError('Truncated VFAT chain')
    break
   cluster=following
  out+=self.read(start,span)
  return bytes(out[:n] if n else out)
 def fat_dir(self,at=None):
  raw=self.fat_data(at or self.first);entries={};long=b''
  for i in range(0,len(raw),32):
   row=raw[i:i+32]
   if not row[0]:break
   if row[0]==0xe5:long=b'';continue
   if row[11]==0xf:
    long=row[1:11]+row[14:26]+row[28:32]+long;continue
   name=(long.decode('utf-16-le').split('\0')[0] if long else (row[:8].decode('ascii','replace').strip()+'.'+row[8:11].decode('ascii','replace').strip()).rstrip('.'))
   long=b''
   if row[11]&8 or name in ('.','..'):continue
   entries[name.lower()]=(num(row,26,2)+(num(row,20,2)<<16),num(row,28),row[11])
  return entries
 def boot(self,name):
  c,sz,m=self.fat_dir()[name.lower()]
  if m&16 or not sz:return b''
  return self.fat_data(c,sz)
 def inode(self,idx):
  if idx<1:raise ValueError('Bad inode')
  group,off=divmod(idx-1,self.ipg)
  info=self.read(self.ext+self.bs+group*self.desc,self.desc)
  table=num(info,8)+(num(info,40)<<32 if self.desc>=64 else 0)
  return self.read(self.ext+table*self.bs+off*self.isize,self.isize)
 def blocks(self,data,level=0):
  magic,count,n,depth=struct.unpack_from('<4H',data)
  if magic!=0xf30a or count>n or depth>5 or level>5:raise ValueError('Expected extent tree')
  for i in range(count):
   l,a,b,c=struct.unpack_from('<IHHI',data,12+i*12)
   if depth:
    ptr=a+(b<<16)+((c&65535)<<32)
    yield from self.blocks(self.read(self.ext+ptr*self.bs,self.bs),level+1)
   elif a<=32768:yield l,a,c+(b<<32)
 def content(self,idx):
  inode=self.inode(idx);size=num(inode,4)+(num(inode,108)<<32)
  if size>128*1024**2:raise ValueError('File too large')
  if not size:return b''
  if (num(inode,0,2)&0xf000)==0xa000 and size<=60:return inode[40:40+size]
  data=bytearray(size)
  for l,n,b in self.blocks(inode[40:100]):
   at=l*self.bs;count=min(n*self.bs,size-at)
   if count<=0:continue
   if b*self.bs+count>self.maxlen:raise ValueError('Read outside partition')
   data[at:at+count]=self.read(self.ext+b*self.bs,count)
  return bytes(data)
 def children(self,idx):
  raw=self.content(idx);pos=0;rows={}
  while pos+8<=len(raw):
   ino,rec,n,t=struct.unpack_from('<IHBB',raw,pos)
   if rec<8 or n>rec-8 or pos+rec>len(raw):raise ValueError('Directory format')
   if ino:
    name=raw[pos+8:pos+8+n].decode('utf8','replace')
    if name not in ('.','..'):rows[name]=(ino,t)
   pos+=rec
  return rows
 def locate(self,name):
  i=2
  for part in name.strip('/').split('/'):
   if part:i=self.children(i)[part][0]
  return i
 def file(self,name):return self.content(self.locate(name))
 def close(self):self.f.close()
if __name__=='__main__':
 import sys,json
 w=Path(os.environ['NU_PWORK'])
 c=Card(Path(sys.argv[1]) if len(sys.argv)>1 else w/'base-arm64.img')
 print(c.parts,c.ptid,c.extid,c.efree,c.esize)
 entries=c.fat_dir()
 print('Firmware',[(k,v[1]) for k,v in entries.items() if k.startswith(('kernel','bcm2712-rpi-5','bcm2711-rpi-4-b','initramfs','config.txt','cmdline.txt','start4.elf','fixup4.dat'))])
 for f in ('cmdline.txt','config.txt'):
  b=c.boot(f);print(f,b[:230])
  if len(sys.argv)==1:(w/'inputs'/f).write_bytes(b)
 r=c.file('/var/lib/dpkg/status')
 print('Packages',r.count(b'\nPackage: ')+1)
 if len(sys.argv)==1:(w/'inputs/pi.status').write_bytes(r)
 for name in ('/etc/os-release','/usr/lib/os-release','/etc/apt/sources.list.d/debian.sources','/etc/apt/sources.list.d/raspi.sources'):
  try:print(name,c.file(name)[:160])
  except KeyError:pass
 c.close()
