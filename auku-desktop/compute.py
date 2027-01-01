# SPDX-License-Identifier: GPL-3.0-or-later
"""auku_ runtime policy. Only local preferences are serializable."""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import socket
import ssl
import sys
import threading
import time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'studio'))
import desk_rules as rules

SOURCE = (ROOT / 'Compute.nu').read_text('utf8')
THREADS = max(1, os.cpu_count() or 1)
CONTEXTS = (2048, 4096, 8192)
RETENTION = (0, 120, 600, 1800)
CLOUD = 'https://ollama.com'
DEFAULT_REMOTE = 'gpt-oss:20b'
# Choose a protocol explicitly. The hostname alone never enables a service.
PROVIDERS = {
    'Ollama Cloud': (CLOUD, 'ollama'),
    'OpenAI': ('https://api.openai.com/v1', 'chat'),
    'Google Gemini': ('https://generativelanguage.googleapis.com/v1beta/openai', 'chat'),
    'Anthropic': ('https://api.anthropic.com/v1', 'messages'),
    'OpenRouter': ('https://openrouter.ai/api/v1', 'chat'),
    'DeepSeek': ('https://api.deepseek.com', 'chat'),
}
PROTOCOLS = {'Ollama': 'ollama', 'OpenAI compatible': 'chat', 'Anthropic Messages': 'messages'}
_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]*(?:/[A-Za-z0-9][A-Za-z0-9._-]*)*(?::[A-Za-z0-9][A-Za-z0-9._-]*)?')
_DEVICE = re.compile(r'[a-f0-9]{32}')


def device_key(raw: bytes) -> str:
    """Only retain an opaque selection handle in the encrypted profile."""
    return hashlib.sha256(b'auku-device-v1\0' + raw).hexdigest()[:32]


@lru_cache(maxsize=12)
def policy(event: int, arg: int = 0):
    return tuple(rules.evaluate(SOURCE, event, arg))


def integer(value, allowed, default):
    return value if type(value) is int and value in allowed else default


def selection(value):
    return value if isinstance(value, str) and _DEVICE.fullmatch(value) else ''


def local_settings(raw=None):
    """Allowlist user preferences, excluding network choices and credentials."""
    d = raw if isinstance(raw, dict) else {}
    device = integer(d.get('device'), range(3), 0)
    return {
        'device': device,
        'gpu': selection(d.get('gpu')) if device == 2 else '',
        'threads': integer(d.get('threads'), range(THREADS + 1), 0),
        'context': integer(d.get('context'), CONTEXTS, 4096),
        'keep': integer(d.get('keep'), RETENTION, 600),
        'input': selection(d.get('input')),
        'output': selection(d.get('output')),
    }


