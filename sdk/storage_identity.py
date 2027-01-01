"""Optional LUKS volume identity check; UUIDs are cloneable, not secrets."""
import json, uuid, subprocess
from pathlib import Path
from usbkey import verify_mount

def run(args):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=10).stdout

def canonical(value):
    return str(uuid.UUID(value))

def _topology(mount):
    root = verify_mount(mount)
    rows = json.loads(run(['findmnt','--json','--mountpoint',str(root),'--output','SOURCE,TARGET']))['filesystems']
    if len(rows)!=1 or Path(rows[0]['target']).resolve()!=root:
        raise ValueError('Mount mismatch')
    source=rows[0]['source'].split('[',1)[0]
    if not source.startswith('/dev/'):
        raise ValueError('Not a block device')
    nodes=json.loads(run(['lsblk','--json','--inverse','--paths','--output','NAME,KNAME,TYPE,FSTYPE,UUID,TRAN',source]))['blockdevices']
    def walk(items):
        for item in items:
            yield item
            yield from walk(item.get('children',[]))
    chain=list(walk(nodes))
    if not any(n.get('type')=='crypt' for n in chain) or not any(n.get('tran')=='usb' for n in chain):
        raise ValueError('Encrypted USB required')
    ids={canonical(n['uuid']) for n in chain if n.get('fstype')=='crypto_LUKS'}
    if len(ids)!=1 or verify_mount(mount)!=root:
        raise ValueError('Ambiguous or changed volume')
    return ids.pop(), chain

def identify(mount):
    return _topology(mount)[0]

def event_devices(mount, expected_uuid):
    """Return kernel names for the verified encrypted volume and its dependencies."""
    identity, chain = _topology(mount)
    if identity != canonical(expected_uuid):
        raise ValueError("Unexpected LUKS volume")
    names = set()
    for node in chain:
        name = node.get("kname")
        if not isinstance(name, str): raise ValueError("Missing kernel name")
        name = name.removeprefix("/dev/")
        if not name or "/" in name or "\0" in name: raise ValueError("Invalid kernel name")
        names.add(name.encode("ascii"))
    if not names: raise ValueError("Empty topology")
    return frozenset(names)

def require(mount, expected_uuid):
    if identify(mount)!=canonical(expected_uuid):
        raise ValueError('Unexpected LUKS volume')
