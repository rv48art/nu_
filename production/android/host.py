"""Inspect an Android build directory without modifying it or contacting any device."""
from pathlib import Path
import argparse,ctypes,hashlib,json,os,platform,re,shutil,struct,sys
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
import nu_rules,unpack_kit as kit
from verify_inputs import digest,require,emit

GB=10**9
def capacity():
    if sys.platform=='linux':
        text=Path('/proc/meminfo').read_text('ascii')
        ram=int(re.search(r'^MemTotal:\s+([0-9]+) kB$',text,re.M)[1])*1024
        # Container limits can be stricter than the virtualized memory report.
        for f in (Path('/sys/fs/cgroup/memory.max'),Path('/sys/fs/cgroup/memory/memory.limit_in_bytes')):
            if f.is_file():
                value=f.read_text('ascii').strip()
                if value.isdigit():ram=min(ram,int(value))
        return ram
    if sys.platform=='win32':
        count=ctypes.c_ulonglong()
        if ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(count)):return count.value*1024
    return 0
def platform_ok():
    name,v=platform.libc_ver()
    result=re.match(r'([0-9]+)[.]([0-9]+)',v)
    return bool(sys.platform=='linux'and platform.machine().lower()=='x86_64'and struct.calcsize('P')==8 and
        name=='glibc'and result and tuple(map(int,result.groups()))>=(2,17))
def thresholds(checked,layer,same,payload=kit.TOTAL):
    base=(0 if checked else 250*GB)+(0 if layer else payload)
    build=150*GB
    return (base+build,0)if same else (base,build)
def physical(path,kind):
    return path.resolve()==path and (path.is_dir() if kind=='directory'else path.is_file())
def product(path,tree):
    if path is None:return False
    source=path.absolute()
    require(source.is_relative_to(tree)and physical(source,'file')and source.suffix=='.mk'and
        source.stat().st_size<=2**20,'Select the board product makefile within this checkout')
    content=source.read_text('utf-8').replace('\\\n',' ')
    return bool(re.search(r'(?m)^\s*\$\(call\s+inherit-product\s*,\s*vendor/nu_os/phone/full[.]mk\s*\)\s*(?:#.*)?$',content))
def installed(tree,table=None):
    if table is None:table=kit.book()
    top=tree/kit.ROOT
    if not os.path.lexists(top):return False
    require(physical(top,'directory'),'The board path must be a physical directory')
    seen=set()
    for f in top.rglob('*'):
        require(f.resolve()==f and not f.is_symlink(),'Unexpected alias in board directory')
        if f.is_dir():continue
        rel=f.relative_to(top).as_posix()
        require(f.is_file()and rel in table and f.stat().st_size==table[rel]['bytes'],'Review the board directory before reuse')
        require(digest(f)==table[rel]['sha256'],'Changed board input '+rel)
        seen.add(rel)
    require(seen==set(table),'The existing board layer is incomplete')
    return True
def run(tree,out,make,touch=None,controls=None):
    require(physical(tree,'directory')and physical(out,'directory'),'Use physical source and output roots')
    checked=all(physical(tree/f,'file')for f in ('build/envsetup.sh','build/make/core/main.mk','build/soong/soong_ui.bash'))
    require(touch is None or controls is None,'Select a single build profile')
    table=kit.book()
    profile=kit.PROFILE
    if controls is not None:
        play=kit.controls_module()
        changes=play.supplement(controls,table)
        play.install(controls,changes,None)
        table.update(changes)
        profile=play.PROFILE
    if touch is not None:
        profile=kit.TOUCH
        changes=kit.supplement(touch,table)
        kit.install_changes(touch,changes,None)
        table.update(changes)
    layer=installed(tree,table)
    root_free=shutil.disk_usage(tree).free
    output_free=shutil.disk_usage(out).free
    same=tree.stat().st_dev==out.stat().st_dev
    root_needed,out_needed=thresholds(checked,layer,same,sum(o['bytes'] for o in table.values()))
    ram=capacity()
    facts=dict(workstation=platform_ok(),memory=ram>=64*GB,
        storage=root_free>=root_needed and output_free>=out_needed,checkout=checked,layer=layer,product=product(make,tree))
    decision=nu_rules.decide('android/Host',**facts)
    return dict(decision=decision,checks=facts,memory_bytes=ram,tree_free_bytes=root_free,
        output_free_bytes=output_free,same_device=same,source_minimum_bytes=root_needed,output_minimum_bytes=out_needed,
        profile=profile,firmware_created=False,device_accessed=False,production_approved=False)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--tree',required=True,type=Path,help='Existing checkout root or directory for a new checkout')
    p.add_argument('--output-volume',type=Path,help='Existing directory on the build output disk')
    p.add_argument('--product',type=Path,help='Makefile that directly inherits full.mk')
    p.add_argument('--receipt',type=Path)
    profiles=p.add_mutually_exclusive_group()
    profiles.add_argument('--controls',type=Path,help='Select Board/Controls for NU17BOARD38-4P')
    profiles.add_argument('--touch',type=Path,help='Select the alternative Board/Touch directory for NU17BOARD38-4T')
    args=p.parse_args()
    result=run(args.tree.absolute(),(args.output_volume or args.tree).absolute(),args.product,
               args.touch.absolute()if args.touch else None,args.controls.absolute()if args.controls else None)
    print(json.dumps(result,indent=2))
    if args.receipt:
        out=args.receipt.absolute()
        require(out.suffix=='.json'and not out.is_relative_to(args.tree.absolute()),'New JSON receipt outside the build tree')
        print(emit(out,result))
    sys.exit(0 if result['decision']=='review-board' else 2)
