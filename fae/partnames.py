"""Readable labels for attachment codes ("barhvy" -> "Heavy Barrel", "stock_no" -> "No Stock")."""
import re

# whole codes that read badly when split into words
WHOLE = {
    "rec": "Standard", "barrel": "Standard Barrel", "mag": "Standard Mag", "stock": "Standard Stock",
    "pgrip": "Standard Grip", "stock_no": "No Stock", "trig": "Standard Trigger", "bolt": "Standard Bolt",
    "irons": "Iron Sights", "drummag": "Drum Mag", "xmag": "Extended Mag", "smag": "Small Mag",
    "xsmag": "Extended Small Mag", "ubgl": "Underbarrel Launcher", "ubsh": "Underbarrel Shotgun",
    "ubgrp": "Underbarrel Grip", "holo": "Holographic Sight", "bar_sil": "Suppressed Barrel",
    "barsil": "Suppressed Barrel", "sil": "Suppressor",
}

# word pieces, applied after splitting glued codes like "barhvyshort"
WORDS = {
    "bar": "Barrel", "barrel": "Barrel", "xsmag": "Extended Small Mag", "hvy": "Heavy", "lgt": "Light", "light": "Light", "lng": "Long", "long": "Long",
    "sht": "Short", "short": "Short", "mag": "Mag", "xmag": "Extended Mag", "smag": "Small Mag",
    "drum": "Drum", "stock": "Stock", "stk": "Stock", "pgrip": "Grip", "grip": "Grip", "ass": "Assault",
    "tac": "Tactical", "aim": "Aim", "ske": "Skeleton", "skel": "Skeleton", "snp": "Sniper", "sn": "Sniper",
    "erg": "Ergonomic", "ergo": "Ergonomic", "no": "No", "rec": "Receiver", "sil": "Suppressor",
    "suppressor": "Suppressor", "comp": "Compensator", "bal": "Balanced", "hoz": "Horizontal",
    "vert": "Vertical", "flash": "Flash Hider", "brake": "Muzzle Brake", "choke": "Choke", "trig": "Trigger",
    "trigger": "Trigger", "hair": "Hair", "bolt": "Bolt", "comb": "Comb", "bipod": "Bipod", "bip": "Bipod",
    "guard": "Guard", "laser": "Laser", "scope": "Scope", "sight": "Sight", "rearsight": "Rear Sight",
    "irons": "Irons", "apex": "Apex", "brkn": "Broken", "bull": "Bull", "lrg": "Large", "emp": "Empty",
    "breach": "Breacher", "breacher": "Breacher", "cyl": "Cylinder", "cylinder": "Cylinder",
    "hammer": "Hammer", "fan": "Fan", "quad": "Quad", "ammo": "Ammo", "alt": "Alt", "bayonet": "Bayonet",
    "knife": "Knife", "knives": "Knives", "scout": "Scout", "saw": "Saw", "chainsaw": "Chainsaw",
    "topload": "Top Load", "akimbo": "Akimbo", "ads": "ADS", "hip": "Hip", "fmagwell": "Flared Magwell",
    "quiver": "Quiver", "sp": "SP", "flashlgt": "Flashlight", "ubgrp": "Underbarrel Grip",
}

# glued prefixes we split off: "barhvyshort" -> bar hvy short
GLUE = sorted(["bar", "lrg", "stock", "pgrip", "comp", "hvy", "lgt", "lng", "long", "short", "sht", "light",
               "ass", "aim", "ske", "sn", "tac", "sil", "bal", "hoz", "vert"], key=len, reverse=True)

# words that go last in English ("Heavy Barrel", not "Barrel Heavy")
NOUNS = {"Barrel", "Stock", "Grip", "Mag", "Trigger", "Bolt", "Compensator", "Receiver", "Guard", "Scope",
         "Sight", "Bipod", "Cylinder", "Hammer", "Breacher", "Comb", "Suppressor", "Laser"}

CALIBER = re.compile(r"^\d+(x\d+|mm|s|r)?$")
CALIBER_NAMES = {"545s": "5.45", "762s": "7.62", "762r": "7.62R", "5x28": "5.7\u00d728", "20mm": "20mm"}


def _split(token):
    """Splits glued codes ("barhvyshort" -> bar, hvy, short) when every piece is a known word."""
    if token in WORDS:
        return [token]
    for g in GLUE:
        if token.startswith(g) and len(token) > len(g):
            rest = _split(token[len(g):])
            if all(r in WORDS for r in rest):
                return [g] + rest
    return [token]


def pretty(code):
    """Human label for an attachment code. Unknown pieces are kept as they are."""
    if not code:
        return "None"
    if code in WHOLE:
        return WHOLE[code]
    words, tail = [], []
    for tok in code.split("_"):
        if re.fullmatch(r"v\d+", tok) and code != tok:
            continue
        if CALIBER.match(tok):
            tail.append(CALIBER_NAMES.get(tok, tok.upper()))
            continue
        m = re.fullmatch(r"(lrg)(\d+[sr])", tok)
        if m:
            words.append("Large")
            tail.append(CALIBER_NAMES.get(m.group(2), m.group(2)))
            continue
        m = re.fullmatch(r"([a-z]+)(\d+)", tok)
        if m and m.group(1) in WORDS:
            words.append(WORDS[m.group(1)])
            tail.append(m.group(2))
            continue
        for piece in _split(tok):
            words.append(WORDS.get(piece, piece.title()))
    nouns = [w for w in words if w.split()[-1] in NOUNS]
    adjs = [w for w in words if w not in nouns]
    seen, label = set(), []
    for w in adjs + nouns[:1]:
        if w not in seen:
            seen.add(w)
            label.append(w)
    text = " ".join(label) or code
    return f"{text} ({' '.join(tail)})" if tail else text
