import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from bs4 import BeautifulSoup

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "scraper")
)

from weekly_series_scraper import detect_status, parse_date, scrape


class WeeklySeriesScraperTests(unittest.TestCase):
    def test_detects_belirsiz_status(self):
        self.assertEqual(detect_status("BELİRSİZ"), "Belirsiz")

    def test_parses_years_across_new_year(self):
        self.assertEqual(
            parse_date("1 Ocak Cuma", date(2026, 12, 28))["date"],
            "2027-01-01",
        )
        self.assertEqual(
            parse_date("31 Aralık Perşembe", date(2027, 1, 1))["date"],
            "2026-12-31",
        )

    def test_keeps_channels_after_unclosed_source_cell(self):
        html = """
        <table>
          <tr>
            <!--GÜN--><td><strong>31 Aralık Perşembe</strong></td>
            <!--atv Perşembe--><td><a href="/atv">Dizi ATV</a></td>
            <!--NOW Perşembe--><td></td>
            <!--KANAL D Perşembe--><td><a href="/kanal-d">Dizi Kanal D</a></td>
            <!--SHOW TV Perşembe--><td></td>
            <!--STAR TV Perşembe--><td><td></td>
            <!--TRT 1 Perşembe--><td><a href="/trt-1">Dizi TRT</a></td>
            <!--TV8 Perşembe--><td></td></td>
          </tr>
        </table>
        """

        with patch(
            "weekly_series_scraper.fetch_page",
            return_value=BeautifulSoup(html, "html.parser"),
        ):
            result = scrape()

        self.assertEqual(
            [
                (item["name"], item["channel"])
                for item in result["series"]
            ],
            [
                ("Dizi ATV", "atv"),
                ("Dizi Kanal D", "Kanal D"),
                ("Dizi TRT", "TRT 1"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
