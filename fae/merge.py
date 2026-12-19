"""Merges exported weapon parts (.cast) into a single model.

Every part exported by Saluki is its own model whose root bone is the tag it plugs
into (e.g. the barrel's root is `tag_barrel_attach`). The receiver holds those tags,
so we place each part at the world transform of the matching tag, add its extra
bones to one shared skeleton and remap the skin weights.
"""
import os
from array import array
from pathlib import Path
from . import castfile as cf

NO_PARENT = 0xFFFFFFFF

# -- quaternion helpers (x, y, z, w) -----------------------------------------
def q_mul(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return (aw*bx + ax*bw + ay*bz - az*by,
            aw*by - ax*bz + ay*bw + az*bx,
            aw*bz + ax*by - ay*bx + az*bw,
            aw*bw - ax*bx - ay*by - az*bz)

def q_rotate(q, v):
    x, y, z, w = q
    vx, vy, vz = v
    # v' = v + 2w(q x v) + 2 q x (q x v)
    cx, cy, cz = y*vz - z*vy, z*vx - x*vz, x*vy - y*vx
    cx2, cy2, cz2 = y*cz - z*cy, z*cx - x*cz, x*cy - y*cx
    return (vx + 2*(w*cx + cx2), vy + 2*(w*cy + cy2), vz + 2*(w*cz + cz2))

IDENTITY = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0))

def _transform_vectors(arr, pos, rot, translate=True):
    if rot == (0.0, 0.0, 0.0, 1.0) and (not translate or pos == (0.0, 0.0, 0.0)):
        return arr
    out = array("f", arr)
    px, py, pz = pos if translate else (0.0, 0.0, 0.0)
    for i in range(0, len(out), 3):
        x, y, z = q_rotate(rot, (out[i], out[i+1], out[i+2]))
        out[i], out[i+1], out[i+2] = x + px, y + py, z + pz
    return out


class MergeError(RuntimeError):
    pass


class _Part:
    def __init__(self, path):
        self.path = Path(path)
        roots = cf.load(path)
        self.root = roots[0]
        models = self.root.of(cf.Id.MODEL)
        if not models:
            raise MergeError(f"{self.path.name} has no model")
        self.model = models[0]
        sk = self.model.of(cf.Id.SKELETON)
        self.bones = sk[0].of(cf.Id.BONE) if sk else []
        self.attach = self.bones[0].get("n") if self.bones else None


