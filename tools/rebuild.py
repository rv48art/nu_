"""Build nu_ OS from its nu_ programs, authenticated inputs and an isolated Linux guest.

The host accepts a fixed vocabulary from Build.nu. It never evaluates program
output as a command, Python code, a disk name, or an arbitrary file path.
"""
from pathlib import Path
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'.work'
sys.path.insert(0,str(ROOT/'studio'))
import recipes
from recipes import nu


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def execute(name,**arguments):
    raw=nu.compile_text(recipes.source(name),arguments)
    # The host can run VM5 via the standard library alone. Confirm that
    # minimisation does not change any decision before using it.
    encoded=nu.optimized(raw)
    values=nu.execute(encoded)
    if values!=nu.execute(raw):
        raise ValueError(f'Inconsistent output from {name}.nu')
    return values


def plan(edition,threads,memory):
    result=execute('Build',edition=edition,threads=threads,memory=memory)
    if len(result)<3:
        raise ValueError(str(result))
    cores,mem,*steps=result
    if not (type(cores)==int and type(mem)==int and 1<=cores<=6 and 4096<=mem<=6144):
        raise ValueError('Unsafe guest dimensions')
    if steps[:3]!=['verify-inputs','prepare-base','test-language'] or steps[-2:]!=['package-vm','verify-bundle']:
        raise ValueError('Mandatory checks missing')
    editions=[]
    pending=None
    for step in steps[3:-2]:
        if not isinstance(step,str) or not re.fullmatch(r'(assemble|audit) (Open|Hardware)',step):
            raise ValueError('Unrecognised build step')
        op,ed=step.split()
        if op=='assemble':
            if pending or ed in editions:
                raise ValueError('Unexpected assembly order')
            pending=ed
        elif ed!=pending:
            raise ValueError('Image audit out of order')
        else:
            pending=None
            editions.append(ed)
    if pending or set(editions)!=({'Open','Hardware'} if edition=='All' else {edition}):
        raise ValueError('The selected editions must each be assembled and checked')
    return {'threads':cores,'memory':mem,'steps':steps,'editions':editions}


