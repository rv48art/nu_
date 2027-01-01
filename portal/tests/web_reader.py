#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline checks for /bin/web. Run python -ISB portal/tests/web_reader.py."""
import contextlib
import io
import unittest
from pathlib import Path
import sys
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "guest"))
import web


def reply(data=b"ok", status=200, location=None):
    response = MagicMock(status=status)
    response.__enter__.return_value = response
    response.getheader.side_effect = lambda name, *args: location if name == "Location" else "identity"
    response.headers.get_content_type.return_value = "text/plain"
    response.read.return_value = data
    return response


class ReaderTests(unittest.TestCase):
    def setUp(self):
        # Even if the code under test regresses, these tests make no real requests.
        self.dns = self.enterContext(patch.object(web.socket, "getaddrinfo", side_effect=AssertionError))
        self.raw = self.enterContext(patch.object(web.socket, "socket", side_effect=AssertionError))

    def test_target(self):
        host, path = web.parse("https://Example.org/a b?p=1&x=á#secret")
        self.assertEqual((host, path), ("example.org", "/a%20b?p=1&x=%C3%A1"))
        for bad in ("http://example.org", "file:///etc/hosts", "https://foo@example.org",
                    "https://example.org:9090", "https://localhost", "https://router.lan",
                    "https://x.example/\r\nx", "https://example.org\\@test.net/"):
            with self.subTest(bad=bad), self.assertRaises((web.Error, ValueError)):
                web.parse(bad)

    def test_address_gate_and_pin(self):
        self.dns.side_effect = None
        def answer(ip):
            return (web.socket.AF_INET, web.socket.SOCK_STREAM, 6, "", (ip, 443))
        public = answer("93.184.216.34")
        for blocked in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "192.168.0.1",
                        "224.1.1.1", "0.0.0.0", "100.64.0.1"):
            with self.subTest(ip=blocked), self.assertRaises(web.Error):
                self.dns.return_value = [public, answer(blocked)]
                web.addresses("example.org")
        self.dns.reset_mock()
        self.dns.return_value = [public]
        self.raw.side_effect = None
        sock = self.raw.return_value.__enter__.return_value
        context = MagicMock()
        conn = web.Direct("example.org", timeout=12, context=context)
        conn.connect()
        self.dns.assert_called_once()
        sock.connect.assert_called_once_with(("93.184.216.34", 443))
        context.wrap_socket.assert_called_once_with(sock, server_hostname="example.org")

    def test_redirects_and_limits(self):
        with patch.object(web, "Direct") as direct, patch.object(web.ssl, "create_default_context") as tls:
            response = reply()
            conn = direct.return_value
            conn.getresponse.side_effect = [reply(status=301, location="/ok"), response]
            self.assertEqual(web.fetch("https://example.org"), ("example.org", "text/plain", b"ok"))
            tls.assert_called_once_with(capath="/etc/ssl/roots")
            response.read.assert_called_once_with(web.LIMIT + 1)
            for url in ("http://example.com", "https://example.org:70/"):
                conn.getresponse.side_effect = [reply(status=302, location=url)]
                with self.assertRaises(web.Error):
                    web.fetch("https://example.org")
            conn.getresponse.side_effect = [reply(status=302, location="https://example.net")]
            with self.assertRaises(web.Error):
                web.run(["check"])

    def test_check_fail_closed(self):
        with patch.object(web, "fetch", side_effect=web.ssl.SSLCertVerificationError()) as request:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(web.main(["check"]), 1)
            self.assertIn("verification failed", out.getvalue())
            request.assert_called_once()

    def test_reader(self):
        markup = b"""<html><title>Hello</title><script>doSomething()</script>
            <style>bad CSS</style><nav>ignore</nav><div>Earth <b>&amp; sky</b></div></html>"""
        self.assertEqual(web.page("example.org", "text/html", markup), "example.org\n\nHello\nEarth & sky")
        self.assertEqual(web.clean("abc\u202e\x1b[0m\x00def"), "abc [0m def")
        large = web.page("x", "text/plain", b"a" * (web.LIMIT + 1))
        self.assertLess(len(large), 8000)
        self.assertIn("[Preview limited]", large)
        with self.assertRaises(web.Error):
            web.page("x", "application/octet-stream", b"x")

    def test_news(self):
        feed = b"""<rss><channel><title>Channel</title><item><title><![CDATA[News A]]></title></item>
                    <item><title>News B</title></item></channel></rss>"""
        self.assertEqual(web.headlines(feed), "BBC World News\n1. News A\n\n2. News B")
        with self.assertRaises(web.Error):
            web.headlines(b'<!DOCTYPE rss [<!ENTITY x "x">]>' + feed)

    def test_search(self):
        data = b'{"pages":[{"key":"Test_A","title":"Test A","description":"An example"}]}'
        with patch.object(web, "fetch", return_value=("example.org", "application/json", data)) as request:
            result = web.run(["search", "A & B"])
            request.assert_called_once_with(web.SEARCH + "A%20%26%20B", fixed=True)
            self.assertEqual(result, "Wikipedia\nTest A\nAn example\nen.wikipedia.org/wiki/Test_A")


if __name__ == "__main__":
    unittest.main()
