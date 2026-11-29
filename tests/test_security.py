"""Reader fetch guards and client-IP handling (no network: lookups and the
HTTP opener are mocked)."""

import gzip
import socket
import unittest
from unittest import mock

import _support as T

s = T.server


def addrinfo(*ips):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0)) for ip in ips]


class FakeResponse:
    def __init__(self, body, ctype="text/html", cenc=""):
        self.body = body
        self.headers = {"Content-Type": ctype, "Content-Encoding": cenc}

    def read(self, n=-1):
        return self.body if n < 0 else self.body[:n]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeOpener:
    def __init__(self, response=None):
        self.response = response
        self.opened = []

    def open(self, req, timeout=None):
        self.opened.append(req.full_url)
        if self.response is None:
            raise OSError("no network in tests")
        return self.response


class HostIsPublic(unittest.TestCase):
    def test_private_and_special_addresses(self):
        for ip in ("127.0.0.1", "10.1.2.3", "192.168.0.1", "172.17.0.1", "169.254.169.254",
                   "0.0.0.0", "::1", "fe80::1", "100.64.0.1", "::ffff:127.0.0.1", "fc00::1"):
            with mock.patch.object(s.socket, "getaddrinfo", return_value=addrinfo(ip)):
                self.assertFalse(s._host_is_public("h.example"), ip)

    def test_public(self):
        with mock.patch.object(s.socket, "getaddrinfo", return_value=addrinfo("93.184.216.34")):
            self.assertTrue(s._host_is_public("h.example"))

    def test_any_private_answer_fails(self):
        with mock.patch.object(s.socket, "getaddrinfo",
                               return_value=addrinfo("93.184.216.34", "127.0.0.1")):
            self.assertFalse(s._host_is_public("h.example"))

    def test_lookup_failure(self):
        with mock.patch.object(s.socket, "getaddrinfo", side_effect=socket.gaierror):
            self.assertFalse(s._host_is_public("h.example"))


PUBLIC = "93.184.216.34"


class PinnedConnect(unittest.TestCase):
    """_connect_public: one lookup, checked, and the socket goes to exactly
    the address that was checked."""

    def connect(self, answers, connect_errors=()):
        sockets = []
        errors = list(connect_errors)  # raised by the 1st, 2nd... socket's connect

        def make_socket(*a):
            sk = mock.Mock()
            if errors:
                sk.connect.side_effect = errors.pop(0)
            sockets.append(sk)
            return sk

        with mock.patch.object(s.socket, "getaddrinfo", side_effect=answers) as gai, \
                mock.patch.object(s.socket, "socket", side_effect=make_socket):
            try:
                result = s._connect_public("host.example", 443, 5)
            except OSError as exc:
                result = exc
        return result, gai, sockets

    def test_connects_to_checked_address(self):
        sock, gai, sockets = self.connect([addrinfo(PUBLIC)])
        self.assertIs(sock, sockets[0])
        sock.connect.assert_called_once_with((PUBLIC, 0))
        sock.settimeout.assert_called_once_with(5)
        gai.assert_called_once_with("host.example", 443, type=socket.SOCK_STREAM)

    def test_dns_rebinding(self):
        # a hostile DNS server answers public, then loopback: only the first
        # answer is ever used, because nothing looks the name up a second time
        sock, gai, sockets = self.connect([addrinfo(PUBLIC), addrinfo("127.0.0.1")])
        self.assertEqual(gai.call_count, 1)
        self.assertEqual([c.args[0] for sk in sockets for c in sk.connect.call_args_list], [(PUBLIC, 0)])

    def test_private_refused_before_any_socket(self):
        err, _, sockets = self.connect([addrinfo("127.0.0.1")])
        self.assertIsInstance(err, s._PrivateHost)
        self.assertEqual(sockets, [])

    def test_mixed_answer_refused(self):
        err, _, sockets = self.connect([addrinfo(PUBLIC, "10.0.0.1")])
        self.assertIsInstance(err, s._PrivateHost)
        self.assertEqual(sockets, [])

    def test_tries_next_checked_address(self):
        sock, _, sockets = self.connect([addrinfo(PUBLIC, "93.184.216.35")],
                                        connect_errors=[ConnectionRefusedError()])
        self.assertEqual(len(sockets), 2)
        sockets[0].close.assert_called_once()
        self.assertIs(sock, sockets[1])

    def test_lookup_failure_is_not_private(self):
        err, _, _ = self.connect(socket.gaierror("no such host"))
        self.assertIsInstance(err, socket.gaierror)
        self.assertNotIsInstance(err, s._PrivateHost)

    def test_tls_verifies_the_hostname(self):
        ctx = mock.Mock()
        conn = s._PinnedHTTPSConnection("host.example", 443, timeout=5, context=ctx)
        raw = object()
        with mock.patch.object(s, "_connect_public", return_value=raw) as cp:
            conn.connect()
        cp.assert_called_once_with("host.example", 443, 5)
        ctx.wrap_socket.assert_called_once_with(raw, server_hostname="host.example")
        self.assertIs(conn.sock, ctx.wrap_socket.return_value)


