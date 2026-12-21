import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import rating_changes


def make_program(name="Show", channel="Channel", rating=5):
    return {
        "name": name,
        "channel": channel,
        "rating": rating,
    }


class RatingChangesTests(unittest.TestCase):
    def test_daily_comparison_uses_latest_match_within_30_days_per_audience(self):
        today = date(2026, 12, 20)
        yesterday = today - timedelta(days=1)
        old_date = today - timedelta(days=31)
        reports = {
            old_date: {"audiences": {
                audience: [make_program(rating=2)]
                for audience in rating_changes.AUDIENCES
            }},
            yesterday: {"audiences": {
                "TOTAL": [make_program(rating=4)],
                "AB": [make_program(rating=3)],
                "ABC1": [make_program(rating=2)],
            }},
            today: {"audiences": {
                "TOTAL": [make_program(rating=5)],
                "AB": [make_program(rating=3)],
                "ABC1": [make_program(name="Other", rating=4)],
            }},
        }

        rating_changes.annotate_daily_reports(reports)

        total = reports[today]["audiences"]["TOTAL"][0]
        self.assertEqual(total["previous_date"], yesterday.isoformat())
        self.assertEqual(total["previous_rating"], 4)
        self.assertEqual(total["rating_change"], 1)
        self.assertEqual(reports[today]["audiences"]["AB"][0]["rating_change"], 0)
        for field in rating_changes.CHANGE_FIELDS:
            self.assertIsNone(reports[today]["audiences"]["ABC1"][0][field])

    def test_daily_comparison_includes_exactly_365_days_prior(self):
        today = date(2026, 12, 20)
        previous_day = today - timedelta(days=365)
        reports = {
            previous_day: {"audiences": {
                audience: [make_program(rating=2)]
                for audience in rating_changes.AUDIENCES
            }},
            today: {"audiences": {
                audience: [make_program(rating=3)]
                for audience in rating_changes.AUDIENCES
            }},
        }

        rating_changes.annotate_daily_reports(reports)

        self.assertEqual(
            reports[today]["audiences"]["TOTAL"][0]["previous_date"],
            previous_day.isoformat(),
        )

    def test_weekly_comparison_uses_last_matching_entry_in_four_weeks(self):
        current_week = date(2026, 12, 20)
        previous_week = current_week - timedelta(days=14)
        too_old_week = current_week - timedelta(days=35)
        reports = {
            too_old_week: {"audiences": {
                audience: [{
                    **make_program(rating=2),
                    "date": too_old_week.isoformat(),
                }]
                for audience in rating_changes.AUDIENCES
            }},
            previous_week: {"audiences": {
                audience: [{
                    **make_program(rating=4),
                    "date": (previous_week - timedelta(days=1)).isoformat(),
                }]
                for audience in rating_changes.AUDIENCES
            }},
            current_week: {"audiences": {
                audience: [{
                    **make_program(rating=3),
                    "date": current_week.isoformat(),
                }]
                for audience in rating_changes.AUDIENCES
            }},
        }

        rating_changes.annotate_weekly_reports(reports)

        total = reports[current_week]["audiences"]["TOTAL"][0]
        self.assertEqual(
            total["previous_date"],
            (previous_week - timedelta(days=1)).isoformat(),
        )
        self.assertEqual(total["previous_rating"], 4)
        self.assertEqual(total["rating_change"], -1)

    def test_weekly_comparison_leaves_missing_previous_values_null(self):
        week_end = date(2026, 12, 20)
        reports = {week_end: {"audiences": {
            audience: [{
                **make_program(),
                "date": week_end.isoformat(),
            }]
            for audience in rating_changes.AUDIENCES
        }}}

        rating_changes.annotate_weekly_reports(reports)

        for field in rating_changes.CHANGE_FIELDS:
            self.assertIsNone(
                reports[week_end]["audiences"]["TOTAL"][0][field]
            )

    def test_main_enriches_and_saves_daily_and_weekly_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            daily_dir = root / "ratings"
            weekly_dir = root / "rating_weekly"
            daily_dir.mkdir()
            weekly_dir.mkdir()
            previous_day = date(2026, 12, 19)
            current_day = date(2026, 12, 20)
            previous_week = date(2026, 12, 6)
            current_week = date(2026, 12, 13)

            for report_date, rating in (
                (previous_day, 4),
                (current_day, 5),
            ):
                report = {
                    "date": report_date.isoformat(),
                    "audiences": {
                        audience: [make_program(rating=rating)]
                        for audience in rating_changes.AUDIENCES
                    },
                }
                (daily_dir / f"{report_date}.json").write_text(
                    json.dumps(report), encoding="utf-8"
                )

            for week_end, rating in (
                (previous_week, 4),
                (current_week, 5),
            ):
                report = {
                    "weekEnd": week_end.isoformat(),
                    "audiences": {
                        audience: [{
                            **make_program(rating=rating),
                            "date": week_end.isoformat(),
                        }]
                        for audience in rating_changes.AUDIENCES
                    },
                }
                (weekly_dir / f"{week_end}.json").write_text(
                    json.dumps(report), encoding="utf-8"
                )

            with patch("rating_changes.RATINGS_DIR", daily_dir), patch(
                "rating_changes.WEEKLY_DIR", weekly_dir
            ):
                rating_changes.main()

            daily_saved = json.loads(
                (daily_dir / f"{current_day}.json").read_text(encoding="utf-8")
            )
            weekly_saved = json.loads(
                (weekly_dir / f"{current_week}.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                daily_saved["audiences"]["TOTAL"][0]["rating_change"], 1
            )
            self.assertEqual(
                weekly_saved["audiences"]["ABC1"][0]["rating_change"], 1
            )


if __name__ == "__main__":
    unittest.main()
