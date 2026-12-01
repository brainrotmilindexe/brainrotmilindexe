import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import update_portfolio as portfolio


class PortfolioTests(unittest.TestCase):
    def test_classification_uses_general_for_ambiguous_projects(self):
        self.assertEqual(portfolio.classify({"name": "orbit-tool", "description": "", "topics": []}, {}), "General")
        self.assertEqual(portfolio.classify({"name": "storm-forecast", "description": "weather dashboard", "topics": []}, {}), "Weather")
        self.assertEqual(portfolio.classify({"name": "new-name", "description": "", "topics": []}, {"new-name": "Astronomy"}), "Astronomy")

    def test_filters_private_forks_archived_empty_and_excluded(self):
        repos = [
            {"name": "visible", "size": 10},
            {"name": "private", "size": 10, "private": True},
            {"name": "fork", "size": 10, "fork": True},
            {"name": "archived", "size": 10, "archived": True},
            {"name": "empty", "size": 0},
            {"name": "hidden", "size": 10},
        ]
        config = {"excluded_repositories": ["hidden"], "exclude_forks": True, "exclude_archived": True}
        self.assertEqual([r["name"] for r in portfolio.normalized_repositories(repos, config)], ["visible"])

    def test_generated_artwork_is_valid_xml_and_repeatable(self):
        repo = {"name": "Sample Mission", "description": "An orbital data explorer."}
        first = portfolio.card_svg(repo, "Space Science", "Python")
        second = portfolio.card_svg(repo, "Space Science", "Python")
        self.assertEqual(first, second)
        ET.fromstring(first)
        ET.fromstring(portfolio.make_hero_svg())
        for svg in portfolio.make_backgrounds().values():
            ET.fromstring(svg)

    def test_repository_preview_is_copied_locally_and_external_images_are_ignored(self):
        repo = {"name": "demo", "owner": {"login": "owner"}}
        metadata = json.dumps({"download_url": "https://raw.githubusercontent.com/owner/demo/main/README.md"}).encode()
        readme = b"![preview](images/preview.png)\n![remote](https://outside.example/photo.png)"
        headers = {"Content-Type": "image/png"}
        with mock.patch.object(portfolio, "request", side_effect=[(metadata, {}), (readme, {}), (b"png-data", headers)]):
            path, data = portfolio.repository_preview(repo, None, "https://api.github.com")
        self.assertEqual(path, "assets/previews/demo.png")
        self.assertEqual(data, b"png-data")
        with mock.patch.object(portfolio, "request", side_effect=[(metadata, {}), (b"![remote](https://outside.example/photo.png)", {})]):
            self.assertIsNone(portfolio.repository_preview(repo, None, "https://api.github.com"))

    def test_profile_embeds_only_repository_owned_images(self):
        readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
        images = re.findall(r'<img\b[^>]*\bsrc="([^"]+)"', readme)
        self.assertTrue(images)
        self.assertTrue(all(path.startswith("./assets/") for path in images))

    def test_gallery_update_preserves_manual_readme_and_is_idempotent(self):
        original = "Intro stays.\n\n<!-- AUTO-FEATURED-START -->\n<!-- AUTO-FEATURED-END -->\n\nKeep this note.\n\n<!-- AUTO-RECENT-START -->\n<!-- AUTO-RECENT-END -->\n"
        repos = [
            {"name": "featured", "description": "Orbital mission planner", "html_url": "https://github.com/demo/featured", "size": 20, "language": "Python", "topics": ["orbital"], "created_at": "2024-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z", "stargazers_count": 2, "forks_count": 1},
            {"name": "new-project", "description": "Weather dashboard", "html_url": "https://github.com/demo/new-project", "size": 5, "language": "TypeScript", "topics": ["weather"], "created_at": "2026-02-01T00:00:00Z", "updated_at": "2026-02-02T00:00:00Z", "stargazers_count": 1, "forks_count": 0},
        ]
        config = {"username": "demo", "featured_repositories": ["featured"], "recent_limit": 3, "exclude_forks": True, "exclude_archived": True, "display": {"show_language": True, "show_topics": True, "show_stars": True}, "featured_details": {}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(original, encoding="utf-8")
            portfolio.update(root, config, repos, None, "https://api.github.com")
            first = (root / "README.md").read_text(encoding="utf-8")
            self.assertIn("Intro stays.", first)
            self.assertIn("Keep this note.", first)
            self.assertIn("featured", first)
            self.assertIn("new-project", first)
            generated = sorted((root / "assets").rglob("*.svg"))
            self.assertGreaterEqual(len(generated), 12)
            for path in generated:
                ET.parse(path)
            portfolio.update(root, config, repos, None, "https://api.github.com")
            self.assertEqual(first, (root / "README.md").read_text(encoding="utf-8"))

    def test_api_failure_leaves_readme_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "config" / "projects.yml").write_text("username: demo\nfeatured_repositories: []\n", encoding="utf-8")
            readme = "manual content stays byte-for-byte\n"
            (root / "README.md").write_text(readme, encoding="utf-8")
            with mock.patch.object(sys, "argv", ["update-project-gallery.py", "--root", str(root)]), mock.patch.object(portfolio, "request", side_effect=RuntimeError("offline")):
                self.assertEqual(portfolio.main(), 1)
            self.assertEqual((root / "README.md").read_text(encoding="utf-8"), readme)
            self.assertFalse((root / "assets").exists())


if __name__ == "__main__":
    unittest.main()
