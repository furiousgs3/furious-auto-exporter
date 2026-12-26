import tempfile, unittest
from pathlib import Path
from unittest import mock
from fae import discover
from fae.config import Config


class DiscoverTest(unittest.TestCase):
    def test_finds_saluki_and_cordycep_next_to_it(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "Tools" / "S1R"
            (root / "Cordycep-2.9.6.0").mkdir(parents=True)
            (root / "Saluki.exe").touch()
            (root / "Cordycep-2.9.6.0" / "Cordycep.CLI.exe").touch()
            with mock.patch.object(discover, "_search_roots", lambda: [Path(t)]), \
                    mock.patch.object(discover, "find_game", lambda: None):
                found = discover.find_all(Config())
            self.assertEqual(Path(found["saluki_exe"]), root / "Saluki.exe")
            self.assertEqual(Path(found["cordycep_dir"]), root / "Cordycep-2.9.6.0")

    def test_keeps_paths_that_exist(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "Saluki.exe").touch()
            (Path(t) / "cod.exe").touch()
            (Path(t) / "Cordycep.CLI.exe").touch()
            cfg = Config(game_dir=t, saluki_exe=str(Path(t) / "Saluki.exe"), cordycep_dir=t)
            self.assertEqual(discover.find_all(cfg), {})


if __name__ == "__main__":
    unittest.main()
