"""Host-independent checks for file capabilities, editable programs and assets."""
from pathlib import Path
import hashlib
import io
import json
import sys
import tempfile
import unittest
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import nu_asset,nu_file,nu_language as nu,nu_project,nu_read,nu_unit

class Formats(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work=Path(tmp.name).resolve()
        self.src=(HERE/"examples/Read.nu").read_text("utf8")
        self.blob=nu.compile_text(self.src)
    def write(self,name,data):
        p=self.work/name;p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(data);return p
    def test_info(self):
        p=self.write("note.txt",b"nu_")
        a=list(nu_read.read(self.blob,p))
        self.assertEqual(a,[["note.txt","txt",3,hashlib.sha256(b"nu_").hexdigest()],[0,0]])
    def test_lines(self):
        p=self.write("note.txt","a\r\nβ\n\rlast".encode())
        a=list(nu_read.read(self.blob,p,"lines"))
        self.assertEqual(a[-1],[4,7])
        wrapped=self.work/"inside.nufile"
        nu_file.pack(p,wrapped)
        self.assertEqual(a,list(nu_read.read(self.blob,wrapped,"lines")))
    def test_bytes(self):
        source=nu.compile_text("load 0\npush 1\nsub\njz take\nhalt\ntake:\nload 7\nprint\nload 9\nprint\nload 10\nprint\nhalt")
        p=self.write("bits.xyz",bytes(range(129)))
        self.assertEqual(list(nu_read.read(source,p,"bytes")),[[],[128,0,1],[1,128,0],[]])
        self.assertEqual(list(nu_read.read(self.blob,p,"bytes"))[-1],[2,129])
    def test_untrusted(self):
        p=self.write("note.txt",b"read this")
        wrapped=self.work/"inside.nufile"
        nu_file.pack(p,wrapped)
        bad=wrapped.read_bytes()[:-1]
        wrapped.write_bytes(bad)
        with self.assertRaises(ValueError):next(nu_read.read(self.blob,wrapped,"bytes"))
        with self.assertRaises(ValueError):next(nu_read.read(self.blob,p,"unsafe"))
        for raw in (b"x"*4097,b"\xff",b"\x00"):
            p.write_bytes(raw)
            with self.assertRaises(ValueError):list(nu_read.read(self.blob,p,"lines"))
            with self.assertRaises(ValueError):nu_read.bind(["x="+str(p)],{})
    def test_scalar(self):
        text='"; halt\npush "another instruction"'
        p=self.write("plain.txt",text.encode())
        self.assertEqual(nu.execute(nu.compile_text('# @input msg\npush ""\nprint\nhalt',nu_read.bind(["msg="+str(p)],{}))),[text])
        with self.assertRaises(ValueError):nu_read.bind(["x="+str(p)],{"x":1})
        with self.assertRaises(ValueError):nu_read.bind(["_="+str(self.work)],{})
    def test_authoring(self):
        raw=(HERE/'examples/Bonus.nu').read_text('utf8')
        self.assertEqual(nu_unit.emit(raw),b"function bonus(base, items) {\n    return (base + items) * 3;\n}\n")
        target=raw.replace("javascript","python").replace("\nend\n","\n")
        self.assertEqual(nu_unit.emit(target),b"def bonus(base, items):\n    return (base + items) * 3\n")
        self.assertEqual(nu_unit.emit(target.replace("python","godot").replace("3 mul","9 mul")),
                         b"func bonus(base, items):\n    return (base + items) * 9\n")
        with self.assertRaises(ValueError):nu_unit.emit("# @unit 1 python\nadd")
    def test_no_partial(self):
        asset=self.write("src.nu",b'# @asset 1 text\nline "hello"\ninvalid\n')
        p=self.work/"out.txt"
        with self.assertRaises(ValueError):nu_project.one(asset,p)
        self.assertFalse(p.exists())
        asset.write_bytes(b'# @asset 1 text\nline "hello"\n')
        nu_project.one(asset,p)
        self.assertEqual(p.read_bytes(),b"hello\n")
        with self.assertRaises(FileExistsError):nu_project.one(asset,p)
        self.assertEqual(sorted(x.name for x in self.work.iterdir()),["out.txt","src.nu"])
    def test_binary(self):
        for ext,data in [(".txt",b"\xef\xbb\xbf[Title]\r\nlang=nu_\r\n"),(".raw",bytes(range(256))*257)]:
            src=io.BytesIO()
            nu_asset.import_stream(io.BytesIO(data),src,ext)
            src.seek(0)
            out=io.BytesIO()
            nu_asset.compile_stream(src,out)
            self.assertEqual(out.getvalue(),data)
            src.seek(0)
            with self.assertRaises(ValueError):nu_asset.compile_stream(src,limit=len(data)-1)
    def test_collection(self):
        p=self.write('projects/sample/source/Bonus.nu',(HERE/'examples/Bonus.nu').read_bytes())
        target=nu_unit.emit(p.read_bytes())
        row=[hashlib.sha256(target).hexdigest(),len(target),"javascript","source/Bonus.nu",{}]
        obj={"name":"sample","version":1,"assets":{},"units":{"rules/bonus.js":row}}
        index=self.write('projects/sample/project.json',json.dumps(obj).encode())
        self.assertEqual(nu_project.compile_project(self.work,"sample")["verified"],1)
        p.write_bytes(p.read_bytes().replace(b"3 mul",b"4 mul"))
        tree=self.work/"output"
        with self.assertRaises(ValueError):nu_project.compile_project(self.work,"sample",tree)
        self.assertFalse(tree.exists())
        report=nu_project.compile_project(self.work,"sample",tree,edited=True)
        self.assertEqual(report["changed"],1)
        self.assertIn(b"* 4;",(tree/"rules/bonus.js").read_bytes())
        for name in ("../thing","out/../thing","a\\b","con.txt","team/.env","x/y:stream","a/xx."):
            obj["units"]={name:row}
            index.write_text(json.dumps(obj),encoding="utf8")
            with self.assertRaises(ValueError):nu_project.load(self.work,"sample")

if __name__=="__main__":unittest.main()
