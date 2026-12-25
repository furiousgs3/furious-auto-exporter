"""Weapon pictures for the launcher cards.

Two sources, best first:
1. a side view rendered by Blender after you export a weapon (thumbs/<codename>.png), and
2. the game's own weapon icon (ui_rex_icon_wpn_<codename>...) if you exported it with Saluki.
"""
import json, os, re, subprocess, sys, urllib.parse, urllib.request
from pathlib import Path
from .config import config_path

_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
ADDON_MODULE = "bl_ext.user_default.furious_auto_exporter"
_icon_index = None
_all_icons = None


def thumbs_dir() -> Path:
    d = config_path().parent / "thumbs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def index_icons(export_dir) -> dict:
    """Finds every game icon (ui_rex_icon_*.png) Saluki exported, in any folder under the export dir.
    Returns the weapon icons (codename -> file); all icons stay available through icon()."""
    global _icon_index, _all_icons
    found, every = {}, {}
    root = Path(export_dir)
    skip = {"models", "camos", "merged", "_mat_info", "_images", "sounds", "animations"}
    if root.is_dir():
        pat = re.compile(r"^ui_rex_icon_(.+)\.png$", re.I)
        wpn = re.compile(r"^wpn_(?!color_bp_|bp_)([a-z]{2}_[a-z0-9_]+?)(?:_v\d+)?$")
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d.lower() not in skip]
            for f in files:
                m = pat.match(f)
                if not m:
                    continue
                key = m.group(1).lower()
                every.setdefault(key, os.path.join(dirpath, f))
                w = wpn.match(key)
                if w:
                    found.setdefault(w.group(1), os.path.join(dirpath, f))
    for code in list(found):          # the colored weapon icon looks better on the dark cards
        if f"wpn_color_{code}" in every:
            found[code] = every[f"wpn_color_{code}"]
    # The operator busts are 1336x1688 (2-5 MB): keep a small copy so the cards load fast.
    for key, path in list(every.items()):
        if key.startswith("op_") and not key.endswith("_sm") or key.startswith("wpn_showcase_"):
            # full-body operator pictures are cropped to the same bust framing as the _mid ones
            bust = key.startswith("op_") and not key.endswith("_mid")
            every[key] = small_copy(path, 360, crop_top=0.55 if bust else None) or path
    _icon_index, _all_icons = found, every
    return found


def small_copy(path, side=360, crop_top=None):
    """Cached copy of a big image, at most side px tall (optionally only its top part).
    None if Qt can't read it."""
    src = Path(path)
    out = thumbs_dir() / "cache" / f"{src.stem}_{side}{'_bust' if crop_top else ''}.png"
    try:
        if out.is_file() and out.stat().st_mtime >= src.stat().st_mtime:
            return str(out)
        from PySide6.QtGui import QImage
        from PySide6.QtCore import Qt
        img = QImage(str(src))
        if img.isNull():
            return None
        if crop_top:
            img = img.copy(0, 0, img.width(), int(img.height() * crop_top))
        out.parent.mkdir(parents=True, exist_ok=True)
        img.scaledToHeight(min(side, img.height()), Qt.SmoothTransformation).save(str(out))
        return str(out)
    except Exception:
        return None


def game_icons() -> dict:
    return _icon_index or {}


def icon(*keys):
    """First game icon found for these names (without ui_rex_icon_), or None."""
    for k in keys:
        p = (_all_icons or {}).get(k.lower())
        if p:
            return p
    return None


def skin_icon(key, small=False):
    """Icon of a skin (key = its game code, blackwell_2_1): ui_rex_icon_op_<key>_mid is the bust,
    _sm the small square one, the plain one the full body."""
    # Base skins have all three; most others only the full-body one.
    order = ("_sm", "_mid", "") if small else ("", "_mid", "_sm")
    return icon(*[f"op_{key}{x}" for x in order]) or _wiki.get(key)


def blueprint_icon(codename, version):
    return icon(f"wpn_bp_{codename}_{version}", f"wpn_color_bp_{codename}_{version}") or \
        _wiki.get(f"bp:{codename}_{version}")


def char_thumb(key) -> Path:
    d = thumbs_dir() / "characters"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{key}.png"


def picture_for(codename, export_dir=None):
    """Best picture for a weapon, or None."""
    own = thumbs_dir() / f"{codename}.png"
    if own.is_file():
        return str(own)
    if _icon_index is None and export_dir:
        index_icons(export_dir)
    return (_icon_index or {}).get(codename)


