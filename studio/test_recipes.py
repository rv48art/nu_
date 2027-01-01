"""Exercise every shipped OS program as portable VM bytecode."""
import math
from pathlib import Path
import unittest
import recipes
from recipes import nu


class Recipes(unittest.TestCase):
    def test_source_inventory(self):
        names={p.stem for p in recipes.SYSTEM.glob('*.nu')}
        self.assertEqual(names,set(recipes.PROGRAMS))
        for name,(desc,sym) in recipes.PROGRAMS.items():
            self.assertIn(sym,nu.TOKENS)
            self.assertTrue(desc)
            self.assertTrue(recipes.run(name))

    def test_build_rejects_unknown(self):
        self.assertEqual(recipes.run('Build',edition='Unknown'),['Unknown edition'])
        self.assertEqual(recipes.run('Edition',edition='Unknown'),['Unknown edition'])
        with self.assertRaises(ValueError):
            recipes.run('../Build')

    def test_build_orders_and_resource_limits(self):
        for choice,editions in [('All',['Open','Hardware']),('Open',['Open']),('Hardware',['Hardware'])]:
            plan=recipes.run('Build',edition=choice,threads=200,memory=99999)
            self.assertEqual(plan[:5],[6,6144,'verify-inputs','prepare-base','test-language'])
            self.assertEqual(plan[5:-2],[step+' '+e for e in editions for step in ('assemble','audit')])
            self.assertEqual(plan[-2:],['package-vm','verify-bundle'])
        self.assertEqual(recipes.run('Build',threads=1,memory=256)[:2],[1,4096])

    def test_firmware_split(self):
        for e in ('Open','Hardware'):
            policy,kernel,iso,title,*sources=recipes.run('Edition',edition=e)
            self.assertIn(e,iso)
            self.assertIn(e,title)
            self.assertTrue(kernel.endswith('amd64'))
            self.assertEqual(policy.startswith('remove'),e=='Open')
            self.assertEqual(len(sources),3)
            for s in sources:
                self.assertIn('signed-by=',s)
                self.assertIn('https://deb.debian.org/',s)
                self.assertEqual('non-free' in s,e=='Hardware')

    def test_live_and_local_menus(self):
        for live in (True,False):
            desktop=recipes.workspace(live)
            self.assertEqual('Install nu_ OS' in desktop['session'],live)
            self.assertEqual('Browse symbols' in desktop['session'],not live)
            self.assertEqual(len(desktop['dock']),6)
            self.assertEqual(sum(len(items) for items in desktop.values()),34)
            self.assertEqual(desktop['quick'],['Studio','Create','Games','nu_ Files','Oidar','nu_ Guard','Firefox'])

    def test_uefi_and_bios_options(self):
        for mode in ('grub','bios'):
            lines=recipes.run('Boot',loader=mode)
            kernels=[l for l in lines if 'boot=live' in l]
            self.assertEqual(len(kernels),3)
            for line,opt in zip(kernels,['quiet splash','verify-checksums','nomodeset']):
                self.assertIn('apparmor=1 security=apparmor',line)
                self.assertIn(opt,line)
                self.assertEqual('findiso=' in line, mode=='grub')
        self.assertEqual(recipes.run('Boot',loader='other'),['Unknown bootloader'])

    def test_firewall_and_services(self):
        fw='\n'.join(recipes.run('Firewall'))
        self.assertEqual(fw.count('policy drop;'),2)
        self.assertIn('udp sport 67',fw)
        self.assertNotIn('udp sport 67','\n'.join(recipes.run('Firewall',dhcp=0)))
        self.assertEqual(len(recipes.run('Kernel')),31)
        for live in (1,0):
            units=recipes.run('Services',installed=1-live)
            self.assertIn('enable nftables.service',units)
            self.assertIn('enable apparmor.service',units)
            self.assertEqual('disable bluetooth.service' in units,bool(live))

    def test_health_priority(self):
        self.assertIn('Secure Boot is on',recipes.run('Health')[0])
        self.assertIn('Live changes',recipes.run('Health',live=1)[0])
        self.assertIn('Firewall activity',recipes.run('Health',firewall='Inactive',apparmor='Unavailable')[0])
        self.assertIn('AppArmor activity',recipes.run('Health',apparmor='Inactive',updates='Disabled')[0])
        self.assertIn('Automatic updates',recipes.run('Health',updates='Disabled')[0])
        self.assertIn('not confirmed',recipes.run('Health',secure='Legacy BIOS')[0])

    def test_geometry(self):
        bands=recipes.curves()
        self.assertEqual(len(bands),168)
        for k,points in enumerate(bands):
            self.assertEqual(len(points),243)
            self.assertAlmostEqual(points[1],points[-2])
            self.assertAlmostEqual(points[2],points[-1])
            a=k/168*math.tau
            self.assertAlmostEqual(points[0],35*math.cos(a))
            for j in range(121):
                t=j/120*math.tau
                r=285+77*math.cos(3*t+a)+31*math.sin(2*t-a)
                self.assertAlmostEqual(points[1+j*2],r*math.cos(t)*1.13)
                self.assertAlmostEqual(points[2+j*2],r*math.sin(t)*.83+58*math.sin(2*t+a))

    def test_release_gate(self):
        facts=dict(edition='Open',packages=2400,firmware=0,foreign=0,programs=len(recipes.PROGRAMS),
                   mismatch=0,bios=1,uefi=1,hybrid=1,verified=1)
        self.assertEqual(recipes.run('Audit',**facts),['Accept Open'])
        hardware=dict(facts,edition='Hardware',firmware=34)
        self.assertEqual(recipes.run('Audit',**hardware),['Accept Hardware'])
        self.assertNotEqual(recipes.run('Audit',**dict(hardware,firmware=0)),['Accept Hardware'])
        for key,bad in {'packages':3,'firmware':4,'foreign':1,'programs':0,'mismatch':1,
                        'bios':0,'uefi':0,'hybrid':0,'verified':0,'edition':'Unknown'}.items():
            self.assertFalse(recipes.run('Audit',**{**facts,key:bad})[0].startswith('Accept '))

    def test_native_programs(self):
        for name in recipes.PROGRAMS:
            raw=nu.compile_text(recipes.source(name))
            values=nu.execute(nu.optimized(raw),True)
            ref=nu.execute(raw)
            self.assertEqual(len(ref),len(values))
            for a,b in zip(ref,values,strict=True):
                if type(a)==float:
                    self.assertAlmostEqual(a,float(b))
                else:
                    self.assertEqual(str(a),b)
