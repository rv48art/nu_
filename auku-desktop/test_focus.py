# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
import engine as e

class FocusTests(unittest.TestCase):
    def test_guidance(self):
        for mode,(title,category) in enumerate([('Auto','General'),('Explain','Knowledge'),('Write','Creative'),('Code','Code'),('Plan','How-to')]):
            name,topic,guide,hint=e.focus(mode)
            self.assertEqual((name,topic),(title,category))
            self.assertTrue(hint)
            choice=e.local(e.default_data(),'Hello',mode)
            self.assertEqual(choice['topic'],topic)
            self.assertIn(guide,choice['system'])
    def test_ordinary_commands_win(self):
        for mode in range(5):
            self.assertEqual(e.local(e.default_data(),'12 + 7',mode)['a'],'19')
            self.assertIn('7B',e.local(e.default_data(),'Who are you?',mode)['a'])
    def test_preference_and_saved_model(self):
        d=e.default_data()
        e.vote(d,'Code',3)
        self.assertEqual(e.local(d,'Hello',3)['style'],3)
        self.assertEqual(e.add_model(d,e.BASE,e.BASE_PIN,'Qwen'),e.DEFAULT)
        self.assertEqual(e.add_model(d,'example:local','b'*64,'Example'),'example:local')
        self.assertEqual(e.MODELS.pop('example:local'),('Example','b'*64))
        with self.assertRaises(ValueError):e.add_model(d,'example:cloud','b'*64,'Invalid')
if __name__=='__main__':unittest.main()
