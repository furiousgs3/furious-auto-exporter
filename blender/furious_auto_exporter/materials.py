"""Finds the textures of each Saluki material and builds a PBR shader for it.

Saluki writes, next to every exported part, `_mat_info/<material>.txt` with the
material's texture list as `semantic,image_name`. For MW4 (mw7) weapons:
  47 -> albedo (RGB color, A = metal mask)
  48 -> packed NOG (R = gloss, G = normal X, B = occlusion, A = normal Y)
  61 / 71 -> camo blend masks (lbm1 / lbm2), used later for camos
"""
import os

SEMANTICS = {"47": "albedo", "48": "nog", "61": "lbm1", "71": "lbm2", "a": "damage", "12": "decal",
             "4a": "opacity", "4e": "sss", "57": "layer_color", "5a": "layer_mask"}
# Character print layers (CDL team logos on vests): 57 = the print's color, 5a = where it goes, both on
# the second UV map. Velcro and shirts use 57/5a too, as tiling fabric under a 61 region mask: those
# have a real 61 image (read as lbm1), so a print is only a 57 + 5a pair without one.
# Characters (heads, from rex_head_mp_dallas_1_1):
#   4a -> grayscale opacity (hair cards, eyebrows, eyelashes); on eyes it is the iris mask
#   4e -> skin scatter color (red, alpha = amount); on hair cards it repeats the albedo
#   the head albedo's alpha is not metal (skin is never metallic)


def kind_of(name):
    """weapon | skin | hair | eye | wet | glass | trans: picks the shader recipe for a material."""
    n = name.lower().replace("\\", "/").split("/")[-1]
    if any(k in n for k in ("haircard", "eyebrow", "eyelash", "beard", "stubble", "_hair")):
        return "hair"
    if "meniscus" in n or "tearline" in n or "eye_wet" in n:
        return "wet"
    if n.endswith("_eyes") or "_eye_" in n or n.endswith("_eye"):
        return "eye"
    if "glass" in n or "lens" in n or "visor" in n:
        return "glass"
    if "_trans" in n:               # smoked see-through weapon parts (mag_9p_trans): opacity in 4e's alpha
        return "trans"
    if (n.startswith(("rex_head_", "rex_arms_", "base_male_arm", "base_female_arm")) or "_skin" in n
            or "inside_mouth" in n or "teeth" in n):
        return "skin"
    return "weapon"



def _mat_info_path(albedo_path, material_name):
    """<part>/_images/<...>/img.png -> <part>/_mat_info/<material>.txt"""
    p = albedo_path.replace("\\", "/")
    idx = p.rfind("/_images/")
    if idx < 0:
        return None
    short = material_name.replace("\\", "/").split("/")[-1]
    return p[:idx] + "/_mat_info/" + short + ".txt"


def read_mat_info(path):
    out = {}
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if "," not in line or line.startswith("semantic"):
                    continue
                sem, img = line.strip().split(",", 1)
                key = SEMANTICS.get(sem.replace("unk_semantic_", ""))
                if key:
                    out[key] = img
    except OSError:
        pass
    return out


def _positional_fallback(mat, files, base, entry):
    """Without _mat_info, use the slot layout Saluki writes for MW4 weapon materials:
    the slot right after "albedo" is the packed NOG, and extra27 / extra38 are lbm1 / lbm2."""
    keys = list(mat.props.keys())

    def path_of(key):
        prop = mat.props.get(key)
        p = files.get(prop.values[0]) if prop is not None else None
        if not p or os.path.basename(p).startswith("$"):
            return None
        return os.path.normpath(os.path.join(base, p.replace("\\", "/")))

    if "nog" not in entry and "albedo" in keys:
        i = keys.index("albedo")
        if i + 1 < len(keys):
            p = path_of(keys[i + 1])
            if p:
                entry["nog"] = p
    if "extra40" in keys:
        for key, slot in (("lbm1", "extra27"), ("lbm2", "extra38")):
            if key not in entry:
                p = path_of(slot)
                if p:
                    entry[key] = p


def texture_sets(cast_path, castfile):
    """Returns {material name: {"albedo": abs path, "nog": abs path, ...}} for a .cast file."""
    base = os.path.dirname(os.path.abspath(cast_path))
    sets = {}
    for root in castfile.load(cast_path):
        for model in root.of(castfile.Id.MODEL):
            for mat in model.of(castfile.Id.MATERIAL):
                name = mat.get("n")
                files = {f.hash: f.get("p") for f in mat.children if f.id == castfile.Id.FILE}
                albedo = files.get(mat.get("albedo"))
                if not albedo:
                    continue
                albedo_abs = os.path.normpath(os.path.join(base, albedo.replace("\\", "/")))
                folder = os.path.dirname(albedo_abs)
                entry = {"albedo": albedo_abs}
                # Image names referenced by the material itself, without extension.
                by_name = {}
                for p in files.values():
                    if p:
                        ap = os.path.normpath(os.path.join(base, p.replace("\\", "/")))
                        by_name[os.path.splitext(os.path.basename(ap))[0].lower()] = ap
                info = read_mat_info(_mat_info_path(albedo_abs, name) or "")
                for key, img in info.items():
                    if key == "albedo" or img.startswith("$"):
                        continue
                    if img.lower() in by_name:
                        entry[key] = by_name[img.lower()]
                        continue
                    candidate = os.path.join(folder, img + ".png")
                    if os.path.isfile(candidate):
                        entry[key] = candidate
                if "nog" not in entry or "lbm1" not in entry:
                    _positional_fallback(mat, files, base, entry)
                entry["kind"] = kind_of(name)
                sets[name] = entry
    return sets
