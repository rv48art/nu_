"""Read local status for the desktop and CLI. Never run privileged commands."""
import json
from pathlib import Path
import platform
import subprocess
import sys

LIVE = Path('/run/live/medium/live/filesystem.squashfs').is_file()
VERSION = '2.0 RC4'
RELEASE = Path('/etc/nu-edition')


def output(*argv):
    try:
        p = subprocess.run(argv, capture_output=True, timeout=2, text=True, errors='replace')
        if p.stdout.strip():
            return p.stdout.strip()
        if argv[0]=='mokutil' and p.stderr.strip():
            return p.stderr.strip()
        return 'Unavailable'
    except (OSError, subprocess.SubprocessError):
        return 'Unavailable'


def read(path, fallback='Unavailable'):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return fallback


def secure_boot():
    if not Path('/sys/firmware/efi').is_dir():
        return 'Legacy BIOS'
    try:
        raw = next(Path('/sys/firmware/efi/efivars').glob('SecureBoot-*')).read_bytes()
        return {0: 'Off', 1: 'On'}.get(raw[4], 'Unknown')
    except (OSError, IndexError, StopIteration):
        state = output('mokutil', '--sb-state')
        if 'SecureBoot enabled' in state:
            return 'On'
        if 'SecureBoot disabled' in state:
            return 'Off'
        if "doesn't support Secure Boot" in state or 'not supported' in state:
            return 'UEFI · Unsupported'
        return 'UEFI · Unknown'


def filesystem():
    if LIVE:
        return 'Temporary overlay'
    kind = output('findmnt','-n','-o','FSTYPE','/')
    src = output('findmnt','-n','-o','SOURCE','/').split('[',1)[0]
    if src.startswith('/dev/'):
        chain = output('lsblk','-sno','TYPE,FSTYPE','--',src).split()
        if 'crypto_LUKS' in chain:
            return kind + ' · LUKS'
        if 'crypt' in chain:
            return kind + ' · Encrypted'
    return kind


def snapshot():
    if sys.platform == 'win32':
        import windows_host
        return windows_host.snapshot(VERSION)
    aa = read('/sys/module/apparmor/parameters/enabled')
    updates = output('systemctl','is-enabled','apt-daily-upgrade.timer')
    return {
        'Edition': 'nu_ OS ' + VERSION + '  /  ' + read(RELEASE, 'Open'),
        'Session': 'Live USB or ISO' if LIVE else 'Installed system',
        'Kernel': platform.release(),
        'Root filesystem': filesystem(),
        'Secure Boot': secure_boot(),
        'Firewall service': output('systemctl','is-active','nftables.service').capitalize(),
        'AppArmor': output('systemctl','is-active','apparmor.service').capitalize() if aa=='Y' else 'Unavailable',
        'Update timer': updates.capitalize(),
        'nu_ SDK': '1.0.90  /  84 symbols',
        'CPU': f'{platform.machine()}  /  {output("nproc")} threads',
    }


if __name__ == '__main__':
    data = snapshot()
    if '--json' in sys.argv:
        print(json.dumps(data,indent=2))
    else:
        for key,value in data.items():
            print(f'{key:<21} {value}')
