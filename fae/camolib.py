"""Camos for the launcher: list, real names and small preview pictures.

Saluki writes each camo to exported_files/<game>/camos/<camo>/ with <camo>.txt (semantic,image)
and the PNGs next to it. Semantic 0 is the main color texture, used for the preview.
"""
import json, zipfile
from pathlib import Path
from .config import config_path

PREFIXES = ("rex_camo_", "jup_camo_", "sat_camo_", "cer_camo_", "camo_")
_names = None
_info = None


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


def info(name):
    """Wiki facts about a camo: {"name", "weapon" (whose challenges unlock it), "wiki_image"}."""
    global _info
    if _info is None:
        try:
            from .names import DATA
            _info = json.loads(DATA.read_text(encoding="utf-8")).get("camo_names", {})
        except (OSError, ValueError):
            _info = {}
    return _info.get(name, {})


def game_icon(name):
    """The game's own icon for this camo (ui_rex_icon_camo_base_a_01 for rex_camo_base_a_01), if exported."""
    from .thumbs import icon
    return icon(name[4:] if name.startswith("rex_") else name)


def names():
    """codename -> real name: wiki names, the add-on's list, then the user's own names."""
    global _names
    if _names is None:
        info("")
        _names = {k: v["name"] for k, v in _info.items()}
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


def preview(root, name, size=160):
    """Path of a small cached preview for one camo (made on first use), or None."""
    from PySide6.QtGui import QImage
    from PySide6.QtCore import Qt
    gi = game_icon(name)       # the game's icon shows the camo as players know it
    dst = preview_dir() / f"{name}{'_icon' if gi else ''}.png"
    if dst.is_file():
        return str(dst)
    src = gi or color_texture(root, name)
    if not src:
        return None
    img = QImage(src)
    if img.isNull():
        return None
    img.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation).save(str(dst))
    return str(dst)
