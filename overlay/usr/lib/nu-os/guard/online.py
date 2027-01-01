#!/usr/bin/python3 -I
# SPDX-License-Identifier: GPL-3.0-or-later
"""Skip timer runs offline. A route is only a prerequisite, never evidence of a successful update."""
import subprocess,sys
for version in ('-4','-6'):
    try:
        c=subprocess.run(['/usr/sbin/ip',version,'route','show','default'],timeout=4,capture_output=True,check=True)
        if c.stdout.strip():sys.exit(0)
    except (OSError,subprocess.SubprocessError):pass
sys.exit(1)
