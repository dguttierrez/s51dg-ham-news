import json
import os
import tempfile
import sys
import shutil
import subprocess
from types import SimpleNamespace
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

from scripts import generate

NOW = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
ARTICLE = {
    "id": "test-novica",
    "date": "2026-12-30",
    "title": "Članek <script>",
    "summary": "Izvirni slovenski povzetek",
    "author": "S51DG",
    "body": ["Prvi odstavek & drugi."],
    "sources": [{"label": "Uradni vir", "url": "https://example.org/"}],
}
RSS = {
    "id": "abc123", "title": "RSS", "summary": "RSS description",
    "date": "2026-12-30", "url": "https://example.org/rss", "source": "RSS",
}


class LocalNewsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "content/local-news.json"
        self.path.parent.mkdir()
        self.write([ARTICLE])

    def write(self, data):
        self.path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def load(self):
        return generate.read_local(self.path, NOW.date())

    def build(self, now=NOW, weekly="0", rss=None):
        items = [RSS.copy()] if rss is None else rss
        with patch.object(generate, "ROOT", self.root), \
             patch.object(generate, "collect", return_value=items), \
             patch.dict(os.environ, {"WEEKLY": weekly}):
            generate.main(now)
        return json.loads((self.root / "news/latest.json").read_text())

    def test_rss_limit_does_not_evict_local_article(self):
        rss = [{**RSS, "id": str(i), "url": RSS["url"] + str(i)} for i in range(35)]
        items = generate.merge_items(rss, self.load())
        self.assertEqual(len(items), 36)
        self.assertEqual(items[0]["id"], "local-test-novica")

    def test_daily_build_and_relative_links(self):
        data = self.build()
        local = data["items"][0]
        self.assertEqual(local["title"], ARTICLE["title"])
        self.assertNotIn("body", local)
        self.assertEqual(local["kind"], "local")
        home = (self.root / "index.html").read_text()
        self.assertIn('href="news/articles/test-novica.html"', home)
        self.assertIn("Preberi članek", home)
        self.assertIn('href="https://example.org/rss"', home)
        second = self.build(now=datetime(2026, 12, 31, tzinfo=timezone.utc), rss=[])
        self.assertEqual([i["id"] for i in second["items"]], ["local-test-novica"])
        self.assertEqual(second["items"][0]["url"], local["url"])

    def test_weekly_archive_survives_daily_update(self):
        saturday = datetime(2027, 1, 2, tzinfo=timezone.utc)
        self.build(now=saturday, weekly="1")
        archive = self.root / "archive/2027-01-02.html"
        before = archive.read_bytes()
        self.assertIn(b'href="../news/articles/test-novica.html"', before)
        self.assertIn('href="2027-01-02.html"', (self.root / "archive/index.html").read_text())
        self.build(now=datetime(2027, 1, 3, tzinfo=timezone.utc), rss=[])
        self.assertEqual(archive.read_bytes(), before)
        self.assertTrue((self.root / "news/articles/test-novica.html").is_file())

    def test_article_escapes_all_text_and_has_working_navigation(self):
        self.build()
        article = (self.root / "news/articles/test-novica.html").read_text()
        self.assertIn("Članek &lt;script&gt;", article)
        self.assertNotIn("<script>", article)
        self.assertIn("Prvi odstavek &amp; drugi.", article)
        self.assertIn('href="../../assets/style.css"', article)
        self.assertIn('href="../../archive/"', article)
        self.assertIn('href="https://example.org/"', article)

    def test_future_article_is_not_published(self):
        self.write([{**ARTICLE, "date": "2027-01-01"}])
        self.assertEqual(self.load(), [])
        self.assertEqual(len(self.build()["items"]), 1)
        self.assertFalse((self.root / "news/articles/test-novica.html").exists())

    def test_validation_duplicate_invalid_date_path_source_and_body(self):
        cases = [
            [ARTICLE, ARTICLE],
            [{**ARTICLE, "date": "2026-02-30"}],
            [{**ARTICLE, "id": "../escape"}],
            [{**ARTICLE, "sources": [{"label": "Bad", "url": "javascript:alert(1)"}]}],
            [{**ARTICLE, "body": []}],
            [{**ARTICLE, "title": ""}],
            {"items": [ARTICLE]},
        ]
        for value in cases:
            with self.subTest(value=value):
                self.write(value)
                with self.assertRaises(ValueError):
                    self.load()

    def test_malformed_input_does_not_overwrite_published_output(self):
        self.build()
        previous = (self.root / "news/latest.json").read_bytes()
        self.path.write_text("{", encoding="utf-8")
        with patch.object(generate, "ROOT", self.root), patch.object(generate, "collect") as collect:
            with self.assertRaises(json.JSONDecodeError):
                generate.main(NOW)
            collect.assert_not_called()
        self.assertEqual(previous, (self.root / "news/latest.json").read_bytes())

    def test_structured_blocks_and_image(self):
        image = self.root / "assets/articles/test-novica/slika.png"
        image.parent.mkdir(parents=True)
        image.write_bytes(b"fixture")
        body = [
            {"type": "heading", "level": 2, "text": "Naslov <script>"},
            {"type": "heading", "level": 3, "text": "Podnaslov"},
            {"type": "paragraph", "text": "Odstavek"},
            {"type": "image", "src": "assets/articles/test-novica/slika.png",
             "alt": "Moja postaja", "caption": "Opis & podpis"},
            {"type": "table", "headers": ["Parameter", "Vrednost"],
             "rows": [["Strežnik", "<script>"]]},
            {"type": "code", "text": "host < test\nport=14580"},
        ]
        self.write([{**ARTICLE, "body": body}])
        self.build()
        page = (self.root / "news/articles/test-novica.html").read_text()
        for expected in ('<h2>Naslov &lt;script&gt;</h2>', '<h3>Podnaslov</h3>',
                         '<p>Odstavek</p>', 'src="../../assets/articles/test-novica/slika.png"',
                         'alt="Moja postaja"', '<figcaption>Opis &amp; podpis</figcaption>',
                         '<th scope="col">Parameter</th>', '<td>&lt;script&gt;</td>',
                         '<pre><code>host &lt; test\nport=14580</code></pre>'):
            self.assertIn(expected, page)
        self.assertNotIn("<script>", page)
        self.assertEqual((self.root / "news/articles/../../assets/articles/test-novica/slika.png").resolve(), image)

    def test_invalid_blocks_rejected(self):
        invalid = [
            {"type": "html", "text": "<script>"},
            {"type": "heading", "level": 1, "text": "Invalid"},
            {"type": "heading", "level": 2.0, "text": "Invalid"},
            {"type": "code", "text": ""},
            {"type": "image", "src": "https://example.org/a.png", "alt": "A"},
            {"type": "image", "src": "assets/articles/test-novica/../a.png", "alt": "A"},
            {"type": "image", "src": "assets/articles/test-novica/missing.png", "alt": "A"},
            {"type": "image", "src": "assets/articles/test-novica/a.svg", "alt": "A"},
            {"type": "table", "headers": ["A", "B"], "rows": [["C"]]},
            {"type": "table", "headers": ["A"], "rows": [["B", "C"]]},
        ]
        for block in invalid:
            with self.subTest(block=block):
                self.write([{**ARTICLE, "body": [block]}])
                with self.assertRaises(ValueError):
                    self.load()

    def test_symlink_image_is_rejected(self):
        target = self.root / "private.png"
        target.write_bytes(b"fixture")
        image = self.root / "assets/articles/test-novica/slika.png"
        image.parent.mkdir(parents=True)
        image.symlink_to(target)
        self.write([{**ARTICLE, "body": [
            {"type": "image", "src": "assets/articles/test-novica/slika.png", "alt": "A"}
        ]}])
        with self.assertRaises(ValueError):
            self.load()

    def test_local_index_and_navigation(self):
        self.build(weekly="1")
        local = (self.root / "news/index.html").read_text()
        self.assertIn("<h1>Slovenske novice</h1>", local)
        self.assertIn('href="../news/articles/test-novica.html"', local)
        self.assertNotIn('https://example.org/rss', local)
        self.assertIn('href="../index.html"', local)
        self.assertIn('href="news/"', (self.root / "index.html").read_text())
        self.assertIn('href="../news/"', (self.root / "archive/2026-12-30.html").read_text())
        self.assertIn('href="../news/"', (self.root / "archive/index.html").read_text())
        self.assertIn('href="../">Slovenske novice', (self.root / "news/articles/test-novica.html").read_text())

    def test_partial_rss_failure_keeps_previous_source(self):
        old = {**RSS, "source": "AMSAT", "id": "old"}
        parsed = SimpleNamespace(entries=[{"title":"Novo", "link":"https://example.org/new",
                                          "summary":"Opis"}], bozo=False)
        with patch.object(generate, "SOURCES", {"AMSAT":"a", "ARRL":"b"}), \
             patch.object(generate, "fetch_feed", side_effect=[OSError("offline"), parsed]):
            result = generate.collect([old], today=NOW.date())
        self.assertEqual(len(result), 2)
        cached = next(i for i in result if i["source"] == "AMSAT")
        fresh = next(i for i in result if i["source"] == "ARRL")
        self.assertTrue(cached["cached"])
        self.assertFalse(fresh.get("cached", False))
        self.assertIn("zadnji znani zapis", generate.card(cached))

    def test_all_rss_failed_keeps_local_and_cached_foreign_items(self):
        old = {**RSS, "source": "AMSAT"}
        self.build(rss=[old])
        with patch.object(generate, "ROOT", self.root), \
             patch.object(generate, "fetch_feed", side_effect=TimeoutError("timeout")), \
             patch.object(generate, "sleep"), \
             patch.dict(os.environ, {"WEEKLY":"1"}):
            generate.main(NOW)
        data = json.loads((self.root / "news/latest.json").read_text())
        self.assertEqual(len(data["items"]), 2)
        self.assertEqual(data["items"][0]["kind"], "local")
        self.assertTrue(data["items"][1]["cached"])
        self.assertTrue((self.root / "archive/2026-12-30.html").exists())

    def test_no_rss_still_creates_local_pages(self):
        with patch.object(generate, "ROOT", self.root), \
             patch.object(generate, "collect", side_effect=OSError("offline")), \
             patch.dict(os.environ, {"WEEKLY":"1"}):
            generate.main(NOW)
        data = json.loads((self.root / "news/latest.json").read_text())
        self.assertEqual([i["id"] for i in data["items"]], ["local-test-novica"])
        self.assertTrue((self.root / "archive/2026-12-30.html").exists())
        self.assertTrue((self.root / "news/index.html").exists())

    def test_cached_items_preserve_original_language(self):
        old = {**RSS, "source": "SRS · Srbija", "title": "Nove radio-amaterske vesti",
               "summary": "Objavljen je novi broj biltena."}
        self.build(rss=[old])
        with patch.object(generate, "SOURCES", {"SRS · Srbija": "https://example.org/feed"}), \
             patch.object(generate, "fetch_feed", side_effect=TimeoutError("timeout")), \
             patch.object(generate, "sleep"), \
             patch.object(generate, "ROOT", self.root):
            generate.main(NOW)
        data = json.loads((self.root / "news/latest.json").read_text())
        cached = next(i for i in data["items"] if i["source"] == old["source"])
        self.assertTrue(cached["cached"])
        for field in ("title", "summary", "url"):
            self.assertEqual(cached[field], old[field])
        home = (self.root / "index.html").read_text()
        self.assertIn(old["title"], home)
        self.assertIn(old["summary"], home)

    def test_fetch_feed_uses_timeout_and_response_size_limit(self):
        from unittest.mock import MagicMock, Mock
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = b"<rss/>"
        response.geturl.return_value = "https://example.org/feed"
        response.headers = {"Content-Type": "application/rss+xml"}
        parse = Mock(return_value=SimpleNamespace(entries=[]))
        with patch.dict(sys.modules, {"feedparser": SimpleNamespace(parse=parse)}), \
             patch.object(generate, "urlopen", return_value=response) as urlopen:
            generate.fetch_feed("https://example.org/feed")
            self.assertEqual(urlopen.call_args.kwargs["timeout"], 15)
            response.read.assert_called_once_with(5 * 1024 * 1024 + 1)
            parse.assert_called_once_with(b"<rss/>", response_headers={
                "content-location": "https://example.org/feed",
                "content-type": "application/rss+xml",
            })
            response.read.return_value = b"x" * (5 * 1024 * 1024 + 1)
            with self.assertRaises(ValueError):
                generate.fetch_feed("https://example.org/feed")

    def test_foreign_rss_preserves_source_language_in_json_and_html(self):
        fixtures = {
            "ARRL": ("New amateur radio bulletin", "A new edition is available."),
            "SRS · Srbija": ("Nove vesti radio-amatera", "Objavljen je novi bilten."),
            "HRS · Hrvaška": ("Nove radioamaterske vijesti", "Objavljen je novi bilten."),
            "ZRS": ("Radioamaterske novice", "Objavljen je nov bilten."),
        }
        def fetch(url):
            source = next(s for s, u in generate.SOURCES.items() if u == url)
            title, summary = fixtures[source]
            return SimpleNamespace(entries=[{"title": title, "summary": summary,
                                  "link": url + "news",
                                  "published_parsed": (2026, 12, 30, 0, 0, 0)}], bozo=False)
        sources = {source: generate.SOURCES[source] for source in fixtures}
        with patch.object(generate, "SOURCES", sources), \
             patch.object(generate, "fetch_feed", side_effect=fetch), \
             patch.object(generate, "ROOT", self.root):
            generate.main(NOW)
        data = json.loads((self.root / "news/latest.json").read_text())
        home = (self.root / "index.html").read_text()
        for source, (title, summary) in fixtures.items():
            item = next(i for i in data["items"] if i["source"] == source)
            self.assertEqual((item["title"], item["summary"]), (title, summary))
            self.assertIn(title, home)
            self.assertIn(summary, home)
        self.assertIn(fixtures["ZRS"][0], (self.root / "news/index.html").read_text())

    def test_previous_cache_excludes_editorial_and_invalid_urls(self):
        path = self.root / "news/latest.json"
        path.parent.mkdir()
        old = {**RSS, "source": "AMSAT"}
        path.write_text(json.dumps({"items": [old, {**old, "kind":"local"},
                                             {**old, "url":"javascript:alert(1)"}]}))
        self.assertEqual(generate.previous_rss(path), [old])

    def test_source_balance_freshness_and_undated_limit(self):
        def item(source, index, published, title="News"):
            return {**RSS, "source": source, "id": str(index),
                    "url": f"https://example.org/{source.replace(' ', '-')}/{index}",
                    "date": published, "title": title}
        crowded = [item("AMSAT", i, "2026-12-30", f"ANS-{i} AMSAT News Service")
                   for i in range(10)]
        crowded += [item("DX-World", i, "2026-12-30") for i in range(10)]
        crowded += [item("ZRS", 99, "2026-12-09"),
                    item("ARRL", 1, "2026-10-01"),
                    item("ARRL", 2, "2027-01-01"),
                    item("RSGB", 1, ""), item("RSGB", 2, "")]
        selected = generate.select_rss(crowded, NOW.date())
        self.assertEqual(len([i for i in selected if i["source"] == "AMSAT"]), 2)
        self.assertEqual(len([i for i in selected if i["source"] == "DX-World"]), 5)
        self.assertEqual(len([i for i in selected if i["source"] == "RSGB"]), 1)
        self.assertFalse(any(i["source"] == "ARRL" for i in selected))
        self.assertTrue(any(i["source"] == "ZRS" for i in selected))
        with patch.object(generate, "MAX_RSS", 4):
            self.assertEqual(len({i["source"] for i in generate.select_rss(crowded, NOW.date())}), 4)

    def test_duplicate_links_and_cached_priority(self):
        live = {**RSS, "source": "ARRL"}
        cached = {**RSS, "source": "RSGB", "cached": True}
        result = generate.select_rss([cached, live], NOW.date())
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["source"], "ARRL")

    def test_arrl_legacy_http_links_and_fallback(self):
        parsed = SimpleNamespace(entries=[
            {"title": "New RFI Book", "link": "http://www.arrl.org/news/view/book"},
            {"title": "unsafe", "link": "http://evil.example/"},
        ], bozo=False)
        with patch.object(generate, "SOURCES", {"ARRL": "primary"}), \
             patch.object(generate, "FEED_FALLBACKS", {"ARRL": ("backup",)}), \
             patch.object(generate, "fetch_feed", side_effect=[OSError("offline"), parsed]):
            result = generate.collect(today=NOW.date())
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["url"], "https://www.arrl.org/news/view/book")
        self.assertEqual(result[0]["category"], "tech")
        self.assertEqual(generate.publication_url("http://www.arrl.org@evil.example/", "ARRL"), "")
        self.assertEqual(generate.publication_url("http://other.example/", "RSGB"), "")

    def test_zrs_and_categories_and_theme_everywhere(self):
        zrs = {**RSS, "source": "ZRS", "url": "https://www.hamradio.si/novica"}
        dx = {**RSS, "source": "DX-World", "url": "https://dx-world.net/news/"}
        old_archive = self.root / "archive/2026-12-20.html"
        old_archive.parent.mkdir()
        old_archive.write_text("<html><head></head><body>Arhivska vsebina</body></html>")
        self.build(rss=[zrs, dx], weekly="1")
        home = (self.root / "index.html").read_text()
        local = (self.root / "news/index.html").read_text()
        self.assertIn('id="slovenia"', home)
        self.assertIn('id="dx"', home)
        self.assertIn(zrs["url"], local)
        self.assertNotIn(dx["url"], local)
        for file in ("index.html", "news/index.html", "news/articles/test-novica.html",
                     "archive/index.html", "archive/2026-12-30.html", "archive/2026-12-20.html"):
            self.assertIn("assets/theme.js", (self.root / file).read_text(), file)
        old = old_archive.read_text()
        self.assertIn("Arhivska vsebina", old)
        self.build(rss=[])
        self.assertEqual(old_archive.read_text(), old)

    def test_generation_ignores_legacy_openai_key(self):
        from unittest.mock import Mock
        constructor = Mock(side_effect=AssertionError("API must not be used"))
        original = {**RSS, "source": "RSGB", "title": "News in English",
                    "summary": "Original description."}
        with patch.dict(sys.modules, {"openai": SimpleNamespace(OpenAI=constructor)}), \
             patch.dict(os.environ, {"OPENAI_API_KEY": "unused-test-key", "OPENAI_MODEL": "unused-model"}):
            result = self.build(rss=[original])
        constructor.assert_not_called()
        item = next(i for i in result["items"] if i["source"] == "RSGB")
        self.assertEqual((item["title"], item["summary"]),
                         (original["title"], original["summary"]))

    def test_regional_sources_and_syndication_filters(self):
        original = {**RSS, "title": "New FCC License Fees", "source": "ARRL"}
        mirror = {**original, "url": "https://twiar.net/copy", "source": "This Week in Amateur Radio",
                  "title": "via the ARRL: New FCC License Fees"}
        revoked = {**RSS, "url": "https://github.com/example/revoked",
                   "title": "Firmware Alpha (Revoked)", "source": "Meshtastic firmware"}
        regional = {**RSS, "source": "HRS · Hrvaška", "url": "https://www.hamradio.hr/vijesti/",
                    "title": "9A DX Contest"}
        selected = generate.select_rss([mirror, original, revoked, regional], NOW.date())
        self.assertEqual(len(selected), 2)
        self.assertEqual(generate.category_for(regional), "regional")
        self.assertIn('id="regional"', generate.render(selected, NOW))
        self.assertIn('https://www.hamradio.hr/vijesti/', generate.render(selected, NOW))
        self.assertEqual(generate.category_for({**RSS, "source": "ZRS dogodki"}), "slovenia")
        self.assertEqual(generate.category_for({**RSS, "source": "RSGB Contest News"}), "contests")

    @unittest.skipUnless(shutil.which("node"), "Node.js is required for the theme test")
    def test_theme_javascript(self):
        subprocess.run(["node", str(Path(__file__).with_name("test_theme.js"))], check=True)

    def test_real_editorial_file_is_valid(self):
        articles = generate.read_local(
            Path(__file__).resolve().parents[1] / "content/local-news.json",
            date(2026, 12, 30),
        )
        self.assertTrue(any(i["id"] == "local-2026-12-30-t2slo" for i in articles))


if __name__ == "__main__":
    unittest.main()
