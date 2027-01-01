"""Rebuild both architectures on Debian, preserving every unrelated file."""
from pathlib import Path
import hashlib,sys,stat,json,shutil,os
arch,=sys.argv[1:]
assert arch in ('amd64','arm64') and Path.cwd()==Path('/run/nu/nu-'+arch)
old=Path('usr/lib/nu-os')
payload=Path('/run/nu')
inbox=payload/'new'
guard=old/'guard-lts'
def hashes():
    return {f.relative_to(old).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(old.rglob('*'))
            if f.is_file() and f!=old/'manifest.json'}
def put(key,dest,mode=0o644):
    f=inbox/key
    assert f.resolve()==f and f.is_file() and dest.resolve().is_relative_to(Path.cwd())
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(f,dest)
    dest.chmod(mode)
    assert f.read_bytes()==dest.read_bytes()
    if dest.suffix=='.py' or dest.name=='nu-guard':compile(dest.read_bytes(),str(dest),'exec')
h0=json.loads((old/'manifest.json').read_bytes())
stored=hashes()
weights={'assistant/ggml-tiny.bin','assistant/Qwen3-0.6B-Q8_0.gguf'}
assert set(h0)-set(stored)==weights and len(h0)>650
assert all(v==h0[k] for k,v in stored.items())
before=Path('DEBIAN/control').read_text()
assert 'nu-auku-data (= 2.1~rc1-1)' in before and not guard.exists()
assert {t.name for t in Path('DEBIAN').iterdir()}=={'control','md5sums'}
changes=[]
for line in before.splitlines():
    if line.startswith('Version: '):line='Version: 2.1~rc2-1'
    if line.startswith('Installed-Size: '):continue
    if line.startswith('Depends: '):
        names=[z.strip().split()[0] for z in line[9:].split(',')]
        for dep in ('gpgv','curl','init-system-helpers','util-linux','ca-certificates','libc-bin'):
            if dep not in names:line+=', '+dep
    changes.append(line)
Path('DEBIAN/control').write_text('\n'.join(changes)+'\n')
for item in ('postinst','prerm','postrm'):put(item,Path('DEBIAN')/item,0o755)
for item in ('cisco-talos.gpg','capsule.py','refresh.py','guard_lts.py','Select.nu'):put(item,guard/item)
for name in ('bin/clamscan','bin/sigtool','lib/libclamav.so.12','lib/libclammspack.so.0','engine.json'):
    put(arch+'/'+name,guard/'seed'/name,0o755 if name.startswith('bin/') else 0o644)
for kind in ('service','timer'):
    n='nu-guard-engine.'+kind
    put(n,Path('usr/lib/systemd/system')/n)
put('nu-guard',Path('usr/bin/nu-guard'),0o755)
put('GuardStatus.nu',old/'studio/System/GuardStatus.nu')
put('ClamAV.md',Path('usr/share/doc/nu-os-desktop/ClamAV.md'))
# Align the desktop, command help and offline guide with the installed branch.
# Only exact strings from the verified RC1 package may be changed.
def text_update(name,pattern,replacement):
    f=Path(name)
    assert f.resolve().is_relative_to(Path.cwd()) and f.is_file() and f.stat().st_nlink==1
    data=f.read_bytes()
    assert data.count(pattern.encode())==1 and replacement.encode() not in data,(name,pattern)
    out=data.replace(pattern.encode(),replacement.encode())
    if f.suffix=='.py':compile(out,name,'exec')
    f.write_bytes(out)
for item in ('usr/bin/nu_','usr/lib/nu-os/studio/desktop.py','usr/lib/nu-os/studio/system_info.py',
             'usr/share/doc/nu-os/copyright','usr/share/doc/nu-os/index.html'):
    text_update(item,'2.1 RC1','2.1 RC2')
text_update('usr/lib/nu-os/studio/desktop.py',
    'Run nu-verify in Terminal for a local check. On an installed system, run sudo nu-verify --strict for administrator checks.',
    'Run nu_ verify in Terminal to check installed files. Run nu_ guard to see engine and definition dates.')
text_update('usr/lib/nu-os/studio/guard_panel.py',
    'Choose files to scan on demand. FreshClam checks definitions online. Debian security updates supply new engine packages.',
    'Scans run on demand. FreshClam updates definitions. Guard checks for signed ClamAV 1.4 LTS updates every day.')
text_update('usr/share/doc/nu-os/index.html',
    'FreshClam handles signature updates. Use Debian security updates for the engine.',
    'FreshClam updates definitions. Guard checks for signed ClamAV 1.4 LTS engine updates daily. Keep Debian security updates enabled for system software, including FreshClam.')
h=hashes()
assert {k for k in stored if h[k]!=stored[k]}=={'studio/System/GuardStatus.nu','studio/desktop.py','studio/system_info.py','studio/guard_panel.py'}
assert len(h)==len(stored)+10
for k in sorted(weights):h[k]=h0[k]
(old/'manifest.json').write_text(json.dumps(h,indent=2)+'\n')
print(arch,'verified reference',len(h0),'new',len(h))