def tuning(prefs, limit=1024, temperature=0.4):
    p = local_settings(prefs)
    layers = policy(0, p['device'])[1]
    cap, _ = policy(1, p['context'])
    if layers not in (-1, 0, 999) or type(cap) is not int or not 1 <= cap <= 2048:
        raise ValueError('Check the local Compute.nu settings.')
    opts = dict(num_ctx=p['context'], num_predict=min(limit, cap), temperature=temperature)
    if layers >= 0:
        opts['num_gpu'] = layers
    if p['threads']:
        opts['num_thread'] = p['threads']
    return dict(keep_alive=str(p['keep'] // 60) + 'm' if p['keep'] else 0, options=opts)


def input_limit(prefs, seven):
    ctx = local_settings(prefs)['context']
    limit = policy(1, ctx)[1]
    if type(limit) is not int or not 1500 <= limit <= 16384:
        raise ValueError('Check the input limit in Compute.nu.')
    return limit if seven else int(limit * 62 / 77)


def valid_model(name):
    return (isinstance(name, str) and 1 <= len(name) <= 150 and
            _NAME.fullmatch(name) is not None and '..' not in name)


def origin(value, protocol='ollama'):
    """Validate an HTTPS base URL without embedded credentials or query parameters."""
    error = 'Use an HTTPS API base address without credentials or a query string.'
    if (not isinstance(value, str) or not 1 <= len(value) <= 280 or
            not value.isascii() or any(ord(c) <= 32 or ord(c) >= 127 for c in value) or
            any(c in value for c in ('\\', '@', '%', '?', '#'))):
        raise ValueError(error)
    try:
        parts = urlsplit(value)
        host, port = parts.hostname, parts.port
    except ValueError:
        raise ValueError(error) from None
    if (parts.scheme != 'https' or not host or not re.fullmatch(r'(?:/[A-Za-z0-9._~-]+)*/?', parts.path) or any(x in ('.','..') for x in parts.path.split('/'))
            or parts.netloc.endswith(':') or port == 0 or len(host) > 253):
        raise ValueError(error)
    if ':' in host:
        import ipaddress
        try:
            host = '[' + str(ipaddress.IPv6Address(host)) + ']'
        except ValueError:
            raise ValueError(error) from None
    elif (any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', item)
              for item in host.split('.')) or '[' in parts.netloc or ']' in parts.netloc):
        raise ValueError(error)
    base = parts.path.rstrip('/')
    if protocol == 'ollama' and base.endswith('/api'):
        base = base[:-4]
    if base.endswith(('/chat/completions','/messages','/api/chat','/models','/api/tags')):
        raise ValueError('Enter the API base, without a model-list or chat route.')
    return 'https://' + host + (':' + str(port) if port and port != 443 else '') + base


@dataclass(frozen=True)
class Endpoint:
    """Lifetime is one open window. No settings writer accepts this type."""
    url: str
    model: str
    key: str = field(default='', repr=False)
    protocol: str = 'ollama'

    def __post_init__(self):
        if self.protocol not in PROTOCOLS.values():
            raise ValueError('Choose a supported API format.')
        object.__setattr__(self, 'url', origin(self.url, self.protocol))
        if not valid_model(self.model):
            raise ValueError('Use the exact model name from your provider.')
        if not isinstance(self.key, str) or len(self.key) > 2048 or any(not 33 <= ord(c) <= 126 for c in self.key):
            raise ValueError('Check the session key for spaces or special characters.')

    @property
    def title(self):
        return next((name for name, spec in PROVIDERS.items() if spec == (self.url, self.protocol)), 'My server')

    @property
    def chat_url(self):
        return self.url + {'ollama':'/api/chat', 'chat':'/chat/completions','messages':'/messages'}[self.protocol]

    @property
    def list_url(self):
        return self.url + ('/api/tags' if self.protocol == 'ollama' else '/models')

    def ready(self):
        if self.title != 'My server' and not self.key:
            raise ValueError('Enter your '+self.title+' API key for this session.')
        return self


@dataclass(frozen=True)
class Outbound:
    """Review and send the same immutable bytes, never a reconstructed chat."""
    endpoint: Endpoint
    body: bytes = field(repr=False)


def draft(endpoint, query, focus_hint=''):
    endpoint.ready()
    if not query.strip() or len(query.encode('utf8')) > 16384 or '\0' in query:
        raise ValueError('Enter up to 16,384 bytes of text.')
    if endpoint.key and endpoint.key in query:
        raise ValueError('Remove your session key from the message.')
    instruction = (policy(2)[0] + ' ' + focus_hint).rstrip()
    payload = dict(model=endpoint.model, stream=True, messages=[
        dict(role='system', content=instruction),
        dict(role='user', content=query)])
    if endpoint.protocol == 'messages':
        payload['system'] = payload['messages'].pop(0)['content']
        payload['max_tokens'] = 1024
        payload['stream'] = False
    if endpoint.protocol == 'chat':
        # Non-streaming also works on compatible servers that do not implement SSE.
        payload['stream'] = False
        if endpoint.title == 'OpenAI':
            payload['store'] = False
    # Keep invisible control characters escaped in the review, including bidi overrides.
    raw = json.dumps(payload, ensure_ascii=False, indent=2)
    raw = ''.join(c if c.isprintable() or c == '\n' or ord(c) > 65535
                  else '\\u%04x' % ord(c) for c in raw)
    return Outbound(endpoint, raw.encode('utf8'))


def error_text(code):
    if code in (401, 403):
        return 'The provider denied access. Check the key and your model permissions.'
    if code == 404:
        return 'Model or API route unavailable. Refresh the provider’s model list.'
    if code == 429:
        return 'Provider usage limit reached. Try later or switch to this computer.'
    if 300 <= code < 400:
        return 'The server requested a redirect. Check the final HTTPS address.'
    return 'The server returned HTTP ' + str(code) + '. Check the provider and model.'


class RemoteRequest:
    """TLS only, one explicit origin, fixed routes, no redirects and no retries."""
    def __init__(self):
        self.stopped = threading.Event()
        self.conn = None
        self.sock = None

    def stop(self):
        self.stopped.set()
        try:
            if self.sock:
                self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def _open(self, dest, body=None):
        target = urlsplit(dest.list_url if body is None else dest.chat_url)
        ctx = ssl.create_default_context()
        self.conn = http.client.HTTPSConnection(target.hostname, target.port or 443,
                                                timeout=12, context=ctx)
        headers = {'Content-Type':'application/json', 'Accept':'application/json, application/x-ndjson',
                   'Connection':'close'}
        if dest.protocol == 'messages':
            headers['anthropic-version'] = '2023-06-01'
            if dest.key:
                headers['x-api-key'] = dest.key
        elif dest.key:
            headers['Authorization'] = 'Bearer ' + dest.key
        method, path = ('GET' if body is None else 'POST'), target.path
        if self.stopped.is_set():
            raise ValueError('Stopped.')
        self.conn.connect()
        self.sock = self.conn.sock
        if self.stopped.is_set():
            raise ValueError('Stopped.')
        if body is not None:
            self.sock.settimeout(120)
        self.conn.request(method, path, body, headers)
        res = self.conn.getresponse()
        if res.status != 200:
            res.close()
            raise ValueError(error_text(res.status))
        return res

    def _close(self):
        if self.conn is not None:
            self.conn.close()
        self.conn = self.sock = None

    def models(self, dest):
        try:
            with self._open(dest) as response:
                raw = response.read(2*1024*1024 + 1)
                if len(raw) > 2*1024*1024:
                    raise ValueError('Model list is too large.')
                data = json.loads(raw)
                key, prop = ('models', 'name') if dest.protocol == 'ollama' else ('data', 'id')
                items = data.get(key) if isinstance(data, dict) else None
                if not isinstance(items, list):
                    raise ValueError('The model list does not match the selected API. Enter a model manually.')
                return sorted({m[prop] for m in items if isinstance(m, dict) and valid_model(m.get(prop))})[:1000]
        except (json.JSONDecodeError, UnicodeError, RecursionError):
            raise ValueError('The provider returned an invalid model list.') from None
        finally:
            self._close()

    @staticmethod
    def _single(res, dest):
        raw = res.read(4*1024*1024+1)
        if len(raw) > 4*1024*1024:
            raise ValueError('The provider exceeded the response size limit.')
        obj = json.loads(raw)
        bad = ValueError('No usable text came back. Check the API format and model.')
        if not isinstance(obj, dict) or 'error' in obj:
            raise bad
        if dest.protocol == 'chat':
            choices = obj.get('choices')
            if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
                raise bad
            answer = choices[0].get('message')
            if not isinstance(answer, dict) or answer.get('tool_calls') or answer.get('function_call'):
                raise bad
            text = answer.get('content')
            limited = choices[0].get('finish_reason') == 'length'
        else:
            blocks = obj.get('content')
            if not isinstance(blocks, list) or any(not isinstance(b, dict) or
                    b.get('type') in ('tool_use','server_tool_use') for b in blocks):
                raise bad
            text = '\n'.join(b['text'] for b in blocks if b.get('type') == 'text' and isinstance(b.get('text'),str))
            limited = obj.get('stop_reason') == 'max_tokens'
        if not isinstance(text, str) or not 1 <= len(text) <= 32000 or (dest.key and dest.key in text):
            raise bad
        clean = rules.visible(text)
        if not clean:
            raise bad
        return clean + ('\n\n[Reply limit reached.]' if limited else '')

    def chat(self, reviewed, update):
        if not isinstance(reviewed, Outbound):
            raise ValueError('Review the message first.')
        result, total, last = '', 0, 0
        try:
            with self._open(reviewed.endpoint.ready(), reviewed.body) as res:
                if reviewed.endpoint.protocol != 'ollama':
                    return self._single(res, reviewed.endpoint)
                while not self.stopped.is_set():
                    line = res.readline(262145)
                    total += len(line)
                    if not line or len(line) > 262144 or total > 4*1024*1024:
                        break
                    packet = json.loads(line)
                    if not isinstance(packet, dict) or 'error' in packet:
                        break
                    message = packet.get('message', {})
                    if not isinstance(message, dict) or message.get('tool_calls'):
                        raise ValueError('Only text replies are supported. No tool ran.')
                    chunk = message.get('content', '')
                    if not isinstance(chunk, str):
                        break
                    result += chunk
                    if reviewed.endpoint.key and reviewed.endpoint.key in result:
                        raise ValueError('The provider returned sensitive information. The reply was discarded.')
                    if len(result) > 32000:
                        break
                    if result and time.monotonic() - last > .05:
                        update(rules.visible(result))
                        last = time.monotonic()
                    if packet.get('done') is True:
                        output = rules.visible(result)
                        if not output:
                            break
                        return output + ('\n\n[Reply limit reached.]' if packet.get('done_reason') == 'length' else '')
        except (json.JSONDecodeError, UnicodeError, RecursionError):
            raise ValueError('Invalid reply from the provider. No reply was saved.') from None
        finally:
            self._close()
        if not self.stopped.is_set():
            raise ValueError('The provider did not finish its answer. No reply was saved.')
        return ''


def failure(exc):
    if isinstance(exc, ssl.SSLError):
        return 'TLS verification failed. Check the certificate and server address.'
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return 'The server took too long. No automatic retry was made.'
    if isinstance(exc, (OSError, http.client.HTTPException)):
        return 'Cannot reach the HTTPS server. Check your connection and server address.'
    if type(exc) is ValueError:
        return str(exc)
    return 'The provider could not complete this request.'
