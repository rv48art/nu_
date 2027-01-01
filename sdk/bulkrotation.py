"""Migrate explicitly selected HPV1 archives into a new private directory."""
import argparse, getpass, json, os, stat
from pathlib import Path
import rotation, patternkey

def migrate(sources, destination, old_key, new_key):
    if len(old_key)!=32 or len(new_key)!=32 or old_key==new_key:
        raise ValueError('distinct 256-bit keys required')
    paths=[Path(p) for p in sources]
    if not paths or len(paths)>10000: raise ValueError('invalid batch size')
    names=[p.name for p in paths]
    if len(set(n.casefold() for n in names))!=len(names) or any(n in ('','.', '..','migration.json') for n in names):
        raise ValueError('conflicting archive names')
    for p in paths:
        if not stat.S_ISREG(p.lstat().st_mode): raise ValueError('regular source required')
    dest=Path(destination); dest.mkdir(mode=0o700)
    results=[]
    for p in paths:
        try:
            rotation.rotate(p,dest/p.name,old_key,new_key)
            results.append({'archive':p.name,'status':'verified'})
        except Exception as e:
            results.append({'archive':p.name,'status':'failed','error':type(e).__name__})
    report={'complete':all(r['status']=='verified' for r in results),'results':results}
    patternkey.write_new(dest/'migration.json',json.dumps(report,ensure_ascii=False,indent=2).encode())
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('old_credential'); p.add_argument('new_credential'); p.add_argument('destination'); p.add_argument('sources',nargs='+'); a=p.parse_args()
    old=patternkey.unwrap(patternkey.load(a.old_credential),getpass.getpass('Old password: '))
    new=patternkey.unwrap(patternkey.load(a.new_credential),getpass.getpass('New password: '))
    report=migrate(a.sources,a.destination,old,new)
    print(json.dumps(report,ensure_ascii=False)); return 0 if report['complete'] else 1
if __name__=='__main__': raise SystemExit(main())
