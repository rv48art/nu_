"""ARM64 model checks. Keep release deadlines separate from functional results.
Lab executables live only in /run. Both variants use the installed model files.
"""
import hashlib,json,os,subprocess as sp,time,wave
from pathlib import Path
assert os.geteuid()!=0
p=Path('/usr/lib/nu-os/assistant')
lab=Path('/run/nu/ai-tests')
proof=json.loads((lab/'pairs.json').read_bytes())
assert not list(p.glob('lab-*'))
with wave.open('/run/nu/speech.wav','rb') as f:
    assert f.getframerate()==16000 and f.getsampwidth()==2 and f.getnchannels()==1
    data=f.readframes(f.getnframes())
message=b'<|im_start|>system\nAnswer in one sentence.<|im_end|>\n<|im_start|>user\nName the capital of France. /no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def run(path,opts,request,cap):
    start=time.monotonic()
    res=sp.run([path]+opts,input=request,capture_output=True,timeout=cap)
    taken=time.monotonic()-start
    print(path.name,res.returncode,'guest seconds',round(taken,2),res.stdout.decode('utf8','replace')[:240],flush=True)
    return res,taken
def test(name,settings,sample,answer,deadline,expiry,cap):
    prod=p/name
    probe=lab/('lab-'+name)
    assert proof[name]['production']==digest(prod) and proof[name]['comparison']==digest(probe)
    assert digest(prod)!=digest(probe)
    print('NU-AI-ARM-INSTALLED',name,deadline,'s cutoff. Running on TCG.',flush=True)
    res,taken=run(prod,settings,sample,3600)
    if res.returncode==0:
        assert answer in res.stdout.lower()
        print('NU-AI-ARM-SHIPPED-OK',name,flush=True)
        return True
    assert res.returncode==expiry and taken>=deadline-2,(res.returncode,taken,res.stderr[-240:])
    print('NU-AI-ARM-TIMEOUT',name,'TCG simulation. Checking identical sources with only the timeout extended.',flush=True)
    longer,taken=run(probe,settings,sample,cap)
    assert longer.returncode==0 and answer in longer.stdout.lower(),(longer.returncode,longer.stderr[-240:])
    print('NU-AI-ARM-LAB-OK',name,'Functional result with extended lab timer only.',flush=True)
    return False
speech=test('nu-dictate',[p/'ggml-tiny.bin','en'],data,b'country',46,6,7600)
chat=test('nu-model',[p/'Qwen3-0.6B-Q8_0.gguf','32','2'],message,b'paris',150,4,11000)
print('NU-TEST-CONTEXT-VERIFIED',flush=True)
if speech and chat:print('NU-AI-PASS',flush=True)
else:print('NU-AI-ARM-REVIEW Native hardware performance unverified.',flush=True)
print('NU-AI-ARM-FUNCTION-PASS',flush=True)
