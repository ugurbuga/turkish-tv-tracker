import sys
import unittest
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "scraper")
)

from update_tv_series import merge_available_metadata


class UpdateTVSeriesTests(unittest.TestCase):
    def test_missing_scraped_metadata_preserves_existing_values(self):
        metadata = {
            "synopsis": "Existing summary",
            "writers": ["Existing writer"],
            "genre": "Dram",
        }

        merge_available_metadata(
            metadata,
            {
                "synopsis": None,
                "writers": [],
                "genre": "Romantik",
            },
        )

        self.assertEqual(metadata["synopsis"], "Existing summary")
        self.assertEqual(metadata["writers"], ["Existing writer"])
        self.assertEqual(metadata["genre"], "Romantik")


if __name__ == "__main__":
    unittest.main()
