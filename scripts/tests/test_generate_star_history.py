import importlib.util
import pathlib
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "generate-star-history.py"
SPEC = importlib.util.spec_from_file_location("generate_star_history", SCRIPT)
star_history = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(star_history)

REPO = "example/project"
REPO_URL = f"{star_history.GITHUB_API}/repos/{REPO}"
STARGAZERS_URL = f"{REPO_URL}/stargazers?per_page=100&page=1"


class GenerateStarHistoryTests(unittest.TestCase):
    def generate_chart(self, output):
        argv = [str(SCRIPT), "--repo", REPO, "--output", str(output), "--token", "test"]
        with patch.object(sys, "argv", argv), patch.object(star_history, "local_gh_token"):
            self.assertEqual(star_history.main(), 0)
        return ET.parse(output).getroot()

    def test_zero_stars_writes_svg_without_fetching_stargazers(self):
        def github_json(url, token, retries):
            self.assertEqual(url, REPO_URL)
            return {"stargazers_count": 0}

        with tempfile.TemporaryDirectory() as tmp, patch.object(
            star_history, "github_json", side_effect=github_json
        ) as fetch:
            svg = self.generate_chart(pathlib.Path(tmp) / "star-history.svg")

        fetch.assert_called_once()
        self.assertIsNotNone(svg.find(".//{*}g[@aria-label='Current star count: 0']"))
        self.assertIn("No stars yet", svg.find("{*}desc").text)

    def test_one_star_writes_svg_with_history(self):
        responses = {
            REPO_URL: {"stargazers_count": 1},
            STARGAZERS_URL: [{"starred_at": "2026-11-29T00:00:00Z"}],
        }
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            star_history, "github_json", side_effect=lambda url, *_: responses[url]
        ):
            svg = self.generate_chart(pathlib.Path(tmp) / "star-history.svg")

        self.assertIsNotNone(svg.find(".//{*}g[@aria-label='Current star count: 1']"))
        self.assertIsNotNone(svg.find(".//{*}polyline"))

    def test_positive_count_with_no_timestamps_fails_without_writing_svg(self):
        responses = {REPO_URL: {"stargazers_count": 1}, STARGAZERS_URL: []}
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            star_history, "github_json", side_effect=lambda url, *_: responses[url]
        ):
            output = pathlib.Path(tmp) / "star-history.svg"
            with self.assertRaisesRegex(RuntimeError, "did not return starred_at timestamps"):
                self.generate_chart(output)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