def inspect_image(edition):
    folder=WORK/'iso'/edition
    reports=folder/'reports'
    mode,kernel,name,title,*sources=execute('Edition',edition=edition)
    if not re.fullmatch(r'nu_OS_[0-9.]+-rc[0-9]+_'+edition+r'_amd64\.iso',name):
        raise ValueError('Unexpected image name')
    image=folder/name
    sidecar=(folder/(name+'.sha256')).read_text().split()
    if len(sidecar)!=2 or sidecar[1]!=name:
        raise ValueError('Image checksum file malformed')
    sha=digest(image)
    manifest=[x.split('\t') for x in (reports/'manifest.tsv').read_text('utf8').splitlines()]
    if not all(len(row)==5 for row in manifest):
        raise ValueError('Incomplete package information')
    sections=[row[-1] for row in manifest]
    names={row[0].split(':')[0] for row in manifest}
    required={'nu-os-workspace','linux-image-'+kernel,'xfce4-session','calamares','apparmor','nftables',
              'unattended-upgrades','bubblewrap','firefox-esr','libreoffice-writer','cryptsetup','python3',
              'libreoffice-calc','keepassxc','gcc','git','grub-common','xfce4-terminal'}
    required.update('gimp inkscape krita blender kdenlive audacity godot3 geany ffmpeg nodejs esbuild cmake ninja-build python3-pygame sqlite3'.split())
    if required-names:
        raise ValueError('Missing packages: '+str(sorted(required-names)))
    trace=json.loads((reports/'nu-trace.json').read_text('utf8'))
    programs=set()
    mismatch=0
    for item in trace:
        filename=item['program']
        stem=filename.removesuffix('.nu')
        programs.add(stem)
        mismatch+=int(not item['native_matches_reference'] or
                      digest(recipes.SYSTEM/(stem+'.nu'))!=item['source_sha256'] or
                      filename!=stem+'.nu')
    if programs!=set(recipes.PROGRAMS):
        raise ValueError('Incomplete nu_ trace')
    expected={'uefi.cfg':execute('Boot',loader='grub'),'bios.cfg':execute('Boot',loader='bios'),
              'clamd.conf':execute('Antivirus',mode='scanner'),'freshclam.conf':execute('Antivirus',mode='update'),
              'services-live':execute('Services',installed=0),'services-installed':execute('Services',installed=1),
              'sysctl.conf':execute('Kernel'),'nftables.conf':execute('Firewall'),'sources.list':sources}
    for target in ('apt','sudo','limits'):
        expected['privacy-'+target]=execute('Privacy',target=target)
    for path,lines in expected.items():
        if (reports/path).read_bytes()!=('\n'.join(lines)+'\n').encode():
            raise ValueError('Unexpected configuration in '+path)
    entries=(reports/'boot-entries.txt').read_text()
    facts=dict(edition=edition,packages=len(manifest),firmware=sum(s.startswith('non-free-firmware/') for s in sections),
        foreign=sum(s.startswith(('non-free/','contrib/')) for s in sections),
        programs=len(programs),mismatch=mismatch,bios=int('BIOS  y' in entries),uefi=int('UEFI  y' in entries),
        hybrid=int('MBR isohybrid' in entries and 'GPT' in entries),verified=int(sha==sidecar[0]))
    result=execute('Audit',**facts)
    if result!=['Accept '+edition]:
        raise ValueError(str(result))
    audit={'decision':result[0],'inputs':facts,'sha256':sha,'image':name,'title':title,
           'bytes':image.stat().st_size,'program_evaluations':len(trace)}
    (reports/'audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    print(result[0],name,sha,flush=True)
    return audit


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--edition',choices=('All','Open','Hardware'),default='All')
    parser.add_argument('--inputs',type=Path,default=ROOT.parent/'build-inputs')
    parser.add_argument('--threads',type=int,default=os.cpu_count() or 2,help='total host threads available before reservation')
    parser.add_argument('--memory',type=int,default=4352,help='requested guest RAM in MiB')
    parser.add_argument('--accel',choices=('whpx','tcg'),default='whpx')
    parser.add_argument('--plan',action='store_true',help='show the nu_ plan without launching a build')
    parser.add_argument('--capture-build',action='store_true',help='also compile private, isolated QA launcher')
    args=parser.parse_args()
    args.inputs=args.inputs.resolve()
    os.chdir(ROOT)
    data=plan(args.edition,args.threads,args.memory)
    print('nu_ OS   /   Build.nu',flush=True)
    print(json.dumps(data,indent=2),flush=True)
    if args.plan:
        return
    if os.name!='nt':
        raise SystemExit('The packaged VM builder requires a Windows host. Preview is portable.')
    if not args.inputs.is_dir():
        parser.error('Supply the build-inputs directory from the private release')
    tmp=WORK/'tmp'
    tmp.mkdir(exist_ok=True,parents=True)
    os.environ.update(TEMP=str(tmp),TMP=str(tmp),PYTHONDONTWRITEBYTECODE='1')
    (WORK/'logs').mkdir(exist_ok=True)
    data['plan_sha256']=digest(recipes.SYSTEM/'Build.nu')
    data['inputs']={'edition':args.edition,'threads':args.threads,'memory':args.memory}
    data['accelerator']=args.accel
    data['executions']=[]
    data['images']={}
    def save():
        (WORK/'build.json').write_text(json.dumps(data,indent=2)+'\n')
    def task(tool,*parameters):
        subprocess.run([sys.executable,'-IB','-u',ROOT/'tools'/(tool+'.py'),*parameters],check=True)
    def guest(stage,*dirs):
        pairs=[v for arg in dirs for v in ['--add',*arg]]
        task('builder','build/'+stage+'.sh','--mem',str(data['memory']),'--cpus',str(data['threads']),'--accel',args.accel,*pairs)
    def output(path):
        task('retrieve',path)
    studio_files=tuple((d,d) for d in ('sdk','studio','typography/fonts','shared/auku','oidar/nu'))
    app_tools=(
        ('tools/nu.py','tools/nu.py'),('tools/apphost.py','tools/apphost.py'),
        ('tools/app/Program.java','tools/app/Program.java'),
        ('mobile/src/art/nu/home/Machine.java','tools/app/Machine.java'),
        ('mobile/src/art/nu/home/Nu.java','tools/app/Nu.java'),
        ('files/android/res/drawable/mark.xml','tools/app/mark.xml'),
        ('LICENSE','tools/LICENSE'))
    dest=WORK/'stage'
    for i,step in enumerate(data['steps'],1):
        print(f'\n[{i}/{len(data["steps"])}] {step}',flush=True)
        record={'step':step,'utc':dt.datetime.now(dt.timezone.utc).isoformat(),'status':'started'}
        data['executions'].append(record)
        save()
        start=time.monotonic()
        try:
            op,_,ed=step.partition(' ')
            if op=='verify-inputs':
                task('test_host')
                task('bootstrap','--inputs',args.inputs)
                task('prepare_games',args.inputs/'games','Linux','--dest',WORK/'games')
            elif op=='prepare-base':
                guest('prepare',('.work/debs','debs'))
            elif op=='test-language':
                # Compile and test the text-only workers once per build. Their
                # pinned output stays on the private guest volume for both ISOs.
                models=args.inputs/'models'
                if not models.is_dir():
                    models=WORK/'models'
                guest('assistant',('desktop','desktop'),(models,'models'))
                output('.work/qa')
                guest('qa-sdk',*studio_files)
                output('.work/qa')
                results=(WORK/'qa/sdk-tests.log').read_text('utf8',errors='replace')
                if len(re.findall(r'^OK(\s+\(skipped=\d+\))?$',results,re.M))<2 or '84 symbol examples passed on Python and native C' not in results:
                    raise ValueError('Incomplete tests')
            elif op=='assemble':
                guest('assemble',('build/'+ed,'edition'),('.work/guard','guard'),('.work/games','games'),*app_tools,*studio_files,*((d,d) for d in ('build','overlay','boot','desktop')))
                output('.work/iso/'+ed)
                shutil.copyfile(WORK/'vm/assemble.log',WORK/'logs'/(ed+'-assemble.log'))
            elif op=='audit':
                data['images'][ed]=inspect_image(ed)
            elif op=='package-vm':
                if set(data['images'])!=set(data['editions']):
                    raise ValueError('Missing image audit')
                task('sources','--editions',*data['editions'])
                task('package_vm','--images',*data['editions'],*(['--qa'] if args.capture_build else []))
            elif op=='verify-bundle':
                if not (dest/'Start nu_ OS.exe').is_file():
                    raise ValueError('Missing launcher')
                for item in data['images'].values():
                    if digest(dest/'images'/item['image'])!=item['sha256']:
                        raise ValueError('Staged image differs from the audited image')
                data['launcher_sha256']=digest(dest/'Start nu_ OS.exe')
                data['launcher_sources']={p.name:digest(p) for p in (ROOT/'launcher').iterdir() if p.is_file()}
            else:
                raise ValueError('Unsupported build operation')
        except BaseException:
            record['status']='failed'
            raise
        else:
            record['status']='passed'
        finally:
            record['seconds']=round(time.monotonic()-start,2)
            save()
    print('Ready in',dest)


if __name__=='__main__':
    main()
