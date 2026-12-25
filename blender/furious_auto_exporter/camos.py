"""Camo library: the folders Saluki writes to exported_files/<game>/camos/<camo>/.

Each camo folder has <camo>.txt with `semantic,image_name` lines. For MW4 (mw7):
  0 -> color for mask 1 (lbm1), 1 -> color for mask 2 (lbm2)
  7 -> packed NOG for mask 1,   8 -> packed NOG for mask 2
Mastery / animated camos also have:
  23 -> flow map (distorts the effect), f -> ramp; their 0 / 1 textures are color gradients.
"""
import json
import os

_NAMES = None


def _user_names_path():
    import bpy
    return os.path.join(bpy.utils.user_resource("CONFIG"), "fae_camo_names.json")


def _load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def _names():
    """codename -> real name: camo_names.json shipped with the add-on, plus names the user set."""
    global _NAMES
    if _NAMES is None:
        _NAMES = _load(os.path.join(os.path.dirname(__file__), "camo_names.json"))
        # names given in the launcher's Camos page
        appdata = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
        _NAMES.update(_load(os.path.join(appdata, "FuriousAutoExporter", "camo_names.json")))
        _NAMES.update(_load(_user_names_path()))
    return _NAMES


def set_name(codename, real):
    """Saves a user name for a camo (kept in Blender's config folder, survives add-on updates)."""
    path = _user_names_path()
    user = _load(path)
    if real.strip():
        user[codename] = real.strip()
    else:
        user.pop(codename, None)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(user, fh, indent=1, ensure_ascii=False)
    global _NAMES
    _NAMES = None

SEMANTICS = {"0": "color1", "1": "color2", "7": "nog1", "8": "nog2", "f": "fxramp", "23": "fxflow"}


def guess_root(cast_path):
    """exported_files/<game>/models/... (or merged/...) -> exported_files/<game>/camos, if it exists."""
    p = os.path.abspath(cast_path or "")
    while True:
        parent = os.path.dirname(p)
        if parent == p:
            return ""
        if os.path.basename(p).lower() in ("models", "merged") and os.path.isdir(os.path.join(parent, "camos")):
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
    """Real name when known, else rex_camo_base_a_01 -> Base A 01."""
    real = _names().get(name)
    if real:
        return real
    for prefix in ("rex_camo_", "jup_camo_", "sat_camo_", "cer_camo_", "camo_"):
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    return name.replace("_", " ").title()
