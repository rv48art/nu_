"""Record the immutable project payload in the isolated Linux builder."""
import hashlib
import json
import os
from pathlib import Path
import stat

POLICIES = (
    '/etc/nu-guard/clamd.conf','/etc/nu-guard/freshclam.conf',
    '/etc/systemd/system/nu-guard.socket','/etc/systemd/system/nu-guard@.service',
    '/etc/systemd/system/nu-engine.service','/etc/systemd/system/nu-engine.timer',
    '/etc/systemd/system/nu-watch.service','/etc/systemd/system/nu-scanner.service',
    '/etc/systemd/system/nu-signatures.service','/etc/systemd/system/nu-signatures.timer',
    '/usr/share/nu-os/guard/cisco-talos.gpg',
    '/etc/nu-edition','/etc/nftables.conf','/etc/sysctl.d/70-nu-desktop.conf',
    '/etc/apt/apt.conf.d/60nu-security','/etc/apt/apt.conf.d/90nu-trust',
    '/etc/apt/apt.conf.d/20auto-upgrades','/etc/sudoers.d/70-nu-session',
    '/etc/security/limits.d/70-nu-core.conf','/etc/systemd/system.conf.d/70-nu-core.conf',
    '/etc/systemd/user.conf.d/70-nu-core.conf','/etc/systemd/coredump.conf.d/60-nu.conf',
    '/etc/systemd/journald.conf.d/70-nu-privacy.conf',
    '/etc/systemd/system/apparmor.service.d/nu-live.conf',
    '/etc/NetworkManager/conf.d/70-nu-privacy.conf',
    '/etc/firefox/policies/policies.json','/etc/default/grub.d/60-nu.cfg',
    '/etc/fonts/conf.d/56-nu-mono.conf','/etc/lightdm/lightdm-gtk-greeter.conf.d/60-nu.conf',
    '/etc/lightdm/lightdm.conf.d/60-nu.conf','/etc/initramfs-tools/conf.d/nu-privacy',
    '/usr/share/nu-os/nu-trace.json','/usr/share/nu-os/sources.list',
    '/usr/share/nu-os/services-installed','/usr/share/nu-os/firewall.json',
)
def main():
    if os.getuid()!=0 or not Path('/tmp/nu-build/marker').is_file():
        raise PermissionError('Build this inside the offline guest')
    files = set(map(Path,POLICIES))
    # dpkg includes all project files, including the native worker and bundled fonts.
    for name in Path('/var/lib/dpkg/info/nu-os-workspace.list').read_text('utf8').splitlines():
        p=Path(name)
        if p.is_file():
            files.add(p)
    out={}
    for path in sorted(files):
        s=path.lstat()
        if not (path.is_absolute() and stat.S_ISREG(s.st_mode) and not (s.st_uid or s.st_gid or s.st_mode & 0o022)):
            raise ValueError(f'Unexpected file owner, type or mode for {path}')
        with path.open('rb') as f:
            out[str(path)]={'sha256':hashlib.file_digest(f,'sha256').hexdigest(),
                            'mode':stat.S_IMODE(s.st_mode),'size':s.st_size}
    if len(out)<650:raise ValueError('Incomplete payload')
    dest=Path('/usr/share/nu-os/manifest.json')
    dest.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n',encoding='utf8')
    dest.chmod(0o644)
    print(f'Recorded {len(out)} project files and security policies')
if __name__=='__main__':
    main()
