# SPDX-License-Identifier: GPL-3.0-or-later
"""Regression tests for local projects. No player or compiler is executed."""
from pathlib import Path
import hashlib,io,json,sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'sdk'),str(ROOT/'studio')]
import project_tools as tools
import nu_asset

def digest(data):
    return hashlib.sha256(data).hexdigest()

class ProjectTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.work=self.root/'editable'
        self.out=self.root/'build'
        self.src=self.root/'Collection'
        self.project=self.src/'projects/coffee'
        self.program=self.project/'source/demo.nu'
        self.program.parent.mkdir(parents=True)
        self.raw=b'push 144\nprint\n'
        self.program.write_bytes(self.raw)
        self.picture=b'list of local images\n'
        sha=digest(self.picture)
        self.asset=self.src/'resources'/sha[:2]/(sha+'.nu')
        self.asset.parent.mkdir(parents=True)
        with self.asset.open('xb') as f:
            nu_asset.import_stream(io.BytesIO(self.picture),f,'.txt')
        doc=[sha,len(self.picture),'text']
        unit=[digest(self.raw),len(self.raw),'nu','source/demo.nu',{}]
        self.data={'version':1,'name':'coffee','units':{'demo.nu':unit},
                   'assets':{'parts/art.txt':doc,'original.txt':doc}}
        self.index=self.project/'project.json'
        self.index.write_text(json.dumps(self.data),'utf8')
        self.info=tools.summary(self.src,'coffee')
        self.signature=self.info['manifest']
    def do(self,mode,target=None,edited=False,root=None):
        return tools.perform(mode,root or self.src,'coffee',self.signature,target,edited)
    def test_roundtrip(self):
        self.assertEqual(tools.list_projects(self.src),['coffee'])
        self.assertFalse(self.info['working'])
        self.assertEqual(self.do('check')['verified'],3)
        self.assertEqual(tools.source(self.src,'coffee','demo.nu',self.signature),self.program)
        self.assertEqual(self.do('copy',self.work)['verified'],3)
        self.assertTrue(tools.summary(self.work,'coffee')['working'])
        self.assertEqual(len(list((self.work/'resources').rglob('*.nu'))),1)
        self.assertEqual(self.do('build',self.out,root=self.work)['changed'],0)
        self.assertEqual((self.out/'parts/art.txt').read_bytes(),self.picture)
        self.assertEqual((self.out/'original.txt').read_bytes(),self.picture)
        self.assertEqual((self.out/'demo.nu').read_bytes(),self.raw)
    def test_intentional_edit_to_copy(self):
        self.do('copy',self.work)
        update=b'push 256\nprint\n'
        (self.work/self.program.relative_to(self.src)).write_bytes(update)
        with self.assertRaises(ValueError):self.do('build',self.out,root=self.work)
        self.assertFalse(self.out.exists())
        with self.assertRaises(ValueError):self.do('build',self.out,True)
        changed=self.do('build',self.out,True,self.work)
        self.assertEqual((changed['changed'],changed['verified']),(1,2))
        self.assertEqual(self.program.read_bytes(),self.raw)
        self.assertEqual((self.out/'demo.nu').read_bytes(),update)
    def test_destination_rules(self):
        for dest in (self.root,self.src,self.src/'output',self.root/'bad.',self.root/'NUL',self.root/'x:stream',self.root/'demo:stream'):
            with self.subTest(dest=dest):
                with self.assertRaises((ValueError,FileExistsError)):self.do('build',dest)
        with self.assertRaises(ValueError):self.do('check',self.out)
        with self.assertRaises(ValueError):self.do('run')
        self.assertEqual(self.program.read_bytes(),self.raw)
    def test_integrity_on_failed_copy(self):
        self.asset.write_bytes(b'broken')
        with self.assertRaises(ValueError):self.do('copy',self.work)
        with self.assertRaises(ValueError):self.do('build',self.out)
        self.assertEqual(list(self.root.iterdir()),[self.src])
    def test_invalid_key_or_member(self):
        for k in ('..','a/b','a.b','file:abc','A','a'*64):
            with self.assertRaises(ValueError):tools.summary(self.src,k)
        for k in ('../demo.nu','parts/art.txt','demo.nu:foo'):
            with self.assertRaises(ValueError):tools.source(self.src,'coffee',k,self.signature)
        for name in ('../outside.nu','abs\\file.nu','con.nu','game.nu:stream'):
            self.data['units']['demo.nu'][3]=name
            self.index.write_text(json.dumps(self.data),'utf8')
            with self.assertRaises(ValueError):tools.summary(self.src,'coffee')
    def test_stale_index_and_duplicate(self):
        self.index.write_bytes(self.index.read_bytes()+b'\n')
        with self.assertRaises(ValueError):self.do('copy',self.work)
        with self.assertRaises(ValueError):tools.source(self.src,'coffee','demo.nu',self.signature)
        self.index.write_bytes(b'{"name":"coffee","name":"wrong"}')
        with self.assertRaises(ValueError):tools.summary(self.src,'coffee')
    def test_require_valid_marker(self):
        self.do('copy',self.work)
        with self.assertRaises(ValueError):self.do('copy',self.out,root=self.work)
        marker=self.work/tools.MARKER
        for record in ({'name':'other','manifest':self.signature,'version':1},
                       {'name':'coffee','manifest':'0'*64,'version':1},
                       {'name':'coffee','manifest':self.signature,'version':True}):
            marker.write_text(json.dumps(record),'utf8')
            with self.assertRaises(ValueError):tools.summary(self.work,'coffee')
            with self.assertRaises(ValueError):self.do('build',self.out,True,self.work)
        self.assertFalse(self.out.exists())

if __name__=='__main__':unittest.main()
