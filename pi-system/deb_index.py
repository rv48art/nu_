"""Bundle the tested installer, checksums and rendered screenshots without user state."""
from publish import *
import struct
from release import views
def shots(arch,label):
    check(re.fullmatch('desk-(pc|arm)[0-9]+',label) and arch in ('amd64','arm64'),'Test folder')
    home=w/'out'/label
    text=(w/'logs'/(label+'-console.txt')).read_text('utf8',errors='replace')
    path=home/package(arch)
    check('NU-APPS-PASS' in text and 'NU-VALIDATION-PASS' in text and bool(validate_ai(arch,text)) and sha(path)+'  '+path.name in text,'Checked complete package')
    check(sha(destination/'Packages'/path.name)==sha(path),'Ship only captured desktop')
    data={}
    for name in views:
        f=home/(name+'.png')
        pic=f.read_bytes()
        width,height=struct.unpack_from('>2I',pic,16)
        check(('View '+name+' '+str(width)+' '+str(height)+' ') in text and pic.startswith(b'\x89PNG') and pic.endswith(b'IEND\xaeB\x60\x82'),'Captured '+name)
        write(destination/'Screenshots'/arch/f.name,pic)
        data[name]=dict(width=width,height=height,file=f.name,sha256=sha(f))
    write(destination/'reports'/(label+'-views.json'),json.dumps(data,indent=2,ensure_ascii=False)+'\n')
    print('Release views verified',arch,len(data),flush=True)
def finish(pc,arm):
    packages_dir=destination/'Packages'
    meta={}
    for token,pkg in [('MODEL',modelname),('AMD64',package('amd64')),('ARM64',package('arm64'))]:
        file=packages_dir/pkg
        check(file.resolve()==file and packages_dir.resolve()==packages_dir and file.drive=='E:','Release directory')
        digest=sha(file)
        if token=='MODEL':check(digest==modelhash,'Shared data')
        else:
            label=pc if token=='AMD64' else arm
            check(digest+'  '+pkg in (w/'logs'/(label+'-console.txt')).read_text('utf8',errors='replace'),'Guest package checksum')
        meta[token]={'file':pkg,'size':file.stat().st_size,'sha256':digest}
    script=(src/'desktop/install.in').read_text('utf8')
    for k,row in meta.items():
        check(script.count('@'+k+'@')==1,'Installer template')
        script=script.replace('@'+k+'@',row['sha256'])
    write(packages_dir/'SHA256SUMS',''.join(v['sha256']+'  '+v['file']+'\n' for v in meta.values()))
    write(destination/'reports/Packages.json',json.dumps(meta,indent=2)+'\n')
    write(destination/'install.sh',script)
    write(destination/'Start here.md',(src/'desktop/Debian.md').read_bytes())
    print('Debian installer prepared',sha(destination/'install.sh'),flush=True)
if __name__=='__main__':
    if sys.argv[1]=='shots':shots(*sys.argv[2:])
    elif sys.argv[1]=='finish':finish(*sys.argv[2:])
    else:raise SystemExit(2)
