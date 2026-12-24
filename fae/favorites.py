"""Favorites and recently opened items, kept next to config.json.

Keys: "weapon:<codename>", "operator:<codename>", "skin:<skin code>", "camo:<camo codename>".
"""
import json
from .config import config_path

RECENT_MAX = 12
_favs = None


def _path(name):
    return config_path().parent / name


def _read(name):
    try:
        v = json.loads(_path(name).read_text(encoding="utf-8"))
        return v if isinstance(v, list) else []
    except (OSError, ValueError):
        return []


def _write(name, items):
    _path(name).parent.mkdir(parents=True, exist_ok=True)
    _path(name).write_text(json.dumps(items, indent=1), encoding="utf-8")


def favorites():
    global _favs
    if _favs is None:
        _favs = _read("favorites.json")
    return _favs


def is_favorite(key):
    return key in favorites()


def toggle(key):
    """Adds or removes a favorite; returns True if it is a favorite now."""
    favs = favorites()
    on = key not in favs
    if on:
        favs.insert(0, key)
    else:
        favs.remove(key)
    _write("favorites.json", favs)
    return on


def recents():
    return _read("recent.json")


def touch(key):
    items = [key] + [k for k in recents() if k != key]
    _write("recent.json", items[:RECENT_MAX])
