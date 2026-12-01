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
        ET.fromstring(portfolio.constellation_svg([{"name": "Sample Mission", "category": "Space Science"}]))
        for svg in portfolio.make_backgrounds().values():
            ET.fromstring(svg)
        for path in (Path(__file__).resolve().parents[1] / "assets" / "logos").glob("*.svg"):
            ET.parse(path)

    def test_constellation_and_mission_log_include_linked_repository_metadata(self):
        repos = [
            {"name": "Astra", "category": "Space Science", "html_url": "https://github.com/demo/astra", "created_at": "2026-01-02T00:00:00Z", "description": "Orbital analysis", "owner": {"login": "demo"}},
            {"name": "Weather Lab", "category": "Weather", "html_url": "https://github.com/demo/weather", "created_at": "2026-02-02T00:00:00Z", "description": "Forecast tool", "owner": {"login": "demo"}},
        ]
        constellation = portfolio.render_constellation_links(repos, 30)
        self.assertIn("[Astra](https://github.com/demo/astra)", constellation)
        self.assertIn("[Weather Lab](https://github.com/demo/weather)", constellation)
        timeline = portfolio.render_mission_log(repos, {"mission_log_limit": 2, "status_overrides": {"Astra": "Active"}})
        self.assertLess(timeline.index("Weather Lab"), timeline.index("Astra"))
        self.assertIn("Active", timeline)

    def test_readiness_audit_checks_local_links_without_probing_external_urls(self):
        repo = {
            "name": "weather-lab", "owner": {"login": "demo"}, "full_name": "demo/weather-lab",
            "html_url": "https://github.com/demo/weather-lab", "category": "Weather", "description": "A forecast tool",
            "topics": ["weather"], "homepage": "https://demo.example", "size": 10,
            "_audit_tree_paths": ["README.md", ".gitignore", "images/preview.png", "docs/guide.md"],
            "_audit_readme_text": "![Preview](images/preview.png) [guide](docs/guide.md) [broken](missing.md) [external](https://outside.example/page)",
        }
        config = {"status_overrides": {"weather-lab": "Active"}}
        audit = portfolio.audit_repository(repo, config, None, "https://api.github.com", "assets/previews/weather-lab.png", allow_network=False)
        self.assertEqual(audit["broken_links"], ["missing.md"])
        self.assertIn("1 broken local README link(s)", audit["missing"])
        self.assertEqual(audit["status"], "Active")
        self.assertTrue(any("external README link" in suggestion for suggestion in audit["suggestions"]))
        self.assertNotIn("README missing", audit["missing"])

    def test_empty_repositories_remain_visible_to_readiness_audit(self):
        repos = [{"name": "empty", "size": 0}, {"name": "ready", "size": 10}]
        config = {"excluded_repositories": [], "exclude_forks": True, "exclude_archived": True}
        self.assertEqual([r["name"] for r in portfolio.normalized_repositories(repos, config)], ["ready"])
        self.assertEqual([r["name"] for r in portfolio.normalized_repositories(repos, config, include_empty=True)], ["empty", "ready"])

    def test_dna_card_uses_repository_metadata_and_missing_readme_is_reported(self):
        repo = {
            "name": "Astra Lab", "category": "Space Science", "description": "Orbital analysis",
            "language": "Python", "topics": ["orbital", "analysis"], "created_at": "2025-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z", "stargazers_count": 3, "forks_count": 1,
            "_audit_readme_exists": False, "_audit_readme_text": "", "_audit_tree_paths": [".gitignore"],
            "size": 10, "html_url": "https://github.com/demo/astra-lab", "owner": {"login": "demo"},
        }
        card = portfolio.dna_card_svg(repo, {"status_overrides": {"Astra Lab": "Research"}})
        ET.fromstring(card)
        for value in ("Python", "orbital", "2025-01-01", "2026-01-01", "STARS / 3", "Research"):
            self.assertIn(value, card)
        audit = portfolio.audit_repository(repo, {}, None, "https://api.github.com", allow_network=False)
        self.assertIn("README missing", audit["missing"])

    def test_logo_png_export_is_a_real_avatar_and_transparent_primary(self):
        import subprocess
        import sys

        root = Path(__file__).resolve().parents[1]
        subprocess.run([sys.executable, str(root / "scripts" / "export_logo_png.py")], check=True)
        avatar = (root / "assets" / "logos" / "avatar-ready.png").read_bytes()
        primary = (root / "assets" / "logos" / "primary.png").read_bytes()
        self.assertTrue(avatar.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertTrue(primary.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(avatar[24:26], bytes([8, 2]))
        self.assertEqual(primary[24:26], bytes([8, 6]))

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
        sections = ("AUTO-FEATURED", "AUTO-RECENT", "AUTO-CONSTELLATION", "AUTO-QUALITY", "AUTO-MISSION-LOG", "AUTO-RESEARCH")
        original = "Intro stays.\n\n" + "\n\n".join(f"<!-- {name}-START -->\n<!-- {name}-END -->" for name in sections) + "\n\nKeep this note.\n"
        repos = [
            {"name": "featured", "description": "Orbital mission planner", "html_url": "https://github.com/demo/featured", "size": 20, "language": "Python", "topics": ["orbital"], "created_at": "2024-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z", "stargazers_count": 2, "forks_count": 1},
            {"name": "new-project", "description": "Weather dashboard", "html_url": "https://github.com/demo/new-project", "size": 5, "language": "TypeScript", "topics": ["weather"], "created_at": "2026-02-01T00:00:00Z", "updated_at": "2026-02-02T00:00:00Z", "stargazers_count": 1, "forks_count": 0},
        ]
        config = {"username": "demo", "featured_repositories": ["featured"], "recent_limit": 3, "mission_log_limit": 3, "constellation_limit": 30, "quality_report_limit": 30, "exclude_forks": True, "exclude_archived": True, "display": {"show_language": True, "show_topics": True, "show_stars": True}, "featured_details": {}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(original, encoding="utf-8")
            portfolio.update(root, config, repos, None, "https://api.github.com")
            first = (root / "README.md").read_text(encoding="utf-8")
            self.assertIn("Intro stays.", first)
            self.assertIn("Keep this note.", first)
            self.assertIn("featured", first)
            self.assertIn("new-project", first)
            recent_section = first.split("<!-- AUTO-RECENT-START -->", 1)[1].split("<!-- AUTO-RECENT-END -->", 1)[0]
            self.assertIn("**new-project**", recent_section)
            self.assertIn("**featured**", recent_section)
            self.assertLess(recent_section.index("**new-project**"), recent_section.index("**featured**"))
            self.assertTrue((root / "assets" / "cards" / "dna-featured.svg").exists())
            self.assertTrue((root / "assets" / "cards" / "dna-new-project.svg").exists())
            self.assertIn("AUTO-CONSTELLATION", first)
            self.assertIn("new-project", (root / "reports" / "portfolio-quality.md").read_text(encoding="utf-8"))
            generated = sorted((root / "assets").rglob("*.svg"))
            self.assertGreaterEqual(len(generated), 18)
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
