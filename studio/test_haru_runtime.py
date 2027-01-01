# SPDX-License-Identifier: GPL-3.0-or-later
"""Tiny inert test data for the platform-specific bundle reader."""
from pathlib import Path
import hashlib,io,json,sys,tempfile,unittest,zipfile
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'sdk'),str(ROOT/'studio')]
import haru_packs as game,haru_runtime as r,nu_file
def sha(data):return hashlib.sha256(data).hexdigest()

@unittest.skipUnless(sys.platform in game.HOSTS,'Host required')
class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.cache=self.root/'cache'
        self.folder=self.root/'games'
        self.table=self.root/'catalogue'
        self.table.mkdir()
        t=patch.object(game,'TABLE',self.table)
        t.start()
        self.addCleanup(t.stop)
        self.key='common-ground-steward'
        self.label=r.TARGETS[sys.platform][0]
        self.file=self.folder/'Steward'/self.label/(self.key+'.nufile')
        self.file.parent.mkdir(parents=True)
        self.exe=r.entry(self.key)
        self.members={self.exe:b'example',r.data_dir()+'/Game.dll':b'sample library'}
        self.make()
    def make(self,invalid='',bad_hash=False):
        rows=[]
        data=io.BytesIO()
        with zipfile.ZipFile(data,'w') as zip:
            for k,v in self.members.items():
                info=zipfile.ZipInfo(k)
                info.create_system=3
                info.external_attr=0o100644<<16
                if invalid=='deflated':info.compress_type=zipfile.ZIP_DEFLATED
                if invalid=='link':info.external_attr=0o120777<<16
                zip.writestr(info,v)
                rows.append([k,len(v),sha(v)])
        size=data.tell()
        data.seek(0)
        with self.file.open('wb') as f:nu_file.encode(data,f,self.key+'.zip',size)
        row=[self.key,'Common Ground','Steward',self.file.stat().st_size,sha(self.file.read_bytes()),
             '0'*64+'.png',sum(x[1] for x in rows),'a'*64 if bad_hash else r.fingerprint(rows)]
        source='\n'.join('push '+json.dumps(v)+'\nprint' for v in row)+'\nhalt\n'
        (self.table/('Steward-'+self.label+'.nu')).write_text(source,'utf8')
        self.item=r.catalogue(self.table)[self.key]
    def test_import_offline_and_progress(self):
        steps=[]
        path=game.stage(self.item,self.cache,self.folder,lambda n,total:steps.append((n,total)))
        self.assertEqual(steps,sorted(steps))
        self.assertEqual(steps[-1][0],steps[-1][1])
        self.assertEqual(path.read_bytes(),self.members[self.exe])
        self.assertTrue(game.cached(self.item,self.cache))
        self.assertEqual(path,game.stage(self.item,self.cache))
        self.assertFalse(any(self.cache.glob('.import-*')))
    def test_failed_checks_do_not_publish(self):
        for fault in ('deflated','link','pin','tree'):
            with self.subTest(fault=fault):
                self.make(fault,bad_hash=fault=='tree')
                if fault=='pin':self.file.write_bytes(b'broken')
                with self.assertRaises((ValueError,OSError)):game.stage(self.item,self.cache,self.folder)
                self.assertEqual(list(self.cache.iterdir()),[])
    def test_cancel(self):
        def stop(n,t):raise InterruptedError('Cancelled')
        with self.assertRaises(InterruptedError):game.stage(self.item,self.cache,self.folder,stop)
        self.assertEqual(list(self.cache.iterdir()),[])
    def test_forbidden_entries(self):
        for path in ('../escape.exe','X:/else.exe','lib.dll',r.data_dir()+'/../../outside.dll',
                     r.data_dir()+'/NUL.dll',r.data_dir()+'/Game.DLL',r.data_dir()+'/data.json:x'):
            self.members[path]=b'bad'
            self.make()
            with self.assertRaises(ValueError):game.stage(self.item,self.cache,self.folder)
            self.assertEqual(list(self.cache.iterdir()),[])
            del self.members[path]
    def test_changed_dependency(self):
        executable=game.stage(self.item,self.cache,self.folder)
        dll=executable.parent/r.data_dir()/'Game.dll'
        dll.write_bytes(b'bad')
        with self.assertRaises(OSError):game.stage(self.item,self.cache)
        dll.write_bytes(b'sample library')
        (dll.parent/'More.dll').write_bytes(b'extra')
        with self.assertRaises(OSError):game.stage(self.item,self.cache)

if __name__=='__main__':unittest.main()
