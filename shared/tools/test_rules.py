# SPDX-License-Identifier: GPL-3.0-or-later
"""Prove the shipped nu_ rules agree on desktop and Android. No device or network access."""
from pathlib import Path
import sys, itertools, tempfile, subprocess, base64, os, argparse
BASE=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(BASE/'sdk'))
import nu_language as nu

def cases():
 for a,f,e,u,p in itertools.product(range(2),repeat=5):
    yield 'Protection',dict(alert=a,feed_ok=f,engine_ok=e,automatic=u,partial=p),3 if a else 1 if not f or not e else 2 if not u else 4 if p else 0
 for a,c,b in itertools.product(range(2),repeat=3):
    for old,new in itertools.product([-1,0,500001,500002,1000000,500001001],repeat=2):
        yield 'Engine',dict(authentic=a,compatible=c,active=old,offered=new,bootstrap=b),2 if not a or not c or old<0 or new<old else 1 if new>old or b else 0
 for f,e in itertools.product(range(2),repeat=2):
    for period in (7200,14400,21600):
        for age in (-1,0,period-1,period,period+1):
            for delay in (14400,86400):
             for patch in (-1,0,delay-1,delay,delay+1):
                yield 'NextCheck',dict(feed_enabled=f,feed_age=age,feed_interval=period,engine_enabled=e,engine_age=patch,engine_interval=delay),(1 if f and (age<0 or age>=period) else 0)+(2 if e and (patch<0 or patch>=delay) else 0)
 for r,e,p in itertools.product(range(2),repeat=3):
    for n in (-1,0,1,128,299,300,301,100000):
        yield 'WebScope',dict(requested=r,enabled=e,private=p,length=n),0 if not r or not e else 2 if p or not 1<=n<=300 else 1

 for e,s,m in itertools.product(range(2),repeat=3):
    for relevant in (-1,0,1,3,200):
        yield 'Excerpt',dict(eligible=e,overlap=relevant,sentence=s,chosen=m),0 if not e else 1+int(relevant>0)+s+m

 for detail,ref,exact in itertools.product(range(2),repeat=3):
    for score,pct in itertools.product([-1,0,1,2,3,4,5],[-1,0,39,40,69,70,100,101]):
        expected=0 if score<1 or score>4 or pct<40 or pct>100 else score+3*int(pct>=70)+detail*(2+5*ref+10*exact)
        yield 'Rank',dict(excerpt=score,percent=pct,detail=detail,reference=ref,exact=exact),expected

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--jdk',type=Path)
 parser.add_argument('--work',type=Path)
 cfg=parser.parse_args()
 rows=[]
 for name,args,expected in cases():
    source=(BASE/'shared/policies'/(name+'.nu')).read_text('utf8')
    code=nu.compile_text(source,args)
    glyphs=nu.notation(source)
    if nu.compile_text(glyphs,args)!=code or nu.execute(code)!=[expected]:
        raise ValueError((name,args,expected))
    rows.append('\t'.join([name,','.join(f'{k}={v}' for k,v in args.items()),base64.b64encode(code).decode('ascii'),str(expected)]))
 print('PASS  Desktop policies,',len(rows),'expected decisions in words and symbols')
 if cfg.jdk:
    if not cfg.work or not cfg.work.is_dir():raise ValueError('Specify a scratch directory')
    java=cfg.jdk.resolve()/'bin'
    with tempfile.TemporaryDirectory(prefix='nu-rules-',dir=cfg.work) as tmp:
        tmp=Path(tmp).resolve()
        records=tmp/'cases.tsv'
        records.write_text('\n'.join(rows)+'\n','ascii')
        mobile=BASE/'mobile'
        code=mobile/'src/art/nu/home'
        def run(tool,*args):
            ext='.exe' if os.name=='nt' else ''
            subprocess.run([java/(tool+ext),*args],check=True,cwd=tmp,timeout=140)
        run('javac','--release','8','-proc:none','-encoding','UTF-8','-d',tmp,
            code/'Nu.java',code/'Machine.java',Path(__file__).with_name('RuleCheck.java').resolve())
        run('java','-Xmx192m','-cp',tmp,'RuleCheck',mobile/'assets/tokens.txt',BASE/'shared/policies',records)

if __name__=='__main__':main()
