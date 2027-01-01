"""End-to-end process timing, including native startup and file loading."""
import json, pathlib, subprocess, tempfile, time, statistics, platform
import language5, constants

def main():
    root=pathlib.Path(__file__).resolve().parent
    cases={'scalar_loop':'x=0\ns=0\nwhile x<2000:\n s=s+x\n x=x+1\nprint(s)', 'recursion':'def f(x):\n if x<2:\n  return 1\n return x*f(x-1)\nprint(f(10))'}
    results=[]
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d)/'program'
        for name,source in cases.items():
            raw=language5.compile(source); expected=language5.run(raw)
            for fmt,blob in [('VM5',raw),('VM6',constants.pack(raw))]:
                p.write_bytes(blob); times=[]
                for _ in range(15):
                    start=time.perf_counter(); r=subprocess.run([str(root/'native'),str(p)],capture_output=True,text=True,check=True,timeout=5); times.append((time.perf_counter()-start)*1000)
                    assert list(map(float,r.stdout.splitlines()))==expected
                results.append(dict(case=name,format=blob[:3].decode(),bytes=len(blob),median_ms=round(statistics.median(times),3),runs=len(times),output=expected))
    print(json.dumps(dict(platform=platform.platform(),results=results),indent=2))
if __name__=='__main__': main()
