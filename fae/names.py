"""Name database: real name <-> codename <-> parts."""
import json, unicodedata
from pathlib import Path
from .updater import pick_data

BUNDLED = Path(__file__).resolve().parent.parent / "data" / "mw7_names.json"
# a newer list downloaded from GitHub (fae/updater.py) wins over the one shipped with the launcher
DATA = pick_data(BUNDLED)

def _norm(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower().replace("-", " ")

def matches(w, q):
    """q is already normalized. Searches codename, real name and known aliases (old names)."""
    return any(q in _norm(t) for t in (w.get("codename"), w.get("name"), *w.get("aliases", [])))

class NameDB:
    def __init__(self, path=None):
        # picked again each time, so a list downloaded while the launcher runs is used right away
        self.data = json.loads(Path(path or pick_data(BUNDLED)).read_text(encoding="utf-8"))
        self.weapons = self.data["weapons"]

    def search(self, text):
        q = _norm(text)
        return [w for w in self.weapons.values() if matches(w, q)]

    def get(self, code_or_name):
        if code_or_name in self.weapons:
            return self.weapons[code_or_name]
        hits = self.search(code_or_name)
        return hits[0] if len(hits) == 1 else None


# -- parts learned from Saluki exports ----------------------------------------------------------
# New weapons (a new season) can be missing from the public name list or have no part names
# there. Once the user exports their models in Saluki, the folder names tell us every part.
SLOTS = {"bar": "barrel", "barrel": "barrel", "mag": "mag", "drum": "mag", "drummag": "mag",
         "xmag": "mag", "pgrip": "pgrip", "stock": "stock", "rec": "receiver",
         "holo": "optic", "scope": "optic", "sight": "optic", "muz": "muzzle",
         "grip": "underbarrel", "ub": "underbarrel", "laser": "laser", "ammo": "ammo"}
PREFIXES = [("bar", "barrel"), ("mag", "mag"), ("drum", "mag"), ("stock", "stock"),
            ("pgrip", "pgrip"), ("rec", "receiver"), ("ub", "underbarrel"),
            ("irons", "optic"), ("sight", "optic"), ("scope", "optic"), ("muz", "muzzle"),
            ("sup", "muzzle"), ("comp", "muzzle"), ("laser", "laser"), ("grip", "underbarrel"),
            ("sil", "muzzle"), ("brake", "muzzle"), ("flash", "muzzle"), ("choke", "muzzle"),
            ("guard", "handguard"), ("smag", "mag"), ("xsmag", "mag"), ("bipod", "underbarrel"),
            ("trig", "trigger"), ("bolt", "bolt"), ("comb", "stock"), ("rearsight", "optic")]


def slot_of(part):
    head = part.split("_")[0]
    return SLOTS.get(head) or next((v for k, v in PREFIXES if head.startswith(k)), "other")


def learn_parts(weapon, export_dir):
    """Adds the base (_v0) parts found in Saluki's exported models to weapon["attachments"].
    Returns how many new parts were added."""
    import re
    pre = weapon.get("viewmodel_prefix") or f"att_rex_vm_{weapon['codename']}_"
    root = Path(export_dir or ".")
    added = 0
    atts = weapon.setdefault("attachments", {})
    for models in [root / "models", *root.glob("*/models")]:
        if not models.is_dir():
            continue
        dirs = []
        for d in models.iterdir():             # part folders, also inside per-weapon folders
            if d.is_dir() and not d.name.lower().startswith(("att_", "a_att_", "rex_")):
                try:
                    dirs += [c for c in d.iterdir() if c.is_dir()]
                except OSError:
                    pass
            dirs.append(d)
        for d in dirs:
            # a blueprint alias "a::b" is written as "a_att_rex_..." in folder names
            n = (d.stem if d.suffix.lower() == ".cast" else d.name).lower()
            n = n.split("::")[0].split("_att_rex_")[0]
            n = re.sub(r"_lod\d+$", "", n)
            if not n.startswith(pre) or not n.endswith("_v0"):
                continue
            part = n[len(pre):-3]
            if not part:
                continue
            parts = atts.setdefault(slot_of(part), [])
            if part not in parts and not any(part in v for v in atts.values()):
                parts.append(part)
                added += 1
    return added