def merge_parts(paths, out_path, base=None):
    """Merges the given .cast files into `out_path` and returns a short report.

    `base` is the part every other part attaches to (default: the one whose root bone
    is j_gun, i.e. the receiver).
    """
    parts = [_Part(p) for p in paths]
    if base is None:
        base = next((p for p in parts if p.attach == "j_gun"), parts[0])
    else:
        base = next(p for p in parts if Path(p.path) == Path(base))
    out_dir = Path(out_path).resolve().parent

    next_hash = [0x46414500_00000001]  # "FAE" prefix, avoids clashes with source hashes
    def new_hash():
        next_hash[0] += 1
        return next_hash[0]

    model = cf.Node(cf.Id.MODEL, new_hash())
    model.set_str("n", Path(out_path).stem)
    skeleton = cf.Node(cf.Id.SKELETON, new_hash())
    model.children.append(skeleton)
    bone_index = {}        # name -> index in merged skeleton
    bone_world = []        # (pos, rot) per merged bone
    materials = {}         # material name -> new hash
    report = {"attached": [], "skipped": []}

    def add_part(part, att_pos, att_rot):
        # 1. bones
        remap = []
        for i, b in enumerate(part.bones):
            name = b.get("n")
            if name in bone_index:
                remap.append(bone_index[name])
                continue
            nb = cf.Node(cf.Id.BONE, new_hash(), dict(b.props))
            parent = b.get("p")
            nb.set_int("p", b"i\x00", NO_PARENT if parent in (None, NO_PARENT, -1) else remap[parent])
            wp = b.get("wp") or (0.0, 0.0, 0.0)
            wr = b.get("wr") or (0.0, 0.0, 0.0, 1.0)
            new_wp = tuple(a + c for a, c in zip(q_rotate(att_rot, wp), att_pos))
            new_wr = q_mul(att_rot, wr)
            nb.set_array("wp", b"3v", new_wp)
            nb.set_array("wr", b"4v", new_wr)
            if i == 0 and parent in (None, NO_PARENT, -1) and part is not base:
                # orphan root (no matching tag): keep it at the origin of the gun
                pass
            bone_index[name] = len(bone_world)
            bone_world.append((new_wp, new_wr))
            skeleton.children.append(nb)
            remap.append(bone_index[name])

        # 2. materials (shared by name), with texture paths made relative to the output
        mat_remap = {}
        for mat in part.model.of(cf.Id.MATERIAL):
            name = mat.get("n")
            if name in materials:
                mat_remap[mat.hash] = materials[name]
                continue
            nm = cf.Node(cf.Id.MATERIAL, new_hash(), dict(mat.props))
            file_remap = {}
            for f in mat.children:
                nf = cf.Node(f.id, new_hash(), dict(f.props), list(f.children))
                rel = f.get("p")
                if f.id == cf.Id.FILE and rel:
                    absolute = (part.path.parent / rel.replace("\\", "/")).resolve()
                    nf.set_str("p", os.path.relpath(absolute, out_dir).replace("\\", "/"))
                file_remap[f.hash] = nf.hash
                nm.children.append(nf)
            for k, p in list(nm.props.items()):
                if p.kind == b"l\x00" and p.count == 1 and p.values[0] in file_remap:
                    nm.set_int(k, b"l\x00", file_remap[p.values[0]])
            materials[name] = nm.hash
            mat_remap[mat.hash] = nm.hash
            model.children.append(nm)

        # 3. meshes: move vertices to the tag and remap bone indices
        for mesh in part.model.of(cf.Id.MESH):
            nm = cf.Node(cf.Id.MESH, new_hash(), dict(mesh.props), list(mesh.children))
            if "vp" in nm.props:
                nm.set_array("vp", b"3v", _transform_vectors(nm.props["vp"].values, att_pos, att_rot))
            for key in ("vn", "vt"):
                if key in nm.props and nm.props[key].kind == b"3v":
                    nm.set_array(key, b"3v", _transform_vectors(nm.props[key].values, att_pos, att_rot, False))
            if "wb" in nm.props:
                idx = [remap[i] if i < len(remap) else 0 for i in nm.props["wb"].values]
                kind = b"b\x00" if max(idx, default=0) < 256 else (b"h\x00" if max(idx) < 65536 else b"i\x00")
                nm.set_array("wb", kind, idx)
            if "m" in nm.props and nm.get("m") in mat_remap:
                nm.set_int("m", b"l\x00", mat_remap[nm.get("m")])
            model.children.append(nm)

    # base first, then keep attaching parts whose tag already exists
    add_part(base, *IDENTITY)
    report["attached"].append((base.path.name, base.attach))
    pending = [p for p in parts if p is not base]
    while pending:
        progress = False
        for part in list(pending):
            if part.attach in bone_index:
                pos, rot = bone_world[bone_index[part.attach]]
                add_part(part, pos, rot)
                report["attached"].append((part.path.name, part.attach))
                pending.remove(part)
                progress = True
        if not progress:
            break
    for part in pending:
        # No tag to plug into: add it as-is so nothing is lost, and report it.
        add_part(part, *IDENTITY)
        report["skipped"].append((part.path.name, part.attach))

    root = cf.Node(cf.Id.ROOT, new_hash(), {}, [])
    meta = base.root.of(cf.Id.METADATA)
    if meta:
        root.children.append(cf.Node(cf.Id.METADATA, new_hash(), dict(meta[0].props), list(meta[0].children)))
    root.children.append(model)
    cf.save(out_path, [root])
    report["bones"] = len(bone_world)
    report["meshes"] = len(model.of(cf.Id.MESH))
    report["materials"] = len(materials)
    return report
