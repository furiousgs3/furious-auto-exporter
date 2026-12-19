"""Command line. With no command it opens the launcher window.

  python -m fae                      # launcher window
  python -m fae send model.cast      # send a model to the linked Blender

  python -m fae search nightshade
  python -m fae cordycep             # start Cordycep and load the common files
  python -m fae prepare nightshade   # Cordycep + open Saluki with the search copied, wait for the .cast files
  python -m fae pick nightshade      # choose one part per slot (prints what to export in Saluki)
  python -m fae merge <folder>       # merge every exported part in a folder into one .cast
"""
import argparse, sys
from pathlib import Path
from .config import Config
from .names import NameDB

def cmd_search(a, cfg):
    for w in NameDB().search(" ".join(a.text)):
        print(f"\n{w.get('name') or '(no name)'}  [{w['codename']}]  {w['class']}")
        print(f"  Saluki search: {w['viewmodel_prefix']}")
        for slot, parts in w["attachments"].items():
            print(f"  {slot:12} {', '.join(parts)}")
        if w["blueprints"]:
            print(f"  blueprints   {', '.join(w['blueprints'])}")

def start_cordycep(cfg):
    from .cordycep import CordycepSession
    s = CordycepSession(cfg.cordycep_dir, on_output=lambda l: print("  cordycep>", l))
    print("Starting Cordycep (this can take a while)...")
    s.start(cfg.handler, cfg.game_dir, cfg.locale_prefix)
    for pat in cfg.extra_load_patterns:
        s.load_wildcard(pat)
    print("Cordycep ready.")
    return s

def cmd_cordycep(a, cfg):
    s = start_cordycep(cfg)
    input("Cordycep is loaded. Press Enter to close it...")
    s.close()

def pick_parts(w):
    """Asks for one part per slot. Returns {slot: part} (receiver first)."""
    chosen = {}
    slots = sorted(w["attachments"], key=lambda s: (s != "receiver", s))
    for slot in slots:
        options = w["attachments"][slot]
        if slot == "other":
            continue
        if len(options) == 1:
            chosen[slot] = options[0]
            continue
        print(f"\n{slot}:")
        print("   0) none")
        for i, part in enumerate(options, 1):
            print(f"  {i:2}) {part}")
        while True:
            ans = input(f"  pick {slot} [1]: ").strip() or "1"
            if ans.isdigit() and 0 <= int(ans) <= len(options):
                break
        if int(ans):
            chosen[slot] = options[int(ans) - 1]
    return chosen

def cmd_pick(a, cfg):
    w = NameDB().get(" ".join(a.weapon))
    if not w:
        sys.exit("Weapon not found (or more than one match). Try: python -m fae search <text>")
    chosen = pick_parts(w)
    print(f"\nExport these models in Saluki ({w.get('name')}):")
    for slot, part in chosen.items():
        print(f"  {slot:12} att_rex_vm_{w['codename']}_{part}_v...")
    return chosen

def merge_files(files, out=None):
    from .merge import merge_parts
    files = [str(f) for f in files]
    if out is None:
        rec = next((f for f in files if "_rec" in Path(f).name), files[0])
        out = Path(rec).parent.parent / (Path(rec).parent.name.replace("_rec", "") + "_merged.cast")
    rep = merge_parts(files, out)
    print(f"\nMerged {len(rep['attached'])} parts -> {out}")
    print(f"  {rep['meshes']} meshes, {rep['bones']} bones, {rep['materials']} materials")
    for name, tag in rep["skipped"]:
        print(f"  WARNING: {name} has no tag to plug into ({tag}); left at the origin")
    return out

def cmd_merge(a, cfg):
    folder = Path(a.folder)
    files = [f for f in folder.rglob("*.cast") if not f.name.endswith("_merged.cast")]
    if a.lod0:
        files = [f for f in files if "LOD0" in f.name] or files
    if not files:
        sys.exit(f"No .cast files in {folder}")
    merge_files(files, Path(a.out) if a.out else folder / (folder.name.replace(" ", "_") + "_merged.cast"))

