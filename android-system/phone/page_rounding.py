"""Follow up the non-page-sized RELRO declarations in packaging.json.

Restrict this test to compatibility of Android page rounding with writable
ELF sections. No application is run and no signed APK is modified.
"""
import json,struct,hashlib,zipfile,sys
from library import inputs,check,job,read,put,boot
def span(start,size):return start,start+size
def intersects(a,b):return max(a[0],b[0])<min(a[1],b[1])
def pages(a,n):
    return a[0]//n*n,((a[1]+n-1)//n)*n
def measure(data):
    check(data[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',data,18)[0]==183,'ARM64')
    offset,sections=struct.unpack_from('<QQ',data,32)
    ph,pc,sh,sc=struct.unpack_from('<4H',data,54)
    check(ph==56 and sh==64 and 0<pc<128 and 0<sc<0xff00,'ELF header dimensions')
    plans=[struct.unpack_from('<II6Q',data,offset+i*ph) for i in range(pc)]
    table=[struct.unpack_from('<II4Q2I2Q',data,sections+i*sh) for i in range(sc)]
    relro=[span(p[3],p[6]) for p in plans if p[0]==0x6474e552 and p[6]>0]
    loads=[span(p[3],p[6]) for p in plans if p[0]==1 and p[6]>0 and p[1]&2]
    writable=[span(s[3],s[5]) for s in table if s[2]&3==3 and s[5]>0 and not (s[1]==8 and s[2]&0x400)]
    check(relro and writable and loads,'Missing page information')
    result={}
    for n in (4096,16384):
        extra=[extra for r in relro for p in [pages(r,n)] for extra in [(p[0],r[0]),(r[1],p[1])] if extra[0]<extra[1]]
        count=sum(any(intersects(s,r) for r in extra) for s in writable)
        result[str(n)]=dict(additionalWritableSections=count,additionalWritableSegments=sum(
            any(intersects(segment,r) for r in extra) for segment in loads),sectionCheck=count==0)
    return dict(pages=result,declaredRegions=len(relro),writableSections=len(writable))
def audit():
    prior=read(job/'packaging.json')
    check(not any(prior[k] for k in ('zipalign_review','arm64_mapping_review','elf_load_review','missing_relro')),'Run packaging audit first')
    review=prior['elf_relro_review']
    output={}
    for r,f,splits in inputs():
        group=[name.partition('/')[2] for name in review if name.startswith(r['id']+'/')]
        if not group:continue
        check(f.resolve()==f and f.is_file() and boot.sha(f)==r['sha256'],'Changed input')
        with zipfile.ZipFile(f) as z:
            for name in group:
                key=r['id']+'/'+name
                raw=z.read('lib/arm64-v8a/'+name)
                h=hashlib.sha256(raw).hexdigest()
                check(h==r['native'][name]['sha256'],'Unexpected native runtime')
                output[key]=dict(sha256=h,**measure(raw))
                print(key,output[key]['pages'],flush=True)
    check(len(output)==len(review)==5,'Review set')
    data=dict(method='Additional writable-section overlap after page rounding of GNU_RELRO. Android runtime tests remain necessary.',
        androidReference='https://android.googlesource.com/platform/bionic/+/refs/heads/main/linker/linker_phdr.cpp',
        results=output,arm64Run=False,remaining={n:[k for k,d in output.items() if not d['pages'][n]['sectionCheck']]
            for n in ('4096','16384')})
    put(job/'rounding.json',json.dumps(data,indent=2)+'\n')
    print('Needs review',data['remaining'],flush=True)
if __name__=='__main__':audit()
