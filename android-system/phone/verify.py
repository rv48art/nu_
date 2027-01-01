from pathlib import Path
import os,hashlib,zipfile,json,sys
url='https://ci.android.com/builds/submitted/17174557/aosp_cf_arm64_only_phone-userdebug/latest/aosp_cf_arm64_only_phone-img-17174557.zip'
expected=1314229765
def review(file):
    if file.stat().st_size!=expected or file.resolve()!=file:raise ValueError('Check the reference archive')
    with file.open('rb') as r:digest=hashlib.file_digest(r,'sha256').hexdigest()
    if digest!='2e28335423abb020bba47a8c2f3836e59151e7dd0e56a727b58c4680f0e1c538':raise ValueError('Different AOSP build or corrupt archive')
    print('AOSP ARM64 reference',file.name,expected,digest,flush=True)
    with zipfile.ZipFile(file) as z:
        if len(set(z.namelist()))!=len(z.namelist()) or z.testzip():raise ValueError('Invalid ZIP')
        entries={}
        for i in z.infolist():
            if i.is_dir():continue
            if '..' in i.filename or i.filename.startswith('/') or ':' in i.filename or '\\' in i.filename:raise ValueError('Invalid member')
            with z.open(i) as r:b=r.read(8)
            entries[i.filename]={'size':i.file_size,'compressed':i.compress_size,'header':b.hex()}
            if i.filename.endswith('.img') or 'info' in i.filename:print(i.filename,i.file_size,b.hex(),flush=True)
        meta=dict(source=url,sha256=digest,files=entries)
        print('Verified archive members',len(entries))
        return meta
if __name__=='__main__':
    stock=Path(os.environ['NU_WORK'])/'arm-phone/inputs'
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
    from asset_paths import arm
    file=arm(stock)
    result=review(file)
    (stock/'build.json').write_text(json.dumps(result,indent=2)+'\n','utf8')
