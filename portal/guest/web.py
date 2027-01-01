#!/usr/bin/python3.13 -ISB
# SPDX-License-Identifier: GPL-3.0-or-later
"""Read public HTTPS pages as plain text in Portal Linux. No cookies or JS."""
import http.client
from ipaddress import IPv4Address
import re
import signal
import socket
import ssl
import sys
from urllib.parse import quote, urljoin, urlsplit

NEWS = "https://feeds.bbci.co.uk/news/world/rss.xml"
SEARCH = "https://en.wikipedia.org/w/rest.php/v1/search/page?limit=5&q="
CHECK = "https://example.com/"
LIMIT = 192 * 1024
HELP = """web news             BBC World
web search TOPIC     Wikipedia
web example.com      Read a page
web check            Test HTTPS"""


class Error(Exception):
    """Short message suitable for the guest display."""


def parse(url):
    if (len(url) > 2048 or "\\" in url or not url or
            any(not c.isprintable() for c in url)):
        raise Error("Check the web address.")
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.username is not None
            or parts.port not in (443, None) or parts.netloc.endswith(":")):
        raise Error("Use public HTTPS without a login or custom port.")
    host = (parts.hostname or "").encode("idna").decode("ascii").lower()
    if (len(host) > 253 or "." not in host or
            any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                for label in host.split(".")) or
            host.endswith((".localhost", ".local", ".internal", ".lan", ".home", ".onion"))):
        raise Error("Use a public site such as example.com.")
    path = quote(parts.path or "/", safe="/!$&'()*+,;=:@%-._~")
    if parts.query:
        path += "?" + quote(parts.query, safe="?!$&'()*+,;=:@/%-._~")
    return host, path


def addresses(host):
    # IPv4 only on the guest NIC. Pin the validated answers for this request.
    rows = socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
    ips = list(dict.fromkeys(row[4][0] for row in rows))
    for ip in ips:
        addr = IPv4Address(ip)
        if not addr.is_global or addr.is_multicast or addr.is_reserved:
            raise Error("Only public websites are supported.")
    if not ips:
        raise Error("No IPv4 address found.")
    return ips[:2]


class Direct(http.client.HTTPSConnection):
    def connect(self):
        for ip in addresses(self.host):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as raw:
                raw.settimeout(self.timeout)
                try:
                    raw.connect((ip, 443))
                except OSError as exc:
                    problem = exc
                    continue
                self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
                return
        raise problem


def fetch(url, fixed=False):
    context = None
    for _ in range(4):
        host, path = parse(url)
        if context is None:
            context = ssl.create_default_context(capath="/etc/ssl/roots")
        conn = Direct(host, timeout=18, context=context)
        try:
            conn.request("GET", path, headers={
                "User-Agent": "nuPortal/0.2 (Linux text reader)",
                "Accept": "text/*, application/json, application/rss+xml, application/xml, application/xhtml+xml",
                "Accept-Encoding": "identity", "Connection": "close"})
            with conn.getresponse() as r:
                if r.status in (301, 302, 303, 307, 308):
                    location = r.getheader("Location")
                    if not location or fixed:
                        raise Error("Unexpected redirect. Try again later.")
                    url = urljoin(url, location)
                    continue
                if r.status != 200:
                    raise Error(f"{host} returned HTTP {r.status}.")
                if r.getheader("Content-Encoding", "identity").lower() != "identity":
                    raise Error("This site requires compressed content.")
                data = r.read(LIMIT + 1)
                if not data:
                    raise Error("The site returned no text.")
                return host, r.headers.get_content_type(), data
        finally:
            conn.close()
    raise Error("Too many redirects.")


def clean(text):
    # Keep terminal control and bidirectional override characters out of results.
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())


