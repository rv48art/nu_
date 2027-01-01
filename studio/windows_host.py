# SPDX-License-Identifier: GPL-3.0-or-later
"""Windows desktop routes and read-only Windows Security status."""
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SYSTEM = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32'

# Only these application names are accepted. No user text becomes a command.
TARGETS = {
    'Files': Path.home(),
    'Terminal': SYSTEM / 'WindowsPowerShell/v1.0/powershell.exe',
    'Calculator': SYSTEM / 'calc.exe', 'Text editor': SYSTEM / 'notepad.exe',
    'Task manager': SYSTEM / 'Taskmgr.exe', 'Disks': 'ms-settings:disksandvolumes',
    'Passwords': 'ms-settings:signinoptions', 'Settings': 'ms-settings:',
    'Network': 'ms-settings:network', 'Display': 'ms-settings:display',
    'Audio': 'ms-settings:sound', 'Bluetooth': 'ms-settings:bluetooth', 'Power': 'ms-settings:powersleep',
    'Backups': 'ms-settings:backup', 'Updates': 'ms-settings:windowsupdate',
    'All apps': 'shell:AppsFolder', 'Software': 'ms-settings:appsfeatures',
    'Tools': ROOT / 'sdk', 'Symbol guide': ROOT / 'sdk/Symbols.html',
    'Windows Security': 'windowsdefender://threat', 'VPN settings': 'ms-settings:network-vpn',
    'Firewall': 'windowsdefender://network',
}


def launch(name):
    if name == 'Browser':
        import browser_host
        browser_host.launch()
        return
    if name == 'User guide':
        for rel in ('Start here.html', 'README.html', 'README.md', 'sdk/Studio.md'):
            if (ROOT / rel).is_file():
                os.startfile(ROOT / rel)
                return
        raise FileNotFoundError('User guide')
    if name in ('Writer', 'Calc'):
        app = 'swriter.exe' if name == 'Writer' else 'scalc.exe'
        office = 'WINWORD.EXE' if name == 'Writer' else 'EXCEL.EXE'
        for var in ('ProgramFiles', 'ProgramFiles(x86)'):
            if var not in os.environ:
                continue
            for rel in ('LibreOffice/program/' + app, 'Microsoft Office/root/Office16/' + office):
                path = Path(os.environ[var]) / rel
                if path.is_file():
                    os.startfile(path)
                    return
        raise FileNotFoundError(name)
    os.startfile(TARGETS[name])


def secure_boot():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\SecureBoot\State') as key:
            flag = winreg.QueryValueEx(key, 'UEFISecureBootEnabled')[0]
        return {0: 'Off', 1: 'On'}.get(flag, 'Unknown')
    except OSError:
        return 'Unknown'


def snapshot(version):
    return {'Edition': 'nu_ OS ' + version + '  /  Windows',
            'Session': 'Windows desktop app',
            'Host build': str(sys.getwindowsversion().build),
            'Secure Boot': secure_boot(),
            'nu_ SDK': '1.0.90  /  84 symbols',
            'CPU': f'{platform.machine()}  /  {os.cpu_count() or "?"} threads'}


DEFENDER_FLAGS = {
    'AMServiceEnabled': 'Defender service',
    'AntivirusEnabled': 'Antivirus',
    'RealTimeProtectionEnabled': 'Real-time protection',
    'OnAccessProtectionEnabled': 'File protection',
    'BehaviorMonitorEnabled': 'Behaviour monitoring',
    'IoavProtectionEnabled': 'Download scanning',
    'NISEnabled': 'Network inspection',
}
DEFENDER_FIELDS = [('watch','File protection'), ('engine','Engine'),
                   ('database','Definitions'), ('age','Definition age'),
                   ('service','Defender service'), ('realtime','Real-time protection'),
                   ('monitor','Behaviour monitor'), ('downloads','Download scanning')]


def defender_command():
    fields = [*DEFENDER_FLAGS, 'DefenderSignaturesOutOfDate', 'AntivirusSignatureVersion',
              'AntivirusSignatureAge', 'AMEngineVersion']
    command = ("$ErrorActionPreference='Stop'; Get-MpComputerStatus | Select-Object " +
               ','.join(fields) + ' | ConvertTo-Json -Compress')
    return [str(SYSTEM / 'WindowsPowerShell/v1.0/powershell.exe'),
            '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', command]


def flag(value):
    return ('Enabled' if value else 'Disabled') if type(value) is bool else 'Unknown'


def checks(data):
    rows = [(title, data.get(key) is True, flag(data.get(key)))
            for key, title in DEFENDER_FLAGS.items()]
    stale = data.get('DefenderSignaturesOutOfDate')
    version = data.get('AntivirusSignatureVersion')
    status = ('Outdated' if stale else 'Current') if type(stale) is bool else 'Unknown'
    rows.append(('Definitions', stale is False and bool(version), status + '  /  ' + (version or 'Unknown')))
    return rows


def guard_values(data):
    if not isinstance(data, dict) or type(data.get('AMServiceEnabled')) is not bool:
        raise ValueError('Windows Security is unavailable')
    age = data.get('AntivirusSignatureAge')
    values = dict(service=flag(data.get('AMServiceEnabled')),
                  engine=data.get('AMEngineVersion') or 'Unknown',
                  database=data.get('AntivirusSignatureVersion') or 'Unknown',
                  age=f'{age} days' if type(age) is int and 0 <= age < 65535 else 'Unknown',
                  watch=flag(data.get('OnAccessProtectionEnabled')),
                  realtime=flag(data.get('RealTimeProtectionEnabled')),
                  monitor=flag(data.get('BehaviorMonitorEnabled')),
                  downloads=flag(data.get('IoavProtectionEnabled')))
    return all(ok for _, ok, _ in checks(data)), values


