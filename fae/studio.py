"""Studio (launcher side): finds what a first-person scene needs in the export folder (arms,
weapon animations) and builds or renders the scene through Blender (live link or background)."""
import json, os, re, subprocess, threading, time
from pathlib import Path
from . import link
from .blender import ADDON_MODULE
from .names import NameDB

_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

CAMERAS = (("furious", "Furious FPP"), ("game", "Game view"), ("showcase", "Showcase (room on the left)"))
LOOKS = (("furious", "Furious look (sky + rim light)"), ("sunset", "Sunset"), ("night", "Night"),
         ("interior", "Interior (photo studio)"), ("darkstudio", "Dark studio (soft backdrop)"),
         ("dark", "Studio dark"), ("hdri", "Outdoor light"))

# the Furious look's sky (Poly Haven, CC0), fetched once into the app data folder
HDRI_ID = "kloofendal_48d_partly_cloudy_puresky"
# each look that lights the scene with a sky: its Poly Haven HDRI (CC0)
LOOK_HDRIS = {"furious": HDRI_ID, "sunset": "venice_sunset", "night": "satara_night",
              "interior": "brown_photostudio_02"}


def hdri_dir():
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    return Path(base) / "FuriousAutoExporter" / "hdri"


def ensure_hdri(msg, timeout=60):
    """Downloads the sky of the message's look when it has one. Returns its path, or None when it
    is not needed or the download fails (Blender then falls back to its own courtyard sky)."""
    hid = LOOK_HDRIS.get(msg.get("look"))
    if not hid:
        return None
    folder = hdri_dir()
    have = sorted(folder.glob(hid + "*.hdr")) if folder.is_dir() else []
    if have:
        return have[-1]
    import urllib.request
    url = f"https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/2k/{hid}_2k.hdr"
    try:
        with urllib.request.urlopen(f"https://api.polyhaven.com/files/{hid}", timeout=timeout) as r:
            url = json.load(r)["hdri"]["2k"]["hdr"]["url"]
    except Exception:
        pass
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"{hid}_2k.hdr"
    part = out.with_suffix(".part")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "FuriousAutoExporter"})
        with urllib.request.urlopen(req, timeout=timeout) as r, open(part, "wb") as f:
            while chunk := r.read(1 << 16):
                f.write(chunk)
        part.replace(out)
        return out
    except Exception:
        part.unlink(missing_ok=True)
        return None
# full character: how the body stands (the arms and weapon keep the animation's pose)
STANCES = (("standing", "Standing"), ("ready", "Wide stance"), ("stride", "Walking"), ("crouch", "Crouching"),
           ("kneel", "Kneeling"))
ASPECTS = ("16:9", "9:16", "1:1", "4:5")

# words in an animation name -> what to call it; the first match wins
_POSES = (
    ("idle_non_loop", "Idle"), ("idle_active_non_loop", "Idle (active)"), ("idle", "Idle"),
    ("inspect_empty", "Inspect (empty)"), ("inspect", "Inspect"),
    ("reload_empty_fast", "Fast reload (empty)"), ("reload_fast", "Fast reload"),
    ("reload_empty", "Reload (empty)"), ("reload", "Reload"),
    ("super_sprint_loop", "Tactical sprint"), ("sprint_loop", "Sprint"), ("jog_loop", "Jog"), ("walk_loop", "Walk"),
    ("raise_first", "First raise"), ("raise", "Raise"), ("drop", "Put away"),
    ("fidget_large", "Fidget"), ("fidget_small", "Small fidget"), ("fire_last", "Fire (last shot)"), ("fire", "Fire"),
    ("melee", "Melee"),
)
# helpers the game layers on top (hand poses per attachment, transitions); not poses on their own
_HELPERS = re.compile(r"_(pose_[lr]|transition|offset|additive|hybrid|select|branched|checkpoint|nvg|ads|ubgl|ubsh|stream)(_|$)")
ADS = "#ads"        # added to an idle animation's path: aim down the sights


def anim_roots(export_dir):
    """export_dir is Saluki's exported_files/<game> folder (a parent of it works too)."""
    root = Path(export_dir or ".")
    return [d for d in [root / "animations", *root.glob("*/animations")] if d.is_dir()]


def _model_roots(export_dir):
    root = Path(export_dir or ".")
    return [d for d in [root / "models", *root.glob("*/models")] if d.is_dir()]


