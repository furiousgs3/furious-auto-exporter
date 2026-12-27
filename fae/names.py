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
