"""Optional Linux kernel uevent watcher; polling remains mandatory."""
import socket, threading

def removal(packet, devices=None):
    fields=packet.split(b'\0')
    if not (b'ACTION=remove' in fields and b'SUBSYSTEM=block' in fields): return False
    if devices is None: return True
    names=[f[8:] for f in fields if f.startswith(b'DEVNAME=')]
    # Ambiguous events fail closed.
    return len(names)!=1 or not names[0] or names[0] in devices

class StorageEvents:
    def __init__(self, gate, *, devices=None):
        if devices is not None:
            if isinstance(devices,(str,bytes)): raise ValueError('Expected device collection')
            devices=frozenset(devices)
            if not devices or any(not isinstance(n,bytes) or not n or b'/' in n or b'\0' in n for n in devices):
                raise ValueError('Expected kernel block device names as bytes')
        self.devices=devices
        self.gate=gate; self.stop=threading.Event()
        self.sock=socket.socket(socket.AF_NETLINK,socket.SOCK_DGRAM,15)
        try:
            self.sock.bind((0,1)); self.sock.settimeout(.25)
        except BaseException:
            self.sock.close(); raise
        self.thread=threading.Thread(target=self.run,daemon=True)
    @classmethod
    def for_volume(cls, gate, mount, expected_uuid):
        from storage_identity import event_devices
        try:
            watcher = cls(gate, devices=event_devices(mount, expected_uuid))
            try:
                if watcher.devices != event_devices(mount, expected_uuid):
                    raise ValueError("Storage topology changed")
            except BaseException:
                watcher.sock.close()
                raise
            return watcher
        except BaseException:
            gate.lock()
            raise

    def run(self):
        while not self.stop.is_set():
            try:
                packet,addr=self.sock.recvfrom(65536)
                if addr[0]==0 and removal(packet,getattr(self,"devices",None)):
                    self.gate.lock(); return
            except socket.timeout: continue
            except Exception:
                self.gate.lock(); return
    def __enter__(self):
        self.thread.start(); return self
    def __exit__(self,*args):
        self.stop.set(); self.gate.lock(); self.thread.join(); self.sock.close()
