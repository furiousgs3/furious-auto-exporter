"""Finds Call of Duty HQ, Cordycep and Saluki on a fresh PC (Windows), so Setup can fill itself in."""
import os
import re
import string
from pathlib import Path

GAME_NAME = "Call of Duty HQ"
_SKIP = {"windows", "$recycle.bin", "system volume information", "programdata", "appdata", "node_modules",
         "$windows.~bt", "$windows.~ws", "recovery", "perflogs"}


def _drives():
    if os.name != "nt":
        return [Path("/")]
    return [Path(f"{d}:\\") for d in string.ascii_uppercase if os.path.exists(f"{d}:\\")]


def steam_libraries():
    """steamapps folders of every Steam library (from libraryfolders.vdf), default install first."""
    roots = []
    try:
        import winreg
        for hive, key in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                          (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")):
            try:
                with winreg.OpenKey(hive, key) as k:
                    for name in ("SteamPath", "InstallPath"):
                        try:
                            roots.append(Path(winreg.QueryValueEx(k, name)[0]))
                        except OSError:
                            pass
            except OSError:
                pass
    except ImportError:
        pass
    roots.append(Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Steam")
    libs = []
    for r in roots:
        vdf = r / "steamapps" / "libraryfolders.vdf"
        if vdf.is_file():
            for m in re.finditer(r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf-8", errors="ignore")):
                libs.append(Path(m.group(1).replace("\\\\", "\\")) / "steamapps")
        libs.append(r / "steamapps")
    for d in _drives():                                 # libraries Steam forgot, e.g. X:\Games\steamapps
        for sub in ("SteamLibrary", "Steam", "Games", r"Program Files (x86)\Steam", ""):
            libs.append(d / sub / "steamapps")
    out = []
    for l in libs:
        if l.is_dir() and l not in out:
            out.append(l)
    return out


def find_game():
    for lib in steam_libraries():
        g = lib / "common" / GAME_NAME
        if (g / "cod.exe").is_file() or (g / "cod26").is_dir():
            return g
    return None


def _walk(roots, want, depth=4, limit=20000):
    """First folders (breadth-first, shallow) under roots that hold the file `want`."""
    seen, queue, found = 0, [(r, 0) for r in roots if r.is_dir()], []
    while queue and seen < limit:
        d, lvl = queue.pop(0)
        seen += 1
        try:
            entries = list(os.scandir(d))
        except OSError:
            continue
        subdirs = []
        for e in entries:
            try:
                if e.name.lower() == want.lower() and e.is_file():
                    found.append(Path(d))
                elif lvl < depth and e.is_dir(follow_symlinks=False) and e.name.lower() not in _SKIP \
                        and not e.name.startswith("."):
                    subdirs.append((Path(e.path), lvl + 1))
            except OSError:
                continue
        if found:
            return found
        queue += subdirs
    return found


def _search_roots():
    home = Path.home()
    return [home / "Desktop", home / "Downloads", home / "Documents", *_drives()]


def find_saluki():
    hits = _walk(_search_roots(), "Saluki.exe")
    return hits[0] / "Saluki.exe" if hits else None


def find_cordycep(near=()):
    from .config import newest_cordycep
    for n in near:
        c = newest_cordycep([Path(n)], "")
        if c:
            return Path(c)
    hits = _walk([Path(n) for n in near] + _search_roots(), "Cordycep.CLI.exe")
    return max(hits, key=lambda p: p.name) if hits else None


def find_all(cfg):
    """{"game_dir", "saluki_exe", "cordycep_dir"} for the ones whose configured path is missing."""
    out = {}
    if not (Path(cfg.game_dir) / "cod.exe").is_file():
        g = find_game()
        if g:
            out["game_dir"] = str(g)
    sal = Path(cfg.saluki_exe)
    if not sal.is_file():
        s = find_saluki()
        if s:
            out["saluki_exe"] = str(s)
            sal = s
    if not (Path(cfg.cordycep_dir) / "Cordycep.CLI.exe").is_file():
        c = find_cordycep([sal.parent] if sal.is_file() else [])
        if c:
            out["cordycep_dir"] = str(c)
    return out
