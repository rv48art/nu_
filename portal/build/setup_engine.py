# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare the pinned RVVM source for nu_ Portal's single-vCPU configuration."""
from pathlib import Path, PurePosixPath
import hashlib,sys,json,tarfile

work=Path(sys.argv[1]).absolute()
if work.resolve()!=work:raise SystemExit('Choose a local build directory')
wanted=json.loads(Path(__file__).with_name('rvvm.json').read_text('utf8'))
source=work/'inputs/rvvm.tar.gz'
if source.resolve()!=source or hashlib.sha256(source.read_bytes()).hexdigest()!=wanted['sha256']:
    raise SystemExit('RVVM archive does not match the pinned commit')
target=work/'engine-source'
if target.exists() and target.resolve()!=target:raise SystemExit('Use a regular build folder')
seen=set()
with tarfile.open(source) as files:
    for m in files:
        p=PurePosixPath(m.name)
        if p.is_absolute() or '..' in p.parts or '\\' in m.name or ':' in m.name or p.parts[0].lower()!='rvvm-'+wanted['commit']:
            raise SystemExit('Unexpected source path')
        if not m.isfile():continue
        rel='/'.join(p.parts[1:])
        dst=target/rel
        if dst.resolve()!=dst or rel.lower() in seen or m.size>24_000_000:raise SystemExit('Invalid source member')
        seen.add(rel.lower())
        with files.extractfile(m) as stream:data=stream.read()
        if rel=='src/devices/blk/nvme.c':
            if hashlib.sha256(data).hexdigest()!='3495f8f3a1f5cb2f8f391065890424b88c144b5be9db716a1abdef4dcbf799ea':
                raise SystemExit('Review the upstream NVMe implementation first')
            # Keep MPL notices. Only the single-vCPU scheduling choice changes.
            old=b'while (nvme_queue_dequeue(sq, &head)) {\n        if (sq_id) {'
            new=b'''while (nvme_queue_dequeue(sq, &head)) {
        // nu_ Portal, 2026-12-21 (MPL-2.0): finish requests on our one virtual CPU.
        // This keeps completion interrupts ordered with guest doorbell acknowledgements.
        const bool threaded = false;
        if (threaded && sq_id) {'''
            if data.count(old)!=1:raise SystemExit('Unknown NVMe implementation')
            data=data.replace(old,new)
            print('Portal NVMe SHA256',hashlib.sha256(data).hexdigest())
        dst.parent.mkdir(parents=True,exist_ok=True)
        if dst.exists():
            if dst.read_bytes()!=data:raise SystemExit('Different existing file '+rel)
        else:
            with dst.open('xb') as f:f.write(data)
if 'src/devices/blk/nvme.c' not in seen:raise SystemExit('Incomplete source')
if any(p.is_symlink() or p.resolve()!=p or (p.is_file() and p.relative_to(target).as_posix().lower() not in seen) for p in target.rglob('*')):
    raise SystemExit('Use a fresh build directory for the engine')
print('Prepared',len(seen),'RVVM source files, including the MPL-2.0 adaptation')
