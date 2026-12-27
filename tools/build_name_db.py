"""Builds the MW4 (rex) name database from cod-name-db (echo000).

Usage: python build_name_db.py <cod-name-db csv folder> <output.json>
Uses the UI icon names (ui_rex_icon_*) to list weapons, attachments per weapon,
blueprints, camos and operators. Real names (ISO Nightshade) are added later
from the wiki with wiki_names.py.
"""
import csv, json, re, sys
from collections import defaultdict
from pathlib import Path

CLASSES = {"ar": "Assault Rifle", "br": "Battle Rifle", "sm": "SMG",
           "sh": "Shotgun", "lm": "LMG", "dm": "Marksman Rifle",
           "sn": "Sniper Rifle", "pi": "Pistol", "la": "Launcher", "me": "Melee"}
# First word of the part name -> slot
SLOTS = {"bar": "barrel", "barrel": "barrel", "mag": "mag", "drum": "mag", "drummag": "mag",
         "xmag": "mag", "pgrip": "pgrip", "stock": "stock", "rec": "receiver",
         "holo": "optic", "scope": "optic", "sight": "optic", "muz": "muzzle",
         "grip": "underbarrel", "ub": "underbarrel", "laser": "laser", "ammo": "ammo"}

# Prefixes for part names without an underscore (barhvy, barlgtshort, ubgrp...)
PREFIXES = [("bar", "barrel"), ("mag", "mag"), ("drum", "mag"), ("stock", "stock"),
            ("pgrip", "pgrip"), ("rec", "receiver"), ("ub", "underbarrel"),
            ("irons", "optic"), ("sight", "optic"), ("scope", "optic"), ("muz", "muzzle"),
            ("sup", "muzzle"), ("comp", "muzzle"), ("laser", "laser"), ("grip", "underbarrel"),
            ("sil", "muzzle"), ("brake", "muzzle"), ("flash", "muzzle"), ("choke", "muzzle"),
            ("guard", "handguard"), ("smag", "mag"), ("xsmag", "mag"), ("bipod", "underbarrel"),
            ("trig", "trigger"), ("bolt", "bolt"), ("comb", "stock"), ("rearsight", "optic")]

def names(csv_dir):
    for f in sorted(Path(csv_dir).glob("fnv1a_ximages*.csv")):
        with open(f, newline="", encoding="utf-8", errors="replace") as fh:
            for row in csv.reader(fh):
                if len(row) >= 2 and row[1].startswith("ui_rex_icon_"):
                    yield row[1][len("ui_rex_icon_"):]

def viewmodel_weapons(csv_dir, least=20):
    """Weapons that have first-person animations (rex_vm_<class>_<codename>_*) but may still lack a
    UI icon name in the database (new season weapons such as sm_fmgolf, the CSG-35)."""
    count = defaultdict(int)
    for f in sorted(Path(csv_dir).glob("fnv1a_xanims*.csv")):
        with open(f, newline="", encoding="utf-8", errors="replace") as fh:
            for row in csv.reader(fh):
                m = len(row) >= 2 and re.match(r"rex_vm_((?:ar|br|sm|sh|lm|dm|sn|pi|la)_[a-z0-9]+)_", row[1])
                if m:
                    count[m.group(1)] += 1
    return {w for w, n in count.items() if n >= least}


def main(csv_dir, out):
    all_names = set(names(csv_dir))
    weapons = sorted({n[4:] for n in all_names
                      if n.startswith("wpn_") and re.fullmatch(r"wpn_[a-z]{2}_[a-z0-9_]+", n)
                      and not re.match(r"wpn_(prog|showcase|color)_", n)
                      and not n.startswith("wpn_bp_")} | viewmodel_weapons(csv_dir))
    db = {"game": "mw7 (MW4 / 2026)", "source": "github.com/echo000/cod-name-db", "weapons": {}}
    for w in weapons:
        atts = defaultdict(list)
        for n in all_names:
            if n.startswith(f"att_{w}_"):
                part = n[len(f"att_{w}_"):]
                part = re.sub(r"_v\d+$", "", part)
                head = part.split("_")[0]
                slot = SLOTS.get(head) or next((v for k, v in PREFIXES if head.startswith(k)), "other")
                if part not in atts[slot]:
                    atts[slot].append(part)
        bps = sorted({m.group(1) for n in all_names
                      if (m := re.fullmatch(rf"wpn_color_bp_{w}_(v\d+)", n))})
        db["weapons"][w] = {
            "codename": w,
            "class": CLASSES.get(w[:2], w[:2]),
            "name": None,  # filled in from the wiki
            "attachments": {k: sorted(v) for k, v in sorted(atts.items())},
            "blueprints": bps,
            "viewmodel_prefix": f"att_rex_vm_{w}_",  # viewmodel part prefix to search in Saluki
        }
    db["camos"] = sorted(n for n in all_names if n.startswith("camo_"))
    ops = defaultdict(list)
    for n in all_names:
        m = re.fullmatch(r"op_([a-z0-9]+)_(\d+_\d+)", n)
        if m:
            ops[m.group(1)].append(m.group(2))
    db["operators"] = {k: sorted(v) for k, v in sorted(ops.items())}
    Path(out).write_text(json.dumps(db, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(db['weapons'])} weapons, {len(db['camos'])} camos, {len(db['operators'])} operators")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
