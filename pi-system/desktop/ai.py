"""Test both installed auku_ workers offline."""
from pathlib import Path
import subprocess as sp,wave,os,time
p=Path('/usr/lib/nu-os/assistant')
assert os.geteuid()!=0
sample=Path('/run/nu/speech.wav')
with wave.open(str(sample),'rb') as f:
    assert f.getframerate()==16000 and f.getsampwidth()==2 and f.getnchannels()==1
    data=f.readframes(f.getnframes())
def check(args,data,term):
    now=time.monotonic()
    res=sp.run(args,input=data,timeout=4200,capture_output=True)
    print(args[0].name,res.returncode,'seconds',round(time.monotonic()-now,2),res.stdout.decode('utf8','replace')[:320],flush=True)
    if res.returncode or term not in res.stdout.lower():raise ValueError(res.stderr[-230:])
check([p/'nu-dictate',p/'ggml-tiny.bin','en'],data,b'country')
text=b'<|im_start|>system\nAnswer in one sentence.<|im_end|>\n<|im_start|>user\nName the capital of France. /no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
check([p/'nu-model',p/'Qwen3-0.6B-Q8_0.gguf','32','2'],text,b'paris')
print('NU-AI-PASS',flush=True)
