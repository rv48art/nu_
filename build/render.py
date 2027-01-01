"""Render the fixed OS inputs in a disposable build guest under an unprivileged account."""
from pathlib import Path
import hashlib
import json
import math
import os
import re
import sys

APP=Path('/tmp/nu-build/app/usr/lib/nu-os')
OUT=Path('/tmp/nu-build/generated')
sys.path.insert(0,str(APP/'studio'))
import recipes
from recipes import nu

trace=[]

def evaluate(name,**inputs):
    source=recipes.source(name)
    raw=nu.compile_text(source,inputs)
    blob=nu.optimized(raw)
    expected=nu.execute(raw)
    values=nu.execute(blob,True)
    if len(expected)!=len(values):
        raise ValueError(name+' output length')
    for a,b in zip(expected,values,strict=True):
        if type(a)==float:
            if not math.isclose(a,float(b),abs_tol=1e-8,rel_tol=1e-10):
                raise ValueError(name+' numeric mismatch')
        elif str(a)!=b:
            raise ValueError(name+' output mismatch')
    trace.append({'program':name+'.nu','inputs':inputs,'source_sha256':hashlib.sha256(source.encode()).hexdigest(),
                  'vm_bytes':len(raw),'optimised_bytes':len(blob),'outputs':len(values),
                  'native_matches_reference':True})
    # Configuration files come from the compiled C worker.
    return [float(v) if type(a)==float else v for a,v in zip(expected,values,strict=True)]


def write(name,strings):
    if any(not isinstance(s,str) or '\n' in s or '\r' in s or '\0' in s for s in strings):
        raise ValueError('Invalid output for '+name)
    (OUT/name).write_text('\n'.join(strings)+'\n',encoding='utf8')


def generate(edition):
    if os.getuid()==0 or not Path('/tmp/nu-build/marker').is_file():
        raise PermissionError('Use the isolated guest builder')
    if edition not in ('Open','Hardware'):
        raise ValueError('Edition')
    policy,kernel,filename,title,*sources=evaluate('Edition',edition=edition)
    if policy!={'Open':'remove-firmware','Hardware':'keep-firmware'}[edition]:
        raise ValueError('Unexpected firmware profile')
    if len(sources)!=3 or not all(s.startswith('deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] https://deb.debian.org/') for s in sources):
        raise ValueError('Unexpected package sources')
    if any(('non-free-firmware' in s)!=(edition=='Hardware') for s in sources):
        raise ValueError('Firmware repository mismatch')
    if not re.fullmatch(r'[0-9][a-zA-Z0-9.+-]+-amd64',kernel) or not Path('/boot','vmlinuz-'+kernel).is_file():
        raise ValueError('Kernel not installed')
    if not re.fullmatch('nu_OS_[0-9.]+-(?:rc|RC)[0-9]+_'+edition+'_amd64.iso',filename):
        raise ValueError('Invalid image name')
    write('firmware',[policy])
    write('kernel',[kernel])
    write('filename',[filename])
    write('label',[title])
    write('sources.list',sources)
    write('nftables.conf',evaluate('Firewall'))
    write('sysctl.conf',evaluate('Kernel'))
    for profile in ('sudo','apt','limits'):
        write('privacy-'+profile,evaluate('Privacy',target=profile))
    for mode,name in [('scanner','clamd.conf'),('update','freshclam.conf')]:
        write(name,evaluate('Antivirus',mode=mode))
    evaluate('Antivirus',mode='status',running=1,watching=1,automatic=1,current=1,engine=1)
    evaluate('Guard',live=1)
    evaluate('Guard',live=0,filter_active=1,profiles=1,boot_verified=1,disk_private=1,
             swap_private=1,updates_enabled=1,indexes_fresh=1,restart_clear=1,antivirus=1)
    write('uefi.cfg',evaluate('Boot',loader='grub'))
    write('bios.cfg',evaluate('Boot',loader='bios'))
    for installed,suffix in [(0,'live'),(1,'installed')]:
        units=evaluate('Services',installed=installed)
        if not all(re.fullmatch(r'(enable|disable) [A-Za-z0-9-]+\.(service|timer|socket|path)',u) for u in units):
            raise ValueError('Service declaration')
        write('services-'+suffix,units)
        evaluate('Workspace',live=1-installed)
        evaluate('Health',live=1-installed)
    evaluate('Build',edition=edition)
    evaluate('Audit',edition=edition)
    (OUT/'curves.json').write_text(json.dumps(recipes.weave(evaluate),separators=(',',':')))
    (OUT/'nu-trace.json').write_text(json.dumps(trace,indent=2)+'\n')
    print(f'{len(trace)} nu_ evaluations checked against native output. Profile {edition}, image {filename}.')


if __name__=='__main__':
    generate(sys.argv[1])
