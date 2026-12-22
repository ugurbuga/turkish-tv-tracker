import unittest
from datetime import date

from scripts.send_push_notifications import (
    daily_series_notification,
    notifications_for_commits,
)


class PushNotificationTests(unittest.TestCase):
    def test_notifies_once_for_each_new_rating_category(self):
        commits = [
            {
                "added": [
                    "data/ratings/2026-12-17.json",
                    "data/rating_weekly/2026-12-13.json",
                    "data/news/2026-12-17.json",
                ]
            }
        ]

        self.assertEqual(
            notifications_for_commits(commits),
            [
                {
                    "title": "Yeni günlük reytingler",
                    "body": "Yeni günlük reyting verileri yayınlandı.",
                    "data": {"daily_rating": "true"},
                },
                {
                    "title": "Yeni haftalık reytingler",
                    "body": "Yeni haftalık reyting verileri yayınlandı.",
                    "data": {"weekly_rating": "true"},
                },
            ],
        )

    def test_rating_modifications_and_other_files_do_not_notify(self):
        commits = [
            {"added": [], "modified": ["data/ratings/2026-12-17.json"]},
            {"added": ["data/news/2026-12-17.json"]},
        ]

        self.assertEqual(
            notifications_for_commits(commits),
            [],
        )

    def test_daily_notification_lists_only_todays_series_with_routing_data(self):
        notification = daily_series_notification(
            {
                "series": [
                    {
                        "date": "2026-12-22",
                        "time": "20:00",
                        "name": "Dizi A",
                        "channel": "Kanal A",
                        "status": "Yeni Bölüm",
                    },
                    {
                        "date": "2026-12-23",
                        "time": "20:00",
                        "name": "Dizi B",
                        "channel": "Kanal B",
                        "status": "Final",
                    },
                    {
                        "date": "2026-12-22",
                        "time": "20:00",
                        "name": "Dizi C",
                        "channel": "Kanal C",
                        "status": None,
                    },
                    {
                        "date": "2026-12-22",
                        "time": "17:30",
                        "name": "Dizi D",
                        "channel": "Kanal D",
                        "status": "Yeni Bölüm",
                    },
                ]
            },
            date(2026, 12, 22),
        )

        self.assertEqual(
            notification,
            {
                "title": "Bugünün Dizi Takvimi",
                "body": (
                    "Dizi A | Kanal A | Yeni Bölüm\n"
                    "Dizi C | Kanal C | Durum belirtilmedi"
                ),
                "data": {
                    "daily_series": "true",
                    "weekly_calendar": "true",
                    "date": "2026-12-22",
                },
            },
        )

    def test_daily_notification_is_omitted_when_calendar_has_no_shows_today(self):
        self.assertIsNone(
            daily_series_notification(
                {"series": []},
                date(2026, 12, 22),
            )
        )

    def test_daily_notification_is_omitted_when_today_has_no_shows_at_2000(self):
        self.assertIsNone(
            daily_series_notification(
                {
                    "series": [
                        {
                            "date": "2026-12-22",
                            "time": "17:30",
                            "name": "Dizi",
                            "channel": "Kanal",
                            "status": "Yeni Bölüm",
                        }
                    ]
                },
                date(2026, 12, 22),
            )
        )


if __name__ == "__main__":
    unittest.main()
