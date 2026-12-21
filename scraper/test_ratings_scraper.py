import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import ratings_scraper


class RatingsScraperTests(unittest.TestCase):
    def test_saved_report_includes_date_on_each_program(self):
        report_date = datetime(2026, 11, 3)
        audiences = {
            "TOTAL": [{
                "rank": 1,
                "name": "Show",
                "channel": "Channel",
                "rating": 5,
                "share": 20,
            }],
            "AB": [],
        }

        with tempfile.TemporaryDirectory() as directory:
            module_path = Path(directory) / "scraper" / "ratings_scraper.py"
            module_path.parent.mkdir()
            with patch.object(ratings_scraper, "__file__", str(module_path)):
                output_file = ratings_scraper.save_ratings_report(
                    report_date, audiences
                )

            report = json.loads(output_file.read_text(encoding="utf-8"))

        self.assertEqual(report["date"], "2026-11-03")
        self.assertEqual(
            report["audiences"]["TOTAL"][0]["date"], "2026-11-03"
        )
        self.assertEqual(report["audiences"]["AB"], [])
        self.assertNotIn("date", audiences["TOTAL"][0])


if __name__ == "__main__":
    unittest.main()
