#!/usr/bin/python3 -I
# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import os,sys,subprocess,json,time
state=Path('/var/lib/nu-signature-state')
engine=Path('/var/lib/nu-engine/current').resolve(strict=True)
result={'time':int(time.time()),'ok':False,'warning':False}
try:
    proc=subprocess.run([engine/'bin/freshclam','--stdout','--config-file=/etc/nu-guard/freshclam.conf'],
        env={'LD_LIBRARY_PATH':str(engine/'lib'),'PATH':'/usr/bin:/bin','LC_ALL':'C'},
        text=True,errors='replace',timeout=660,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
    print(proc.stdout[-2000:])
    result.update(time=int(time.time()),ok=proc.returncode==0,warning='OUTDATED' in proc.stdout)
    if proc.returncode:raise SystemExit(proc.returncode)
finally:
    p=state/'last.tmp'
    p.write_text(json.dumps(result)+'\n')
    p.chmod(0o644);os.replace(p,state/'last.json')
