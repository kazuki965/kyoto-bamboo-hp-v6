import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class NewsContentTests(unittest.TestCase):
    def setUp(self):
        self.news = json.loads((ROOT / "data" / "news.json").read_text(encoding="utf-8"))
        self.unsplash = json.loads(
            (ROOT / "data" / "unsplash-images.json").read_text(encoding="utf-8")
        )
        self.articles = self.news["articles"]

    def test_exactly_five_sample_articles_are_present(self):
        self.assertEqual(5, len(self.articles))
        self.assertTrue(all(article.get("isSample") is True for article in self.articles))
        self.assertIn("実際の活動実績", self.news["sampleNotice"])

    def test_titles_and_image_ids_match_the_approved_order(self):
        expected = [
            ("京都市長を表敬訪問し、協議会の取り組みを報告しました", "_txscf17b8g"),
            ("加盟事業者の竹製品が〈○○賞〉を受賞しました", "shsJnMCkvhY"),
            ("京都産竹材が〈施設・プロジェクト名〉に採用されました", "iSZ-3TOYWwA"),
            ("京都産竹を活用した新素材・新製品を共同開発しました", "_YZmLkUg_EI"),
            ("〈展示会・発表会名〉で京都産竹材の活用事例を発表しました", "9W2g_Krgr3k"),
        ]
        self.assertEqual(expected, [(a["title"], a["image"]["id"]) for a in self.articles])

    def test_articles_have_unique_ids_and_complete_sample_content(self):
        ids = [article["id"] for article in self.articles]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(3, sum(bool(article["featured"]) for article in self.articles))
        for article in self.articles:
            self.assertTrue(article["summary"].strip())
            self.assertGreaterEqual(len(article["body"]), 2)
            self.assertTrue(all(paragraph.strip() for paragraph in article["body"]))
            self.assertTrue(article["image"]["alt"].strip())

    def test_news_images_and_credits_match_unsplash_manifest(self):
        manifest = {image["id"]: image for image in self.unsplash["images"]}
        for article in self.articles:
            image = article["image"]
            source = manifest[image["id"]]
            self.assertEqual(source["imageUrl"], image["src"])
            self.assertEqual(source["photoUrl"], image["photoUrl"])
            self.assertEqual(source["photographer"]["name"], image["photographer"])
            self.assertEqual(source["photographer"]["profileUrl"], image["profileUrl"])

    def test_pages_load_news_assets_and_expose_expected_mounts(self):
        pages = {
            "index.html": "data-news-carousel",
            "activity.html": "data-news-featured",
            "activity-detail.html": "data-news-detail",
        }
        for filename, mount in pages.items():
            html = (ROOT / filename).read_text(encoding="utf-8")
            self.assertIn('href="css/news.css?v=2"', html)
            self.assertIn('src="js/news.js?v=2"', html)
            self.assertIn(mount, html)
        activity = (ROOT / "activity.html").read_text(encoding="utf-8")
        self.assertIn("data-news-list", activity)
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn(
            '<section id="news-digest" class="chapter chapter--center chapter--mini chapter--alt">\n            <div class="chapter__inner-wide">',
            index,
        )
        self.assertIn('class="hero__council-logo"', index)

    def test_renderer_enforces_sample_badges_and_detail_urls(self):
        script = (ROOT / "js" / "news.js").read_text(encoding="utf-8")
        self.assertIn("const SAMPLE_LABEL = 'サンプル記事'", script)
        self.assertIn("activity-detail.html?id=", script)
        self.assertIn("prefers-reduced-motion: reduce", script)
        self.assertIn("ArrowLeft", script)
        self.assertIn("ArrowRight", script)
        self.assertNotIn("news-sample-notice", script)
        self.assertNotIn("news-carousel__controls", script)
        self.assertNotIn("自動送りを停止", script)

    def test_detail_page_has_only_the_dynamic_article_h1(self):
        detail = (ROOT / "activity-detail.html").read_text(encoding="utf-8")
        script = (ROOT / "js" / "news.js").read_text(encoding="utf-8")
        self.assertNotIn("<h1", detail.lower())
        self.assertIn('<p class="page-hero__title">お知らせ詳細</p>', detail)
        self.assertEqual(1, script.count("element('h1', 'news-detail__title'"))

    def test_generated_project_images_are_used_and_labeled(self):
        placements = {
            "assets/participate-bamboo-work.png": ROOT / "participate.html",
            "assets/participate-modern-use.png": ROOT / "participate.html",
            "assets/pillars-science.png": ROOT / "index.html",
        }
        for asset, page_path in placements.items():
            with self.subTest(asset=asset):
                self.assertTrue((ROOT / asset).is_file())
                page = page_path.read_text(encoding="utf-8")
                self.assertIn(asset, page)
                self.assertIn("生成イメージ", page)


if __name__ == "__main__":
    unittest.main()