def headlines(data):
    from xml.parsers import expat
    parser = expat.ParserCreate("UTF-8")
    fields, stack, items = [], [], []

    def start(name, attrs):
        stack.append(name)

    def end(name):
        if stack == ["rss", "channel", "item", "title"]:
            title = clean("".join(fields))
            if title:
                items.append(title[:220])
            fields.clear()
        stack.pop()

    def text(value):
        if stack == ["rss", "channel", "item", "title"]:
            fields.append(value)

    def reject(*args):
        raise Error("Unsupported news feed.")

    parser.StartElementHandler, parser.EndElementHandler = start, end
    parser.CharacterDataHandler = text
    parser.StartDoctypeDeclHandler = reject
    try:
        parser.Parse(data, True)
    except expat.ExpatError:
        raise Error("Could not read the news feed.") from None
    if not items:
        raise Error("No headlines available. Try later.")
    return "BBC World News\n" + "\n\n".join(f"{i}. {item}" for i, item in enumerate(items[:8], 1))


def results(data):
    import json
    pages = json.loads(data).get("pages", [])
    items = []
    for page in pages[:5]:
        title = clean(page["title"])[:120]
        description = clean(page.get("description") or "")[:230]
        key = quote(page["key"], safe="")
        items.append(f"{title}\n{description}\nen.wikipedia.org/wiki/{key}")
    return "Wikipedia\n" + ("\n\n".join(items) or "No matches. Try a different topic.")


def html_text(text):
    from html.parser import HTMLParser
    hidden = ("script", "style", "svg", "nav", "footer", "noscript", "template", "iframe")
    blocks = ("title", "p", "h1", "h2", "h3", "h4", "br", "li", "tr", "div", "article", "pre")
    words, skip = [], []

    class Reader(HTMLParser):
        def handle_starttag(self, tag, attrs):
            if tag in hidden:
                skip.append(tag)
            elif tag in blocks and not skip:
                words.append("\n")

        def handle_endtag(self, tag):
            if skip and skip[-1] == tag:
                skip.pop()
            elif tag in blocks and not skip:
                words.append("\n")

        def handle_data(self, data):
            if not skip:
                words.append(data.replace("\n", " "))

    reader = Reader()
    reader.feed(text)
    reader.close()
    return "".join(words)


def page(host, mime, data):
    text = data[:LIMIT].decode("utf-8", "replace")
    if mime in ("text/html", "application/xhtml+xml"):
        text = html_text(text)
    elif mime not in ("text/plain", "application/json", "text/markdown", "text/csv"):
        raise Error("Open this type of file in a full browser.")
    body = "\n".join(filter(None, map(clean, text.splitlines())))
    if not body:
        raise Error("No readable text. This page may need JavaScript.")
    raw = body.encode()
    if len(raw) > 7500 or len(data) > LIMIT:
        body = raw[:7500].decode("utf-8", "ignore") + "\n[Preview limited]"
    return f"{host}\n\n{body}"


def run(args):
    if not args or args[0] in ("help", "--help", "-h"):
        return HELP
    if args == ["check"]:
        host, _, _ = fetch(CHECK, fixed=True)
        return f"HTTPS connected\n{host}\nCertificate verified"
    if args == ["news"]:
        return headlines(fetch(NEWS, fixed=True)[2])
    if args[0] == "search":
        topic = clean(" ".join(args[1:]))
        if not 1 <= len(topic) <= 160:
            raise Error("Type a topic of up to 160 characters.")
        return results(fetch(SEARCH + quote(topic, safe=""), fixed=True)[2])
    if len(args) != 1:
        raise Error(HELP)
    url = args[0].strip()
    return page(*fetch(url if "://" in url else "https://" + url))


def deadline(*unused):
    raise TimeoutError()


def main(args):
    try:
        if hasattr(signal, "SIGALRM"):
            signal.signal(signal.SIGALRM, deadline)
            signal.alarm(52)
        print(run(args).encode("utf-8")[:10000].decode("utf-8", "ignore"))
        return 0
    except Error as exc:
        print(exc)
    except ssl.SSLCertVerificationError:
        print("Certificate verification failed. Check the site and device clock.")
    except ssl.SSLError:
        print("A secure connection could not be established.")
    except socket.gaierror:
        print("Site not found. Check the address and phone network.")
    except TimeoutError:
        print("The request timed out. Check the phone network and retry.")
    except (OSError, http.client.HTTPException):
        print("Could not connect. Check the phone network and try again.")
    except (ValueError, KeyError, TypeError, RecursionError, AttributeError, AssertionError):
        print("Check the address or try another page.")
    finally:
        if hasattr(signal, "SIGALRM"):
            signal.alarm(0)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
