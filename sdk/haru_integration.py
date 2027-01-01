"""Trusted in-process nu_ OS adapter. Keep the historical module name for callers."""
from contextlib import contextmanager
from security_config import SecurityConfig
from session_guard import SessionGate
from managed_vault import operate_monitored


def guardian(*args, **kwargs):
    # Load Linux storage dependencies only when opening a real vault.
    import sys
    if sys.platform != 'linux':
        raise NotImplementedError('The nu_ OS managed vault requires Linux')
    from guardian_service import guardian as open_guardian
    return open_guardian(*args, **kwargs)

@contextmanager
def protected_vault(mount,password,registry_path,administrator_secret,expected_digest,*,expected_uuid,recovery_provider,recovery_parent,config=SecurityConfig()):
    previous=SessionGate(lambda:None)
    previous.lock()
    with guardian(previous,mount,password,registry_path,administrator_secret,expected_digest,expected_uuid=expected_uuid,recovery_provider=recovery_provider,recovery_parent=recovery_parent,config=config) as (gate,removed):
        def operate(source,destination,*,decrypt=False,folder=False):
            gate.activity()
            return operate_monitored(mount,password,registry_path,administrator_secret,expected_digest,source,destination,expected_uuid=expected_uuid,decrypt=decrypt,folder=folder,session=gate)
        try:
            yield operate,removed
        finally:
            gate.lock()
