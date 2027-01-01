#!/usr/bin/python3 -I
# SPDX-License-Identifier: GPL-3.0-or-later
"""Anonymous local alerts. Only the time of each kind of event is stored."""
from pathlib import Path
import os,re,stat,subprocess,sys,time

DIRECTORY=Path('/var/lib/nu-events')
# Retain the old unclassified marker across upgrades.
MARKER=DIRECTORY/'detected'
KINDS=('incomplete','detected','finding')
NOTICES={
    'incomplete':('normal','nu_ Guard could not finish a scan',
                  'A limit or encrypted content prevented a full check. Leave the file closed and review Guard.'),
    'detected':('critical','nu_ Guard needs review',
                'A detection or scan limit was reported. Leave the file closed and review Guard.'),
    'finding':('critical','nu_ Guard found a possible threat',
               'Leave the flagged file closed. Open System → Guard to review protection.'),
}

def classify(signature):
    # This matches the scan broker. Do not copy a filename or signature into
    # a path, command, argument, log, desktop message or marker.
    if not signature:return 'detected'
    if signature.startswith(('Heuristics.Limits.','Heuristics.Encrypted.')):return 'incomplete'
    return 'finding'

def record_event():
    # The unprivileged scanner owns its systemd StateDirectory. Refuse links,
    # non-regular files, multiple hardlinks or any change to the expected owner.
    kind=classify(os.environ.get('CLAM_VIRUSEVENT_VIRUSNAME',''))
    uid=os.geteuid()
    base=os.open(DIRECTORY,os.O_DIRECTORY|os.O_NOFOLLOW|os.O_RDONLY|os.O_CLOEXEC)
    try:
        info=os.fstat(base)
        if uid==0 or info.st_uid!=uid or info.st_mode&0o022:
            raise PermissionError('Unexpected event directory')
        fd=os.open(kind,os.O_WRONLY|os.O_NOFOLLOW|os.O_CREAT|os.O_NONBLOCK|os.O_CLOEXEC,0o600,dir_fd=base)
        try:
            info=os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid!=uid or info.st_nlink!=1 or info.st_size:
                raise PermissionError('Unexpected event marker')
            os.utime(fd,None)
        finally:os.close(fd)
    finally:os.close(base)

def modified(path=MARKER):
    try:
        info=path.lstat()
        return info.st_mtime_ns if stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_size==0 else 0
    except OSError:return 0

def events():
    return {k:modified(DIRECTORY/k) for k in KINDS}

def notify(kind='detected',previous=None):
    urgency,title,body=NOTICES[kind]
    args=['/usr/bin/notify-send','--app-name=nu_ Guard','--urgency='+urgency,
          '--icon=security-high','--print-id']
    if kind=='incomplete':args.append('--expire-time=12000')
    if type(previous) is int and 0<previous<2**32:args.append('--replace-id='+str(previous))
    try:
        done=subprocess.run([*args,title,body],timeout=10,stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env={k:v for k,v in os.environ.items()
            if not k.startswith('CLAM_VIRUSEVENT_')})
        if done.returncode==0 and re.fullmatch(rb'[1-9][0-9]{0,9}\n?',done.stdout):
            return int(done.stdout)
    except (OSError,subprocess.SubprocessError):pass

def monitor():
    if os.getuid()==0 or not os.environ.get('DBUS_SESSION_BUS_ADDRESS'):return
    sid=os.environ.get('XDG_SESSION_ID','')
    session=Path('/run/systemd/sessions')/sid if re.fullmatch('[a-zA-Z0-9_-]{1,48}',sid) else None
    if session and not session.exists():session=None
    seen=events()
    next_notice,ids={},{}
    while session is None or session.exists():
        time.sleep(3)
        latest=events()
        for kind,stamp in latest.items():
            if stamp and stamp!=seen[kind] and time.monotonic()>=next_notice.get(kind,0):
                # A limit alert must never delay a separate threat alert.
                ids[kind]=notify(kind,ids.get(kind))
                seen[kind]=stamp
                next_notice[kind]=time.monotonic()+(600 if kind=='incomplete' else 60)

if __name__=='__main__':
    if sys.argv[1:]==['--event']:record_event()
    elif len(sys.argv)==1:monitor()
    else:sys.exit(2)
