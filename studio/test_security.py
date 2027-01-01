"""Security regressions using in-memory inputs, never a user's files or network."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
import checks
import protection
import recipes
import worker


class Security(unittest.TestCase):
    def test_decisions(self):
        facts=dict(live=0,filter_active=1,profiles=1,boot_verified=1,disk_private=1,swap_private=1,
                   updates_enabled=1,indexes_fresh=1,restart_clear=1,antivirus=1)
        self.assertIn('strict',recipes.run('Guard',**facts)[0])
        for name,part in [('filter_active','firewall'),('profiles','AppArmor'),('boot_verified','Secure Boot'),
                          ('disk_private','root volume'),('swap_private','Swap'),('updates_enabled','timers'),
                          ('indexes_fresh','signed package'),('restart_clear','restart'),('antivirus','antivirus')]:
            self.assertIn(part,recipes.run('Guard',**dict(facts,**{name:0}))[0])
        self.assertIn('Live session',recipes.run('Guard',**dict(facts,live=1))[0])
        self.assertIn('firewall',recipes.run('Guard',**dict(facts,filter_active=0,swap_private=0))[0])

    def test_antivirus(self):
        import itertools
        for items in itertools.product((0,1),repeat=5):
            facts=dict(zip(('running','watching','automatic','current','engine'),items))
            message=recipes.run('Antivirus',mode='status',**facts)[0]
            reasons=('Scanner starting','On-access','Automatic checks','signature updates','LTS engine')
            self.assertIn('update checks current' if all(items) else reasons[items.index(0)],message)
        scanner=recipes.run('Antivirus',mode='scanner')
        self.assertIn('OfficialDatabaseOnly yes',scanner)
        self.assertIn('OnAccessPrevention yes',scanner)
        self.assertFalse(any(x.startswith('TCP') for x in scanner))
        self.assertIn('TestDatabases yes',recipes.run('Antivirus',mode='update'))
        self.assertIn('Unrecognised',recipes.run('Antivirus',mode='unknown')[0])
        for live in (1,0):
            units=recipes.run('Services',installed=1-live)
            for unit in ('nu-scanner.service','nu-watch.service','nu-signatures.timer','nu-engine.timer','nu-guard.socket'):
                self.assertIn('enable '+unit,units)

    def test_secure_configuration(self):
        self.assertIn('timestamp_timeout=2','\n'.join(recipes.run('Privacy',target='sudo')))
        self.assertIn('* hard core 0',recipes.run('Privacy',target='limits'))
        self.assertEqual(recipes.run('Privacy',target='unknown'),['Unknown policy target'])
        keys={'kernel.sysrq = 0','kernel.kexec_load_disabled = 1','net.core.bpf_jit_harden = 2',
              'net.ipv4.ip_forward = 0','net.ipv6.conf.all.forwarding = 0'}
        self.assertTrue(keys<=set(recipes.run('Kernel')))
        for loader in ('grub','bios'):
            boot=[s for s in recipes.run('Boot',loader=loader) if 'boot=live' in s]
            self.assertEqual(len(boot),3)
            for s in boot:
                self.assertIn('init_on_alloc=1 init_on_free=1 slab_nomerge',s)

    def test_package_policy(self):
        lines=recipes.run('Privacy',target='apt')+[
          'APT::Periodic::Unattended-Upgrade "1";','APT::Periodic::Update-Package-Lists "1";',
          'Unattended-Upgrade::Origins-Pattern:: "origin=Debian,codename=trixie-security,label=Debian-Security";']
        text='\n'.join(lines)
        self.assertTrue(checks.update_policy(text)[0])
        for i in range(len(lines)):
            self.assertFalse(checks.update_policy('\n'.join(lines[:i]+lines[i+1:]))[0])
        self.assertFalse(checks.update_policy(text+'\nAcquire::https::Verify-Peer "false";')[0])
        self.assertFalse(checks.update_policy(text+'\nUnattended-Upgrade::Origins-Pattern:: "other";')[0])

    def test_freshness(self):
        info='Origin: Debian\nCodename: trixie-security\nDate: Thu, 01 Jan 1970 00:01:00 UTC\nValid-Until: Sat, 10 Jan 1970 00:00:00 UTC'
        status=lambda t:protection.release_status(info,'trixie-security',t)[0]
        self.assertTrue(status(120))
        self.assertFalse(status(-100))
        self.assertFalse(status(700000))
        self.assertFalse(status(864000))
        self.assertFalse(protection.release_status(info.split('Valid-Until:')[0],'trixie-security',120)[0])
        for s in (info+'\nOrigin: Debian',info.replace('Debian','Other'),info.replace('trixie','bookworm')):
            with self.assertRaises(ValueError):
                protection.release_status(s,'trixie-security',120)

    def test_index_requires_a_verified_signature(self):
        with tempfile.TemporaryDirectory() as d,patch.object(protection,'LISTS',Path(d)):
            self.assertFalse(protection.indexes()[0])
            (Path(d)/protection.RELEASES['trixie']).write_bytes(b'local sample')
            with patch.object(protection.subprocess,'run',return_value=Mock(returncode=1)) as verify:
                self.assertEqual(protection.indexes(),(False,'Signature unconfirmed'))
                self.assertEqual(verify.call_args.args[0][:3],['/usr/bin/gpgv','--keyring',protection.KEYS])

    def test_swap(self):
        def read(device,chain=''):
            with patch.object(Path,'read_text',return_value='Filename Type Size Used Priority\n'+device),\
                 patch.object(protection.system_info,'output',return_value=chain):
                return protection.swap_state()[0]
        self.assertTrue(read(''))
        self.assertTrue(read('/dev/zram0 partition'))
        self.assertTrue(read('/dev/dm-1 partition','crypt swap\npart crypto_LUKS'))
        self.assertFalse(read('/dev/sda2 partition','part swap'))
        self.assertFalse(read('/swapfile file'))
        self.assertFalse(read('/dev/zramX partition'))

    def test_firewall_preserves_order_and_policy(self):
        rule=lambda i:{'rule':{'handle':i,'expr':[{'counter':{'bytes':i,'packets':3}},{'drop':None}]}}
        a=checks.table({'nftables':[{'metainfo':{}},rule(1)]})
        self.assertEqual(a,checks.table({'nftables':[rule(9)]}))
        different={'rule':{'expr':[{'accept':None}]}}
        self.assertNotEqual(a,checks.table({'nftables':[different]}))
        self.assertNotEqual(checks.table({'nftables':[different,rule(1)]}),checks.table({'nftables':[rule(1),different]}))
        with self.assertRaises(ValueError):
            checks.table({'nftables':[{'chain':{}}]})

    def test_listeners(self):
        for addr in ('127.0.0.1','[::1]','127.0.1.1'):
            self.assertTrue(checks.listeners(f'LISTEN 0 42 {addr}:1234 0.0.0.0:*')[0])
        self.assertTrue(checks.listeners('')[0])
        for addr in ('0.0.0.0','*','[::]','192.0.2.1'):
            self.assertFalse(checks.listeners(f'LISTEN 0 42 {addr}:1234 0.0.0.0:*')[0])
        with self.assertRaises(ValueError):
            checks.listeners('incomplete')

    def test_worker_surface(self):
        args=worker.command(worker.NATIVE,Path('test.nub'),8)
        self.assertEqual(args[-2:],['/worker','/program'])
        self.assertTrue({'--unshare-user','--unshare-net','--clearenv','--unshare-pid','--seccomp',
                         '--assert-userns-disabled','--die-with-parent','--cap-drop','--cpu=5'}<=set(args))
        mounts=[args[i+1] for i,v in enumerate(args) if v=='--ro-bind']
        self.assertEqual(mounts,list(worker.LIBRARIES)+[str(worker.NATIVE),str(Path('test.nub'))])
        self.assertFalse({'/','/home','/proc','/usr','/dev','/etc','/tmp'}&set(mounts))
        self.assertTrue({'clone','socket','socketpair','connect','unshare','ptrace'}<=set(worker.DENY))
        with self.assertRaises(ValueError):
            worker.command(Path('unapproved'),Path('test.nub'),8)
