import tempfile, unittest
from pathlib import Path
from fae import castfile as cf
from fae.merge import merge_parts

def make_part(path, bones, mesh_bone=0, mat_name="mat"):
    """bones: list of (name, parent, world_pos)."""
    root = cf.Node(cf.Id.ROOT, 1)
    model = cf.Node(cf.Id.MODEL, 2); root.children.append(model)
    sk = cf.Node(cf.Id.SKELETON, 3); model.children.append(sk)
    for i, (name, parent, wp) in enumerate(bones):
        b = cf.Node(cf.Id.BONE, 10 + i)
        b.set_str("n", name); b.set_int("p", b"i\x00", parent)
        b.set_array("wp", b"3v", wp); b.set_array("wr", b"4v", (0, 0, 0, 1))
        b.set_array("lp", b"3v", wp); b.set_array("lr", b"4v", (0, 0, 0, 1))
        sk.children.append(b)
    mat = cf.Node(cf.Id.MATERIAL, 50); mat.set_str("n", mat_name)
    f = cf.Node(cf.Id.FILE, 51); f.set_str("p", "_images/a.png"); mat.children.append(f)
    mat.set_int("albedo", b"l\x00", 51); model.children.append(mat)
    mesh = cf.Node(cf.Id.MESH, 60)
    mesh.set_array("vp", b"3v", (1, 0, 0, 0, 1, 0))
    mesh.set_array("wb", b"b\x00", (mesh_bone, mesh_bone)); mesh.set_array("wv", b"f\x00", (1, 1))
    mesh.set_int("mi", b"b\x00", 1); mesh.set_int("m", b"l\x00", 50)
    model.children.append(mesh)
    path.parent.mkdir(parents=True, exist_ok=True)
    cf.save(path, [root])

class MergeTest(unittest.TestCase):
    def test_parts_land_on_tags(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            NP = 0xFFFFFFFF
            make_part(d / "rec/rec.cast", [("j_gun", NP, (0, 0, 0)), ("tag_barrel_attach", 0, (10, 0, 2))], mat_name="rec")
            make_part(d / "bar/bar.cast", [("tag_barrel_attach", NP, (0, 0, 0)), ("tag_flash", 0, (5, 0, 0))], 1, "bar")
            out = d / "merged.cast"
            rep = merge_parts([d / "bar/bar.cast", d / "rec/rec.cast"], out)
            self.assertEqual(rep["skipped"], [])
            model = cf.load(out)[0].of(cf.Id.MODEL)[0]
            bones = model.of(cf.Id.SKELETON)[0].of(cf.Id.BONE)
            names = [b.get("n") for b in bones]
            self.assertEqual(names, ["j_gun", "tag_barrel_attach", "tag_flash"])
            self.assertEqual(tuple(bones[2].get("wp")), (15, 0, 2))
            self.assertEqual(bones[2].get("p"), 1)
            meshes = model.of(cf.Id.MESH)
            self.assertEqual(list(meshes[1].props["vp"].values[:3]), [11, 0, 2])  # moved to the tag
            self.assertEqual(list(meshes[1].props["wb"].values), [2, 2])          # tag_flash in merged skeleton
            mats = {m.hash: m for m in model.of(cf.Id.MATERIAL)}
            self.assertEqual(len(mats), 2)
            self.assertIn(meshes[1].get("m"), mats)
            bar = mats[meshes[1].get("m")]
            self.assertEqual(bar.children[0].get("p"), "bar/_images/a.png")
            self.assertEqual(bar.get("albedo"), bar.children[0].hash)

    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.cast"
            make_part(p, [("j_gun", 0xFFFFFFFF, (0, 0, 0))])
            data = p.read_bytes()
            cf.save(p, cf.load(p))
            self.assertEqual(p.read_bytes(), data)

if __name__ == "__main__":
    unittest.main()