def weapon_anims(export_dir, codename):
    """[(label, path)] of the weapon's exported viewmodel animations, idle first."""
    short = codename.split("_", 1)[1] if "_" in codename else codename
    found = []
    for d in anim_roots(export_dir):
        for f in d.glob("vm_*.cast"):
            stem = f.stem.lower()
            m = re.match(r"vm_[a-z0-9]+_[a-z]+_" + re.escape(short.lower()) + r"_(.+)$", stem)
            if not m or _HELPERS.search("_" + m.group(1)):
                continue
            found.append((pose_label(m.group(1)), str(f), m.group(1)))
    order = {k: i for i, (k, _l) in enumerate(_POSES)}

    def rank(item):
        rest = item[2]
        hit = next((i for k, i in order.items() if rest.startswith(k)), len(order))
        return (hit, rest)
    found.sort(key=rank)
    seen, out = set(), []
    for label, path, _rest in found:
        if label in seen:                       # the looping copy of an idle etc.
            continue
        seen.add(label)
        out.append((label, path))
    idle = next((p for l, p in out if l == "Idle"), None)
    if idle:
        out.insert(1, ("Aim down sights", idle + ADS))
    # saved still poses (arms + camera) that take any weapon, no animation export needed
    return CUSTOM_POSES + out


POSE_PREFIX = "fae-pose:"
CUSTOM_POSES = [("FPP by Furious", POSE_PREFIX + "fpp_furious")]


def is_custom_pose(path):
    return str(path or "").startswith(POSE_PREFIX)


def pose_label(rest):
    for key, label in _POSES:
        if rest.startswith(key):
            tail = rest[len(key):].strip("_")
            if tail and tail not in ("loop", "01", "non_loop"):
                return f"{label} ({tail.replace('_', ' ')})"
            return label
    return rest.replace("_", " ").capitalize()


def anim_search(codename):
    """What to type in Saluki to list a weapon's viewmodel animations."""
    return "vm_p01_" + codename


def _arms_names():
    out = {}
    try:
        chars = NameDB().data.get("characters") or {}
    except (OSError, ValueError):
        chars = {}
    for op in chars.values():
        for skin in (op.get("skins") or {}).values():
            if skin.get("arms"):
                out[skin["arms"].lower()] = f"{op.get('name', '')} · {skin.get('name', '')}".strip(" ·")
    return out


def find_arms(export_dir):
    """[(label, path)] of exported first-person arms (an operator's rex_vm_arms_* or viewhands_*)."""
    names = _arms_names()
    out = []
    files = [f for d in _model_roots(export_dir) for f in d.glob("**/*.cast")]
    for f in files:
        stem = f.stem.lower()
        if not (stem.startswith("rex_vm_arms_") or stem.startswith("viewhands_")):
            continue
        if "_lod" in stem and not stem.endswith("_lod0"):
            continue
        base = re.sub(r"_lod\d+$", "", stem)
        label = names.get(base) or ("Default arms" if base.startswith("viewhands_base") else base)
        if any(l == label for l, _p in out):  # the same arms linked into a skin's folder
            continue
        out.append((label, str(f)))
    out.sort(key=lambda x: (x[0] == "Default arms", x[0]))     # operators first
    return out


def studio_msg(arms, weapon, anim, camo="", camera="furious", look="furious", aspect="16:9",
               transparent=True, quality="final"):
    anim = str(anim)
    ads = anim.endswith(ADS)
    return {"cmd": "studio", "arms": str(arms), "weapon": str(weapon), "anim": anim[:-len(ADS)] if ads else anim,
            "camo": camo or "", "camera": camera, "look": look, "aspect": aspect,
            "transparent": bool(transparent), "quality": quality, "ads": ads}


def character_msg(body, head, arms, weapon, anim, camo="", look="furious", aspect="4:5", transparent=True,
                  quality="final", angle=35.0, stance="standing"):
    anim = str(anim)
    if anim.endswith(ADS):
        anim = anim[:-len(ADS)]
    return {"cmd": "character", "body": str(body), "head": str(head or ""), "arms": str(arms),
            "weapon": str(weapon), "anim": anim, "camo": camo or "", "look": look, "aspect": aspect,
            "transparent": bool(transparent), "quality": quality, "angle": float(angle),
            "stance": stance}


def character_parts(files):
    """(body, head, arms) .cast paths from a character export's files ('' when missing)."""
    pick = lambda tag: next((f for f in files if tag in Path(f).name.lower()), "")
    return pick("_body_"), pick("_head_"), pick("_vm_arms_")


