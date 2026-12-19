"""Adds real weapon names to mw7_names.json by searching each codename on the fandom wiki.
Usage: python wiki_names.py <mw7_names.json>
"""
import json, sys, time, urllib.parse, urllib.request
API = "https://callofduty.fandom.com/api.php"
UA = {"User-Agent": "FuriousAutoExporter/0.1"}

def get(params):
    url = API + "?" + urllib.parse.urlencode({**params, "format": "json"})
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.load(r)

def wikitext(title):
    d = get({"action": "parse", "page": title, "prop": "wikitext", "redirects": 1})
    return d.get("parse", {}).get("wikitext", {}).get("*", "")

def main(path):
    db = json.load(open(path, encoding="utf-8"))
    for code, w in db["weapons"].items():
        hits = get({"action": "query", "list": "search", "srsearch": f'"{code}"', "srlimit": 10})["query"]["search"]
        cands = []
        for h in hits:
            t = h["title"]
            if "/" in t:  # subpages (Gallery, Camos...)
                continue
            txt = wikitext(t)
            if code in txt:
                score = sum(k in txt for k in ("Modern Warfare 4", "MW4", "Call of Duty: Modern Warfare 4"))
                cands.append((score, h["size"], t))
            time.sleep(0.3)
        cands.sort(reverse=True)
        w["name"] = cands[0][2] if cands else None
        w["wiki_candidates"] = [c[2] for c in cands]
        print(code, "->", w["name"], [c[2] for c in cands[1:]])
    json.dump(db, open(path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

if __name__ == "__main__":
    main(sys.argv[1])
