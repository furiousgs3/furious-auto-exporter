import tempfile, unittest, zipfile
from pathlib import Path
from fae import blender


class AddonZipTest(unittest.TestCase):
    def test_zip_has_manifest_and_code(self):
        with tempfile.TemporaryDirectory() as d:
            z = blender.build_zip(Path(d))
            self.assertIn(blender.addon_version(), z.name)
            names = zipfile.ZipFile(z).namelist()
            for f in ("blender_manifest.toml", "__init__.py", "importer.py", "castfile.py"):
                self.assertIn("furious_auto_exporter/" + f, names)
            self.assertFalse(any("__pycache__" in n for n in names))

    def test_addon_castfile_matches_launcher(self):
        root = Path(blender.__file__).resolve().parents[1]
        self.assertEqual((root / "fae/castfile.py").read_bytes(),
                         (root / "blender/furious_auto_exporter/castfile.py").read_bytes())


if __name__ == "__main__":
    unittest.main()
