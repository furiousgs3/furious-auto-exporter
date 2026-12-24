"""Adds real camo names from the Call of Duty fandom wiki to the name database.

Usage: python tools/wiki_camos.py <folder with ui_rex_icon_camo_base_*.png> [data/mw7_names.json]

The game's camo icons (ui_rex_icon_camo_base_a_01, exported with Saluki) belong 1:1 to the camo
folders (rex_camo_base_a_01). The wiki's camo page has the names, the weapon that unlocks each
camo and the icon file, but no game codes. The wiki's icon files are the game's icons uploaded
unchanged, so an exact byte-size match links a wiki name to a game camo.
"""
import time, json, re, sys
from pathlib import Path
from wiki_skins import _get, wikitext

PAGE = "Weapon Camouflage/Call of Duty: Modern Warfare 4"
# "Special" camos: [[File:X|120px]]<br>Name<br><small>[[Weapon]]</small>
CELL = re.compile(r"\[\[File:([^|\]]+)[^\]]*\]\]<br>([^<\n]+)<br><small>\[\[([^\]|]+)")
# table rows: |Name \n |style...|[[File:X
ROW = re.compile(r"^\|+([^|\n{}=!][^|\n]*)\n\|[^\n]*\[\[File:([^|\]]+)", re.M)
# f_01..f_05: solid colours (tiny icons, not on the wiki under these files); checked by their colour
SOLIDS = {"f_01": "Green", "f_02": "Red", "f_03": "Cyan", "f_04": "White", "f_05": "Yellow"}


def wiki_camos():
    text = wikitext(PAGE)
    ents = {f.strip(): (n.strip(), w.strip()) for f, n, w in CELL.findall(text)}
    for n, f in ROW.findall(text):
        ents.setdefault(f.strip(), (n.strip(), ""))
    sizes, files = {}, list(ents)
    for i in range(0, len(files), 50):
        q = _get({"action": "query", "prop": "imageinfo", "iiprop": "size",
                  "titles": "|".join("File:" + f for f in files[i:i + 50])})["query"]["pages"]
        for p in q.values():
            if p.get("imageinfo"):
                sizes[p["title"][5:]] = p["imageinfo"][0]["size"]
    return ents, sizes


def main(images, db="data/mw7_names.json"):
    game = {}
    for p in Path(images).glob("ui_rex_icon_camo_base_*.png"):
        game.setdefault(p.stat().st_size, []).append(p.stem[len("ui_rex_icon_camo_"):])
    ents, sizes = wiki_camos()
    out = {}
    for f, size in sizes.items():
        keys = game.get(size, [])
        if len(keys) == 1:
            name, weapon = ents[f]
            out["rex_camo_" + keys[0]] = {"name": name, "weapon": weapon, "wiki_image": f}
    for k, name in SOLIDS.items():
        out.setdefault(f"rex_camo_base_{k}", {"name": name, "weapon": "", "wiki_image": ""})
    data = json.loads(Path(db).read_text(encoding="utf-8"))
    data["camo_names"] = dict(sorted(out.items()))
    data["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())   # lets launchers pick it up
    Path(db).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    # the Blender add-on's Apply Camo list uses the same names
    addon = Path(__file__).resolve().parent.parent / "blender" / "furious_auto_exporter" / "camo_names.json"
    names = json.loads(addon.read_text(encoding="utf-8"))
    names.update({k: v["name"] for k, v in out.items()})
    addon.write_text(json.dumps(dict(sorted(names.items())), indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(out)} camos named")


if __name__ == "__main__":
    main(*sys.argv[1:])
