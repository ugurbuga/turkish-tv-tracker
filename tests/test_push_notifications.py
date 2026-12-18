import unittest

from scripts.send_push_notifications import notifications_for_commits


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
            notifications_for_commits(commits, "ratings"),
            [
                (
                    "Yeni günlük reytingler",
                    "Yeni günlük reyting verileri yayınlandı.",
                ),
                (
                    "Yeni haftalık reytingler",
                    "Yeni haftalık reyting verileri yayınlandı.",
                ),
            ],
        )

    def test_commit_notifications_are_separate_and_rating_modifications_are_ignored(self):
        commits = [
            {"added": [], "modified": ["data/ratings/2026-12-17.json"]},
            {"added": ["data/news/2026-12-17.json"]},
        ]

        self.assertEqual(
            notifications_for_commits(commits, "ratings"),
            [],
        )
        self.assertEqual(
            notifications_for_commits(commits, "every-commit"),
            [
                (
                    "Turkish TV Tracker güncellendi",
                    "Uygulama verilerinde yeni bir güncelleme var.",
                ),
                (
                    "Turkish TV Tracker güncellendi",
                    "Uygulama verilerinde yeni bir güncelleme var.",
                ),
            ],
        )


if __name__ == "__main__":
    unittest.main()
