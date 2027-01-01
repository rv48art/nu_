"""Explicit credential providers; no automatic fallback."""
import os, subprocess
from dataclasses import dataclass
from recovery_encrypted import secret
from recovery_records import cleanup

@dataclass(frozen=True)
class PasswordProvider:
    directory: str
    password: str
    def load(self):
        return secret(self.directory,self.password)

class TPMProvider:
    """TPM-only sealing adapter. Encrypted blob persistence is caller-owned."""
    executable='/usr/bin/systemd-creds'
    def available(self):
        return os.access(self.executable,os.X_OK) and os.path.exists('/dev/tpmrm0')
    def _run(self,args,data):
        if not self.available(): raise RuntimeError('TPM unavailable; no fallback')
        result=subprocess.run([self.executable,*args],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30,check=True)
        return result.stdout
    def seal(self,key):
        if not isinstance(key,bytes) or len(key)!=32: raise ValueError('32-byte secret required')
        blob=self._run(['--with-key=tpm2','--name=harudots-recovery','--tpm2-pcrs=7','encrypt','-','-'],key)
        if not blob or len(blob)>65536: raise ValueError('invalid sealed blob')
        return blob
    def unseal(self,blob):
        if not isinstance(blob,bytes) or not 0<len(blob)<=65536: raise ValueError('invalid sealed blob')
        key=self._run(['--name=harudots-recovery','decrypt','-','-'],blob)
        if len(key)!=32: raise ValueError('invalid recovered secret')
        return key

def startup(provider,parent,*,checkpoint=None):
    key=provider.load()
    if not isinstance(key,bytes) or len(key)!=32: raise ValueError('invalid provider secret')
    if checkpoint is None: return cleanup(parent,key)
    checkpoint()
    return cleanup(parent,key,checkpoint=checkpoint)
