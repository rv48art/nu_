"""Non-destructive migration of legacy recovery secrets."""
import os, hmac, secrets
from recovery_records import parent_fd
import recovery_startup as legacy
import recovery_encrypted as encrypted
from patternkey import wrap

def migrate(directory, password):
    if not isinstance(password,str) or len(password)<12:
        raise ValueError('password must contain at least 12 characters')
    key=legacy.secret(directory)
    blob=wrap(key,password)
    fd=parent_fd(directory)
    tmp='.migration-'+secrets.token_hex(16)
    created=False
    try:
        f=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
        created=True
        with os.fdopen(f,'wb') as out:
            out.write(blob); out.flush(); os.fsync(out.fileno())
        os.link(tmp,encrypted.NAME,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        os.unlink(tmp,dir_fd=fd); created=False
        os.fsync(fd)
        if not hmac.compare_digest(key,encrypted.secret(directory,password)):
            raise ValueError('migration verification failed')
    finally:
        if created: os.unlink(tmp,dir_fd=fd)
        os.close(fd)
