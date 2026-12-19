"""Name database: real name <-> codename <-> parts."""
import json, unicodedata
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "mw7_names.json"

def _norm(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower().replace("-", " ")

class NameDB:
    def __init__(self, path=DATA):
        self.data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.weapons = self.data["weapons"]

    def search(self, text):
        q = _norm(text)
        return [w for code, w in self.weapons.items() if q in _norm(code) or q in _norm(w.get("name"))]

    def get(self, code_or_name):
        if code_or_name in self.weapons:
            return self.weapons[code_or_name]
        hits = self.search(code_or_name)
        return hits[0] if len(hits) == 1 else None
