"""Trusted dispatcher for explicitly approved file pairs; not an OS sandbox."""
from dataclasses import dataclass
from pathlib import Path
from threading import RLock
@dataclass(frozen=True)
class Grant:
    source: str
    destination: str
    decrypt: bool = False
    folder: bool = False
    def __post_init__(self):
        for p in (self.source,self.destination):
            if not isinstance(p,str) or not Path(p).is_absolute() or '\x00' in p or '..' in Path(p).parts:
                raise ValueError('absolute approved path required')
        if type(self.decrypt) is not bool or type(self.folder) is not bool: raise ValueError('invalid flags')
        if self.source == self.destination: raise ValueError('identical paths')
class Bridge:
    def __init__(self,operate,grants):
        self._operate=operate
        self._lock=RLock()
        self._grants=frozenset(grants)
        if not all(isinstance(g,Grant) for g in self._grants): raise ValueError('invalid grant')
    def revoke(self, grant):
        """Trusted administrator only; waits for an active operation."""
        if not isinstance(grant,Grant): raise ValueError("invalid grant")
        with self._lock:
            self._grants=self._grants-{grant}
    def revoke_all(self):
        with self._lock:
            self._grants=frozenset()
    def dispatch(self,request):
        if type(request) is not dict or set(request)!={'source','destination','decrypt','folder'}: raise ValueError('invalid request')
        grant=Grant(**request)
        with self._lock:
            if grant not in self._grants: raise PermissionError('operation not approved')
            self._operate(grant.source,grant.destination,decrypt=grant.decrypt,folder=grant.folder)
        return {'status':'completed'}
