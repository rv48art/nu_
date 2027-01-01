# SPDX-License-Identifier: GPL-3.0-or-later
"""Prove quick.c against the canonical toolchain. Use a NU_COMPARISON executable."""
from pathlib import Path
import hashlib, os, random, subprocess, sys, tempfile
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'sdk'))
import nu_language as nu

def test(exe,workspace):
    totals=[0,0,0,0]
    with tempfile.TemporaryDirectory(dir=workspace,prefix='nu-compare-') as name:
        program=Path(name)/'Program.nu'
        def compare(value):
            if isinstance(value,str):value=value.encode()
            program.write_bytes(value)
            try:
                source=value.decode('utf-8-sig')
                expected=nu.compile_text(source)
            except Exception:
                p=subprocess.run([exe,program,'--native'],capture_output=True,timeout=10)
                assert p.returncode==75 and not p.stdout,(p.returncode,value[:60])
                totals[3]+=1;return
            for i,(op,body) in enumerate((('--native',expected),('--words',nu.notation(source,False).encode()),('--symbols',nu.notation(source,True).encode()))):
                p=subprocess.run([exe,program,op],capture_output=True,timeout=10)
                if p.returncode==75:
                    assert not p.stdout
                    totals[2]+=1
                    continue
                assert not p.returncode and p.stdout==body,(i,op,source[:96],p.returncode,len(p.stdout),len(body),p.stdout[:70],body[:70],p.stderr[:100])
                totals[0 if not i else 1]+=1
        spellings=[]
        for w,i in nu.TOKENS.items():
            suffix=' 7' if i in (1,2,3,16) else ' end' if i in (12,13,14) else ''
            spellings.append('  '+w+suffix+'  \t')
        compare('\n'.join(spellings)+'\nend:\nhalt\n')
        for f in sorted((ROOT/'portal/programs').glob('*.nu')):
            source=f.read_text('utf8')
            compare(source);compare(nu.notation(source))
        rng=random.Random(437)
        for i in range(96):
            items=['# Example  '+'عربي 한글 नमस्ते 🙂', 'head:','push "nu_ 你好"','push 6','push 7','mul','print']
            for j in range(8+i%33):
                items.append(rng.choice(['\tpush '+str(rng.randrange(-(2**63-1),2**63)),'push '+str(rng.randrange(-2048,2048)),'push '+str(rng.uniform(-1e15,1e15)),'push "αβ\\\\γ\\t☺\\\"\\n"','push ""','push "stack"','push 0','push -0.0','load 4095','store 27','jump head','call end','jz guarded','relu\nsquare','square\nsqrt','sum3\nrelu','dot3\nrelu','array_mean\nrelu',rng.choice(spellings)]))
            items+=['square','guarded:','sqrt','end:','halt']
            source='\n'.join(items)+('\n' if i%2 else '')
            compare(nu.notation(source) if i%3==0 else source)
        for source in ['','push','\0','halt\0','push 01','print 1','store -1','array 4097','load 4096','jump missing','jump last\nlast:','same:\nsame:\nhalt','push "oops','push "one" "two"','push -9223372036854775808','push 9223372036854775808','push NaN','push 1e50000','call','+','push true','push null','push 00.2','push +1','push 0x11','push "bad\\v"','push "\\u0000"','push "'+'n'*4097+'"','push 01.0', 'push 6\n# @input test\nprint',b'push "\xed\xa0\x80"',b'push "\x80"',b'\xf5',b'\x80\xc0',b'\xc1',b'\xf0\xbf']:
            compare(source)
        for source in ['# @input who\npush "you"\nprint\nhalt\n','push "\\u0394"\nprint\nhalt','halt\r\n','push 11\n'*4097,'push 19\n# @input value\npush 4\nprint\nhalt']:
            compare(source)
    assert totals[0]>=100 and totals[1]>=200 and totals[2]>=12 and totals[3]>=30,totals
    print("PASS  exact bytecode %d, exact notation %d, delegated %d, rejected %d"%tuple(totals))
    print("Vocabulary",len(nu.TOKENS),"spellings",len(nu.BY_ID),"operations",len(nu.cc._PAIRS),"fusion rules")
if __name__=="__main__":test(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
