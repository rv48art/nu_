# SPDX-License-Identifier: GPL-3.0-or-later
"""Foreground-only networking. Feed questions remain local. Chat is opt-in per message."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
import email.utils
import html
import http.client
import json
import re
import ssl
import time
import unicodedata
from urllib.parse import urlsplit, urlencode, quote
from xml.etree import ElementTree as ET
from desk_rules import call, normalize, visible

LABELS=["World","Sport","Technology","Business","Science","Health","Culture","UK","US","Africa"]
NAMES=["BBC News","The Guardian","NPR","UN News"]
URLS=[
        ["https://feeds.bbci.co.uk/news/world/rss.xml","https://www.theguardian.com/world/rss","https://feeds.npr.org/1001/rss.xml","https://news.un.org/feed/subscribe/en/news/all/rss.xml"],
        ["https://feeds.bbci.co.uk/sport/rss.xml","https://www.theguardian.com/uk/sport/rss"],
        ["https://feeds.bbci.co.uk/news/technology/rss.xml","https://www.theguardian.com/uk/technology/rss"],
        ["https://feeds.bbci.co.uk/news/business/rss.xml","https://www.theguardian.com/uk/business/rss"],
        ["https://feeds.bbci.co.uk/news/science_and_environment/rss.xml","https://www.theguardian.com/science/rss"],
        ["https://feeds.bbci.co.uk/news/health/rss.xml","https://www.theguardian.com/society/health/rss"],
        ["https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml","https://www.theguardian.com/uk/culture/rss"],
        ["https://feeds.bbci.co.uk/news/uk/rss.xml","https://www.theguardian.com/uk-news/rss"],
        ["https://feeds.bbci.co.uk/news/world/us_and_canada/rss.xml","","https://feeds.npr.org/1003/rss.xml"],
        ["https://feeds.bbci.co.uk/news/world/africa/rss.xml","","","https://news.un.org/feed/subscribe/en/news/region/africa/feed/rss.xml"]
    ]
HOSTS=[
        ["www.bbc.com","www.bbc.co.uk","bbc.com","bbc.co.uk"],
        ["www.theguardian.com","theguardian.com"],
        ["www.npr.org","npr.org"],["news.un.org"]
    ]


def https(value):
    if (not isinstance(value,str) or not value.startswith('https://') or len(value)>2048
        or '\\' in value or any(s.isspace() or unicodedata.category(s) in ('Cf','Cc','Cs') for s in value)):
        raise ValueError('Enter an HTTPS address.')
    info=urlsplit(value)
    if (not info.hostname or info.username is not None or info.password is not None or '%' in info.netloc
        or not info.netloc.isascii() or not re.fullmatch(r'[A-Za-z0-9._:\[\]-]+',info.netloc)
        or info.port is not None and not 0<info.port<=65535):
        raise ValueError('Check the host name and port. Leave sign-in details out of the address.')
    return info


def get_bytes(url,limit,seconds,body=None,token=''):
    info=https(url)
    path=info.path or '/'
    if info.query:path+='?'+info.query
    headers={'User-Agent':'nuOS/2.0 (desktop reader)','Accept-Encoding':'identity',
             'Accept':'application/json' if body else 'application/rss+xml, application/xml, text/xml, */*;q=0.1'}
    if body:headers['Content-Type']='application/json; charset=utf-8'
    if token:headers['Authorization']='Bearer '+token
    client=http.client.HTTPSConnection(info.hostname,info.port,timeout=min(15,seconds),context=ssl.create_default_context())
    deadline=time.monotonic()+seconds
    try:
        # Never follow redirects, forward a token to another URL or load a subresource.
        client.request('POST' if body else 'GET',path,body,headers)
        response=client.getresponse()
        if response.status!=200:raise ValueError('The service returned HTTP '+str(response.status)+'.')
        if response.getheader('Content-Encoding','identity')!='identity':raise ValueError('Unexpected response encoding.')
        if response.length and response.length>limit:raise ValueError('Response too large.')
        buf=bytearray()
        while len(buf)<=limit:
            if time.monotonic()>deadline:raise TimeoutError('Network time limit.')
            part=response.read1(min(32768,limit+1-len(buf)))
            if not part:break
            buf.extend(part)
        if len(buf)>limit or response.length:raise ValueError('Incomplete or oversized response.')
        return bytes(buf)
    finally:
        client.close()


def xml(data):
    if len(data)>896*1024 or b'\x00' in data or re.search(br'<!\s*(?:DOCTYPE|ENTITY)\b',data,re.I):
        raise ValueError('Unsupported feed format.')
    return ET.fromstring(data.decode('utf-8-sig'))


def plain(value):
    return ' '.join(''.join(x for x in html.unescape(value or '') if unicodedata.category(x) not in ('Cf','Cs','Cc')).split())


def dated(stamp):
    try:t=email.utils.parsedate_to_datetime(stamp)
    except (TypeError,ValueError,OverflowError):t=datetime.fromisoformat(stamp.replace('Z','+00:00'))
    if t.tzinfo is None:raise ValueError('Undated')
    return int(t.timestamp())


@dataclass(frozen=True)
class Article:
    publisher: int
    title: str
    url: str
    when: int

    @property
    def name(self):
        return NAMES[self.publisher]

    @property
    def date(self):
        return datetime.fromtimestamp(self.when).astimezone().strftime('%d %b  %H:%M %Z')


@dataclass(frozen=True)
class Bulletin:
    articles: tuple
    unavailable: tuple
    checked: int
    count: int

    def ranked(self,section,query='',now=None):
        moment=int(time.time()) if now is None else now
        terms=set(normalize(query).split())
        rows=[]
        for a in self.articles:
            title=normalize(a.title)
            hits=sum(word in title for word in terms)
            score=call('News',1,int((moment-a.when)/60),hits,len(terms))[0]
            if score>=0:rows.append((score,a.when,a))
        rows.sort(key=lambda t:(t[0],t[1]),reverse=True)
        urls=set()
        titles=set()
        lead=[]
        others=[]
        seen=set()
        mix=call('News',3,section,len(terms))[0]
        for _,_,item in rows:
            key=normalize(item.title)
            if item.url in urls or key in titles:continue
            urls.add(item.url)
            titles.add(key)
            (lead if mix and item.publisher not in seen else others).append(item)
            seen.add(item.publisher)
        return lead+others


def articles(data,provider):
    items=[]
    root=xml(data)
    for it in root.iter():
        if it.tag.rsplit('}',1)[-1] not in ('item','entry'):continue
        fields={child.tag.rsplit('}',1)[-1]:child.text or child.get('href') or '' for child in it}
        try:
            title=plain(fields['title'])
            url=fields['link'].strip()
            when=dated(fields.get('pubDate') or fields.get('date') or fields.get('published') or fields['updated'])
            info=https(url)
            if not 0<len(title)<=360 or info.hostname not in HOSTS[provider] or info.port not in (443,None):continue
            items.append(Article(provider,title,url,when))
            if len(items)>=120:break
        except (KeyError,ValueError,TypeError,OverflowError,OSError):pass
    if not items:raise ValueError('No dated articles available.')
    return items


def headlines(section,get=get_bytes):
    if type(section) is not int or not 0<=section<len(LABELS):raise ValueError('Unknown section.')
    publishers=call('News',2,section)
    def read(provider):return articles(get(URLS[section][provider],896*1024,10),provider)
    result=[]
    failed=[]
    # Only immutable public URLs enter the network worker, regardless of filter terms.
    with ThreadPoolExecutor(max_workers=4,thread_name_prefix='Headlines') as pool:
        futures={pool.submit(read,i):i for i in publishers}
        for task in as_completed(futures):
            try:result.extend(task.result())
            except (OSError,ValueError,ET.ParseError,http.client.HTTPException):
                failed.append(NAMES[futures[task]])
    return Bulletin(tuple(sorted(result,key=lambda a:a.publisher)),tuple(sorted(failed)),int(time.time()),len(publishers)-len(failed))


def peer_rule(url,model,message,approved=False):
    info=https(url)
    valid=bool(not info.query and not info.fragment and info.path.endswith('/chat/completions')
               and info.path.isascii() and len(info.path)<=384 and not re.search(r'(?:^|/)\.\.?(?:/|$)',info.path))
    if not valid:raise ValueError('Enter the full HTTPS chat/completions address without query or fragment.')
    if not re.fullmatch(r'[a-zA-Z0-9_:/.@+-]{1,128}',model):raise ValueError('Enter the model ID.')
    if not message.strip() or '\0' in message:raise ValueError('Enter one message.')
    mode=call('Peers',1,len(message),valid,len(model),approved)[0]
    if mode not in ('review','chat'):raise ValueError('Use one message up to 4,000 characters.')
    return mode


def send_peer(url,model,message,token,approved=False,send=get_bytes):
    if peer_rule(url,model,message,approved)!='chat':raise ValueError('Review the message first.')
    if token and not re.fullmatch(r'[!-~]{1,2048}',token):raise ValueError('Check the token.')
    data=json.dumps({'model':model,'messages':[{'role':'user','content':message}],
                     'max_tokens':512,'stream':False},ensure_ascii=False).encode()
    try:
        raw=send(url,256*1024,45,data,token)
        text=json.loads(raw)['choices'][0]['message']['content']
        if type(text) is not str:raise ValueError('Unexpected reply.')
        # Do not echo a credential even if a provider returns it in the body.
        text=visible(text.replace(token,'[hidden]') if token else text)
        if call('Peers',2,len(text),0,0,1)[0]!='read-only':raise ValueError('Invalid reply.')
        return text
    except (KeyError,IndexError,TypeError,ValueError,OSError,RecursionError,http.client.HTTPException):
        raise ValueError('No valid text reply. Check the service address, model and access token.') from None


def lookup_url(kind,query):
    query=' '.join(query.strip().split())
    if not 0<len(query)<=320:raise ValueError('Enter a search up to 320 characters.')
    if kind=='maps':return 'https://www.openstreetmap.org/search?'+urlencode({'query':query})
    if kind=='wikipedia':return 'https://en.wikipedia.org/wiki/Special:Search?'+urlencode({'search':query})
    if kind=='translate':return 'https://translate.google.com/?'+urlencode({'sl':'auto','text':query,'op':'translate'})
    if kind=='search':return 'https://duckduckgo.com/?'+urlencode({'q':query})
    raise ValueError('Unknown destination.')
