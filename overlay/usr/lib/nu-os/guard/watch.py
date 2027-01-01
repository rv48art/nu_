#!/usr/bin/python3 -I
# SPDX-License-Identifier: GPL-3.0-or-later
"""Wait for the engine before enabling permission checks. Never delay graphical login."""
from pathlib import Path
import os, socket, time
exe='/var/lib/nu-engine/current/sbin/clamonacc'
for _ in range(600):
    try:
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as conn:
            conn.settimeout(2)
            conn.connect('/run/nu-guard/clamd.sock')
            conn.sendall(b'zPING\0')
            if conn.recv(32).rstrip(b'\0\n')==b'PONG':
                os.execv(exe,[exe,'--foreground','--fdpass','--config-file=/etc/nu-guard/clamd.conf'])
    except OSError:pass
    time.sleep(1)
raise SystemExit('nu_ Guard could not confirm the scan engine')
