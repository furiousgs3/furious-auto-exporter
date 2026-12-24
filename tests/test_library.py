import json, os, tempfile, unittest
from pathlib import Path


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["APPDATA"] = self.tmp

    def test_pick_data_prefers_newer_download(self):
        from fae import updater
        bundled = Path(self.tmp) / "bundled.json"
        bundled.write_text(json.dumps({"schema": 1, "updated": "2026-01-01", "weapons": {}}))
        self.assertEqual(updater.pick_data(bundled), bundled)
        user = updater.user_data_path()
        user.parent.mkdir(parents=True)
        user.write_text(json.dumps({"schema": 1, "updated": "2026-02-01", "weapons": {}}))
        self.assertEqual(updater.pick_data(bundled), user)
        user.write_text(json.dumps({"schema": 2, "updated": "2027-01-01", "weapons": {}}))
        self.assertEqual(updater.pick_data(bundled), bundled)       # a newer format this launcher can't read

    def test_versions(self):
        from fae.updater import vtuple
        self.assertGreater(vtuple("v0.10.0"), vtuple("0.9.3"))

    def test_history_dedupes_and_removes(self):
        from fae import history
        a = history.add("weapon", "M4A1", ["/x/M4A1_merged.cast"], "ar_mike4")
        history.add("weapon", "M4A1", ["/x/M4A1_merged.cast"], "ar_mike4", camo="rex_camo_base_a_01")
        items = history.load()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["camo"], "rex_camo_base_a_01")
        history.remove(items[0]["id"])
        self.assertEqual(history.load(), [])

    def test_favorites(self):
        from fae import favorites
        favorites._favs = None
        self.assertTrue(favorites.toggle("weapon:ar_mike4"))
        self.assertTrue(favorites.is_favorite("weapon:ar_mike4"))
        self.assertFalse(favorites.toggle("weapon:ar_mike4"))
        favorites.touch("camo:a"); favorites.touch("camo:b"); favorites.touch("camo:a")
        self.assertEqual(favorites.recents(), ["camo:a", "camo:b"])


if __name__ == "__main__":
    unittest.main()
