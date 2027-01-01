"""In-process Guardian lifecycle; no privileged daemon or implicit fallback."""
from contextlib import contextmanager
from security_config import monitored_session, SecurityConfig
from recovery_provider import startup

@contextmanager
def guardian(previous,mount,password,registry_path,administrator_secret,expected_digest,*,expected_uuid,recovery_provider,recovery_parent,config=SecurityConfig()):
    with monitored_session(previous,mount,password,registry_path,administrator_secret,expected_digest,expected_uuid=expected_uuid,config=config) as gate:
        gate.check()
        removed=startup(recovery_provider,recovery_parent,checkpoint=gate.check)
        gate.check()
        yield gate,tuple(removed)
