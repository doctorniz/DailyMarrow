"""The RSS feed of the current edition (/feed.xml): the builder's output and
the HTTP route. Runs a real server on a random local port; nothing leaves the
machine."""

import http.client
import threading
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

import _support as T

s = T.server
SITE = "https://paper.example.net"


def parse(raw):
    return ET.fromstring(raw)


def edition(*items, section="World", generated="2026-12-14T07:00:00+10:00"):
    return {"generated": generated, "sections": [
        {"id": "w", "title": section, "kind": "news", "items": list(items)}]}


STORY = {
    "title": "Rain & wind <due>",
    "link": "https://news.example.com/a?x=1&y=2",
    "summary": "Storms move east.",
    "source": "Example Wire",
    "published": "2026-12-14T06:30:00+10:00",
}


class FeedBuilder(unittest.TestCase):
    def test_item_fields_come_from_the_story(self):
        ch = parse(s._rss_feed(edition(STORY), SITE)).find("channel")
        item = ch.find("item")
        self.assertEqual(item.findtext("title"), "Rain & wind <due>")
        self.assertEqual(item.findtext("link"), STORY["link"])
        guid = item.find("guid")
        self.assertEqual(guid.text, STORY["link"])
        self.assertEqual(guid.get("isPermaLink"), "true")
        self.assertEqual(item.findtext("description"), "Example Wire: Storms move east.")
        self.assertEqual(item.findtext("category"), "World")
        self.assertEqual(item.findtext("pubDate"), "Mon, 14 Dec 2026 06:30:00 +1000")

    def test_channel_points_at_this_site(self):
        ch = parse(s._rss_feed(edition(STORY), SITE)).find("channel")
        self.assertEqual(ch.findtext("title"), "Daily Marrow")
        self.assertEqual(ch.findtext("link"), SITE + "/")
        self.assertEqual(ch.findtext("lastBuildDate"), "Mon, 14 Dec 2026 07:00:00 +1000")

    def test_only_http_links_are_kept(self):
        bad = dict(STORY, link="javascript:alert(1)", title="x")
        empty = dict(STORY, link="", title="y")
        ch = parse(s._rss_feed(edition(bad, empty, STORY), SITE)).find("channel")
        self.assertEqual(len(ch.findall("item")), 1)

    def test_every_section_contributes(self):
        other = dict(STORY, link="https://news.example.com/b", title="Second")
        ed = {"generated": "", "sections": [
            {"id": "w", "title": "World", "items": [STORY]},
            {"id": "t", "title": "Tech", "items": [other]}]}
        items = parse(s._rss_feed(ed, SITE)).find("channel").findall("item")
        self.assertEqual([i.findtext("category") for i in items], ["World", "Tech"])

    def test_missing_or_bad_dates_are_left_out(self):
        story = dict(STORY, published="not a date")
        ch = parse(s._rss_feed(edition(story, generated=""), SITE)).find("channel")
        self.assertIsNone(ch.find("lastBuildDate"))
        self.assertIsNone(ch.find("item/pubDate"))

    def test_empty_edition_gives_a_valid_empty_feed(self):
        root = parse(s._rss_feed({}, SITE))
        self.assertEqual(root.tag, "rss")
        self.assertEqual(root.get("version"), "2.0")
        self.assertEqual(root.find("channel").findall("item"), [])

    def test_special_characters_round_trip(self):
        raw = s._rss_feed(edition(STORY), SITE)
        self.assertIn(b"&amp;", raw)
        self.assertEqual(parse(raw).find("channel/item/title").text, "Rain & wind <due>")


class FeedRoute(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = s.ThreadingServer(("127.0.0.1", 0), s.Handler)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        T.clear_news_dir()
        T.reset_server_state()
        patcher = mock.patch.object(s.Handler, "log_message", lambda *a: None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def get(self, path="/feed.xml", headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", path, headers=headers or {"Host": "paper.example.net"})
        r = c.getresponse()
        data = r.read()
        c.close()
        return r, data

    def test_feed_serves_the_edition_as_rss(self):
        T.write_edition(edition(STORY))
        r, data = self.get()
        self.assertEqual(r.status, 200)
        self.assertEqual(r.getheader("Content-Type"), "application/rss+xml; charset=utf-8")
        items = parse(data).find("channel").findall("item")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].findtext("link"), STORY["link"])

    def test_links_follow_the_host_the_reader_used(self):
        T.write_edition(edition(STORY))
        _, data = self.get(headers={"Host": "daily.local:5551"})
        self.assertEqual(parse(data).find("channel/link").text, "http://daily.local:5551/")

    def test_forwarded_https_is_honoured(self):
        T.write_edition(edition(STORY))
        _, data = self.get(headers={"Host": "paper.example.net", "X-Forwarded-Proto": "https"})
        self.assertEqual(parse(data).find("channel/link").text, "https://paper.example.net/")

    def test_no_edition_yet_gives_an_empty_feed(self):
        r, data = self.get()
        self.assertEqual(r.status, 200)
        self.assertEqual(parse(data).find("channel").findall("item"), [])


if __name__ == "__main__":
    unittest.main()
