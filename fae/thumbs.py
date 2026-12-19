"""Weapon pictures for the launcher cards.

Two sources, best first:
1. a side view rendered by Blender after you export a weapon (thumbs/<codename>.png), and
2. the game's own weapon icon (ui_rex_icon_wpn_<codename>...) if you exported it with Saluki.
"""
import json, os, re, subprocess, sys
from pathlib import Path
from .config import config_path

_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
ADDON_MODULE = "bl_ext.user_default.furious_auto_exporter"
_icon_index = None


def thumbs_dir() -> Path:
    d = config_path().parent / "thumbs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def index_icons(export_dir) -> dict:
    """codename -> icon file, from images Saluki exported (any folder under the export dir)."""
    global _icon_index
    found = {}
    root = Path(export_dir)
    skip = {"models", "camos", "merged", "_mat_info", "_images", "sounds", "animations"}
    if root.is_dir():
        pat = re.compile(r"ui_rex_icon_wpn_(?!color_bp_)([a-z0-9]+_[a-z0-9]+?)(?:_v\d+)?\.(png|tga|dds)$", re.I)
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d.lower() not in skip]
            for f in files:
                m = pat.search(f)
                if m and f.lower().endswith(".png"):
                    found.setdefault(m.group(1).lower(), os.path.join(dirpath, f))
    _icon_index = found
    return found


def game_icons() -> dict:
    return _icon_index or {}


def picture_for(codename, export_dir=None):
    """Best picture for a weapon, or None."""
    own = thumbs_dir() / f"{codename}.png"
    if own.is_file():
        return str(own)
    if _icon_index is None and export_dir:
        index_icons(export_dir)
    return (_icon_index or {}).get(codename)


def render(blender_exe, cast_path, codename, timeout=300):
    """Renders the merged weapon with Blender in the background. Returns the picture path."""
    out = thumbs_dir() / f"{codename}.png"
    expr = ("import importlib, sys\n"
            f"t = importlib.import_module({ADDON_MODULE + '.thumbnail'!r})\n"
            f"t.render_file({str(cast_path)!r}, {str(out)!r})\n")
    res = subprocess.run([blender_exe, "-b", "--python-exit-code", "1", "--python-expr", expr],
                         capture_output=True, text=True, timeout=timeout, creationflags=_NO_WINDOW)
    if res.returncode != 0 or not out.is_file():
        raise RuntimeError((res.stdout + res.stderr).strip()[-600:] or "Blender could not render")
    return str(out)