def send_to_blender(msg):
    """Builds the scene in the linked Blender. Returns the add-on's reply."""
    ensure_hdri(msg)
    return link.send(msg, timeout=600)


def open_new_blender(exe, msg):
    """Opens a new Blender that builds the scene once the add-on is ready."""
    ensure_hdri(msg)
    expr = ("import bpy, importlib, json\n"
            "def _fae_go():\n"
            f"    link = importlib.import_module({ADDON_MODULE + '.link'!r})\n"
            f"    print('FAE:', link._run(json.loads({json.dumps(msg)!r})))\n"
            "bpy.app.timers.register(_fae_go, first_interval=1.0)\n")
    return subprocess.Popen([exe, "--python-expr", expr])


def render(exe, msg, out, video=False, on_line=None, should_stop=None):
    """Builds the scene in a background Blender and renders it to out (PNG, or MP4 when video).
    on_line gets Blender's output lines (progress). Returns out."""
    done = render_batch(exe, [(msg, out)], video, on_line, should_stop)
    if not done:
        raise RuntimeError("Blender could not render")
    return done[0]


def render_batch(exe, jobs, video=False, on_line=None, should_stop=None):
    """Renders several scenes in one background Blender: jobs = [(message, out)]. Returns the
    files that were made (a weapon that fails is skipped, the rest still render)."""
    for m, _o in jobs:
        ensure_hdri(m)
    plan = [(m, str(o)) for m, o in jobs]
    expr = ("import bpy, importlib, json\n"
            f"s = importlib.import_module({ADDON_MODULE + '.studio'!r})\n"
            f"jobs = json.loads({json.dumps(plan)!r})\n"
            f"s.run_batch(bpy.context, jobs, video={bool(video)!r})\n")
    for _m, o in plan:
        Path(o).parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen([exe, "-b", "--python-exit-code", "1", "--python-expr", expr],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            creationflags=_NO_WINDOW)
    tail, done, failed = [], [], []
    stopped = threading.Event()

    def watch():                              # Blender can be silent for minutes on a big map
        while proc.poll() is None:
            if should_stop():
                stopped.set()
                proc.kill()
                return
            time.sleep(0.3)
    if should_stop:
        threading.Thread(target=watch, daemon=True).start()
    for line in proc.stdout:
        line = line.rstrip()
        tail = (tail + [line])[-30:]
        if line.startswith("FAE-DONE "):
            done.append(line[9:])
        elif line.startswith("FAE-FAIL "):
            failed.append(line[9:])
        if on_line:
            on_line(line)
    proc.wait()
    if stopped.is_set():
        raise RuntimeError("Render cancelled")
    done = [d for d in done if Path(d).is_file()]
    if not done:
        raise RuntimeError(("\n".join(failed) or "\n".join(tail))[-800:] or "Blender could not render")
    return done


def presets():
    """[(look key, label)] of the scene presets saved from Blender (Save as Studio Preset)."""
    d = hdri_dir().parent / "presets"
    return [(f"preset:{p.stem}", f"Preset: {p.stem}") for p in sorted(d.glob("*.json"))] if d.is_dir() else []


def series(base, weapons, camos, anims_for):
    """The jobs of a render series: every weapon with every camo, same pose label, camera and look.
    weapons = [{"path", "codename", "name"}], camos = [codename or ""], anims_for(codename) -> [(label, path)].
    Returns [(message, name)] (weapons without that pose fall back to their first one)."""
    label = base.get("pose_label", "")
    out = []
    for w in weapons:
        anims = anims_for(w["codename"])
        if not anims:
            continue
        path = next((p for l, p in anims if l == label), anims[0][1])
        for camo in camos:
            m = dict(base)
            m.update(weapon=str(w["path"]), camo=camo or "")
            ads = path.endswith(ADS)
            m["anim"], m["ads"] = (path[:-len(ADS)] if ads else path), ads
            out.append((m, f"{w.get('name') or w['codename']}_{camo or 'nocamo'}".replace(" ", "_")))
    return out


def progress_of(line):
    """0..1 from a Blender render log line ("Sample 12/256", "Fra:3 ..."), or None."""
    m = re.search(r"Sample (\d+)/(\d+)", line) or re.search(r"Rendered (\d+)/(\d+) Tiles", line)
    if m:
        return int(m.group(1)) / max(1, int(m.group(2)))
    return None


def renders_dir(export_dir):
    return Path(export_dir or ".") / "renders"
