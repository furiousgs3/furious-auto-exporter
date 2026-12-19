import sys, unittest
from pathlib import Path
from fae.cordycep import CordycepSession

FAKE = Path(__file__).with_name("fake_cordycep.py")

class FakeSession(CordycepSession):
    def _spawn(self, args, timeout):
        return super()._spawn([sys.executable, "-I", str(FAKE), *args[1:]], timeout)

class CordycepTest(unittest.TestCase):
    def test_start_send_close(self):
        out = []
        s = FakeSession(FAKE.parent, on_output=out.append, exe_name=FAKE.name)
        text = s.start("mw7", "X:\\Games\\Call of Duty HQ\\")
        self.assertIn("sethandler mw7 init X:\\Games\\Call of Duty HQ setlocaleprefix eng_ loadcommonfiles", text)
        self.assertIn("code_pre_gfx", text)
        self.assertIn("Command entered: listloaded", s.list_loaded())
        self.assertIn("No files found", s.load_wildcard("*camo*"))
        s.close()
        self.assertFalse(s.running)

class NamesTest(unittest.TestCase):
    def test_search(self):
        from fae.names import NameDB
        db = NameDB()
        self.assertEqual(db.get("nightshade")["codename"], "sm_spier9")
        self.assertEqual(db.get("sm_spier9")["name"], "ISO Nightshade")

if __name__ == "__main__":
    unittest.main()
