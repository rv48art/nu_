"""Cooperative, keyless session gate for a single trusted process."""
import time, math, threading
class SessionLocked(PermissionError): pass
class SessionGate:
    def __init__(self, verify, timeout=300, *, clock=time.monotonic):
        if isinstance(timeout,bool) or not isinstance(timeout,(int,float)) or not math.isfinite(timeout) or timeout<=0: raise ValueError('invalid timeout')
        self._verify=verify; self._timeout=timeout; self._clock=clock
        self._lock=threading.RLock(); self._closed=False; self._last=clock()
        self.check()
    def lock(self):
        with self._lock: self._closed=True
    def check(self):
        with self._lock:
            if self._closed or self._clock()-self._last>=self._timeout:
                self._closed=True; raise SessionLocked('session locked')
            try: self._verify()
            except Exception as e:
                self._closed=True; raise SessionLocked('storage verification failed') from e
            if self._clock()-self._last>=self._timeout:
                self._closed=True; raise SessionLocked('session expired')
    def activity(self):
        with self._lock:
            self.check(); self._last=self._clock()

class SessionMonitor:
    """Explicitly started monitor; closing it also locks the gate."""
    def __init__(self, gate, interval=1.0):
        if isinstance(interval,bool) or not isinstance(interval,(int,float)) or not math.isfinite(interval) or interval<=0:
            raise ValueError('invalid interval')
        self.gate=gate; self.interval=interval
        self._stop=threading.Event(); self.locked=threading.Event()
        self._thread=threading.Thread(target=self._run,daemon=True)
    def _run(self):
        while not self._stop.is_set():
            try: self.gate.check()
            except Exception:
                self.gate.lock(); self.locked.set(); return
            self._stop.wait(self.interval)
    def start(self):
        self._thread.start(); return self
    def close(self):
        self._stop.set(); self.gate.lock(); self.locked.set()
        if self._thread.ident is not None: self._thread.join()
    def __enter__(self): return self.start()
    def __exit__(self,*args): self.close()
