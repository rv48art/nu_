"""Named constants are ordinary push operations with reviewed, typed overrides."""
import unittest
import nu_language as n


class Inputs(unittest.TestCase):
    source='# @input edition\npush "Open"\nprint\npush "Open"\nprint\nhalt'

    def test_default_does_not_change_bytecode(self):
        self.assertEqual(n.compile_text(self.source),n.compile_text(self.source.split('\n',1)[1]))

    def test_binding_does_not_modify_matching_literals(self):
        supplied={'edition':'Hardware'}
        raw=n.compile_text(self.source,supplied)
        self.assertEqual(n.execute(raw),['Hardware','Open'])
        self.assertEqual(n.execute(n.optimized(raw), True),['Hardware','Open'])
        self.assertEqual(supplied,{'edition':'Hardware'})

    def test_newline_is_only_data(self):
        text='a"\nhalt\nprint'
        self.assertEqual(n.execute(n.compile_text(self.source,{'edition':text})),[text,'Open'])

    def test_invalid_declarations(self):
        for text in ['# @input a','# @input a\n# @input b\npush 1\nhalt',
                     '# @input a\nstore 0\nhalt','# @input 7\npush 1\nhalt',
                     '# @input a\npush 1\n# @input a\npush 2\nhalt']:
            with self.subTest(text=text), self.assertRaises(ValueError):
                n.compile_text(text)

    def test_wrong_inputs(self):
        for supplied in [{'unknown':'Open'},{'edition':1},{'edition':False},{'edition':['a']},
                         {'edition':'x'*4097},{'edition':'\0'}]:
            with self.assertRaises(ValueError):
                n.compile_text(self.source,supplied)

    def test_notation(self):
        text='# halt\n  push "push"\n  print\nstart:\n  push 8\ntriangle:horizontal\nprint\nhalt\n'
        result=n.notation(text)
        self.assertIn('# halt\n',result)
        self.assertIn('  '+chr(0xe001)+' "push"',result)
        self.assertIn('start:\n',result)
        self.assertEqual(n.compile_text(result),n.compile_text(text))
        self.assertEqual(n.compile_text(n.notation(result,False)),n.compile_text(text))

    def test_all_notations(self):
        for name in [*n.NAMES,*n.geo.PATTERNS]:
            char=n.notation(name)
            self.assertEqual(char,chr(0xe000+n.TOKENS[name]))
            self.assertEqual(n.TOKENS[n.notation(char,False)],n.TOKENS[name])

    def test_numbers(self):
        src='# @input x\npush 1\n# @input y\npush 1.0\nmul\nprint\nhalt'
        self.assertEqual(n.execute(n.compile_text(src,n.arguments(['x=4','y=-1.25']))),[-5.0])
        for bad in [{'x':2**63},{'x':True},{'y':float('inf')},{'x':'3'}]:
            with self.assertRaises(ValueError):
                n.compile_text(src,bad)

    def test_command_line_arguments(self):
        self.assertEqual(n.arguments(['x="123"','a=Open','b=-30','c=0.25','z=one=two']),
                         {'x':'123','a':'Open','b':-30,'c':0.25,'z':'one=two'})
        for pairs in [['a=1','a=2'],['key'],['=v'],['a b=x'],['a="']]:
            with self.assertRaises(ValueError):
                n.arguments(pairs)
