"""Durable administrator journal. Startup must finish before serving requests."""
import os, stat, fcntl, secrets
from recovery_records import parent_fd

class JournalStore:
    def __init__(self, directory, journal):
        self.directory, self.journal = directory, journal
    def stage(self, old, new):
        record = self.journal.authorize(old, new)
        fd = parent_fd(self.directory)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            name = '.journal-' + secrets.token_hex(16)
            f = os.open(name, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600, dir_fd=fd)
            try:
                with os.fdopen(f, 'wb') as out:
                    out.write(record); out.flush(); os.fsync(out.fileno())
                os.link(name, 'pending', src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
            finally:
                os.unlink(name, dir_fd=fd)
            os.fsync(fd)
        finally: os.close(fd)
    def startup(self):
        fd = parent_fd(self.directory)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            try: f = os.open('pending', os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK, dir_fd=fd)
            except FileNotFoundError: return None
            with os.fdopen(f, 'rb') as inp:
                s = os.fstat(inp.fileno())
                if not stat.S_ISREG(s.st_mode) or s.st_uid != os.getuid() or stat.S_IMODE(s.st_mode) != 0o600 or s.st_nlink != 1:
                    raise PermissionError('unsafe journal')
                record = inp.read(97)
            result = self.journal.recover(record)
            os.unlink('pending', dir_fd=fd); os.fsync(fd)
            return result
        finally: os.close(fd)
