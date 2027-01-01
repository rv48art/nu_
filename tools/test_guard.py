# SPDX-License-Identifier: GPL-3.0-or-later
"""Portable, offline regressions. Use no external services and no live disk operations."""
from pathlib import Path
import itertools,json,sys,tempfile,unittest,os,time
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/p) for p in ('studio','build','overlay/usr/lib/nu-os/guard')]
import client,engine,recipes,finish_disk

class Guard(unittest.TestCase):
    def test_seed_and_policy(self):
        lock=json.loads((ROOT/'build/guard.lock.json').read_text())
        self.assertEqual(lock[engine.name(engine.VERSION)],engine.PIN)
        self.assertEqual(lock['cisco-talos.gpg'],engine.KEYHASH)
        for app,mode in [('clamd','scanner'),('freshclam','update')]:
            cfg=(ROOT/'overlay/etc/nu-guard'/(app+'.conf')).read_bytes()
            self.assertEqual(cfg,('\n'.join(recipes.run('Antivirus',mode=mode))+'\n').encode())
        self.assertIn('OnAccessDenyOnError no',recipes.run('Antivirus',mode='scanner'))
        self.assertFalse(any(x.startswith('TCPSocket') for x in recipes.run('Antivirus',mode='scanner')))

    def test_engine_version_and_digests(self):
        def entry(version,pre=False):
            basename='clamav-'+version+'.linux.x86_64.deb'
            return dict(tag_name='clamav-'+version,draft=False,prerelease=pre,
                        assets=[dict(name=basename+x,digest='sha256:'+'1'*64,size=250) for x in ('','.sig')])
        self.assertEqual(engine.newer([entry('1.4.10'),entry('1.4.9'),entry('1.4.12',True),entry('1.5.5')])[0],'1.4.10')
        for invalid in [[],[entry('1.4.6')],[entry('1.4.9',True)],[entry('1.5.6')],[entry('1.4.9-rc1')]]:
            with self.assertRaises(ValueError):engine.newer(invalid)
        for key,bad in [('digest',None),('digest','sha256:a'),('size',0),('size',300000000)]:
            obj=entry('1.4.9')
            obj['assets'][0][key]=bad
            with self.assertRaises(ValueError):engine.newer([obj])

    def test_retry_transport_only(self):
        import subprocess
        failure=subprocess.CalledProcessError(92,['curl'])
        with patch.object(engine.subprocess,'check_output',side_effect=[failure,b'{}']) as request,patch.object(engine.time,'sleep') as delay:
            self.assertEqual(engine.retrieve(engine.INDEX,64),b'{}')
            self.assertEqual(request.call_count,2);delay.assert_called_once_with(3)
            for args in request.call_args_list:
                cmd=args.args[0]
                self.assertIn('--no-new-privs',cmd);self.assertEqual(cmd[-1],engine.INDEX)
                self.assertIn('=https',cmd);self.assertNotIn('--insecure',cmd)
            self.assertIn('--http1.1',request.call_args.args[0])
        for code in (22,60,63):
            with patch.object(engine.subprocess,'check_output',side_effect=subprocess.CalledProcessError(code,['curl'])) as request:
                with self.assertRaises(subprocess.CalledProcessError):engine.retrieve(engine.INDEX,4)
                self.assertEqual(request.call_count,1)
        with patch.object(engine.subprocess,'check_output',side_effect=failure) as request,patch.object(engine.time,'sleep'):
            with self.assertRaises(subprocess.CalledProcessError):engine.retrieve(engine.INDEX,4)
            self.assertEqual(request.call_count,3)
        for data in (b'',b'12345'):
            with patch.object(engine.subprocess,'check_output',return_value=data) as request:
                with self.assertRaises(ValueError):engine.retrieve(engine.INDEX,4)
                self.assertEqual(request.call_count,1)

    def test_generic_alert(self):
        import alerts
        event=[s for s in recipes.run('Antivirus',mode='scanner') if s.startswith('VirusEvent ')]
        self.assertEqual(event,['VirusEvent /usr/bin/python3 -IS /usr/lib/nu-os/guard/alerts.py --event'])
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'marker'
            self.assertEqual(alerts.modified(f),0)
            f.touch();self.assertEqual(alerts.modified(f),f.stat().st_mtime_ns)
            f.write_bytes(b'example-user-data');self.assertEqual(alerts.modified(f),0)
            self.assertEqual(alerts.modified(Path(d)),0)
        with patch.object(alerts.subprocess,'run') as run:
            alerts.notify()
            self.assertNotIn('example-user-data',str(run.call_args.args))
            self.assertEqual(run.call_args.args[0][0],'/usr/bin/notify-send')
            self.assertFalse(run.call_args.kwargs.get('shell'))

    def test_event_classification(self):
        import alerts,subprocess
        for word,kind in [('', 'detected'),('Heuristics.Limits.Exceeded.MaxScanSize','incomplete'),
                            ('Heuristics.Encrypted.Zip','incomplete'),('Example.Alert','finding'),
                            ('xHeuristics.Limits.Exceeded','finding'),('/../..','finding')]:
            self.assertEqual(alerts.classify(word),kind)
        with patch.dict(os.environ,{'CLAM_VIRUSEVENT_FILENAME':'example-user-data',
                                    'CLAM_VIRUSEVENT_VIRUSNAME':'untrusted-name'}):
            with patch.object(alerts.subprocess,'run',return_value=subprocess.CompletedProcess([],0,b'13\n')) as call:
                self.assertEqual(alerts.notify('incomplete'),13)
                self.assertIn('--urgency=normal',call.call_args.args[0])
                self.assertNotIn('threat',' '.join(call.call_args.args[0]))
                self.assertEqual(alerts.notify('finding',12),13)
                self.assertIn('--urgency=critical',call.call_args.args[0])
                self.assertIn('--replace-id=12',call.call_args.args[0])
                self.assertNotIn('example-user-data',str(call.call_args))
                self.assertNotIn('untrusted-name',str(call.call_args))
        with tempfile.TemporaryDirectory() as d,patch.object(alerts,'DIRECTORY',Path('/')):
            alerts.DIRECTORY=Path(d)
            for name in alerts.KINDS:(Path(d)/name).touch()
            self.assertTrue(all(alerts.events().values()))
            (Path(d)/'finding').write_bytes(b'unexpected')
            self.assertFalse(alerts.events()['finding'])

    def test_clock_handling(self):
        t=1750000000
        for offset,expected in [(10,True),(-301,False),(24*3600,True),(24*3600+1,False)]:
            self.assertEqual(client.fresh(dict(time=t-offset,ok=True),t,86400),expected)
        for bad in [{},{'time':'today','ok':True},{'time':t,'ok':False},{'time':t,'ok':1}]:
            self.assertFalse(client.fresh(bad,t,86400))

    def test_definitions(self):
        with tempfile.TemporaryDirectory() as d,patch.object(client,'DB',Path(d)):
            self.assertEqual(client.stamp(),(0,0))
            for n,body in [('cvd',b'ClamAV-VDB:date:28216:3:90:digest:sig:owner:1797661626'),
                           ('cld',b'ClamAV-VDB:date:28217:3:90:digest:sig:owner:1797748026')]:
                (Path(d)/('daily.'+n)).write_bytes(body.ljust(512,b' '))
            self.assertEqual(client.stamp(),(28217,1797748026))
            (Path(d)/'daily.cld').write_bytes(b'unreadable')
            self.assertEqual(client.stamp(),(28216,1797661626))

    def test_status(self):
        keys=['running','watching','automatic','current','engine']
        for values in itertools.product((0,1),repeat=len(keys)):
            result=recipes.run('Antivirus',mode='status',**dict(zip(keys,values)))
            self.assertEqual(len(result),1)
            self.assertEqual('update checks current' in result[0],all(values))

    def test_daemon_absent(self):
        with patch.object(client,'request',return_value='UNAVAILABLE'),patch.object(client,'system',return_value=''),\
                patch.object(client,'record',return_value={}),patch.object(client,'stamp',return_value=(0,0)):
            data=client.check()
            self.assertFalse(any(data[x] for x in ['running','watching','automatic','current','engine','ok']))

    def test_sandbox_services(self):
        for name in ['nu-guard@','nu-scanner','nu-signatures','nu-engine','nu-watch']:
            unit=(ROOT/'overlay/etc/systemd/system'/(name+'.service')).read_text()
            for rule in ['ProtectSystem=strict','NoNewPrivileges=yes','ProtectKernelModules=yes','LimitCORE=0']:
                self.assertIn('\n'+rule+'\n',unit)
            if name in ['nu-guard@','nu-scanner','nu-watch']:
                self.assertIn('\nPrivateNetwork=yes\n',unit)
                self.assertIn('\nRestrictAddressFamilies=AF_UNIX\n',unit)

    # Partition names come from a Linux mount table, even when exercising the parser on Windows.
    @patch.object(finish_disk.os.path,'normpath',__import__('posixpath').normpath)
    def test_final_mount_order(self):
        root='/tmp/calamares-root-1234abcd'
        table=['/',root,root+'/dev',root+'-unrelated/run',root+'/dev/pts',root+'/proc']
        self.assertEqual(finish_disk.order(root,table),[root+'/dev/pts',root+'/dev',root+'/proc',root])
        for bad in ['/','/tmp','/tmp/user',root+'/../foreign',root+'/etc']:
            with self.assertRaises(ValueError):finish_disk.order(bad,[bad])
        for invalid in [[root,root],[],[root,root+'/../../etc']]:
            with self.assertRaises(ValueError):finish_disk.order(root,invalid)

    def test_not_a_file(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            self.assertTrue(client.scan(root).startswith('SKIP'))
            empty=root/'empty';empty.touch()
            self.assertEqual(client.scan(empty),'SKIP empty')
            self.assertTrue(client.scan(root/'missing').startswith('INCOMPLETE'))
            with patch.object(client,'LIMIT',10):
                big=root/'oversize';big.write_bytes(b'0'*11)
                self.assertTrue(client.scan(big).startswith('LIMIT'))
if __name__=='__main__':unittest.main(verbosity=2)
