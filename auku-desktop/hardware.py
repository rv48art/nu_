# SPDX-License-Identifier: GPL-3.0-or-later
"""Read hardware locally. Pinned adapters use a short-lived, loopback-only runner."""
from __future__ import annotations

import csv
import ctypes
import http.client
import json
import os
import platform
import signal
import socket
import subprocess
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from compute import THREADS, device_key

WINDOWS = os.name == 'nt'
FLAGS = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
SYSTEM = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32'


def tool(name):
    if WINDOWS:
        paths = {
            'nvidia-smi': [SYSTEM/'nvidia-smi.exe',
                           Path(os.environ.get('ProgramFiles', r'C:\Program Files'))/'NVIDIA Corporation/NVSMI/nvidia-smi.exe'],
            'ollama': [Path(os.environ.get('LOCALAPPDATA', str(Path.home()/'AppData/Local')))/'Programs/Ollama/ollama.exe',
                       Path(os.environ.get('ProgramFiles', r'C:\Program Files'))/'Ollama/ollama.exe'],
            'powershell': [SYSTEM/'WindowsPowerShell/v1.0/powershell.exe'],
        }.get(name, [])
    else:
        paths = [Path(base)/name for base in ('/usr/bin', '/usr/local/bin', '/bin')]
    return next((p for p in paths if p.is_absolute() and p.is_file() and os.access(p, os.X_OK)), None)


@dataclass(frozen=True)
class Adapter:
    name: str
    total: int
    free: int
    driver: str
    _id: str = field(repr=False)

    @property
    def key(self):
        return device_key(self._id.encode())


def accelerators():
    import re
    smi = tool('nvidia-smi')
    if not smi:
        return []
    try:
        job = subprocess.run(
            [smi, '--query-gpu=index,name,memory.total,memory.free,driver_version,uuid',
             '--format=csv,noheader,nounits'], stdin=subprocess.DEVNULL,
            capture_output=True, timeout=5, check=True, creationflags=FLAGS)
        rows = csv.reader(job.stdout.decode('utf8', 'replace').splitlines(), skipinitialspace=True)
        return [Adapter(f'{i} · {name[:72]}', int(total), int(free), driver[:24], uid)
                for i, name, total, free, driver, uid in rows
                if i.isdecimal() and re.fullmatch(r'GPU-[0-9a-fA-F-]{36}', uid)]
    except (OSError, ValueError, subprocess.SubprocessError, csv.Error):
        return []


def memory():
    """Return total and available physical RAM in MiB without using swap."""
    try:
        if WINDOWS:
            from ctypes import wintypes
            class Status(ctypes.Structure):
                _fields_ = [('size', wintypes.DWORD), ('load', wintypes.DWORD)] + [
                    (k, ctypes.c_ulonglong) for k in ('ram', 'free', 'pf', 'pfree', 'va', 'vfree', 'ext')]
            buf = Status()
            buf.size = ctypes.sizeof(buf)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(buf)):
                return buf.ram >> 20, buf.free >> 20
        else:
            mem = {k:int(v.strip().split()[0]) for k,v in
                   (row.split(':', 1) for row in Path('/proc/meminfo').read_text().splitlines())}
            return mem['MemTotal'] >> 10, mem['MemAvailable'] >> 10
    except (OSError, AttributeError, KeyError, ValueError):
        pass
    return 0, 0


def cpu():
    try:
        if WINDOWS:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as k:
                return winreg.QueryValueEx(k, 'ProcessorNameString')[0].strip()[:110]
        for row in Path('/proc/cpuinfo').read_text().splitlines():
            if row.partition(':')[0].strip().lower() in ('model name', 'hardware'):
                return row.partition(':')[2].strip()[:110]
    except (OSError, ValueError):
        pass
    return platform.machine() or 'Processor'


def get_json(port, route, timeout=2):
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=timeout)
    try:
        conn.request('GET', route, headers={'Connection':'close'})
        with conn.getresponse() as r:
            if r.status != 200:
                return {}
            result = json.loads(r.read(512*1024))
            return result if isinstance(result, dict) else {}
    except (ValueError, RecursionError, OSError, http.client.HTTPException):
        return {}
    finally:
        conn.close()


def placement(port, model):
    for entry in get_json(port, '/api/ps').get('models') or []:
        if not isinstance(entry, dict) or entry.get('name') != model:
            continue
        vram, total = entry.get('size_vram'), entry.get('size')
        if type(vram) is int and type(total) is int and 0 <= vram <= total and total:
            return ('CPU' if not vram else 'GPU' if vram == total else 'CPU + GPU',
                    round(vram / 1024**2), entry.get('context_length'))
    return None


