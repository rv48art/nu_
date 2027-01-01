# SPDX-License-Identifier: GPL-3.0-or-later
"""Test Compare.nu in the standalone language runtime and check page permissions."""
import base64,hashlib,io,re,tempfile,sys
from pathlib import Path
src=Path(__file__).resolve().parent
sys.path.insert(0,str(src))
from build import nu,nu_file,build,source
import nu_read

def main():
    page=build().decode('utf8')
    for section in ('script','style'):
        single=re.findall('<'+section+'>(.*?)</'+section+'>',page,re.S)
        assert len(single)==1
        tag=base64.b64encode(hashlib.sha256(single[0].encode()).digest()).decode('ascii')
        assert section+"-src 'sha256-"+tag+"'" in page
    assert "connect-src 'none'" in page and 'http-equiv="Content-Security-Policy"' in page
    with tempfile.TemporaryDirectory() as tmp:
        a,b,c=[Path(tmp)/s for s in ('Left.txt','Right.txt','Right.nufile')]
        def run(a,b):
            args=nu_read.bind(['left='+str(a),'right='+str(b)],{})
            return nu.execute(nu.optimized(nu.compile_text(source('Compare.nu'),args)))
        for s in ('','0','one\r\ntwo','\ufefftext','🟢 λ café','red\n"quoted"\nprint\nhalt\n','b'*4096):
            raw=s.encode('utf8');a.write_bytes(raw);b.write_bytes(raw)
            with c.open('wb') as f:nu_file.encode(io.BytesIO(raw),f,b.name,len(raw))
            assert run(a,b)==run(a,c)==['Same contents']
            b.write_bytes(b'other')
            assert run(b,c)==['Different contents']
        for bad in (b'a'*4097,b'x\0',b'\xff'):
            a.write_bytes(bad)
            try:run(a,b)
            except ValueError:pass
            else:raise AssertionError('unsafe text')
        a.write_bytes(b'x')
        c.write_bytes(c.read_bytes()[:-1])
        try:run(a,c)
        except (ValueError,EOFError):pass
        else:raise AssertionError('damaged container')
    print("PASS 21 nu_ text comparisons, 4 expected refusals and offline CSP")
if __name__=='__main__':main()
