import json
import unittest
from pathlib import Path
import nu_language as n

SOURCE = """# @slot delta 0
# @slot total 512
load @delta
jz start
load @delta
load @total
add
store @total
jump done
start:
push 0
store @total
done:
load @total
print
halt
"""


class SessionTests(unittest.TestCase):
    def make(self, source=SOURCE, **options):
        return n.Session(n.optimized(n.compile_text(source)), **options)

    def test_named_slots(self):
        raw=n.compile_text(SOURCE)
        numbered=SOURCE.replace('load @delta','load 0').replace('load @total','load 512').replace('store @total','store 512')
        self.assertEqual(raw,n.compile_text(numbered))
        self.assertEqual(raw,n.compile_text(n.notation(SOURCE)))
        self.assertEqual(n.notation(n.notation(SOURCE),False),SOURCE)

    def test_slot_diagnostics(self):
        for text,reason in [('load @bad','unknown slot'),('push hey','quoted string'),
                            ('# @slot x 4096','4095'),('# @slot x 1\n# @slot y 1','already declared'),
                            ('# @slot x 2\n# @slot x 3','already declared'),
                            ('store foo','whole-number'),('array @total','whole-number')]:
            with self.subTest(source=text),self.assertRaisesRegex(ValueError,'line [12] .*'+reason):
                n.compile_text(text+'\nhalt\n')

    def test_sessions_and_reset(self):
        a,b=self.make(),self.make()
        self.assertEqual([a.event(x) for x in (0,5,8,-3)],[[0],[5],[13],[10]])
        self.assertEqual(a.frames,4)
        self.assertEqual(b.event(0),[0])
        self.assertEqual(a.event(1),[11])
        a.reset()
        self.assertEqual(a.frames,0)
        with self.assertRaisesRegex(ValueError,'unset slot'):
            a.event(1)
        self.assertEqual(a.frames,0)
        self.assertEqual(a.event(0),[0])

    def test_invalid_field_does_not_change_state(self):
        a=self.make()
        a.event(0)
        for value in (True,False,None,[],{},float('nan'),float('inf'),-(2**63),2**63,'a'*4097,'\0'):
            with self.assertRaises(ValueError):
                a.event(value)
        with self.assertRaises(ValueError):
            a.event(*([0]*513))
        self.assertEqual(a.frames,1)
        self.assertEqual(a.event(2),[2])

    def test_rollback_of_mutable_state(self):
        p=self.make("""load 0
jz boot
load 0
push 1
eq
jz view
load 513
push 0
push 77
setindex
push 1
push 0
div
pop
jump view
boot:
push 33
array 1
store 513
load 513
store 514
view:
load 514
push 0
index
print
halt""")
        self.assertEqual(p.event(0),[33])
        with self.assertRaisesRegex(ValueError,'event 2'):
            p.event(1)
        self.assertEqual(p.event(2),[33])
        self.assertEqual(p.frames,2)

    def test_no_stack_leak_or_unbounded_loop(self):
        with self.assertRaisesRegex(ValueError,'values on stack'):
            self.make('push 1\nhalt').event()
        with self.assertRaisesRegex(ValueError,'instruction limit'):
            self.make('here:\njump here\nhalt',budget=11).event()
        for limit in (False,0,1000001):
            with self.assertRaises(ValueError):self.make(budget=limit)

    def test_old_output_is_unchanged(self):
        self.assertEqual(n.execute(n.compile_text('push 7\nprint\nhalt')),[7])


if __name__=='__main__':unittest.main()
