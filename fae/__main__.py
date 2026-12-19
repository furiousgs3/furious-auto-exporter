"""Test command line (the GUI comes later).

  python -m fae search nightshade
  python -m fae cordycep             # start Cordycep and load the common files
  python -m fae prepare nightshade   # Cordycep + open Saluki with the search copied, wait for the .cast files
"""
import argparse, sys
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
    finally:
        s.close()

def main(argv=None):
    p = argparse.ArgumentParser(prog="fae", description="Furious Auto Exporter")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("search", help="find a weapon by real name or codename")
    b.add_argument("text", nargs="+"); b.set_defaults(f=cmd_search)
    c = sub.add_parser("cordycep", help="start Cordycep and load the common files")
    c.set_defaults(f=cmd_cordycep)
    r = sub.add_parser("prepare", help="load Cordycep, open Saluki and collect the exported parts")
    r.add_argument("weapon", nargs="+")
    r.add_argument("--parts", type=int, default=5, help="how many .cast files to wait for (default 5)")
    r.set_defaults(f=cmd_prepare)
    a = p.parse_args(argv)
    a.f(a, Config.load())

if __name__ == "__main__":
    main()
