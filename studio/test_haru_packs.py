# SPDX-License-Identifier: GPL-3.0-or-later
"""Use tiny inert files for game import tests. None of the fixtures are executed."""
from pathlib import Path
import hashlib,sys,tempfile,unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'sdk'),str(ROOT/'studio')]
import haru_packs as pack
def digest(data):return hashlib.sha256(data).hexdigest()

@unittest.skipUnless(sys.platform in pack.HOSTS,'Windows or Linux')
class Import(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name).resolve()
        self.cache=self.root/'library'
        self.src=self.root/'release'
        (self.src/'packs').mkdir(parents=True)
        self.blob=b'map01'*512
        self.player=b'inert player'
        (self.src/'Player.bin').write_bytes(self.player)
        (self.src/'packs/reef.pck').write_bytes(self.blob)
        self.item=pack.Pack('reef','Reef','Test',len(self.blob),digest(self.blob),'0'*64+'.png')
        hosts=patch.dict(pack.HOSTS,{sys.platform:('Player.bin','game.bin',digest(self.player),len(self.player))})
        hosts.start()
        self.addCleanup(hosts.stop)

    def test_import_offline_copy(self):
        steps=[]
        f=pack.stage(self.item,self.cache,self.src,lambda n,total:steps.append((n,total)))
        self.assertEqual(f.read_bytes(),self.player)
        self.assertEqual((f.parent/'game.pck').read_bytes(),self.blob)
        self.assertTrue(pack.cached(self.item,self.cache))
        self.assertEqual(steps[-1][0],steps[-1][1])
        self.assertEqual(pack.stage(self.item,self.cache,None),f)
        self.assertEqual((self.src/'packs/reef.pck').read_bytes(),self.blob)
    def test_invalid_source(self):
        (self.src/'packs/reef.pck').write_bytes(self.blob[::-1])
        with self.assertRaises(OSError):pack.stage(self.item,self.cache,self.src)
        self.assertEqual(list(self.cache.iterdir()),[])
    def test_invalid_player(self):
        (self.src/'Player.bin').write_bytes(self.player[::-1])
        with self.assertRaises(OSError):pack.stage(self.item,self.cache,self.src)
        self.assertEqual(list(self.cache.iterdir()),[])
    def test_changed_cache(self):
        f=pack.stage(self.item,self.cache,self.src)
        (f.parent/'game.pck').write_bytes(self.blob[::-1])
        with self.assertRaises(OSError):pack.stage(self.item,self.cache,self.src)
        self.assertEqual((f.parent/'game.pck').read_bytes(),self.blob[::-1])
    def test_extra_files(self):
        f=pack.stage(self.item,self.cache,self.src)
        (f.parent/'extra.txt').write_bytes(b'other data')
        with self.assertRaises(OSError):pack.stage(self.item,self.cache)
    def test_cancellation(self):
        def stop(n,t):raise InterruptedError('Cancelled')
        with self.assertRaises(InterruptedError):pack.stage(self.item,self.cache,self.src,stop)
        self.assertFalse(pack.cached(self.item,self.cache))
        self.assertEqual(list(self.cache.iterdir()),[])
    def test_missing_and_invalid(self):
        with self.assertRaises(OSError):pack.stage(self.item,self.cache)
        item=pack.Pack('../unsafe','Text','Here',1,digest(b'x'),'')
        with self.assertRaises(ValueError):pack.stage(item,self.cache,self.src)
    def test_catalogue(self):
        f=self.root/'Collection.nu'
        vals=['reef','Reef','Test',str(len(self.blob)),digest(self.blob),'0'*64+'.png']
        code=''.join('push "' + v + '"\nprint\n' for v in vals)
        f.write_text(code+'halt\n',encoding='utf8')
        self.assertEqual(pack.catalogue(self.root),{'reef':self.item})
        for bad in (code+code,code.replace('reef','../unsafe'),code.replace('.png','.exe')):
            f.write_text(bad+'halt\n',encoding='utf8')
            with self.assertRaises(ValueError):pack.catalogue(self.root)
if __name__=='__main__':unittest.main()
