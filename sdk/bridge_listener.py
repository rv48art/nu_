"""Local listener in a dedicated trusted directory; no automatic stale socket removal."""
import os, socket, stat
from bridge_ipc import serve_connection

class Listener:
    def __init__(self, directory, bridge, allowed_uid):
        if type(allowed_uid) is not int or allowed_uid < 0: raise ValueError('invalid uid')
        self.bridge, self.uid = bridge, allowed_uid
        self.fd = os.open(directory, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        self.sock = None
        self.identity = None
        try:
            s = os.fstat(self.fd)
            if s.st_uid != os.getuid() or stat.S_IMODE(s.st_mode) != 0o700: raise PermissionError('private directory required')
            self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.sock.bind(f'/proc/self/fd/{self.fd}/bridge.sock')
            s = os.stat('bridge.sock', dir_fd=self.fd, follow_symlinks=False)
            self.identity = (s.st_dev,s.st_ino)
            os.chmod('bridge.sock',0o600,dir_fd=self.fd)
            self.sock.listen(8)
        except BaseException:
            self.close(); raise
    def serve_once(self, timeout=1):
        self.sock.settimeout(timeout)
        try: conn,_ = self.sock.accept()
        except socket.timeout: return False
        serve_connection(conn,self.bridge,self.uid)
        return True
    def close(self):
        if self.sock is not None: self.sock.close(); self.sock=None
        if self.fd is not None:
            try:
                if self.identity is not None:
                    s=os.stat('bridge.sock',dir_fd=self.fd,follow_symlinks=False)
                    if stat.S_ISSOCK(s.st_mode) and (s.st_dev,s.st_ino)==self.identity: os.unlink('bridge.sock',dir_fd=self.fd)
            except FileNotFoundError: pass
            finally: os.close(self.fd); self.fd=None
    def __enter__(self): return self
    def __exit__(self,*args): self.close()
