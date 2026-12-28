import tempfile, unittest, zipfile, hashlib, io, json
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from fae import maps


def cfg(root, **kw):
    return SimpleNamespace(game_dir=str(root / "hq"), saluki_exe=str(root / "Saluki.exe"), blender_exe="blender",
                           saluki_export_dir=root / "exported_files" / "mw7", **kw)


class MapsTest(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.root = Path(self._t.name)
        self.addCleanup(self._t.cleanup)
        z = self.root / "hq" / "cod26"
        z.mkdir(parents=True)
        for n in ("mp_rex_rm_shipment", "mp_rex_rm_shipment_entities", "mp_rex_x_subset_ai", "mp_frontend_rex_01",
                  "mp_rex_tumen", "mp_codcaster", "mp_rex_hallway_stairs"):
            (z / (n + ".ff")).write_bytes(b"x")
        for i in range(60):
            (z / f"mp_rex_tumen_{i}_tr.ff").write_bytes(b"x")

    def test_list_maps(self):
        got = maps.list_maps(self.root / "hq")
        self.assertEqual([(m.code, m.name, m.big) for m in got],
                         [("mp_rex_rm_shipment", "Shipment", False), ("mp_rex_tumen", "Tumen", True)])
        self.assertEqual(maps.list_maps(self.root / "none"), [])

    def test_pick_blender(self):
        c = cfg(self.root)
        with mock.patch.object(maps.blender, "version_of", return_value=(4, 4, 0)), \
             mock.patch.object(maps.blender, "find_blenders", return_value=[("new", (5, 3, 1)), ("old", (4, 4, 0))]):
            self.assertEqual(maps.pick_blender(c), "new")
        with mock.patch.object(maps.blender, "version_of", return_value=(5, 3, 1)):
            self.assertEqual(maps.pick_blender(c), "blender")

    def test_find_graywolf(self):
        c = cfg(self.root)
        p = mock.patch.object(maps, "default_graywolf_dir", return_value=self.root / "none")
        p.start()
        self.addCleanup(p.stop)
        self.assertIsNone(maps.find_graywolf(c))
        exe = self.root / "GrayWolf" / "GrayWolf.exe"
        exe.parent.mkdir()
        exe.write_bytes(b"x")
        self.assertEqual(maps.find_graywolf(c), exe)

    def test_export_command(self):
        cmd = maps.export_command("gw.exe", "D:/hq", "mp_rex_rm_shipment", "out")
        self.assertNotIn("--cdn-images", cmd)
        self.assertEqual(cmd[cmd.index("--map-textures") + 1], "1k")
        with self.assertRaises(ValueError):
            maps.export_command("gw.exe", "D:/hq", "m", "out", "9k")

    def _install(self, digest=None):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("GrayWolf.exe", "x")
        data = buf.getvalue()
        rel = {"tag_name": "v1", "assets": [{"name": "GrayWolf-1.0.0-x64.zip", "browser_download_url": "https://x/y",
               "digest": "sha256:" + (digest or hashlib.sha256(data).hexdigest())}]}
        with mock.patch("urllib.request.urlopen", side_effect=[io.BytesIO(json.dumps(rel).encode()), io.BytesIO(data)]):
            return maps.install_graywolf(self.root / "gw", lambda s: None)

    def test_install_checks_digest(self):
        self.assertTrue(self._install().is_file())
        with self.assertRaises(maps.MapError):
            self._install("0" * 64)

    def test_scene_script_compiles(self):
        compile(maps.SCENE_SCRIPT, "scene", "exec")


if __name__ == "__main__":
    unittest.main()