def cmd_prepare(a, cfg):
    from . import saluki
    w = NameDB().get(" ".join(a.weapon))
    if not w:
        sys.exit("Weapon not found (or more than one match). Try: python -m fae search <text>")
    s = start_cordycep(cfg)
    try:
        query = w["viewmodel_prefix"]
        saluki.copy_to_clipboard(query)
        before = saluki.snapshot(cfg.saluki_export_dir)
        saluki.open_saluki(cfg.saluki_exe)
        print(f"\nSaluki is open. Paste (Ctrl+V) into the search box: {query}")
        print("Select the parts you want and click Export. Waiting for the .cast files...")
        files = saluki.wait_for_new_casts(cfg.saluki_export_dir, before, expected=a.parts,
                                          on_found=lambda p: print("  new:", p))
        print(f"\nDone: {len(files)} .cast files exported.")
        if files and not a.no_merge:
            merge_files(files)
    finally:
        s.close()

def cmd_blender(a, cfg):
    from fae import blender
    if a.action == "zip":
        print(blender.build_zip(Path(a.out or "dist")))
        return
    found = [(a.exe, blender.version_of(a.exe))] if a.exe else blender.find_blenders()
    if not found:
        print("No Blender found. Pass its path with --exe.")
        return
    for exe, ver in found:
        tag = ".".join(map(str, ver)) or "?"
        ok_ver = ver[:2] >= blender.MIN_VERSION
        if a.action == "list":
            print(f"Blender {tag}: {exe}" + ("" if ok_ver else "  (too old, needs 4.2+)"))
            continue
        if not ok_ver:
            print(f"Skipping Blender {tag} (needs 4.2+): {exe}")
            continue
        ok, out = blender.install_addon(exe)
        print(f"{'Installed' if ok else 'FAILED'} in Blender {tag}: {exe}")
        if not ok:
            print(out)


def main(argv=None):
    p = argparse.ArgumentParser(prog="fae", description="Furious Auto Exporter")
    sub = p.add_subparsers(dest="cmd")
    g = sub.add_parser("gui", help="open the launcher window (default)")
    g.set_defaults(f=lambda a, cfg: sys.exit(__import__("fae.gui.main", fromlist=["run"]).run()))
    sd = sub.add_parser("send", help="send a .cast to the Blender that has the add-on open")
    sd.add_argument("path"); sd.add_argument("--camo")
    sd.set_defaults(f=lambda a, cfg: print(__import__("fae.link", fromlist=["send_model"]).send_model(a.path, a.camo)))
    b = sub.add_parser("search", help="find a weapon by real name or codename")
    b.add_argument("text", nargs="+"); b.set_defaults(f=cmd_search)
    c = sub.add_parser("cordycep", help="start Cordycep and load the common files")
    c.set_defaults(f=cmd_cordycep)
    r = sub.add_parser("prepare", help="load Cordycep, open Saluki and collect the exported parts")
    r.add_argument("weapon", nargs="+")
    r.add_argument("--parts", type=int, default=5, help="how many .cast files to wait for (default 5)")
    r.add_argument("--no-merge", action="store_true", help="do not merge the parts at the end")
    r.set_defaults(f=cmd_prepare)
    k = sub.add_parser("pick", help="choose one part per slot for a weapon")
    k.add_argument("weapon", nargs="+"); k.set_defaults(f=cmd_pick)
    m = sub.add_parser("merge", help="merge exported parts into one .cast")
    m.add_argument("folder"); m.add_argument("--out")
    m.add_argument("--all-lods", dest="lod0", action="store_false", help="also use LOD1+ files")
    m.set_defaults(f=cmd_merge)
    bl = sub.add_parser("blender", help="find Blender and install the FAE add-on")
    bl.add_argument("action", choices=["list", "install", "zip"])
    bl.add_argument("--exe", help="path to blender.exe (default: search)")
    bl.add_argument("--out", help="zip: output folder (default dist)")
    bl.set_defaults(f=cmd_blender)
    a = p.parse_args(argv)
    if not a.cmd:
        a = p.parse_args(["gui"])
    a.f(a, Config.load())

if __name__ == "__main__":
    main()
