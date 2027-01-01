from pathlib import Path
import tempfile,subprocess,re,sys
root=Path.cwd()
src=(root/'.work/language/Symbols.html').read_text('utf8')
inject=(root/'tools/test_symbols.js').read_text('utf8')
page=src.replace('</body>','<script>'+inject+'</script></body>')
browser=Path(r'C:/Program Files/Google/Chrome/Application/chrome.exe')
if len(sys.argv)>1:browser=Path(sys.argv[1])
with tempfile.TemporaryDirectory(dir=root/'.work/tmp',prefix='symbols-') as name:
    d=Path(name)
    html=d/'test.html'
    html.write_text(page,encoding='utf8')
    for w,h in ((1440,1000),(960,768),(412,920),(320,820)):
        args=[browser,'--headless','--disable-gpu','--disable-extensions','--disable-background-networking','--disable-sync','--no-default-browser-check','--no-first-run','--disable-breakpad','--disable-component-update','--user-data-dir='+str(d/'profile'),f'--window-size={max(530,w)},1050','--virtual-time-budget=120000','--dump-dom']
        frame=d/'probe.html'
        frame.write_text(f'<!doctype html><meta charset="utf-8"><body><script>window.addEventListener("message",e=>document.body.textContent=e.data);</script><iframe width="{w}" height="{h}" src="test.html"></iframe>',encoding='utf8')
        proc=subprocess.run([*args,frame.as_uri()],capture_output=True,timeout=60,creationflags=subprocess.CREATE_NO_WINDOW)
        report=re.search('<body[^>]*>((?:PASS|FAILED) [^<]+)</body>',proc.stdout.decode('utf8','replace'))
        if not report or proc.returncode:raise ValueError((w,h,proc.returncode))
        print(f'{w}x{h}',report[1])
        if report[1]!='PASS 176 checks':raise ValueError('Browser check failed')
