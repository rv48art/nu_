"""Validated, non-secret configuration for managed sessions."""
from dataclasses import dataclass
import json, math
from contextlib import contextmanager, ExitStack
from session_guard import SessionMonitor
from storage_events import StorageEvents

@dataclass(frozen=True)
class SecurityConfig:
    timeout: float = 300
    interval: float = 1
    events: str = 'conservative'
    def __post_init__(self):
        for value, maximum in ((self.timeout,86400),(self.interval,60)):
            if type(value) not in (int,float) or not math.isfinite(value) or not 0 < value <= maximum:
                raise ValueError('invalid timing')
        if self.interval > self.timeout: raise ValueError('poll interval exceeds timeout')
        if self.events not in ('conservative','targeted'): raise ValueError('invalid event policy')
    @classmethod
    def parse(cls, raw):
        if not isinstance(raw,(str,bytes)) or len(raw)>4096: raise ValueError('invalid config size')
        def unique(pairs):
            result={}
            for k,v in pairs:
                if k in result: raise ValueError('duplicate config key')
                result[k]=v
            return result
        obj=json.loads(raw,object_pairs_hook=unique)
        if type(obj) is not dict or set(obj)-{'timeout','interval','events'}: raise ValueError('invalid config keys')
        return cls(**obj)

@contextmanager
def monitored_session(previous,mount,password,registry_path,administrator_secret,expected_digest,*,expected_uuid,config=SecurityConfig()):
    from managed_vault import renew_session
    if not isinstance(config,SecurityConfig): raise TypeError('expected SecurityConfig')
    gate=renew_session(previous,mount,password,registry_path,administrator_secret,expected_digest,expected_uuid=expected_uuid,timeout=config.timeout)
    try:
        with ExitStack() as stack:
            stack.enter_context(SessionMonitor(gate,config.interval))
            watcher=StorageEvents.for_volume(gate,mount,expected_uuid) if config.events=='targeted' else StorageEvents(gate)
            stack.enter_context(watcher)
            gate.check()
            yield gate
    finally:
        gate.lock()