class ReaderOpener(unittest.TestCase):
    def test_handlers(self):
        opener = s._reader_opener()
        kinds = [type(h) for h in opener.handlers]
        self.assertIn(s._PinnedHTTPSHandler, kinds)
        self.assertIn(s._SafeRedirect, kinds)
        # the stock HTTPS handler (which resolves again) must be replaced
        self.assertNotIn(s.urllib.request.HTTPSHandler, kinds)
        # ProxyHandler({}) replaces the default env-reading one and, having no
        # proxies, is left out of the opener altogether
        with mock.patch.dict(s.os.environ, {"HTTPS_PROXY": "http://proxy.example:3128"}):
            opener = s._reader_opener()
        proxies = [h for h in opener.handlers if isinstance(h, s.urllib.request.ProxyHandler)]
        self.assertEqual(proxies, [])

    def test_real_opener_never_reaches_a_local_service(self):
        """End to end through _fetch_article with the real opener: a service
        listening on loopback sees no connection, even with a proxy set."""
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(0.3)
        port = listener.getsockname()[1]
        try:
            with mock.patch.dict(s.os.environ, {"HTTPS_PROXY": "http://127.0.0.1:%d" % port,
                                                "https_proxy": "http://127.0.0.1:%d" % port}):
                for url in ("https://localhost:%d/x" % port, "https://127.0.0.1:%d/x" % port):
                    self.assertEqual(s._fetch_article(url), {"ok": False, "reason": "private-host"}, url)
            with self.assertRaises(socket.timeout):
                listener.accept()
        finally:
            listener.close()

    def test_rebinding_through_fetch_article(self):
        with mock.patch.object(s.socket, "getaddrinfo", return_value=addrinfo(PUBLIC, "127.0.0.1")):
            self.assertEqual(s._fetch_article("https://rebind.example/x"),
                             {"ok": False, "reason": "private-host"})


class FetchArticle(unittest.TestCase):
    def fetch(self, url, opener):
        with mock.patch.object(s, "_reader_opener", return_value=opener):
            return s._fetch_article(url), None

    def test_gzip_bomb_rejected(self):
        bomb = gzip.compress(b"<html>" + b"\0" * (s.MAX_BYTES * 4))
        self.assertLess(len(bomb), s.MAX_BYTES)
        res, _ = self.fetch("https://e.example/a", FakeOpener(FakeResponse(bomb, cenc="gzip")))
        self.assertEqual(res["reason"], "too-large")

    def test_plain_body_too_large(self):
        body = b"<html>" + b"x" * s.MAX_BYTES
        res, _ = self.fetch("https://e.example/a", FakeOpener(FakeResponse(body)))
        self.assertEqual(res["reason"], "too-large")

    def test_gzip_article_decoded(self):
        page = (T.FIXTURES / "article.html").read_bytes()
        res, _ = self.fetch("https://e.example/a",
                            FakeOpener(FakeResponse(gzip.compress(page), cenc="gzip")))
        self.assertTrue(res["ok"], res)

    def test_not_html(self):
        res, _ = self.fetch("https://e.example/a", FakeOpener(FakeResponse(b"%PDF-1.4", "application/pdf")))
        self.assertEqual(res["reason"], "not-html")

    def test_busy_when_all_slots_taken(self):
        for _ in range(3):
            s._read_semaphore.acquire()
        try:
            res, _ = self.fetch("https://e.example/a", FakeOpener())
        finally:
            for _ in range(3):
                s._read_semaphore.release()
        self.assertEqual(res["reason"], "busy")


