"""Library of everything exported through the launcher (exports.json next to config.json).

Each entry: {"id", "kind": "weapon"|"character", "name", "detail", "codename", "picture_key",
"files": [...], "camo", "time"} — newest first. Weapons merged before the library existed are
picked up from the merged folder.
"""
import re
import json, time, uuid
from pathlib import Path
from .config import config_path

MAX = 500


def _path():
    return config_path().parent / "exports.json"


def load():
    try:
        items = json.loads(_path().read_text(encoding="utf-8"))
        return items if isinstance(items, list) else []
    except (OSError, ValueError):
        return []


def _save(items):
    _path().parent.mkdir(parents=True, exist_ok=True)
    tmp = _path().with_suffix(".tmp")
    tmp.write_text(json.dumps(items[:MAX], indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(_path())


def add(kind, name, files, codename="", detail="", camo="", picture_key="", **extra):
    """Records one export. The same files exported again move to the top instead of doubling."""
    files = [str(f) for f in files]
    items = [e for e in load() if e.get("files") != files]
    entry = {"id": uuid.uuid4().hex[:12], "kind": kind, "name": name, "detail": detail,
             "codename": codename, "picture_key": picture_key or codename, "files": files,
             "camo": camo or "", "time": time.time(), **extra}
    _save([entry] + items)
    return entry


def remove(entry_id):
    _save([e for e in load() if e.get("id") != entry_id])


def touch(entry_id):
    """Moves an entry to the top (it was just reopened)."""
    items = load()
    hit = [e for e in items if e.get("id") == entry_id]
    if hit:
        hit[0]["time"] = time.time()
        _save(hit + [e for e in items if e.get("id") != entry_id])


def scan_merged(export_dir, weapons_by_name):
    """Adds merged weapons that are on disk but not in the library yet (exported before it existed).
    weapons_by_name: {"M4A1": weapon dict} with the names the merge files are saved under."""
    folder = Path(export_dir) / "merged"
    if not folder.is_dir():
        return 0
    items = load()
    known = {f for e in items for f in e.get("files", [])}
    added = []
    for p in folder.glob("*_merged.cast"):
        if str(p) in known:
            continue
        stem = p.stem[:-len("_merged")]
        m = re.match(r"^(.*?)_(BP\d+)$", stem)              # a blueprint: M4A1_BP09
        base, tag = (m.group(1), m.group(2)) if m else (stem, "")
        w = weapons_by_name.get(base, {})
        name = (w.get("name") or base.replace("_", " ")) + (" " + tag if tag else "")
        added.append({"id": uuid.uuid4().hex[:12], "kind": "weapon", "name": name,
                      "detail": w.get("class", ""), "codename": w.get("codename", ""),
                      "picture_key": w.get("codename", ""), "files": [str(p)], "camo": "",
                      "time": p.stat().st_mtime})
    if added:
        _save(sorted(items + added, key=lambda e: -e.get("time", 0)))
    return len(added)


def exists(entry):
    return all(Path(f).is_file() for f in entry.get("files", []))
