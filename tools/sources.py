"""Map the installed binaries to exact Debian source archives, offline.

Only --fetch contacts the Debian mirrors. Run bootstrap.py first to authenticate
the saved package and source indexes. The original source for nu-os-workspace
is the local project.
"""
from pathlib import Path
import argparse
import hashlib
import json
import lzma
import re
import subprocess
import sys
import os

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'.work'
DATA=WORK/'downloads'
SOURCES=[('src.main','deb','debian'),('src.sec','trixie.sec','debian-security')]


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def stanzas(file):
    with lzma.open(file,'rt',encoding='utf8') as fp:
        lines=[]
        for line in fp:
            if line=='\n':
                if lines:yield ''.join(lines)
                lines=[]
            else:
                lines.append(line)
        if lines:yield ''.join(lines)


def index(wanted):
    result={}
    for name,release,mirror in SOURCES:
        for area in ('main','non-free-firmware'):
            file=DATA/(name+('.fw' if area!='main' else ''))
            signed=(DATA/release).read_text('utf8')
            if not re.search(r'^ '+digest(file)+r' +'+str(file.stat().st_size)+r' '+area+'/source/Sources.xz$',signed,re.M):
                raise ValueError('Source index differs from InRelease')
            for doc in stanzas(file):
                pkg=doc.split('Package: ',1)[1].splitlines()[0]
                ver=doc.split('\nVersion: ',1)[1].splitlines()[0]
                key=(pkg,ver)
                if key not in wanted or key in result:continue
                folder=doc.split('\nDirectory: ',1)[1].splitlines()[0]
                items=[]
                for line in doc.split('\nChecksums-Sha256:\n',1)[1].splitlines():
                    if not line.startswith(' '):break
                    sha,size,part=line.strip().split()
                    if not re.fullmatch(r'[a-z0-9][A-Za-z0-9.~+_-]+',part) or not re.fullmatch(r'[a-f0-9]{64}',sha):
                        raise ValueError('Source filename or hash')
                    items.append({'file':part,'url':'https://deb.debian.org/'+mirror+'/'+folder+'/'+part,
                                  'size':int(size),'sha256':sha})
                if not any(j['file'].endswith('.dsc') for j in items):
                    raise ValueError('Missing source description')
                result[key]={'source':pkg,'version':ver,'component':area,'index':file.name,'files':items}
    if wanted-set(result):
        raise ValueError('Missing sources: '+repr(sorted(wanted-set(result))[:12]))
    return result


def generate(editions, reports=None):
    counts={}
    for ed in editions:
        rows=((reports/ed/'manifest.tsv') if reports else WORK/'iso'/ed/'reports/manifest.tsv').read_text('utf8').splitlines()
        for row in rows:
            pkg,ver,src,revision,section=row.split('\t')
            if src=='nu-os-workspace':continue
            counts.setdefault((src,revision),{}).setdefault(ed,[]).append(pkg)
        pool=(reports/ed/'installer.Packages') if reports else WORK/'iso'/ed/'reports/installer.Packages'
        for doc in pool.read_text('utf8').strip().split('\n\n'):
            item=dict(l.split(': ',1) for l in doc.splitlines() if ': ' in l and not l.startswith(' '))
            pkg=item['Package']
            src=item.get('Source',pkg).split()
            ver=src[1].strip('()') if len(src)>1 else item['Version']
            counts.setdefault((src[0],ver),{}).setdefault(ed+' installer',[]).append(pkg)
    # OVMF is an extra build dependency of the Windows VM kit.
    ovmf=next(j for j in json.loads((ROOT/'build/packages.lock.json').read_text()) if j['name']=='ovmf')
    counts.setdefault(('edk2',ovmf['version']),{})['Windows VM']=['ovmf']
    records=index(set(counts))
    out=[]
    for key in sorted(counts):
        out.append({**records[key],'binaries':counts[key]})
    dest=WORK/'sources.json'
    dest.write_text(json.dumps(out,indent=2)+'\n',encoding='utf8')
    sizes={j['sha256']:j['size'] for d in out for j in d['files']}
    print('Recorded',len(out),'Debian source versions,',len(sizes),'distinct files,',sum(sizes.values()),'bytes')
    return out


def fetch_one(item):
    file=WORK/'archives'/item['sha256'][:2]/item['file']
    file.parent.mkdir(parents=True,exist_ok=True)
    if file.exists():
        if digest(file)==item['sha256']:return file
        raise FileExistsError('Wrong content at '+str(file))
    part=file.with_name(file.name+'.partial')
    subprocess.run(['curl.exe' if os.name=='nt' else 'curl','--proto','=https','--proto-redir','=https',
                    '--connect-timeout','20','--max-time','1200','--retry','2','-fsSL',item['url'],'-o',part],check=True)
    if part.stat().st_size!=item['size'] or digest(part)!=item['sha256']:
        raise ValueError('Archive differs from the signed source index: '+file.name)
    part.rename(file)
    return file


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--editions',nargs='+',choices=['Open','Hardware'],default=['Open','Hardware'])
    parser.add_argument('--fetch',nargs='+',metavar='SOURCE',help='fetch named sources or the explicit keyword ALL')
    parser.add_argument('--inputs',type=Path,help='verified build-inputs directory instead of .work')
    parser.add_argument('--reports',type=Path,help='release reports directory instead of .work/iso')
    args=parser.parse_args()
    global DATA
    if args.inputs: DATA=args.inputs.resolve()/'downloads'
    WORK.mkdir(exist_ok=True,parents=True)
    records=generate(args.editions,args.reports)
    if args.fetch:
        requested=set(args.fetch)
        if 'ALL' not in requested and requested-{x['source'] for x in records}:
            raise ValueError('Unknown source package '+repr(sorted(requested-{x['source'] for x in records})))
        for d in records:
            if 'ALL' in requested or d['source'] in requested:
                for part in d['files']:
                    print(fetch_one(part),flush=True)


if __name__=='__main__':
    main()
