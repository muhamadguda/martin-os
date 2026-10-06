import json
from pathlib import Path
import tempfile
import unittest

from martin.realm import palette


class RealmPaletteTest(unittest.TestCase):
    def test_seven_generated_realms(self):
        root = Path(__file__).resolve().parents[1]
        for realm in ("halo", "monolith", "solace", "vanguard", "atlas", "tide", "observatory"):
            path = root / "identity/themes" / realm / "shell/theme.json"
            self.assertEqual(palette(path)["accent"], json.loads(path.read_text())["c"]["accent"])

    def test_updates_and_incomplete_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "theme.json"
            self.assertEqual(palette(path), {})
            path.write_text('{"c":{"accent":"#123456","invalid":"red"}}')
            self.assertEqual(palette(path), {"accent": "#123456"})
            path.write_text('{"c":{"accent":"#abcdef"}}')
            self.assertEqual(palette(path), {"accent": "#abcdef"})
            path.write_text('{"c":')
            self.assertEqual(palette(path), {})


if __name__ == "__main__":
    unittest.main()
