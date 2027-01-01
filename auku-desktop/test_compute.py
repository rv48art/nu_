# SPDX-License-Identifier: GPL-3.0-or-later
"""Deterministic runtime and HTTPS protocol tests. No external traffic or secrets."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import io
import json
import ssl
import threading
import unittest
from unittest.mock import patch, MagicMock

import engine as e
import compute as c
import hardware


class Settings(unittest.TestCase):
    def test_device_policy(self):
        for device, layers in enumerate((-1, 0, 999)):
            r = c.tuning({'device':device,'threads':1,'context':2048,'keep':0})
            self.assertEqual(r['options'].get('num_gpu', -1), layers)
            self.assertEqual(r['options']['num_thread'], 1)
            self.assertEqual(r['options']['num_predict'], 512)
            self.assertEqual(r['keep_alive'], 0)
        self.assertEqual(c.input_limit({'context':4096}, True), 7700)
        self.assertEqual(c.input_limit({}, False), 6200)
        self.assertGreater(c.input_limit({'context':8192}, True), 7700)

    def test_profile_allowlist(self):
        key = c.device_key(b'fake adapter')
        base = dict(device=2,gpu=key,input=key,output=key,threads=1,keep=120,context=8192)
        self.assertEqual(c.local_settings(dict(base, key='hidden', endpoint='private', cloud=True)), base)
        self.assertEqual(c.local_settings(dict(device=True,threads=-1,context='8192', input='not an id',
                                               gpu=key, keep=-1)), c.local_settings())
        profile = e.default_data()
        profile['compute'] = dict(base, key='hidden')
        self.assertEqual(e.check(profile)['compute'], base)

    def test_compute_applies_to_real_engine_request(self):
        d = e.default_data()
        d['compute'] = dict(device=1,threads=1,context=2048,keep=0)
        job = e.local(d,'Write an example of a fruit.')
        output = b'{"done":true,"message":{"content":"pear"}}\n'
        req = e.Request()
        with patch.object(req,'tags',return_value=[job['model']]),patch.object(req,'open',return_value=io.BytesIO(output)) as post:
            self.assertEqual(req.chat(job,e.messages(job,'fruit',[]),lambda _:None),'pear')
        data=json.loads(post.call_args.args[2])
        self.assertEqual(data['keep_alive'],0)
        self.assertEqual(data['options']['num_gpu'],0)
        self.assertEqual(data['options']['num_ctx'],2048)
        self.assertEqual(data['options']['num_thread'],1)

    def test_small_budget(self):
        job = dict(model=e.DEFAULT,system='x',compute=dict(context=2048))
        with self.assertRaises(ValueError):
            e.messages(job, 'x'*3800, [])
        job['compute']['context'] = 8192
        self.assertEqual(e.messages(job, 'x'*3800, [])[-1]['content'], 'x'*3800)

    def test_missing_gpu_does_not_change_devices(self):
        with patch.object(hardware,'accelerators',return_value=[]):
            with self.assertRaises(ValueError):
                with hardware.runner(dict(gpu='a'*32),threading.Event()):
                    self.fail('unexpected fallback')
        with hardware.runner({},threading.Event()) as port:
            self.assertEqual(port,11434)

    def test_reported_placement(self):
        for used,title in [(0,'CPU'),(100,'CPU + GPU'),(300,'GPU')]:
            with patch.object(hardware,'get_json',return_value={'models':[dict(name='foo',size=300,size_vram=used)]}):
                self.assertEqual(hardware.placement(11434,'foo')[0],title)
                self.assertIsNone(hardware.placement(11434,'bar'))

    def test_remote_alias_never_matches_local(self):
        name=e.DEFAULT
        tags={'models':[dict(name=name, digest=e.MODELS[name][1],remote_host='https://cloud.example.org')]}
        req=e.Request()
        with patch.object(req,'open',return_value=io.BytesIO(json.dumps(tags).encode())):
            self.assertNotIn(name,req.tags())


class Reply(io.BytesIO):
    def __init__(self,body,status=200):
        super().__init__(body)
        self.status=status


class Protocol(unittest.TestCase):
    def setUp(self):
        mock=patch.object(c.http.client,'HTTPSConnection')
        self.factory=mock.start()
        self.addCleanup(mock.stop)
        self.conn=self.factory.return_value
        self.token='test-session-only'
        self.host=c.Endpoint(c.CLOUD, 'sample', self.token)
        self.out=c.draft(self.host,'Synthesize a story.')

    def reply(self, body, status=200):
        if not isinstance(body,bytes):
            body=json.dumps(body).encode()
        self.conn.getresponse.return_value=Reply(body,status)

    def test_no_prompt_history_or_settings(self):
        body=json.loads(self.out.body)
        self.assertEqual(set(body),{'messages','model','stream'})
        self.assertEqual([m['role'] for m in body['messages']],['system','user'])
        self.assertNotIn(self.token.encode(),self.out.body)
        self.assertNotIn(self.token,repr(self.out))
        self.assertNotIn(self.token,repr(self.host))
        self.assertNotIn('Synthesize',repr(self.out))
        self.assertFalse(self.factory.called)

    def test_unicode(self):
        q='Crème · 한국어 · λ 💡\nA\u202eB'
        out=c.draft(self.host,q)
        self.assertEqual(json.loads(out.body)['messages'][1]['content'], q)
        self.assertNotIn('\u202e',out.body.decode())

    def test_bad_origins(self):
        for addr in ('http://a','file:///c:/test','//foo','https://foo@bar','https://foo:pass@bar',
                     'https://test:0','https://foo:65536','https://test/path?q=key','https://a/b#f',
                     'https://bad\nhost','https://bad\\host','https://foo/%2e%2e','https://a/../v1',
                     'https://[::1','https://host/foo//bar','https://host/api/chat'):
            with self.subTest(addr=addr),self.assertRaises(ValueError):
                c.Endpoint(addr,'model')
        self.assertEqual(c.origin('https://Example.org:443/api/'),'https://example.org')
        self.assertEqual(c.origin('https://[::1]:11434/api'),'https://[::1]:11434')
        self.assertEqual(c.origin('https://server.example.org/team/api'),'https://server.example.org/team')
        self.assertFalse(self.factory.called)

    def test_bad_fields(self):
        for model in ('', ' ', 'a?x=3', 'x\nY: payload','a//b','../../file','x'*151):
            with self.assertRaises(ValueError):c.Endpoint(c.CLOUD,model)
        with self.assertRaises(ValueError):c.Endpoint(c.CLOUD,'foo','invalid\r\nHeader: b')
        with self.assertRaises(ValueError):c.Endpoint(c.CLOUD,'foo','test','other')
        with self.assertRaises(ValueError):c.Endpoint(c.CLOUD,'foo').ready()
        with self.assertRaises(ValueError):c.draft(self.host,self.token)
        self.assertFalse(self.factory.called)

    def test_direct_ollama(self):
        self.reply(b'{"message":{"content":"O"}}\n{"message":{"content":"K"},"done":true}\n')
        answer=c.RemoteRequest().chat(self.out,lambda _:None)
        self.assertEqual(answer,'OK')
        self.assertEqual(self.factory.call_args.args,('ollama.com',443))
        self.assertEqual(self.factory.call_args.kwargs['context'].verify_mode,ssl.CERT_REQUIRED)
        self.assertTrue(self.factory.call_args.kwargs['context'].check_hostname)
        method,path,data,headers=self.conn.request.call_args.args
        self.assertEqual((method,path,data),('POST','/api/chat',self.out.body))
        self.assertEqual(headers['Authorization'],'Bearer '+self.token)
        self.conn.close.assert_called()

    def test_hosted_and_custom(self):
        for label,(base,proto) in c.PROVIDERS.items():
            dest=c.Endpoint(base,'vendor/model:tag',self.token,proto)
            self.assertEqual(dest.title,label)
            model='vendor/model:tag'
            self.reply({'models':[{'name':model}]} if proto=='ollama' else {'data':[{'id':model}]})
            self.assertEqual(c.RemoteRequest().models(dest),[model])
            self.assertTrue(dest.list_url.endswith(self.conn.request.call_args.args[1]))
            if proto=='ollama':continue
            reviewed=c.draft(dest,'hello')
            data=json.loads(reviewed.body)
            self.assertFalse(data['stream'])
            if proto=='messages':
                self.assertEqual(len(data['messages']),1)
                self.assertIn('system',data)
                self.reply({'content':[dict(type='text',text='Hello')]})
            else:
                self.reply({'choices':[dict(message=dict(role='assistant',content='Hello'))]})
                if label=='OpenAI':self.assertIs(data['store'], False)
            answer=c.RemoteRequest().chat(reviewed,lambda _:None)
            self.assertEqual(answer,'Hello')
            method,path,body,headers=self.conn.request.call_args.args
            self.assertTrue(dest.chat_url.endswith(path))
            self.assertEqual(body,reviewed.body)
            self.assertEqual(method,'POST')
            if proto=='messages':
                self.assertEqual(headers['x-api-key'],self.token)
                self.assertNotIn('Authorization',headers)
            else:
                self.assertEqual(headers['Authorization'],'Bearer '+self.token)
        own=c.Endpoint('https://server.example.org:8888/public/v1','test',protocol='chat')
        self.reply({'data':[{'id':'good'}, {'id':'not a model'}, {'id':'good'}, {}, 'bad']})
        self.assertEqual(c.RemoteRequest().models(own),['good'])
        self.assertEqual(self.conn.request.call_args.args[1],'/public/v1/models')
        self.assertNotIn('Authorization',self.conn.request.call_args.args[3])

    def test_reject_redirect_and_never_repeat(self):
        for code in (301,307,401,403,404,429,500):
            self.conn.request.reset_mock()
            self.reply(dict(error='do not expose '+self.token),code)
            with self.assertRaises(ValueError) as err:c.RemoteRequest().chat(self.out,lambda _:None)
            self.assertNotIn(self.token,str(err.exception))
            self.assertEqual(self.conn.request.call_count,1)

    def test_bad_replies_and_tool_requests(self):
        for body in (b'{',b'{"message":{"content":"partial"}}\n',
                     b'{"done":true,"message":{"tool_calls":[{}]}}\n',
                     b'{"done":true,"message":{"content":"test-session-only"}}\n',
                     b'{"message":{"content":"'+b'Z'*32100+b'"},"done":true}',
                     b'{"error":"server-provided detail"}\n',b'{"done":true,"message":{"content":44}}'):
            self.reply(body)
            with self.assertRaises(ValueError):
                c.RemoteRequest().chat(self.out,lambda _:None)
        dest=c.Endpoint('https://server.example.org/v1','example',protocol='chat')
        self.reply({'choices':[dict(message=dict(content='OK',tool_calls=[{}]))]})
        with self.assertRaises(ValueError):c.RemoteRequest().chat(c.draft(dest,'hello'),lambda _:None)

    def test_cancel_before_send(self):
        req=c.RemoteRequest()
        req.stop()
        with self.assertRaises(ValueError):req.chat(self.out,lambda _:None)
        self.conn.request.assert_not_called()


if __name__=='__main__':
    unittest.main()