def display_names():
    """Active Windows display names or Linux DRM vendors, never serials."""
    import re
    result = []
    if WINDOWS:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DEVICEMAP\VIDEO') as devices:
                for i in range(winreg.QueryInfoKey(devices)[1]):
                    name, path, _ = winreg.EnumValue(devices, i)
                    if not re.fullmatch(r'\\Device\\Video\d+', name, re.I):
                        continue
                    sub = re.sub(r'^\\Registry\\Machine\\', '', path, flags=re.I)
                    try:
                        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub) as k:
                            label = winreg.QueryValueEx(k, 'DriverDesc')[0]
                            if type(label) is str and label.strip() and label not in result:
                                result.append(label[:90])
                    except OSError:
                        pass
        except (OSError, TypeError):
            pass
    else:
        vendors = {'0x1002':'AMD', '0x10de':'NVIDIA', '0x8086':'Intel', '0x1af4':'Virtio'}
        for path in Path('/sys/class/drm').glob('card[0-9]*/device/vendor'):
            try:
                vendor = vendors.get(path.read_text().strip())
                if vendor and vendor not in result:
                    result.append(vendor)
            except OSError:
                pass
    return result[:8]


def profile_space():
    import shutil
    try:
        # Only the volume capacity is used. Do not retain the user path.
        stat = shutil.disk_usage(Path.home())
        return int(stat.total >> 20), int(stat.free >> 20)
    except OSError:
        return (0, 0)


def inspect(model=None):
    devices = accelerators()
    return dict(cpu=cpu(), displays=display_names(), storage=profile_space(), threads=THREADS, memory=memory(), gpus=devices,
                runnable=tool('ollama') is not None, system=platform.system() + ' ' + platform.release(),
                loaded=placement(11434, model) if model else None)


class Family:
    """Own only the child processes that this instance creates."""
    def __init__(self):
        self.kernel = self.handle = None
        if WINDOWS:
            from ctypes import wintypes
            k = self.kernel = ctypes.WinDLL('kernel32', use_last_error=True)
            k.CreateJobObjectW.restype = wintypes.HANDLE
            k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
            k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
            k.CloseHandle.argtypes = [wintypes.HANDLE]
            k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
            # JOBOBJECT_EXTENDED_LIMIT_INFORMATION. Use the actual ABI layout.
            class Basic(ctypes.Structure):
                _fields_ = [('user',ctypes.c_int64), ('job',ctypes.c_int64), ('flags',wintypes.DWORD),
                            ('min',ctypes.c_size_t), ('max',ctypes.c_size_t), ('active',wintypes.DWORD),
                            ('affinity',ctypes.c_size_t), ('prio',wintypes.DWORD), ('sched',wintypes.DWORD)]
            class Extended(ctypes.Structure):
                _fields_ = [('basic', Basic), ('io', ctypes.c_ulonglong * 6),
                            ('limits', ctypes.c_size_t * 4)]
            limits = Extended()
            limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            self.handle = k.CreateJobObjectW(None, None)
            if not self.handle or not k.SetInformationJobObject(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
                self.close()
                raise ValueError('Windows did not allow an isolated GPU session.')

    def attach(self, proc):
        if WINDOWS and not self.kernel.AssignProcessToJobObject(self.handle, int(proc._handle)):
            raise ValueError('Unable to isolate the GPU runner. Try Automatic.')

    def close(self, proc=None):
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle = None
        if proc is None:
            return
        if not WINDOWS:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3)


@contextmanager
def runner(prefs, stopped):
    """Use the ordinary service unless a physical adapter was selected explicitly."""
    selected = prefs.get('gpu')
    if not selected:
        yield 11434
        return
    adapter = next((a for a in accelerators() if a.key == selected), None)
    if not adapter:
        raise ValueError('The selected GPU is no longer available. Open Compute and choose a device.')
    binary = tool('ollama')
    if not binary:
        raise ValueError('Cannot find the Ollama program for a dedicated GPU runner.')
    with socket.socket() as test:
        test.bind(('127.0.0.1', 0))
        port = test.getsockname()[1]
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith('OLLAMA_') or k.upper() == 'OLLAMA_MODELS'}
    env.update(OLLAMA_HOST='127.0.0.1:' + str(port), OLLAMA_NO_CLOUD='1', OLLAMA_NOPRUNE='1',
               CUDA_VISIBLE_DEVICES=adapter._id, ROCR_VISIBLE_DEVICES='-1', HIP_VISIBLE_DEVICES='-1',
               GGML_VK_VISIBLE_DEVICES='-1', OLLAMA_VULKAN='0', OLLAMA_MAX_LOADED_MODELS='1')
    family = Family()
    proc = None
    try:
        proc = subprocess.Popen([binary, 'serve'], env=env, cwd=binary.parent, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                start_new_session=not WINDOWS, creationflags=FLAGS)
        family.attach(proc)
        until = time.monotonic() + 75
        while not stopped.is_set() and proc.poll() is None and time.monotonic() < until:
            if get_json(port, '/api/version', 1.3).get('version') and proc.poll() is None:
                yield port
                return
            stopped.wait(.12)
        if not stopped.is_set() and proc.poll() is None:
            raise ValueError('GPU discovery took too long. Check the driver or choose Automatic in Compute.')
        raise ValueError('Could not start the selected GPU. Check available memory and the local Ollama installation.')
    finally:
        family.close(proc)
