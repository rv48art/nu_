#!/usr/bin/python3 -I
# SPDX-License-Identifier: GPL-3.0-or-later
"""One request per connection. Only a read-only regular fd, a fixed ping or a version query.
The caller cannot provide a server-side file name, clamd command or arguments.
"""
import array, fcntl, os, re, socket, stat
SOCKET='/run/nu-guard/clamd.sock'
MAX=256*1024*1024
def inspect_fd(fd):
    entry=os.fstat(fd)
    flags=fcntl.fcntl(fd,fcntl.F_GETFL)
    if not stat.S_ISREG(entry.st_mode) or flags&os.O_ACCMODE!=os.O_RDONLY or flags&getattr(os,'O_PATH',0):
        raise ValueError('Not a read-only regular file')
    if not 0<entry.st_size<=MAX:raise ValueError('Empty or oversized file')
def query(command,fd=None):
    cmd={b'F':b'zFILDES\0',b'V':b'zVERSION\0',b'P':b'zPING\0'}[command]
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as out:
        out.settimeout(98 if fd is not None else 3)
        out.connect(SOCKET)
        out.sendall(cmd)
        if fd is not None:socket.send_fds(out,[b'\0'],[fd])
        # Do not expose paths, file contents or untrusted strings.
        raw=b''
        while not raw.endswith(b'\0'):
            block=out.recv(2048)
            if not block or len(raw)>4096:raise ValueError('Invalid scanner response')
            raw+=block
        raw=raw[:-1]
    if command==b'P' and raw==b'PONG':return b'PONG'
    if command==b'V':
        match=re.fullmatch(rb'ClamAV ([0-9.]{3,18})/([0-9]{1,10})/[^\x00\r\n]{1,80}',raw)
        if match:return b'VERSION '+match[1]+b' '+match[2]
    if command==b'F':
        if raw.endswith(b': OK'):return b'OK'
        match=re.fullmatch(rb'[^:\n\r\x00]{1,128}: ([A-Za-z0-9_.+:-]{1,140}) FOUND',raw)
        if match:
            if match[1].startswith((b'Heuristics.Limits.',b'Heuristics.Encrypted.')):return b'INCOMPLETE'
            return b'FOUND '+match[1]
    return b'INCOMPLETE'
def handle(client):
    fds=[]
    try:
        client.settimeout(3)
        cmd,fds,flags,_=socket.recv_fds(client,2,1)
        if flags&(socket.MSG_CTRUNC|socket.MSG_TRUNC):raise ValueError('Truncated request')
        if cmd==b'F' and len(fds)==1:
            inspect_fd(fds[0])
            return query(cmd,fds[0])
        if cmd in (b'V',b'P') and not fds:return query(cmd)
        return b'REJECTED'
    except (OSError,ValueError,KeyError):return b'UNAVAILABLE'
    finally:
        for fd in fds:os.close(fd)
if __name__=='__main__':
    with socket.socket(fileno=0) as client:
        try:client.sendall(handle(client)+b'\n')
        except OSError:pass
