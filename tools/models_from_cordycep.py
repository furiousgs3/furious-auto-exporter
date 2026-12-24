"""Adds what only the loaded game knows to data/mw7_names.json: weapon blueprints and character models.

Usage: python tools/models_from_cordycep.py <xmodels.txt> [data/mw7_names.json]

xmodels.txt is the list of XModel names read from a running Cordycep (pool 8) with
probe/fae_probe_names2.py after `loadall`. Names look like:
  att_rex_vm_ar_mike4_barhvy_v08                              blueprint part with its own model
  att_rex_vm_ar_mike4_mag_v01::att_rex_vm_ar_mike4_mag_v0     blueprint part that reuses another model
  rex_body_mp_blackwell_2_1 / rex_head_mp_blackwell_2_1_high / rex_vm_arms_mp_blackwell_2_1
"""
import time, json, re, sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_name_db import SLOTS, PREFIXES  # noqa: E402

PREFIXES = PREFIXES + [("carryhandle", "optic")]
VERSION = re.compile(r"_(v\d+)$")


def slot_of(part):
    head = part.split("_")[0]
    return SLOTS.get(head) or next((v for k, v in PREFIXES if head.startswith(k)), "other")


def weapon_models(names, weapons):
    """Returns {codename: {"parts": {slot: [base parts]}, "blueprints": {vNN: {slot: model suffix}}}}."""
    out = {}
    for code in weapons:
        pre = f"att_rex_vm_{code}_"
        bps, parts = defaultdict(dict), defaultdict(set)
        for n in names:
            if not n.startswith(pre):
                continue
            own, _, target = n.partition("::")
            part = own[len(pre):]
            m = VERSION.search(part)
            if not m:
                continue
            base, ver = part[:m.start()], m.group(1)
            slot = slot_of(base)
            if slot == "other":
                continue
            if ver == "v0":
                parts[slot].add(base)
                continue
            model = part
            if target:
                if not target.startswith(pre):
                    continue                      # world model alias, the viewmodel one is listed too
                model = target[len(pre):]
                # a blueprint stock may point at every stock; keep the one with its own base
                old = bps[ver].get(slot)
                if old and VERSION.sub("", old) == base:
                    continue
            bps[ver][slot] = model
        out[code] = {"parts": {k: sorted(v) for k, v in parts.items()},
                     "blueprints": {v: dict(sorted(s.items())) for v, s in sorted(bps.items(), key=lambda x: int(x[0][1:]))}}
    return out


def op_name(code):
    special = {"ctsfo": "CTSFO", "sas": "SAS", "uctf": "UCTF", "nk_boss": "NK Boss"}
    if code in special:
        return special[code]
    code = re.sub(r"^[mf]_", "", code)
    code = code.replace("milsim_", "Milsim ").replace("cdl_", "CDL ")
    upper = {"us", "sf", "fr", "sk", "ct", "ksk", "ksm", "sas", "g2", "koi"}
    return " ".join(w.upper() if w.lower() in upper else w if w[:1].isupper() else w.title()
                    for w in code.replace("_", " ").split())


def characters(names):
    s = set(names)
    ops = defaultdict(dict)
    for n in sorted(s):
        if not n.startswith("rex_body_mp_") or n.endswith("_fe"):
            continue
        rest = n[len("rex_body_mp_"):]
        m = re.fullmatch(r"(.+?)_(\d+_\d+)", rest) or re.fullmatch(r"(cdl_[a-z0-9]+)_(.+)", rest)
        op, skin = (m.group(1), m.group(2)) if m else (rest, "default")
        stem = f"{op}_{skin}" if m else op
        heads = [f"rex_head_mp_{stem}{x}" for x in ("_high", "_base", "", "_high_fe")] + \
                [f"rex_head_mp_{op}{x}" for x in ("_high", "_base", "_high_fe")]
        head = next((h for h in heads if h in s), None)
        arms = f"rex_vm_arms_mp_{stem}"
        legs = f"rex_viewlegs_mp_{stem}"
        ops[op][skin] = {k: v for k, v in (("body", n), ("head", head),
                                           ("arms", arms if arms in s else None),
                                           ("legs", legs if legs in s else None)) if v}
    return {op: {"name": op_name(op), "skins": skins} for op, skins in sorted(ops.items())}


def main(xmodels, out="data/mw7_names.json"):
    names = [l.strip() for l in Path(xmodels).read_text(encoding="utf-8").splitlines() if l.strip()]
    db = json.loads(Path(out).read_text(encoding="utf-8"))
    wm = weapon_models(names, db["weapons"])
    for code, info in wm.items():
        w = db["weapons"][code]
        for slot, parts in info["parts"].items():
            have = w["attachments"].setdefault(slot, [])
            have.extend(p for p in parts if p not in have)
            have.sort()
        w["blueprint_parts"] = info["blueprints"]
        w["blueprints"] = sorted(set(w.get("blueprints", [])) | set(info["blueprints"]), key=lambda v: int(v[1:]))
    db["characters"] = characters(names)
    db["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())   # lets launchers pick it up
    Path(out).write_text(json.dumps(db, indent=2, ensure_ascii=False), encoding="utf-8")
    nb = sum(len(i["blueprints"]) for i in wm.values())
    ns = sum(len(o["skins"]) for o in db["characters"].values())
    print(f"{nb} blueprints on {sum(1 for i in wm.values() if i['blueprints'])} weapons, "
          f"{len(db['characters'])} characters with {ns} skins")


if __name__ == "__main__":
    main(*sys.argv[1:])
