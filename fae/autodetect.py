"""Notices what you export in Saluki on your own (outside a launcher export) and sorts it:
weapon parts are merged into one model, a skin's body / head / arms go together, animations
become Studio poses. The GUI then sends models to Blender by itself."""
import re
from pathlib import Path

_PART = re.compile(r"^att_rex_vm_([a-z]+)_([a-z0-9]+)_(.+?)_v(\d+)")
_CHAR = re.compile(r"^rex_(body|head|vm_arms)_(?:mp_|sp_)?(.+?)(?:_base|_high|_fe)?$")


def model_name(path):
    """The Saluki model a .cast belongs to: its folder (Saluki puts each model in its own)."""
    p = Path(path)
    name = p.parent.name if p.parent.name.lower() not in ("models", "animations") else p.stem
    return re.sub(r"_lod\d+$", "", name.lower())


def _lod0(paths):
    """One file per model, the LOD0 when the model has LODs."""
    best = {}
    for p in map(Path, paths):
        key = (p.parent, model_name(p))
        lod = re.search(r"_lod(\d+)$", p.stem.lower())
        rank = int(lod.group(1)) if lod else 0
        if key not in best or rank < best[key][0]:
            best[key] = (rank, p)
    return [p for _r, p in best.values()]


def classify(paths):
    """{"weapons": {codename: [part files]}, "characters": {skin: [files]}, "animations": [...],
    "other": [...]} for a batch of new .cast files."""
    out = {"weapons": {}, "characters": {}, "animations": [], "other": []}
    for p in map(Path, paths):
        if "merged" in (s.lower() for s in p.parts[-3:-1]):
            continue                                   # the launcher's own output
        if "animations" in (s.lower() for s in p.parts[-3:-1]):
            out["animations"].append(p)
    rest = [p for p in map(Path, paths) if p not in out["animations"]
            and "merged" not in (s.lower() for s in p.parts[-3:-1])]
    for p in _lod0(rest):
        name = model_name(p)
        m = _PART.match(name)
        if m:
            out["weapons"].setdefault(f"{m.group(1)}_{m.group(2)}", []).append(p)
            continue
        m = _CHAR.match(name)
        if m:
            out["characters"].setdefault(m.group(2), []).append(p)
            continue
        out["other"].append(p)
    return out


def split_versions(parts):
    """{"" : base parts, "v09": blueprint 9's parts} from a batch of one weapon's parts."""
    out = {}
    for p in parts:
        m = _PART.match(model_name(p).split("_att_rex_")[0])
        v = int(m.group(4)) if m else 0
        out.setdefault(f"v{v:02d}" if v else "", []).append(p)
    return out


def split_part(path):
    """(codename, part, version) of a weapon part file, or None: ("sm_fmgolf", "rec", "v02")."""
    m = _PART.match(model_name(path).split("_att_rex_")[0])
    return (f"{m.group(1)}_{m.group(2)}", m.group(3), "v" + m.group(4)) if m else None


def one_per_slot(parts, weapon):
    """One part per slot, the plainest one (rec, mag, stock...), so a batch with every variant of a
    weapon doesn't end up stacked in one model. Extras (a lens on a guard) stay with their part."""
    from .names import slot_of
    from .partnames import WHOLE
    slots = {p: s for s, ps in (weapon.get("attachments") or {}).items() for p in ps}
    code = {p: (split_part(p) or ("", model_name(p), ""))[1] for p in parts}
    kits = {c.split("_", 1)[1] for c in code.values() if c.startswith("rec_")}
    best, extras = {}, []

    def rank(p):                                 # the weapon's standard part, then the shortest name
        c = code[p]
        return any(c.endswith("_" + k) for k in kits), not WHOLE.get(c, "").startswith("Standard"), len(c), c
    for p in sorted(parts, key=rank):
        slot = slots.get(code[p]) or slot_of(code[p])
        if slot == "other":
            extras.append(p)
        else:
            best.setdefault(slot, p)
    rec = code.get(best.get("receiver"), "rec")
    if not rec.startswith("rec_"):               # conversion kit parts only fit the kit's receiver
        best = {s: p for s, p in best.items() if not any(code[p].endswith("_" + k) for k in kits)}
    keep = list(best.values())
    mains = [p for p in parts if p not in extras]
    for p in extras:                             # guard_tac_lens goes with guard_tac, not with guard
        owners = [m for m in mains if code[p].startswith(code[m] + "_")]
        if owners and max(owners, key=lambda m: len(code[m])) in best.values():
            keep.append(p)
    return keep


def skin_rest(skin, op_name):
    """The skin's own part of its code: ("cdl_thieves_male_home", "CDL Thieves") -> "Male Home"."""
    op = re.sub(r"[^a-z0-9]+", "_", op_name.lower()).strip("_")
    rest = skin[len(op):] if skin.startswith(op + "_") else skin
    return rest.strip("_").replace("_", " ").title()


def receiver_for(models_dir, codename, have, bp=""):
    """When a batch of parts has no receiver, the newest receiver already exported for that weapon
    (in any sub folder; the blueprint's own receiver first)."""
    if any("_rec" in model_name(p) for p in have):
        return None
    root = Path(models_dir)
    recs = [p for p in root.glob(f"**/att_rex_vm_{codename}_rec*/*.cast") if p.is_file()] if root.is_dir() else []
    recs = _lod0(recs)
    if not recs:
        return None
    own = [p for p in recs if bp and model_name(p).split("_att_rex_")[0].endswith("_" + bp)]
    base = [p for p in recs if model_name(p).split("_att_rex_")[0].endswith("_v0")]
    pick = own or base or recs
    return max(pick, key=lambda p: p.stat().st_mtime)


def skin_label(skin):
    """dallas_6_1 -> Dallas 6_1 (until the name data knows better)."""
    op, _, rest = skin.partition("_")
    return (op.capitalize() + (" " + rest if rest else "")).strip()


def skin_names(names, parts):
    """(operator, skin) from the name data for a skin's exported models, or None."""
    want = {model_name(p) for p in parts}
    for op in ((names.data or {}).get("characters") or {}).values():
        for skin in (op.get("skins") or {}).values():
            models = {str(skin.get(k) or "").lower() for k in ("body", "head", "arms")}
            if want & models:
                return op.get("name", ""), skin.get("name", "")
    return None
