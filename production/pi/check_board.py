#!/usr/bin/python3 -IB
"""Review an installed nu_ OS on Pi 4 or 5 from a regular account.

Run after first login with python3 -IB check_board.py. This program only reads
local status. It never writes a card, changes settings, collects a board serial
number, scans personal files, starts a network connection or tries an update.
The checks cannot prove hardware authenticity or replace a physical test.
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess as sp
import sys

PI = {4:(4096,'bcm2711'),5:(16384,'bcm2712')}
POWER = ('low voltage','frequency limited','throttling','thermal limit')
NU = '/usr/bin/nu_'
ENV = {'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8','HOME':'/nonexistent',
       'SYSTEMD_PAGER':'cat','SYSTEMD_COLORS':'0','PAGER':'cat'}


def board_number(model,compat):
    ids=set(compat.split(b'\0'))
    found=[n for n in PI if ('raspberrypi,%d-model-b'%n).encode() in ids and
           ('brcm,'+PI[n][1]).encode() in ids]
    if len(found)!=1:
        return None
    n=found[0]
    # Some base trees only set compatible. Firmware can add a board revision.
    if not model:
        return n
    match=re.fullmatch(rb'Raspberry Pi ([45])(?: Model B)?(?: Rev [0-9.]+)?',model.rstrip(b'\0\n'))
    return n if match and int(match[1])==n else None


def power(text):
    """Firmware status bits per raspberrypi.com/documentation/computers/os.html."""
    m=re.fullmatch('throttled=0[xX]([0-9a-fA-F]{1,8})',text.strip())
    if not m:
        return False,'Unavailable. Check cooling and the power supply.'
    bits=int(m[1],16)
    notes=[when+POWER[i] for start,when in ((0,'now · '),(16,'since boot · '))
           for i in range(4) if bits & (1<<(start+i))]
    if bits & ~0x000f000f:
        notes.append('additional hardware flags')
    return bits==0,', '.join(notes) or 'No firmware power or thermal flags'


def checker(executable,*params,seconds=25):
    """Use only the system commands named below. Never print raw output."""
    try:
        p=Path(executable)
        st=p.stat()
        if not (str(p) in ('/usr/bin/systemctl','/usr/bin/vcgencmd','/usr/bin/timedatectl',
                      '/usr/bin/dpkg-query',NU) and stat.S_ISREG(st.st_mode)
                and st.st_uid==0 and not st.st_mode & 0o022):
            return None
        child=sp.run([executable,*params],cwd='/',stdin=sp.DEVNULL,timeout=seconds,
            capture_output=True,env=ENV,encoding='utf-8',errors='strict')
        if child.returncode==0 and len(child.stdout)<131072:
            return child.stdout.strip()
    except (OSError,ValueError,sp.SubprocessError):
        pass
    return None


def fields(text):
    def pairs(items):
        data=dict(items)
        if len(data)!=len(items):raise ValueError('Repeated field')
        return data
    try:
        result=json.loads(text,object_pairs_hook=pairs)
        if type(result) is dict:
            return result
    except (TypeError,ValueError,RecursionError):
        pass
    return {}


def version(text):
    return text if type(text) is str and re.fullmatch(r'[0-9][0-9a-zA-Z.+:~_-]{0,40}',text) else 'Unknown'


def evaluate(data):
    entries=[]
    def add(name,test,detail=''):
        entries.append(dict(check=name,ok=test is True,observed=detail))
    board=data['board']
    add('Board and architecture',board in PI and data['arch']=='aarch64' and data['bits']==64,
        'Pi '+str(board)+' Model B · '+data['arch']+' · '+str(data['bits'])+' bit')
    add('Page size',board in PI and data['page']==PI[board][0],str(data['page'])+' bytes')
    total,free=data['root']
    add('Expanded root',total>9648 and free>0,f'{free} MiB available of {total} MiB')
    ok,note=power(data['power'] or '')
    add('Power and cooling',ok,note)
    add('Clock synchronized',data['clock']=='yes')
    units=data['failed']
    add('Failed systemd units',units=='','Unknown' if units is None else str(len(units.splitlines())))
    installed=version(data['desktop'])
    add('Desktop version',installed=='2.1~rc4-1',installed)
    state=fields(data['files'])
    for key in ('nu-os-desktop','nu-auku-data','Installed SHA-256 files'):
        add('Verify '+key,state.get(key) is True)
    guard=fields(data['guard'])
    engine=version(guard.get('installed'))
    add('Guard engine',guard.get('engine') is True and guard.get('running') is True
        and bool(re.fullmatch(r'1\.4\.[0-9]+',engine)) and int(engine.split('.')[-1])>=7,engine)
    feed=guard.get('daily')
    count=feed if type(feed) is int and 0<feed<1000000000 else 0
    add('Definitions',count>=28226 and guard.get('active_database')==count and guard.get('current') is True,
        str(count) if count else 'Unknown')
    add('Recent engine verification',guard.get('engine_current') is True)
    add('Automatic engine checks',guard.get('engine_timer') is True)
    add('Automatic definitions',guard.get('definitions_timer') is True)
    add('System update schedule',guard.get('system_updates') is True)
    add('Guard reports ready',guard.get('ok') is True and guard.get('automatic') is True)
    return entries


def collect():
    if sys.platform!='linux' or platform.machine()!='aarch64' or sys.maxsize<2**32:
        raise ValueError('Use this tool on a 64-bit Pi after first login.')
    if os.geteuid()==0:
        raise ValueError('Run from a regular account without sudo.')
    tree=Path('/sys/firmware/devicetree/base')
    def prop(name):
        with (tree/name).open('rb') as f:
            return f.read(2048)
    board=board_number(prop('model') if (tree/'model').is_file() else b'',prop('compatible'))
    if board not in PI:
        raise ValueError('This checklist targets Raspberry Pi 4 Model B and Pi 5 Model B.')
    store=shutil.disk_usage('/')
    # Leave out serial numbers, hostnames, addresses, failed unit names and usernames.
    return dict(board=board,arch='aarch64',bits=64,page=os.sysconf('SC_PAGE_SIZE'),
        root=(store.total//2**20,store.free//2**20),
        power=checker('/usr/bin/vcgencmd','get_throttled'),
        failed=checker('/usr/bin/systemctl','--failed','--no-legend','--no-pager','--plain'),
        clock=checker('/usr/bin/timedatectl','show','--property=NTPSynchronized','--value'),
        desktop=checker('/usr/bin/dpkg-query','-W',r'-f=${Version}','nu-os-desktop'),
        files=checker(NU,'verify','--json',seconds=1100),
        guard=checker(NU,'guard','--json',seconds=190))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json',action='store_true',help='Print a machine-readable summary on standard output')
    a=parser.parse_args()
    try:
        checks=evaluate(collect())
    except (OSError,ValueError) as err:
        print('Check unavailable. '+(str(err) if isinstance(err,ValueError) else 'Review access to the board and system status.'),file=sys.stderr)
        return 2
    successful=sum(item['ok'] for item in checks)
    summary=dict(tool='nu_ OS 2.1 RC4',time=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
        checks=checks,passed=successful,total=len(checks),scope='Local status only. Guard scans on demand. Physical devices still need a manual check.')
    if a.json:
        print(json.dumps(summary,ensure_ascii=True,indent=2))
    else:
        for item in checks:
            print('OK    ' if item['ok'] else 'REVIEW',item['check'],item['observed'])
        print(f'{successful}/{len(checks)} local checks passed.')
        print(summary['scope'])
        if successful!=len(checks):
            print('See the first-start checklist. An unavailable check or a newer release may need review.')
    return 0 if successful==len(checks) else 1


if __name__=='__main__':
    sys.exit(main())
