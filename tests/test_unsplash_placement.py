import html
import json
import unittest
from pathlib import Path


PROJECT_DIR = Path(__file__).parents[1]


class UnsplashPlacementTests(unittest.TestCase):
    def test_selected_images_have_compliant_site_placements(self):
        manifest = json.loads(
            (PROJECT_DIR / "data" / "unsplash-images.json").read_text(encoding="utf-8")
        )
        placements = {
            "5oguG6eOYrk": PROJECT_DIR / "index.html",
            "Q4ZIK52weRg": PROJECT_DIR / "certification.html",
            "09kQUTP-o0c": PROJECT_DIR / "activity.html",
        }
        self.assertEqual(set(placements), {item["id"] for item in manifest["images"]})

        for image in manifest["images"]:
            page = html.unescape(placements[image["id"]].read_text(encoding="utf-8"))
            with self.subTest(photo_id=image["id"]):
                self.assertIn(image["imageUrl"], page)
                self.assertIn(image["photoUrl"], page)
                self.assertIn(image["photographer"]["profileUrl"], page)
                self.assertIn(image["photographer"]["name"], page)
                self.assertIn("Unsplash", page)
                self.assertIn("（イメージ写真）", page)
                self.assertNotIn("UNSPLASH_ACCESS_KEY", page)


if __name__ == "__main__":
    unittest.main()
