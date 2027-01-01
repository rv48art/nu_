# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the two original nu_ readers against raw files and v1 copies."""
import hashlib,io,os,base64,json,struct,sys,tempfile,csv,random
from pathlib import Path
src=Path(__file__).resolve().parent
tree=src.parent
sys.path.insert(0,str(tree/'sdk'))
import nu_language as nu,nu_file,nu_read

def tables():
    def counts(rows,cols,odd,lines):
        return ["Rows including first",rows,"Columns in first row",cols,"Rows with another width",odd,"Text lines",lines]
    yield (src/'Studio.csv').read_bytes(),counts(5,3,0,6)
    yield b'',counts(0,0,0,0)
    yield b'\n',counts(1,1,0,1)
    yield b'a,b,\r\n1,2\r\n,,\n',counts(3,3,1,3)
    yield b'\xef\xbb\xbf"quoted, value",hi\r""",",",,"',counts(2,2,0,2)
    yield b'foo,bar\r"hello\nworld",0\ra,"1""2"',counts(3,2,0,4)
    yield b'x\n'+b'x'*1024,counts(2,1,0,2)
    yield b'"\nline\n"\n""""\n',counts(2,1,0,4)
    yield b'123,"\n',["Unclosed quote at end of file"]
    yield b'test\nx"hi",3\nok,4',["Check quotes on line",2]
    yield b'"x"x',["Check quotes on line",1]
    yield b'a'*1025,["Over 1024 characters on line",1]
    yield b'1,2\r\n'+b'x'*1025+b'\n3,4',["Over 1024 characters on line",2]
    rng=random.Random(236)
    values=['1','3.14',' A ','naïve','A\nB','둘','🤍','"','"x"','\t','a,b','',',','two\r\nrows','é']
    for i in range(24):
        csvdata=io.StringIO(newline='')
        rows=[[rng.choice(values) for _ in range(rng.randrange(1,8))] for j in range(1+i%8)]
        writer=csv.writer(csvdata,lineterminator='\r\n',quoting=(csv.QUOTE_ALL if i%2 else csv.QUOTE_MINIMAL))
        writer.writerows(rows)
        data=csvdata.getvalue().encode()
        cols=len(rows[0]);odd=sum(len(row)!=cols for row in rows)
        yield data,counts(len(rows),cols,odd,data.count(b'\n'))

def media():
    img=(src/'Yolk63.png').read_bytes()
    assert hashlib.sha256(img).hexdigest()=='473f83c78764b85fdc2975a91bffa217d1a9311d6a6d1fba9b8afad7739d9378'
    def png(w,h,b):return ["PNG header","Width in pixels",w,"Height in pixels",h,"Bit depth",b]
    other=["Expected PNG, GIF or a standard PCM WAV header"]
    yield img,png(192,192,8)
    yield b'',["Empty file"]
    for n in (1,5,7,10,12,16,24,32):yield img[:n],other
    for w,h in [(1920,1080),(1,512),(257,55555),(512,48)]:
        yield img[:16]+struct.pack('>IIB',w,h,16)+bytes(8),png(w,h,16)
        for signature in (b'GIF89a',b'GIF87a'):
            yield signature+struct.pack('<HHBBB',w,h,0,0,0),["GIF header","Canvas width",w,"Canvas height",h]
    for rate,ch,depth in [(44100,1,8),(48000,2,16),(192000,8,24),(22050,1,32)]:
        align=ch*depth//8
        header=b'RIFF'+struct.pack('<I',36)+b'WAVEfmt '+struct.pack('<IHHIIHH',16,1,ch,rate,align*rate,align,depth)+b'data'+bytes(4)
        yield header,["PCM WAV header","Channels",ch,"Sample rate in Hz",rate,"Bits per sample",depth,"Audio data bytes",0]
        yield header[:-1],other
        yield header[:20]+b'\x03'+header[21:],other
    yield b'RIFF'+bytes(4)+b'WAVE'+bytes(80),other
    yield b'GIF89a',other
    yield b'<svg></svg>',other

def checks(base):
    results=[]
    for name,mode,func,ext in [('Table','lines',tables,'csv'),('Media','bytes',media,'bin')]:
        code=nu.optimized(nu.compile_text((src/(name+'.nu')).read_text('utf8')))
        n=0
        for i,(data,expect) in enumerate(func()):
            path=base/f'{name}-{i}.{ext}'
            path.write_bytes(data)
            copy=path.with_suffix('.nufile')
            nu_file.pack(path,copy)
            for p in (path,copy):
                rows=[v for part in nu_read.read(code,p,mode) for v in part]
                assert rows==expect,(name,i,rows,expect)
                results.append(dict(reader=name,mode=mode,data=p.name,values=rows))
                n+=1
        print('PASS',name+'.nu',n,'plain or wrapped inputs')
    return results

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as path:checks(Path(path))
