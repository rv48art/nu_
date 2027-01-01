# SPDX-License-Identifier: GPL-3.0-or-later
"""Check Words.nu on plain and wrapped text using the nu_ reference machine."""
import json,re,random,sys,tempfile
from pathlib import Path
src=Path(__file__).resolve().parent
sys.path.insert(0,str(src.parent/'sdk'))
import nu_language as nu,nu_file,nu_read

def expected(data):
    lines=data.decode('utf-8-sig').replace('\r\n','\n').replace('\r','\n').split('\n')
    if not lines[-1]:lines.pop()
    words=paras=characters=previous=0
    for i,line in enumerate(lines,1):
        if len(line)>1024:return ['Over 1024 characters on line',i]
        n=len(re.findall(r'[^ \t\u00a0\u202f\u3000]+',line))
        words+=n
        paras+=int(n>0 and not previous)
        previous=n
        characters+=len(line)
    return ['Words',words,'Paragraphs',paras,'Lines',len(lines),'Characters',characters,'File bytes',len(data)]

def texts():
    yield (src/'Letter.txt').read_bytes()
    for data in ['','\r',' ','\t\t\r\n \r \n','\ufeff','\ufeffHello','\ufeffHello\n\n','a b c\n d\n \n \r\n e f g','a\r\nb\rc\n','one\ttwo   three\t \n','Café\u00a0naïve\u202frésumé','a\u3000b c','🔑🇿🇦\t🙂 🤍','e\u0301,  é.\n\rМосква 東京\n\nПривет','مرحبا  بالعالم\nสวัสดี','a'*1024,'x'*1025,'Hi\n'+'🚀'*1024,'hey\n'+'x'*1025+'\nOK',' a'*512]:
        yield data.encode('utf8')
    rng=random.Random(741)
    alphabet=['book','Page ','\n','\r\n','\t','\r','  ','\u202f','\u00a0','\u3000','good-bye','👍🏽','外','🍁','\u0301','coût','¿qué?','Zürich','123']
    for i in range(25):
        yield ''.join(rng.choice(alphabet) for _ in range(20+i)).encode('utf8')
def checks(base):
    results=[]
    code=nu.optimized(nu.compile_text((src/'Words.nu').read_text('utf8')))
    for i,data in enumerate(texts()):
        expect=expected(data)
        path=base/f'Words-{i}.txt'
        path.write_bytes(data)
        copy=path.with_suffix('.nufile')
        nu_file.pack(path,copy)
        for p in (path,copy):
            rows=[v for part in nu_read.read(code,p,'lines') for v in part]
            assert rows==expect,(i,rows,expect)
            results.append(dict(reader='Words',mode='lines',data=p.name,values=rows))
    assert results[0]['values']==['Words',23,'Paragraphs',2,'Lines',5,'Characters',115,'File bytes',120]
    print('PASS Words.nu',len(results),'plain and wrapped inputs')
    return results

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as path:checks(Path(path))
