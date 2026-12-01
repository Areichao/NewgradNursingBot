import json
import tempfile
import unittest
from pathlib import Path

from newgrad_nursing_bot.storage import load_seen_keys, save_seen_keys


class StorageTests(unittest.TestCase):
    def test_round_trips_seen_keys(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            state_path = Path(temporary_directory) / "nested" / "seen.json"

            save_seen_keys(state_path, {"source:job-1", "source:job-2"})

            self.assertEqual(
                load_seen_keys(state_path),
                {"source:job-1", "source:job-2"},
            )

    def test_rejects_malformed_state_shape(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            state_path = Path(temporary_directory) / "seen.json"
            state_path.write_text(json.dumps({"job": "id"}), encoding="utf-8")

            with self.assertRaises(ValueError):
                load_seen_keys(state_path)


if __name__ == "__main__":
    unittest.main()
