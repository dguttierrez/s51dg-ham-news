"""Offline regression tests for RSGB and SRS feed outages."""
import ssl
import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch
from urllib.error import URLError

from scripts import generate

TODAY = date(2027, 1, 1)
RSGB = "RSGB"
CONTEST = "RSGB Contest News"
SRS = "SRS · Srbija"
PODCAST = generate.RSGB_PODCAST_FEED


def entry(url, day=24, month=12, title="News bulletin"):
    return {"link": url, "title": title, "summary": "<p>Official update</p>",
            "published_parsed": (2026, month, day, 12, 0, 0, 0, 0, 0)}


def parsed(*entries):
    return SimpleNamespace(entries=list(entries), bozo=False)


def previous(source, url, published="2026-12-20"):
    return {"id": "previous-" + url, "source": source, "url": url,
            "title": "Previous article", "summary": "Last known summary",
            "date": published}


class RSSResilienceTests(unittest.TestCase):
    def collect(self, sources, responses, old=()):
        source_map = {source: generate.SOURCES[source] for source in sources}
        with patch.object(generate, "SOURCES", source_map), \
             patch.object(generate, "fetch_feed", side_effect=responses) as fetch, \
             patch.object(generate, "sleep") as sleep:
            items = generate.collect(old, today=TODAY)
        return items, fetch, sleep

    def test_primary_rsgb_success_does_not_fetch_podcast_or_retain_cache(self):
        old = previous(RSGB, "https://gb2rs.podbean.com/e/previous/")
        current = entry("https://rsgb.org/main/blog/news/current/")
        items, fetch, sleep = self.collect([RSGB], [parsed(current)], [old])
        fetch.assert_called_once_with(generate.SOURCES[RSGB])
        sleep.assert_not_called()
        self.assertEqual([i["url"] for i in items], [current["link"]])
        self.assertNotIn("cached", items[0])

    def test_rsgb_tls_timeout_uses_latest_official_bulletin_and_keeps_text_cache(self):
        latest = entry("https://gb2rs.podbean.com/e/current/", day=23)
        older = entry("https://gb2rs.podbean.com/e/older/", day=18)
        old_article = previous(RSGB, "https://rsgb.org/main/blog/news/previous/")
        old_episode = previous(RSGB, older["link"])
        invalid = entry("https://unrelated.example/e/invalid/", day=28)
        invalid_path = entry("https://gb2rs.podbean.com/", day=29)
        future = {**latest, "published_parsed": (2027, 1, 2, 0, 0, 0, 0, 0, 0)}
        items, fetch, sleep = self.collect(
            [RSGB], [URLError(TimeoutError("_ssl.c:994: The handshake operation timed out")),
                     parsed(older, invalid, invalid_path, future, latest)],
            [old_article, old_episode],
        )
        self.assertEqual(fetch.call_args_list, [call(generate.SOURCES[RSGB]), call(PODCAST)])
        sleep.assert_not_called()
        self.assertEqual([i["url"] for i in items], [latest["link"], old_article["url"]])
        self.assertEqual(items[0]["source"], RSGB)
        self.assertNotIn("cached", items[0])
        self.assertTrue(items[1]["cached"])
        self.assertIn("zadnji znani zapis", generate.card(items[1]))

    def test_unusable_or_stale_podcast_never_displaces_rsgb_cache(self):
        cached = previous(RSGB, "https://rsgb.org/main/blog/news/previous/")
        old_episode = entry("https://gb2rs.podbean.com/e/stale/", day=1, month=11)
        undated = {"link": "https://gb2rs.podbean.com/e/undated/", "title": "Undated"}
        http = entry("http://gb2rs.podbean.com/e/insecure/")
        for fallback in (parsed(), parsed(old_episode, undated, http), TimeoutError("offline")):
            with self.subTest(fallback=fallback):
                items, fetch, sleep = self.collect(
                    [RSGB], [TimeoutError("offline"), fallback], [cached])
                self.assertEqual(fetch.call_count, 2)
                sleep.assert_not_called()
                self.assertEqual(items, [{**cached, "cached": True, "category": "international"}])

    def test_srs_transient_timeout_retries_once_and_stays_regional(self):
        current = entry("https://yu1srs.org.rs/novica/")
        old = previous(SRS, "https://yu1srs.org.rs/previous/")
        items, fetch, sleep = self.collect(
            [SRS], [URLError(TimeoutError("timed out")), parsed(current)], [old])
        self.assertEqual(fetch.call_args_list, [call(generate.SOURCES[SRS])] * 2)
        sleep.assert_called_once_with(generate.TIMEOUT_RETRY_DELAY)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["url"], current["link"])
        self.assertEqual(items[0]["category"], "regional")
        self.assertNotIn("cached", items[0])

    def test_srs_persistent_timeout_keeps_cache_and_other_sources_continue(self):
        old = previous(SRS, "https://yu1srs.org.rs/previous/")
        expired = previous(SRS, "https://yu1srs.org.rs/expired/", "2026-11-01")
        current = entry("https://www.amsat.org/news/")
        items, fetch, sleep = self.collect(
            [SRS, "AMSAT"], [TimeoutError("timeout"), URLError(TimeoutError("timeout")),
                             parsed(current)], [old, expired])
        self.assertEqual(fetch.call_args_list, [call(generate.SOURCES[SRS])] * 2
                         + [call(generate.SOURCES["AMSAT"])])
        sleep.assert_called_once_with(generate.TIMEOUT_RETRY_DELAY)
        cached = next(i for i in items if i["source"] == SRS)
        self.assertEqual(cached["url"], old["url"])
        self.assertTrue(cached["cached"])
        self.assertEqual(cached["category"], "regional")
        self.assertEqual(len(items), 2)

    def test_contest_timeout_retries_without_mislabeling_general_podcast(self):
        self.assertNotIn(CONTEST, generate.FEED_FALLBACKS)
        current = entry("https://rsgb.org/main/blog/news/gb2rs/contest-news/current/")
        items, fetch, sleep = self.collect([CONTEST], [TimeoutError("tls timeout"), parsed(current)])
        self.assertEqual(fetch.call_args_list, [call(generate.SOURCES[CONTEST])] * 2)
        sleep.assert_called_once_with(generate.TIMEOUT_RETRY_DELAY)
        self.assertEqual(items[0]["source"], CONTEST)
        self.assertEqual(items[0]["category"], "contests")

    def test_contest_persistent_timeout_uses_only_valid_contest_cache(self):
        old = previous(CONTEST, "https://rsgb.org/main/blog/news/gb2rs/contest-news/previous/")
        expired = previous(CONTEST, "https://rsgb.org/expired/", "2026-11-01")
        items, fetch, sleep = self.collect(
            [CONTEST], [TimeoutError("tls timeout"), TimeoutError("tls timeout")], [old, expired])
        self.assertEqual(fetch.call_args_list, [call(generate.SOURCES[CONTEST])] * 2)
        sleep.assert_called_once_with(generate.TIMEOUT_RETRY_DELAY)
        self.assertEqual(items, [{**old, "cached": True, "category": "contests"}])

    def test_certificate_failure_is_not_retried_or_ignored(self):
        old = previous(SRS, "https://yu1srs.org.rs/previous/")
        error = URLError(ssl.SSLCertVerificationError("certificate verify failed"))
        items, fetch, sleep = self.collect([SRS], [error], [old])
        fetch.assert_called_once_with(generate.SOURCES[SRS])
        sleep.assert_not_called()
        self.assertTrue(items[0]["cached"])

    def test_empty_primary_rsgb_uses_podcast(self):
        current = entry("https://gb2rs.podbean.com/e/current/")
        items, fetch, sleep = self.collect([RSGB], [parsed(), parsed(current)])
        self.assertEqual(fetch.call_args_list, [call(generate.SOURCES[RSGB]), call(PODCAST)])
        self.assertEqual(items[0]["url"], current["link"])
        sleep.assert_not_called()

    def test_real_feedparser_with_synthetic_podcast_rss(self):
        # Real RSS parsing and HTTPS link selection; no network or production data.
        payload = b"""<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel><title>GB2RS fixture</title>
        <link>https://gb2rs.podbean.com/</link><description>Fixture</description>
        <item><title>Test bulletin</title>
        <link>https://gb2rs.podbean.com/e/test-bulletin/</link>
        <pubDate>Wed, 23 Dec 2026 18:41:19 GMT</pubDate>
        <description><![CDATA[<p>Test summary.</p>]]></description>
        <enclosure url="https://example.org/test.mp3" length="12" type="audio/mpeg"/>
        </item></channel></rss>"""
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = payload
        response.geturl.return_value = PODCAST
        response.headers = {"Content-Type": "application/rss+xml"}
        with patch.object(generate, "SOURCES", {RSGB: generate.SOURCES[RSGB]}), \
             patch.object(generate, "urlopen", side_effect=[URLError(TimeoutError("tls timeout")), response]) as open_url:
            items = generate.collect(today=TODAY)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["url"], "https://gb2rs.podbean.com/e/test-bulletin/")
        self.assertEqual(items[0]["date"], "2026-12-23")
        self.assertEqual(items[0]["summary"], "Test summary.")
        self.assertEqual([c.args[0].full_url for c in open_url.call_args_list],
                         [generate.SOURCES[RSGB], PODCAST])
        self.assertTrue(all(c.kwargs == {"timeout": 15} for c in open_url.call_args_list))


if __name__ == "__main__":
    unittest.main()
