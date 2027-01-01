"""Security status for the desktop and strict local verification. Never changes the machine."""
from email.utils import parsedate_to_datetime
from pathlib import Path
import os
import subprocess
import time

import sys
import json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import system_info
import recipes

KEYS = '/usr/share/keyrings/debian-archive-keyring.gpg'
LISTS = Path('/var/lib/apt/lists')
RELEASES = {
    'trixie': 'deb.debian.org_debian_dists_trixie_InRelease',
    'trixie-updates': 'deb.debian.org_debian_dists_trixie-updates_InRelease',
    'trixie-security': 'deb.debian.org_debian-security_dists_trixie-security_InRelease'
}

def release_status(clear, codename, now):
    fields = {}
    for line in clear.splitlines():
        if line.startswith(('Date: ', 'Valid-Until: ', 'Codename: ', 'Origin: ')):
            key, value = line.split(': ',1)
            if key in fields:raise ValueError('Duplicate release field')
            fields[key] = value
    if fields['Codename'] != codename or fields['Origin'] != 'Debian':
        raise ValueError('Unexpected archive')
    issued = parsedate_to_datetime(fields['Date']).timestamp()
    if issued > now + 60:
        return False,'Check the clock'
    if codename != 'trixie':
        if 'Valid-Until' not in fields or (now-issued)>7*86400:
            return False,'Refresh required'
    if 'Valid-Until' in fields and parsedate_to_datetime(fields['Valid-Until']).timestamp() <= now:
        return False,'Index expired'
    return True, fields['Date'][5:16].strip()


def indexes():
    stamp = ''
    now = time.time()
    for codename, name in RELEASES.items():
        path = LISTS / name
        if not path.is_file():
            return False,'Run nu-update'
        try:
            if path.is_symlink() or path.stat().st_size>4*1024*1024:
                return False,'Review APT indexes'
            check = subprocess.run(['/usr/bin/gpgv','--keyring',KEYS,'--output','-',str(path)],
                    stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,stdout=subprocess.PIPE,timeout=8)
            if check.returncode:
                return False,'Signature unconfirmed'
            ok,stamp = release_status(check.stdout.decode('utf8'),codename,now)
            if not ok:return False,stamp
        except (OSError,ValueError,TypeError,KeyError,OverflowError,subprocess.SubprocessError):
            return False,'Review APT indexes'
    return True,'Verified · '+stamp


def swap_state():
    try:
        table = Path('/proc/swaps').read_text('utf8').splitlines()
        if not table or not table[0].startswith('Filename'):return False,'Unknown'
        entries = [line.split()[0] for line in table[1:] if line.strip()]
        if not entries:return True,'No active swap'
        for device in entries:
            if device.startswith('/dev/zram') and device[9:].isdigit():continue
            if not device.startswith('/dev/'):return False,'Review swap file'
            chain = system_info.output('lsblk','-sno','TYPE,FSTYPE','--',device).split()
            if 'crypt' not in chain or 'crypto_LUKS' not in chain:
                return False,'Encryption unconfirmed'
        return True,'Encrypted or in RAM'
    except (OSError,ValueError,IndexError):
        return False,'Unknown'


def antivirus():
    try:
        raw = subprocess.check_output(['/usr/local/bin/nu-guard','--json'],stdin=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,timeout=22)
        result = json.loads(raw)
        if result['ok'] is True:return True,'Active · '+str(result['active_database'])
        if not result['running']:return False,'Starting or unavailable'
        if not result['watching']:return False,'File watcher off'
        if not result['automatic']:return False,'Timers off'
        return False,'Open Guard to check updates'
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        return False,'Unavailable'


def probe():
    info = system_info.snapshot()
    fw = info['Firewall service']
    aa = info['AppArmor']
    boot = info['Secure Boot']
    disk = info['Root filesystem']
    lockdown = system_info.read('/sys/kernel/security/lockdown','').split()
    secure = boot=='On' and bool({'[integrity]','[confidentiality]'} & set(lockdown))
    timers = all(system_info.output('systemctl','is-active',timer)=='active' and
                 system_info.output('systemctl','is-enabled',timer)=='enabled'
                 for timer in ('apt-daily.timer','apt-daily-upgrade.timer'))
    swap,swap_note = swap_state()
    signed,date = indexes()
    clear = not Path('/run/reboot-required').exists()
    state = {
      'filter_active': ('Firewall service',fw=='Active',fw),
      'profiles': ('AppArmor service',aa=='Active',aa),
      'boot_verified': ('Secure Boot and lockdown',secure,'Enforced' if secure else ('Review lockdown' if boot=='On' else boot)),
      'disk_private': ('System volume',not system_info.LIVE and 'LUKS' in disk,disk),
      'swap_private': ('Swap',swap,swap_note),
      'updates_enabled': ('Automatic update timers',timers,'Both active' if timers else 'Check timers'),
      'indexes_fresh': ('Debian signatures',signed,date),
      'restart_clear': ('Pending restart',clear,'None flagged' if clear else 'Restart required'),
      'antivirus': ('Antivirus',*antivirus())
    }
    inputs = {k:int(ok) for k,(_,ok,_) in state.items()}
    text = recipes.run('Guard', live=int(system_info.LIVE), **inputs)[0]
    return text, list(state.values())


if __name__ == '__main__':
    if sys.platform == 'win32':
        from windows_host import probe
    print(json.dumps(probe()))