PROTECTION_FIELDS = [('provider','Antivirus'), ('definitions','Signatures'),
                     ('health','Security Center'), ('firewall','Firewall'),
                     ('public','Public default'), ('private','Private default'),
                     ('domain','Domain default'), ('updates','Update policy')]


def security_command():
    return [sys.executable, '-IB', str(Path(__file__).with_name('windows_security.py'))]


def rating(value):
    if type(value) is not int:
        return 'Unknown'
    return {0: 'Healthy', 1: 'Not monitored', 2: 'Needs attention', 3: 'Paused'}.get(value, 'Unknown')


def protection(data):
    import re
    if not isinstance(data, dict):
        raise ValueError('Security Center response is unavailable')
    health, network, products = (data.get(key, default) for key, default in
                                 [('health', {}), ('network', {}), ('products', [])])
    if not isinstance(health, dict) or not isinstance(network, dict) or not isinstance(products, list):
        raise ValueError('Invalid Security Center response')
    active = []
    for item in products:
        if not isinstance(item, dict) or type(item.get('state')) is not int or item['state'] not in range(4):
            raise ValueError('Invalid protection state')
        if item['state'] == 0:
            name = item.get('name')
            if not isinstance(name, str) or not re.fullmatch(r'[\w .()+\-®™]{1,60}', name) or not name.strip():
                raise ValueError('Unknown active vendor')
            active.append(item)
    names = ', '.join(item['name'] for item in active)
    sig = [i['signatures'] if type(i.get('signatures')) is int else -1 for i in active]
    def inbound(key):
        value = network.get(key)
        return 'Block inbound' if value is True else 'Review' if value is False else 'Unknown'
    values = dict(provider=names or 'Unconfirmed',
                  definitions='Outdated' if 0 in sig else 'Current' if sig and all(v==1 for v in sig) else 'Unknown',
                  health=rating(health.get('av')), firewall=rating(health.get('firewall')),
                  public=inbound('Public'), private=inbound('Private'), domain=inbound('Domain'),
                  updates=rating(health.get('updates')))
    av_ok = bool(active) and values['health']=='Healthy' and values['definitions']=='Current'
    return av_ok, values


def system_checks(data, boot):
    av_ok, values = protection(data)
    expected = dict(health='Healthy', definitions='Current', firewall='Healthy', public='Block inbound',
                    private='Block inbound', domain='Block inbound', updates='Healthy')
    rows = [('Secure Boot', boot=='On', boot)]
    for key, label in PROTECTION_FIELDS:
        ok = av_ok if key=='provider' else values[key]==expected[key]
        rows.append((label, ok, values[key]))
    return ('Windows checks passed' if all(ok for _, ok, _ in rows)
            else 'Review these checks in Windows Security'), rows


def probe():
    try:
        result = subprocess.run(security_command(), stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=23, check=True,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        return system_checks(json.loads(result.stdout), secure_boot())
    except (OSError, ValueError, subprocess.SubprocessError):
        return system_checks({}, secure_boot())


def wireguard_path():
    root = Path(os.environ.get('ProgramW6432', os.environ.get('ProgramFiles', r'C:\Program Files')))
    return root / 'WireGuard/wireguard.exe'


def wireguard_package():
    return ROOT / 'VPN/wireguard-amd64-1.1.1.msi'


def launch_wireguard():
    """Only invoked after the user selects the client or installer."""
    import hashlib
    target = wireguard_path()
    installing = not target.is_file()
    if installing:
        target = wireguard_package()
        if not target.is_file() or target.stat().st_size != 3293184:
            raise OSError('Missing installer')
        if hashlib.sha256(target.read_bytes()).hexdigest() != '7bfed60ad61b785c914b38b61555a975488e1d3ec472dbfb2fcdf498fca75242':
            raise OSError('Unexpected installer')
    if not target.is_absolute() or target.resolve()!=target:
        raise OSError('Invalid WireGuard location')
    # Pass a path as data only. Do not send the profile or its path to PowerShell.
    command = r"""$ErrorActionPreference='Stop'
$env:PSModulePath=$PSHOME+'\Modules'
$s=Get-AuthenticodeSignature -LiteralPath $env:NU_WG_PROGRAM
if($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch '^CN=WireGuard LLC, O=WireGuard LLC,'){exit 1}
"""
    try:
        subprocess.run([str(SYSTEM / 'WindowsPowerShell/v1.0/powershell.exe'), '-NoProfile',
                        '-NonInteractive', '-Command', command], cwd=SYSTEM,
                       env=dict(os.environ, NU_WG_PROGRAM=str(target)), check=True, timeout=18,
                       stdin=subprocess.DEVNULL, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.SubprocessError as exc:
        raise OSError('Unable to verify the WireGuard publisher') from exc
    if installing:
        os.startfile(str(SYSTEM / 'msiexec.exe'), 'open', '/i "' + str(target) + '" /norestart')
    else:
        os.startfile(str(target))


if __name__ == '__main__' and sys.argv[1:] == ['--wireguard'] and sys.platform == 'win32':
    launch_wireguard()
