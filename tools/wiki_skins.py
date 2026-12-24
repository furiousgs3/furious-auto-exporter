"""Adds real skin and blueprint names (and rarities) from the Call of Duty fandom wiki.

Usage: python tools/wiki_skins.py [data/mw7_names.json]

Operator pages list each skin with its game code (blackwell_2_1 -> "Ozone"), weapon pages list
blueprints with their version (v08 -> "Burning Circuity"). Characters are regrouped by the
operator who wears them: a skin can use another model line (Blackwell's "Cold Turkey" is
milsim_us_sf_2_1). Run after models_from_cordycep.py.
"""
import time, json, re, sys, urllib.parse, urllib.request
from pathlib import Path

API = "https://callofduty.fandom.com/api.php"
SKIN_ROW = re.compile(r'\|style="text-align:center"\|([^\n<]+)<br><small><tt>([a-z0-9_]+)</tt></small>\s*\n'
                      r'\|[^\n]*\{\{Rarity\|([^|}]+)[^\n]*\n\|\[\[File:([^|\]]+)')
BP_ROW = re.compile(r'\|style="text-align:center"\|([^\n<]+)<br><small><tt>(v\d+)</tt></small>\s*\n'
                    r'\|\[\[File:([^|\]]+)[^\n]*\n\|[^\n]*\{\{Rarity\|([^|}]+)')
SHORT = {"Simon \"Ghost\" Riley (Reboot)": "Ghost", "John Price (Reboot)": "Price", "Cho \"Chow\" Han": "Chow",
         "Kwon \"Kal\" Hae-Soo": "Kal", "Zhiqiang \"Zimo\" Huang": "Zimo", "Coffey (Modern Warfare 4)": "Coffey",
         "Hunter Killer (operator)": "Hunter Killer", "SAS (operator)": "SAS", "Joseph Dunn": "Dunn",
         "Kyle Carpenter": "Carpenter", "Luca Marchand": "Luca", "Park Hyun-Jun": "Park",
         "So Jae-Woo": "Jae", "Valeria Garza": "Valeria", "Reginald West": "West"}


def _get(params):
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(dict(params, format="json")),
                                 headers={"User-Agent": "FuriousAutoExporter/0.1"})
    return json.load(urllib.request.urlopen(req, timeout=30))


def wikitext(title):
    try:
        return _get({"action": "parse", "prop": "wikitext", "redirects": 1, "page": title})["parse"]["wikitext"]["*"]
    except Exception:
        return ""


def clean(name):
    return re.sub(r"\[\[File:[^\]]*\]\]", "", name).strip()


def operators():
    members = _get({"action": "query", "list": "categorymembers", "cmlimit": 500,
                    "cmtitle": "Category:Call of Duty: Modern Warfare 4 Operators"})["query"]["categorymembers"]
    for m in members:
        yield m["title"], SKIN_ROW.findall(wikitext(m["title"]))


def regroup(characters, wiki_ops):
    """characters: {model_op: {"skins": {"2_1": models}}} -> {operator: {"name", "skins": {code: ...}}}."""
    models = {f"{op}_{sk}": (op, m) for op, info in characters.items() for sk, m in info["skins"].items()}
    out, used = {}, set()
    for title, rows in wiki_ops:
        skins = {}
        for name, code, rarity, image in rows:
            key = next((k for k in (code, "milsim_" + code) if k in models), None)
            if not key or key in used:
                continue
            used.add(key)
            op, m = models[key]
            skins[key] = dict(m, name=clean(name), rarity=rarity.strip(), model_op=op, wiki_image=image.strip())
        if skins:
            slug = re.sub(r"[^a-z0-9]+", "_", SHORT.get(title, title).lower()).strip("_")
            out[slug] = {"name": SHORT.get(title, title), "wiki": title, "skins": skins}
    for op, info in characters.items():          # skins the wiki doesn't list yet (CDL kits...)
        rest = {f"{op}_{sk}": dict(m, model_op=op) for sk, m in info["skins"].items() if f"{op}_{sk}" not in used}
        if rest:
            slot = out.setdefault(op, {"name": info["name"], "skins": {}})
            slot["skins"].update(rest)
    return out


def main(path="data/mw7_names.json"):
    db = json.loads(Path(path).read_text(encoding="utf-8"))
    if any("model_op" in s for o in db["characters"].values() for s in o["skins"].values()):
        sys.exit("characters are already regrouped: run models_from_cordycep.py first")
    db["characters"] = regroup(db["characters"], list(operators()))
    n = 0
    for code, w in db["weapons"].items():
        if not w.get("name"):
            continue
        for t in dict.fromkeys([f"{w['name']} (Modern Warfare 4)"] + list(w.get("wiki_candidates") or []) + [w["name"]]):
            txt = wikitext(t)
            if "MW4" in txt and "==Blueprints" in txt:
                seg = txt[txt.find("==Blueprints"):]
                names = {v: {"name": clean(nm), "rarity": r.strip(), "wiki_image": img.strip()}
                         for nm, v, img, r in BP_ROW.findall(seg)}
                if names:
                    w["blueprint_names"] = names
                    n += len(names)
                break
    db["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())   # lets launchers pick it up
    Path(path).write_text(json.dumps(db, indent=2, ensure_ascii=False), encoding="utf-8")
    named = sum(1 for o in db["characters"].values() for s in o["skins"].values() if s.get("name"))
    print(f"{len(db['characters'])} operators, {named} named skins, {n} named blueprints")


if __name__ == "__main__":
    main(*sys.argv[1:])