def render(blender_exe, cast_path, codename, timeout=300, out=None, kind="weapon"):
    """Renders the merged weapon (or a character's casts, kind="character") with Blender in the
    background. Returns the picture path."""
    out = Path(out) if out else thumbs_dir() / f"{codename}.png"
    casts = [str(c) for c in cast_path] if isinstance(cast_path, (list, tuple)) else str(cast_path)
    size = "width=320, height=420, " if kind == "character" else ""
    expr = ("import importlib, sys\n"
            f"t = importlib.import_module({ADDON_MODULE + '.thumbnail'!r})\n"
            f"t.render_file({casts!r}, {str(out)!r}, {size}kind={kind!r})\n")
    res = subprocess.run([blender_exe, "-b", "--python-exit-code", "1", "--python-expr", expr],
                         capture_output=True, text=True, timeout=timeout, creationflags=_NO_WINDOW)
    if res.returncode != 0 or not out.is_file():
        raise RuntimeError((res.stdout + res.stderr).strip()[-600:] or "Blender could not render")
    return str(out)


# -- pictures from the Call of Duty fandom wiki (skins and blueprints the game icons don't cover) --
WIKI_IMG = "https://static.wikia.nocookie.net/callofduty/images/{a}/{ab}/{name}/revision/latest/scale-to-width-down/{w}"
_wiki = {}          # key (skin code or "bp:<codename>_<v>") -> cached picture


def wiki_url(file_name, width=420):
    """Direct URL of a wiki file, scaled down by the wiki (MediaWiki hashed upload path)."""
    import hashlib
    n = file_name.strip().replace(" ", "_")
    h = hashlib.md5(n.encode("utf-8")).hexdigest()
    return WIKI_IMG.format(a=h[0], ab=h[:2], name=urllib.parse.quote(n), w=width)


def fetch_wiki(items, on_done=None, should_stop=None):
    """items: {key: (file name, bust crop?)}. Downloads what isn't cached yet (thumbs/wiki)."""
    d = thumbs_dir() / "wiki"
    d.mkdir(parents=True, exist_ok=True)
    for key, (name, bust) in items.items():
        if should_stop and should_stop():
            return
        raw = d / re.sub(r"[^A-Za-z0-9_.-]", "_", name)
        try:
            if not raw.is_file():
                req = urllib.request.Request(wiki_url(name), headers={"User-Agent": "FuriousAutoExporter/0.1"})
                data = urllib.request.urlopen(req, timeout=8).read()
                if not data.startswith(b"\x89PNG") and not data.startswith(b"\xff\xd8"):
                    continue
                raw.write_bytes(data)
            _wiki[key] = small_copy(raw, 360, crop_top=0.55 if bust else None) or str(raw)
            if on_done:
                on_done(key)
        except Exception:
            continue


def wiki_picture(key):
    return _wiki.get(key)


# -- 3D view: the weapon spinning, rendered once and cached ----------------------------------------
TURN_FRAMES = 36


def turntable_dir(cast_path, camo=""):
    p = Path(cast_path)
    stamp = int(p.stat().st_mtime) if p.is_file() else 0
    return thumbs_dir() / "turntable" / f"{p.stem}_{camo or 'nocamo'}_{stamp}"


def turntable_ready(cast_path, camo=""):
    d = turntable_dir(cast_path, camo)
    return d if len(list(d.glob("*.png"))) >= TURN_FRAMES else None


def turntable(blender_exe, cast_path, camo="", on_frame=None, should_stop=None):
    """Renders (or reuses) the spinning pictures of a weapon. Returns their folder."""
    have = turntable_ready(cast_path, camo)
    if have:
        return have
    out = turntable_dir(cast_path, camo)
    expr = ("import importlib\n"
            f"t = importlib.import_module({ADDON_MODULE + '.thumbnail'!r})\n"
            f"t.turntable_file({str(cast_path)!r}, {str(out)!r}, frames={TURN_FRAMES}, camo={camo or ''!r})\n")
    proc = subprocess.Popen([blender_exe, "-b", "--python-exit-code", "1", "--python-expr", expr],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, creationflags=_NO_WINDOW)
    tail = []
    for line in proc.stdout:
        tail = (tail + [line.rstrip()])[-20:]
        if line.startswith("FAE-FRAME") and on_frame:
            done, total = line.split()[1].split("/")
            on_frame(int(done), int(total))
        if should_stop and should_stop():
            proc.kill()
            raise RuntimeError("Cancelled")
    proc.wait()
    if not turntable_ready(cast_path, camo):
        raise RuntimeError("\n".join(tail)[-600:] or "Blender could not render the 3D view")
    return out
