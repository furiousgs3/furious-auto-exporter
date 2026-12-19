"""Camos for the launcher: list, real names and small preview pictures.

Saluki writes each camo to exported_files/<game>/camos/<camo>/ with <camo>.txt (semantic,image)
and the PNGs next to it. Semantic 0 is the main color texture, used for the preview.
"""
import json, zipfile
from pathlib import Path
from .config import config_path

PREFIXES = ("rex_camo_", "jup_camo_", "sat_camo_", "cer_camo_", "camo_")
_names = None


def list_camos(root):
    root = Path(root)
    if not root.is_dir():
        return []
    return sorted(d.name for d in root.iterdir() if (d / f"{d.name}.txt").is_file())


def color_texture(root, name):
    """Path of the camo's main color image (semantic 0, else 1), or None."""
    folder = Path(root) / name
    found = {}
    try:
        for line in (folder / f"{name}.txt").read_text(encoding="utf-8", errors="replace").splitlines():
            if "," in line and not line.startswith("semantic"):
                sem, img = line.strip().split(",", 1)
                found[sem.replace("unk_semantic_", "")] = folder / f"{img}.png"
    except OSError:
        return None
    for sem in ("0", "1"):
        if sem in found and found[sem].is_file():
            return str(found[sem])
    return None


def is_special(root, name):
    """Mastery / animated camos have a flow map (semantic 23)."""
    try:
        return "unk_semantic_23," in (Path(root) / name / f"{name}.txt").read_text(errors="replace")
    except OSError:
        return False


def _user_path():
    return config_path().parent / "camo_names.json"


def _load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def names():
    """codename -> real name: the add-on's list plus the user's own names."""
    global _names
    if _names is None:
        _names = {}
        try:
            from .blender import bundled_zip
            with zipfile.ZipFile(bundled_zip()) as z:
                _names.update(json.loads(z.read("furious_auto_exporter/camo_names.json")))
        except (OSError, KeyError, ValueError, zipfile.BadZipFile):
            pass
        _names.update(_load(_user_path()))
    return _names


def set_name(codename, real):
    user = _load(_user_path())
    if real.strip():
        user[codename] = real.strip()
    else:
        user.pop(codename, None)
    _user_path().parent.mkdir(parents=True, exist_ok=True)
    _user_path().write_text(json.dumps(user, indent=1, ensure_ascii=False), encoding="utf-8")
    global _names
    _names = None


def pretty(name):
    real = names().get(name)
    if real:
        return real
    for p in PREFIXES:
        if name.startswith(p):
            name = name[len(p):]
            break
    tag = ""
    for suffix, label in (("_mp", ""), ("_sp", " (Campaign)"), ("_dmz", " (DMZ)"), ("_wz", " (WZ)"), ("_br", " (BR)")):
        if name.endswith(suffix):
            name, tag = name[:-len(suffix)], label
            break
    return name.replace("_", " ").title() + tag


def preview_dir():
    d = config_path().parent / "thumbs" / "camos"
    d.mkdir(parents=True, exist_ok=True)
    return d


def make_previews(root, size=160, on_one=None, should_stop=lambda: False):
    """Writes small previews for every camo (skips ones already made). Needs Qt (QImage)."""
    from PySide6.QtGui import QImage
    from PySide6.QtCore import Qt
    out = {}
    for name in list_camos(root):
        if should_stop():
            break
        dst = preview_dir() / f"{name}.png"
        if not dst.is_file():
            src = color_texture(root, name)
            if not src:
                continue
            img = QImage(src)
            if img.isNull():
                continue
            img.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation).save(str(dst))
        out[name] = str(dst)
        if on_one:
            on_one(name, str(dst))
    return out
