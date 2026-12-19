"""Camo library: the folders Saluki writes to exported_files/<game>/camos/<camo>/.

Each camo folder has <camo>.txt with `semantic,image_name` lines. For MW4 (mw7):
  0 -> color for mask 1 (lbm1), 1 -> color for mask 2 (lbm2)
  7 -> packed NOG for mask 1,   8 -> packed NOG for mask 2
"""
import os

SEMANTICS = {"0": "color1", "1": "color2", "7": "nog1", "8": "nog2"}


def guess_root(cast_path):
    """exported_files/<game>/models/... -> exported_files/<game>/camos, if it exists."""
    p = os.path.abspath(cast_path or "")
    while True:
        parent = os.path.dirname(p)
        if parent == p:
            return ""
        if os.path.basename(p).lower() == "models" and os.path.isdir(os.path.join(parent, "camos")):
            return os.path.join(parent, "camos")
        p = parent


def list_camos(root):
    if not root or not os.path.isdir(root):
        return []
    return sorted(d for d in os.listdir(root) if os.path.isfile(os.path.join(root, d, d + ".txt")))


def read_camo(root, name):
    folder = os.path.join(root, name)
    out = {}
    try:
        with open(os.path.join(folder, name + ".txt"), encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if "," not in line or line.startswith("semantic"):
                    continue
                sem, img = line.strip().split(",", 1)
                key = SEMANTICS.get(sem.replace("unk_semantic_", ""))
                path = os.path.join(folder, img + ".png")
                if key and os.path.isfile(path):
                    out[key] = path
    except OSError:
        pass
    return out


def pretty(name):
    """rex_camo_base_a_01 -> Base A 01 (best effort until real names are in the database)."""
    for prefix in ("rex_camo_", "jup_camo_", "sat_camo_", "cer_camo_", "camo_"):
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    return name.replace("_", " ").title()
