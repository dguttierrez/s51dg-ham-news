import json
import os
import tempfile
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
             patch.object(generate, "translate", side_effect=lambda x: x) as translate, \
             patch.dict(os.environ, {"WEEKLY": weekly}):
            generate.main(now)
            translate.assert_called_once_with(items)
        return json.loads((self.root / "news/latest.json").read_text())

    def test_rss_limit_does_not_evict_local_article(self):
        rss = [{**RSS, "id": str(i), "url": RSS["url"] + str(i)} for i in range(35)]
        items = generate.merge_items(rss, self.load())
        self.assertEqual(len(items), 36)
        self.assertEqual(items[0]["id"], "local-test-novica")

    def test_daily_build_translation_and_relative_links(self):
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

    def test_real_editorial_file_is_valid(self):
        articles = generate.read_local(
            Path(__file__).resolve().parents[1] / "content/local-news.json",
            date(2026, 12, 30),
        )
        self.assertTrue(any(i["id"] == "local-2026-12-30-t2slo" for i in articles))


if __name__ == "__main__":
    unittest.main()