class SafeRedirect(unittest.TestCase):
    def setUp(self):
        T.reset_server_state()
        T.write_edition({"sections": [{"items": [{"link": "https://a.example/1"}]}]})
        self.handler = s._SafeRedirect()

    def redirect(self, newurl):
        req = s.urllib.request.Request("https://a.example/1")
        return self.handler.redirect_request(req, None, 302, "Found", {}, newurl)

    def test_same_host_allowed(self):
        self.assertEqual(self.redirect("https://a.example/2").full_url, "https://a.example/2")

    def test_other_host_refused(self):
        with self.assertRaises(s.urllib.error.HTTPError):
            self.redirect("https://evil.example/")

    def test_http_downgrade_refused(self):
        with self.assertRaises(s.urllib.error.HTTPError):
            self.redirect("http://a.example/2")



class EditionAllowlist(unittest.TestCase):
    def test_links(self):
        T.reset_server_state()
        T.write_edition({
            "sections": [{"items": [{"link": "https://a.example/1"}, {"link": "http://plain.example/2"},
                                    {"link": "https://www.youtube.com/watch?v=x"},
                                    {"link": "https://m.youtube.com/watch?v=y"},
                                    {"link": "https://old.reddit.com/r/x"}, {"link": None}]}],
            "curated": {"items": [{"link": "https://c.example/3"}]}})
        idx = s._edition_index()
        self.assertEqual(idx["links"], {"https://a.example/1", "https://c.example/3"})


class ClientIp(unittest.TestCase):
    def ip(self, direct, xff=None):
        h = mock.Mock(client_address=(direct, 0), headers={} if xff is None else {"X-Forwarded-For": xff})
        return s.Handler._client_ip(h)

    def test_untrusted_client_header_ignored(self):
        self.assertEqual(self.ip("198.51.100.7", "1.2.3.4"), "198.51.100.7")

    def test_spoofed_left_entry_ignored(self):
        self.assertEqual(self.ip("127.0.0.1", "6.6.6.6, 203.0.113.9"), "203.0.113.9")

    def test_trusted_proxy_chain(self):
        self.assertEqual(self.ip("172.17.0.1", "203.0.113.9, 127.0.0.1"), "203.0.113.9")

    def test_no_header(self):
        self.assertEqual(self.ip("127.0.0.1"), "127.0.0.1")
        self.assertEqual(self.ip("127.0.0.1", " , "), "127.0.0.1")

    def test_proxy_parsing(self):
        with mock.patch.object(s.sys, "stderr"):
            nets = s._parse_proxies("10.0.0.1, 192.168.0.0/16, not-an-ip,,")
        self.assertEqual([str(n) for n in nets], ["10.0.0.1/32", "192.168.0.0/16"])


class RateLimits(unittest.TestCase):
    def setUp(self):
        T.reset_server_state()

    def test_login_limit(self):
        for _ in range(s.LOGIN_MAX):
            self.assertTrue(s._login_rate_ok("9.9.9.9"))
        self.assertFalse(s._login_rate_ok("9.9.9.9"))
        self.assertTrue(s._login_rate_ok("8.8.8.8"))

    def test_flood_of_new_ips_does_not_unlock(self):
        for _ in range(s.LOGIN_MAX):
            s._login_rate_ok("9.9.9.9")
        for i in range(6000):
            s._login_rate_ok("10.%d.%d.1" % (i // 250, i % 250))
        self.assertFalse(s._login_rate_ok("9.9.9.9"))

    def test_stale_entries_pruned(self):
        s._buckets.update({"old-%d" % i: [0.0] for i in range(5001)})
        self.assertTrue(s._rate_ok("1.1.1.1"))
        self.assertEqual(list(s._buckets), ["1.1.1.1"])

    def test_read_limit(self):
        for _ in range(s.RATE_MAX):
            self.assertTrue(s._rate_ok("7.7.7.7"))
        self.assertFalse(s._rate_ok("7.7.7.7"))


if __name__ == "__main__":
    unittest.main()
