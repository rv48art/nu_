"""Opt-in installation of the user unit; never starts or enables it."""
import argparse, os, subprocess
from pathlib import Path
UNIT='harudots-guardian.service'
def manage(action, home=None, run=subprocess.run):
    home=Path.home() if home is None else Path(home)
    sdk=home/'.local/share/harudots'
    target=home/'.config/systemd/user'/UNIT
    source=sdk/'deployment'/UNIT
    def ctl(*args):
        return run(['systemctl','--user',*args],check=True)
    if action=='status': return ctl('status',UNIT)
    if action=='install':
        if not (sdk/'.venv/bin/python').is_file(): raise FileNotFoundError('run SDK setup first')
        data=source.read_bytes()
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as f: f.write(data)
        return ctl('daemon-reload')
    if action=='remove':
        if target.is_symlink() or target.read_bytes()!=source.read_bytes(): raise PermissionError('unit differs from SDK')
        ctl('stop',UNIT); ctl('disable',UNIT)
        target.unlink(); return ctl('daemon-reload')
    raise ValueError('unknown action')
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['install','remove','status']); manage(p.parse_args().action)
