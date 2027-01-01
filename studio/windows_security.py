# SPDX-License-Identifier: GPL-3.0-or-later
"""Read Windows Security Center without parsing undocumented productState flags.

Run in an isolated child process. Do not query vendor paths or configuration,
VPN names, endpoints, keys, or IP addresses. Never run a remediation command.
"""
import ctypes as ct
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

SYSTEM = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32'
AV, FIREWALL, AUTOUPDATE = 4, 1, 2


def aggregate():
    api = ct.WinDLL(str(SYSTEM / 'wscapi.dll'))
    query = api.WscGetSecurityProviderHealth
    query.argtypes = [ct.c_ulong, ct.POINTER(ct.c_int)]
    query.restype = ct.c_long
    answer = {}
    for key, provider in (('av', AV), ('firewall', FIREWALL), ('updates', AUTOUPDATE)):
        health = ct.c_int(-1)
        # S_FALSE is returned if the service is not running. Only S_OK is a result.
        if query(provider, ct.byref(health)) == 0 and health.value in range(4):
            answer[key] = health.value
    return answer


def products():
    """Use the IWSCProductList and IWscProduct vtables defined in iwscapi.h."""
    ole = ct.WinDLL(str(SYSTEM / 'ole32.dll'))
    automation = ct.WinDLL(str(SYSTEM / 'oleaut32.dll'))
    void, long, ulong = ct.c_void_p, ct.c_long, ct.c_ulong
    byref, ptr = ct.byref, ct.POINTER
    ole.CoInitializeEx.argtypes = [void, ulong]
    ole.CoInitializeEx.restype = long
    ole.CoUninitialize.argtypes = []
    ole.CoUninitialize.restype = None
    ole.CoCreateInstance.argtypes = [void, void, ulong, void, ptr(void)]
    ole.CoCreateInstance.restype = long
    automation.SysFreeString.argtypes = [void]
    automation.SysFreeString.restype = None
    automation.SysStringLen.argtypes = [void]
    automation.SysStringLen.restype = ct.c_uint

    def call(obj, slot, types=(), args=()):
        if not obj.value:
            raise OSError('Missing COM interface')
        table = ct.cast(obj, ptr(ptr(void)))[0]
        function = ct.WINFUNCTYPE(long, void, *types)(table[slot])
        return function(obj, *args)

    def number(obj, slot):
        value = long(-1)
        if call(obj, slot, (ptr(long),), (byref(value),)) == 0:
            return value.value
        return -1

    def name(obj):
        value = void()
        try:
            if call(obj, 7, (ptr(void),), (byref(value),)) or not value:
                return ''
            raw = ct.wstring_at(value, min(automation.SysStringLen(value), 96))
            return re.sub(r'[^\w .()+\-®™]', '', raw).strip()[:60]
        finally:
            if value:
                automation.SysFreeString(value)

    cls = uuid.UUID('17072f7b-9abe-4a74-a261-1eb76b55107a').bytes_le
    iid = uuid.UUID('722a338c-6e8e-4e72-ac27-1417fb0c81c2').bytes_le
    if ole.CoInitializeEx(None, 2) not in (0, 1):
        raise OSError('COM unavailable')
    items = void()
    try:
        # CLSCTX_INPROC_SERVER. Initialize one supported category per list.
        if ole.CoCreateInstance(cls, None, 1, iid, byref(items)) != 0:
            raise OSError('Security Center list unavailable')
        if call(items, 7, (ulong,), (AV,)) != 0:
            raise OSError('Could not read antivirus products')
        count = number(items, 8)
        if not 0 <= count <= 64:
            raise OSError('Unexpected product count')
        found = []
        for i in range(count):
            item = void()
            try:
                if call(items, 9, (ulong, ptr(void)), (i, byref(item))):
                    raise OSError('Could not read product')
                found.append(dict(name=name(item), state=number(item, 8), signatures=number(item, 9)))
            finally:
                if item:
                    call(item, 2)
        return found
    finally:
        if items:
            call(items, 2)
        ole.CoUninitialize()


# Filter in PowerShell so nothing identifying a profile or server leaves the API.
NETWORK = r"""
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$WarningPreference='SilentlyContinue'
$env:PSModulePath=$PSHOME+'\Modules'
$summary=@{}
try {
 $n=@(Get-NetAdapter -IncludeHidden -ErrorAction Stop)
 $wg=@($n|Where-Object {$_.InterfaceDescription -match '^WireGuard Tunnel( #\d+)?$' -and $_.Status -eq 'Up'})
 $summary.wgUp=($wg.Count -gt 0)
 $summary.online=(@($n|Where-Object {$_.Status -eq 'Up' -and $_.HardwareInterface}).Count -gt 0)
 if($wg.Count -gt 0) {
   $routes=@(Get-NetRoute -InterfaceIndex $wg.ifIndex -PolicyStore ActiveStore -ErrorAction Stop)
   $summary.v4=($routes.DestinationPrefix -contains '0.0.0.0/0')
   $summary.v6=($routes.DestinationPrefix -contains '::/0')
 }
} catch {}
try {
 $svc=@(Get-Service -ErrorAction Stop|Where-Object {$_.Name -like 'WireGuardTunnel$*' -and $_.Status -eq 'Running'})
 $summary.wgService=($svc.Count -gt 0)
} catch {}
try {
 $native=@(Get-VpnConnection -ErrorAction Stop)
 $shared=@(Get-VpnConnection -AllUserConnection -ErrorAction Stop)
 $summary.nativeUp=(@(($native+$shared)|Where-Object {$_.ConnectionStatus -eq 'Connected'}).Count -gt 0)
} catch {}
try {
 $profiles=@(Get-NetFirewallProfile -PolicyStore ActiveStore -ErrorAction Stop)
 foreach($zone in 'Domain','Public','Private') {
   $row=@($profiles|Where-Object {$_.Name -eq $zone})
   if($row.Count -eq 1) {
     $summary[$zone]=($row[0].Enabled.ToString() -eq 'True' -and $row[0].DefaultInboundAction.ToString() -eq 'Block')
   }
 }
} catch {}
$summary|ConvertTo-Json -Compress
"""


def _network_sample():
    shell = SYSTEM / 'WindowsPowerShell/v1.0/powershell.exe'
    out = subprocess.run([str(shell), '-NoProfile', '-NoLogo', '-NonInteractive', '-Command', NETWORK],
                         stdin=subprocess.DEVNULL, capture_output=True, timeout=9, check=True,
                         cwd=SYSTEM, creationflags=subprocess.CREATE_NO_WINDOW)
    data = json.loads(out.stdout)
    if not isinstance(data, dict) or not all(type(v) is bool for v in data.values()):
        raise ValueError('Invalid network result')
    return data


def network():
    # A cold CIM provider may take most of the first probe to start. Try once
    # more within the UI timeout. Never combine fields from different samples.
    required = {'wgUp', 'wgService', 'nativeUp', 'Domain', 'Private', 'Public'}
    last = {}
    for _ in range(2):
        try:
            sample = _network_sample()
        except (OSError, ValueError, subprocess.SubprocessError):
            continue
        if sample:
            last = sample
        if required.issubset(sample) and (not sample['wgUp'] or {'v4', 'v6'}.issubset(sample)):
            return sample
    return last


def collect():
    summary = {}
    for key, probe in (('health', aggregate), ('products', products), ('network', network)):
        try:
            summary[key] = probe()
        except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
            continue
    return summary


if __name__ == '__main__' and sys.platform == 'win32':
    print(json.dumps(collect(), ensure_ascii=True))
