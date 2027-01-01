"""Create a new SHA256SUMS for a clean, complete nu_ OS kit. Refuse existing manifests."""
from argparse import ArgumentParser
import hashlib
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent / 'templates'))
from verify_release import CORE, MANIFEST, all_files, kind, member, read_manifest


def generate(folder):
    root = folder.absolute()
    if kind(root) != 'directory':
        raise ValueError('Expected a local directory')
    files = sorted(all_files(root))
    if MANIFEST in files or not CORE.issubset(files):
        raise ValueError('Use a clean new kit without an existing SHA256SUMS')
    rows = []
    size = 0
    for name in files:
        p = member(root, name)
        if p.suffix.lower() in {'.qcow2','.vdi','.pyc','.vhdx','.pfx','.dmp'} or p.name.lower() in {
            'capture qa.exe','request.json','response.json','desktop.ini','thumbs.db'}:
            raise ValueError(f'Unintended test or local file {name}')
        before = p.stat()
        if before.st_size >= 100 * 1024**2:
            print('Reading', name, flush=True)
        with p.open('rb') as f:
            value = hashlib.file_digest(f, 'sha256').hexdigest()
        after = p.stat()
        if (before.st_mtime_ns,before.st_size)!=(after.st_mtime_ns,after.st_size):
            raise ValueError(f'File changed during verification {name}')
        size += after.st_size
        rows.append(f'{value}  {name}\n')
    data = ''.join(rows).encode('utf-8')
    read_manifest(data)
    if sorted(all_files(root)) != files:
        raise ValueError('The release file set changed')
    with (root / MANIFEST).open('xb') as f:
        f.write(data)
    print(f'{len(rows)} files, {size} bytes, manifest adds {len(data)} bytes.')
    print('Manifest SHA-256', hashlib.sha256(data).hexdigest())


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    generate(parser.parse_args().folder)
