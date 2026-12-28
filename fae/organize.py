"""Sorts what Saluki exports into one folder per weapon (or skin) inside its models folder:

    models/M4A1/att_rex_vm_ar_mike4_rec_v0/...        the base weapon's parts
    models/M4A1_BP09/att_rex_vm_ar_mike4_rec_v09/...  a blueprint's parts
    models/CDL Thieves - Male Home/rex_body_.../...   a skin's body, head and arms

Every part folder is self-contained (its .cast reads its textures from its own _images folder), so a
whole part folder can move. Only parts that just arrived from Saluki are moved. A part that was already
somewhere else (another weapon's folder, or loose where older merged models point to it) is hard-linked
into the new folder instead, so nothing that uses the old place breaks and no space is used (a copy when
the disk can't link). Sorting never fails an export: a part that can't be placed is used where it is."""
import os
import re
import shutil
from pathlib import Path

_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_name(text):
    """A folder name Windows accepts: no reserved characters, no trailing dots or spaces."""
    return _BAD.sub("", str(text)).strip().rstrip(". ") or "export"


def blueprint_tag(bp):
    """"v09" -> "BP09"."""
    m = re.match(r"v?(\d+)$", str(bp or ""))
    return f"BP{int(m.group(1)):02d}" if m else ""


def weapon_label(weapon, bp=""):
    """Display name of an export: "M4A1" or "M4A1 BP09"."""
    name = weapon.get("name") or weapon["codename"]
    return f"{name} {blueprint_tag(bp)}" if blueprint_tag(bp) else name


def weapon_folder_name(weapon, bp=""):
    name = safe_name(weapon.get("name") or weapon["codename"])
    return f"{name}_{blueprint_tag(bp)}" if blueprint_tag(bp) else name


def models_root(path):
    """The models folder a part file lives under (the nearest parent called "models")."""
    for p in Path(path).parents:
        if p.name.lower() == "models":
            return p
    return None


def find_folder(models, wanted, aliases=()):
    """An existing folder for this export, matched without case: the wanted name first, then the
    names the user may have made by hand (an alias such as "M4" for the M4A1)."""
    models = Path(models)
    try:
        have = {d.name.lower(): d for d in models.iterdir() if d.is_dir()}
    except OSError:
        have = {}
    for n in (wanted, *aliases):
        d = have.get(safe_name(n).lower())
        if d is not None:
            return d
    return models / wanted


def weapon_folder(models, weapon, bp=""):
    wanted = weapon_folder_name(weapon, bp)
    if blueprint_tag(bp):
        tag = "_" + blueprint_tag(bp)
        aliases = [a + tag for a in weapon.get("aliases", [])] + [weapon["codename"] + tag]
    else:
        aliases = list(weapon.get("aliases", [])) + [weapon["codename"]]
    return find_folder(models, wanted, aliases)


def skin_folder(models, op_name, skin_name=""):
    wanted = safe_name(f"{op_name} - {skin_name}" if skin_name else op_name)
    return find_folder(models, wanted)


def _link_tree(src, dst):
    """Hard links every file of src under dst (a copy where linking fails)."""
    for dirpath, _dirs, files in os.walk(src):
        rel = os.path.relpath(dirpath, src)
        out = os.path.join(dst, rel) if rel != "." else str(dst)
        os.makedirs(out, exist_ok=True)
        for f in files:
            a, b = os.path.join(dirpath, f), os.path.join(out, f)
            if os.path.exists(b) and os.path.samefile(a, b):
                continue
            tmp = b + ".fae-tmp"
            if os.path.exists(tmp):
                os.remove(tmp)
            try:
                os.link(a, tmp)
            except OSError:
                shutil.copy2(a, tmp)
            os.replace(tmp, b)


def place(casts, target, fresh=()):
    """Puts the part folder of each .cast into target. fresh = files that just arrived from Saluki:
    those folders move when they sit loose in the models folder; every other one is linked.
    Returns the .cast paths to use, in the same order (the old path when a part could not be placed)."""
    target = Path(target)
    fresh = {os.path.normcase(os.path.abspath(str(f))) for f in fresh}
    out = []
    for cast in map(Path, casts):
        folder = cast.parent
        try:
            if folder.parent == target or models_root(cast) is None or folder.name.lower() == "models":
                out.append(cast)                          # already there, or not a Saluki part folder
                continue
            dest = target / folder.name
            loose = folder.parent == models_root(cast)
            target.mkdir(parents=True, exist_ok=True)
            is_fresh = loose and os.path.normcase(os.path.abspath(str(cast))) in fresh
            if dest.exists() and is_fresh:                # exported again: the new files win
                _link_tree(folder, dest)
                shutil.rmtree(folder, ignore_errors=True)
                out.append(dest / cast.name)
                continue
            if dest.exists():
                if (dest / cast.name).is_file():
                    out.append(dest / cast.name)          # the same part is there already
                else:
                    out.append(cast)
                continue
            moved = False
            if is_fresh:
                try:
                    os.rename(folder, dest)               # all or nothing (shutil.move can leave half a folder)
                    moved = True
                except OSError:
                    pass
            if not moved:
                _link_tree(folder, dest)
            out.append(dest / cast.name if (dest / cast.name).is_file() else cast)
        except OSError:
            out.append(cast)
    return out
