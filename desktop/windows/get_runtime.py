from pathlib import Path
import urllib.request as web,hashlib,json,shutil,sys,zipfile
from urllib.parse import urlparse

def download(folder,entries):
    folder.mkdir(exist_ok=True,parents=True)
    for name,(url,digest,size) in entries.items():
        remote=urlparse(url)
        if remote.scheme!='https' or remote.netloc not in ('files.pythonhosted.org','www.python.org') or remote.path.split('/')[-1]!=name or Path(name).name!=name:
            raise ValueError('Unexpected input address')
        file=folder/name
        dst=file.with_suffix(file.suffix+'.part')
        if not file.exists():
            h=hashlib.sha256()
            with web.urlopen(url,timeout=60) as response,dst.open('xb') as f:
                if response.geturl()!=url: raise OSError('Unexpected redirect')
                while data:=response.read(1048576):
                    if f.tell()+len(data)>size:raise OSError('Wrong size')
                    h.update(data)
                    f.write(data)
                if h.hexdigest()!=digest or f.tell()!=size:raise OSError('Verification failed')
            dst.rename(file)
        with file.open('rb') as f:
            if file.stat().st_size!=size or hashlib.file_digest(f,'sha256').hexdigest()!=digest:raise ValueError('Changed input '+name)
        with zipfile.ZipFile(file) as z:
            if z.testzip():raise ValueError('Broken archive '+name)
            print('PASS',name,size,'bytes',len(z.namelist()),'entries',flush=True)

if __name__=='__main__':
    download(Path(sys.argv[1]),json.loads(Path(__file__).with_name('python.json').read_text('utf8')))
