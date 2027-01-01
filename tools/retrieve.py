"""Read the build output from a dedicated QEMU raw drive on Windows."""
import argparse, tarfile, hashlib, shutil
from pathlib import Path
ap=argparse.ArgumentParser()
ap.add_argument('destination',type=Path)
ns=ap.parse_args()
p=ns.destination.resolve()
if not p.is_relative_to(Path.cwd().resolve()):
    raise SystemExit('Choose a project destination')
p.mkdir(parents=True,exist_ok=True)
with tarfile.open('.work/vm/output.raw') as z:
    for m in z:
        if not m.isfile():
            continue
        target=(p/m.name).resolve()
        if not target.is_relative_to(p) or ':' in m.name:
            raise SystemExit('Unexpected path')
        target.parent.mkdir(parents=True,exist_ok=True)
        with z.extractfile(m) as i, target.open('wb') as f:
            shutil.copyfileobj(i,f,2*1024*1024)
        if target.stat().st_size != m.size:
            raise SystemExit('Truncated file '+m.name)
        print(m.name,m.size,flush=True)
