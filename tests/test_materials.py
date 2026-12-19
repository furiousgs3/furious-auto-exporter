import importlib.util, sys, tempfile, unittest
from pathlib import Path
from fae import castfile as cf

ADDON = Path(__file__).resolve().parents[1] / "blender" / "furious_auto_exporter"
spec = importlib.util.spec_from_file_location("fae_materials", ADDON / "materials.py")
materials = importlib.util.module_from_spec(spec); spec.loader.exec_module(materials)


def make_cast(path, slots, name="m\\wpn_test_v0"):
    """slots: list of (property, image name) in material order."""
    root = cf.Node(cf.Id.ROOT, 1)
    model = cf.Node(cf.Id.MODEL, 2); root.children.append(model)
    mat = cf.Node(cf.Id.MATERIAL, 3); mat.set_str("n", name); model.children.append(mat)
    for i, (prop, img) in enumerate(slots):
        f = cf.Node(cf.Id.FILE, 100 + i); f.set_str("p", "part/_images/m/wpn_test_v0/%s.png" % img)
        mat.children.append(f); mat.set_int(prop, b"l\x00", 100 + i)
    cf.save(path, [root])


class TextureSetTest(unittest.TestCase):
    def test_mat_info(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            make_cast(d / "w.cast", [("extra0", "$black"), ("albedo", "image_a"), ("extra1", "image_n"),
                                      ("extra2", "wpn_test_v0_lbm1")])
            (d / "part/_mat_info").mkdir(parents=True)
            (d / "part/_mat_info/wpn_test_v0.txt").write_text(
                "semantic,image_name\nunk_semantic_47,image_a\nunk_semantic_48,image_n\n"
                "unk_semantic_61,wpn_test_v0_lbm1\nunk_semantic_49,$black\n")
            sets = materials.texture_sets(str(d / "w.cast"), cf)
            tex = sets["m\\wpn_test_v0"]
            self.assertEqual(Path(tex["nog"]).name, "image_n.png")
            self.assertEqual(Path(tex["lbm1"]).name, "wpn_test_v0_lbm1.png")

    def test_positional_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            slots = [("albedo", "image_a"), ("extra9", "image_n")]
            make_cast(d / "w.cast", slots)
            tex = materials.texture_sets(str(d / "w.cast"), cf)["m\\wpn_test_v0"]
            self.assertEqual(Path(tex["nog"]).name, "image_n.png")


if __name__ == "__main__":
    unittest.main()
