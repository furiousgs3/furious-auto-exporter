"""Multiplayer maps: exported from the game files with GrayWolf and turned into a render-ready .blend.

GrayWolf (https://github.com/Kenshin9977/GrayWolf, GPL-3.0) is a separate program: it is found next to
Saluki or downloaded from its own releases, never bundled. It reads the installed game files; full-size
textures that only the game's servers hold are not downloaded.
"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.request, zipfile
from dataclasses import dataclass
from pathlib import Path
from . import blender
from .config import config_path

RELEASE_API = "https://api.github.com/repos/Kenshin9977/GrayWolf/releases/latest"
_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
_MAP = re.compile(r"^mp_(rex|rew)_[a-z0-9_]+$")
_PART = re.compile(r"_(tr|entities|subset_ai)$")
_NOT_MAPS = ("mp_rex_hallway", "mp_rex_mobility_trials")
MIN_BLENDER = (5, 0)
BIG_ZONES = 50                  # a map streamed in more zones than this is a Warzone / DMZ sized one


class MapError(RuntimeError):
    pass


@dataclass(frozen=True)
class MapInfo:
    code: str                   # mp_rex_rm_shipment
    name: str                   # Shipment
    big: bool                   # Warzone / DMZ size: slow, may not fit in the graphics card
    size_mb: int


def pretty(code):
    """Readable name from the zone's name (these are the game's codenames, not always the public name)."""
    n = re.sub(r"^mp_(rex|rew)_", "", code)
    n = re.sub(r"^(rm|m)_", "", n)
    return n.replace("_", " ").title()


def list_maps(game_dir):
    """Maps of the installed game, by name."""
    zones, streamed = {}, []
    try:
        entries = list(os.scandir(Path(game_dir) / "cod26"))
    except OSError:
        return []
    for e in entries:
        stem, ext = os.path.splitext(e.name.lower())
        if ext != ".ff" or not _MAP.match(stem):
            continue
        if stem.endswith("_tr"):
            streamed.append(stem)
        elif not _PART.search(stem) and not stem.startswith(_NOT_MAPS):
            zones[stem] = e.stat().st_size
    out = []
    for code, size in zones.items():
        parts = sum(1 for t in streamed if t.startswith(code + "_"))
        out.append(MapInfo(code, pretty(code), parts > BIG_ZONES, round(size / 1e6)))
    return sorted(out, key=lambda m: (m.big, m.name))


# ---- GrayWolf

def default_graywolf_dir():
    """Where install_graywolf puts it when it is not already next to Saluki."""
    return config_path().parent / "graywolf"


def find_graywolf(cfg):
    """GrayWolf.exe (Path) from the settings or next to Saluki, else None."""
    own = getattr(cfg, "graywolf_exe", "")
    for p in ([Path(own)] if own else []) + [
            Path(cfg.saluki_exe).parent / "GrayWolf" / "GrayWolf.exe", default_graywolf_dir() / "GrayWolf.exe"]:
        if p.is_file():
            return p
    return None


def install_graywolf(dest=None, on_line=print):
    """Downloads the latest portable GrayWolf from its GitHub releases into dest, checking the sha256
    GitHub publishes for the file. Returns the exe."""
    def get(url):
        return urllib.request.urlopen(url, timeout=60)
    with get(RELEASE_API) as r:
        rel = json.load(r)
    asset = next((a for a in rel.get("assets", []) if re.fullmatch(r"GrayWolf-[\d.]+-x64\.zip", a["name"])), None)
    digest = (asset or {}).get("digest") or ""
    if not digest.startswith("sha256:"):
        raise MapError("GrayWolf's latest release has no download that can be checked")
    on_line(f"Downloading GrayWolf {rel['tag_name']}...")
    dest = Path(dest or default_graywolf_dir())
    with tempfile.TemporaryDirectory() as tmp:
        z, h = Path(tmp) / "graywolf.zip", hashlib.sha256()
        with get(asset["browser_download_url"]) as r, open(z, "wb") as f:
            while chunk := r.read(1 << 20):
                h.update(chunk)
                f.write(chunk)
        if "sha256:" + h.hexdigest() != digest.lower():
            raise MapError("The GrayWolf download is damaged. Try again.")
        with zipfile.ZipFile(z) as zf:
            zf.extractall(dest)
    exe = dest / "GrayWolf.exe"
    if not exe.is_file():
        raise MapError("GrayWolf.exe is not in the download")
    return exe


# ---- export and .blend

def maps_dir(cfg):
    """<exports>/mw7/maps: one folder for every map, so they share textures."""
    return cfg.saluki_export_dir / "maps"


def pick_blender(cfg):
    """The Blender from Settings if it is 5.0 or newer, else the newest one installed that is."""
    if cfg.blender_exe and blender.version_of(cfg.blender_exe) >= MIN_BLENDER:
        return cfg.blender_exe
    return next((exe for exe, v in blender.find_blenders() if v >= MIN_BLENDER), None)


def blend_path(cfg, code):
    return maps_dir(cfg) / f"{code}.blend"


def thumb_path(cfg, code):
    return maps_dir(cfg) / f"{code}.png"


def exported_maps(cfg):
    """[(code, name, blend)] for the maps already built (dated backups and unfinished ones left out)."""
    d = maps_dir(cfg)
    if not d.is_dir():
        return []
    return [(p.stem, pretty(p.stem), p) for p in sorted(d.glob("mp_*.blend"))
            if " " not in p.stem and not p.stem.endswith(".part")]


# a small picture from the map's camera, for the map's card (Eevee, a few seconds)
THUMB_SCRIPT = r'''
import bpy, sys
out = sys.argv[sys.argv.index("--") + 1:][-1]
sc = bpy.context.scene
try:
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in {e.identifier for e in
                       bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items} else "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 16
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 640, 360, 100
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print("FAE map: thumbnail", out)
except Exception as e:                   # no picture is fine: the card shows the icon
    print("FAE map: no thumbnail", e)
'''


def make_thumbnail(exe, blend, out, log=None):
    """Renders the map's camera into out (PNG). Returns True when the picture exists."""
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "fae_map_thumb.py"
        script.write_text(THUMB_SCRIPT, encoding="utf-8")
        cmd = [str(exe), "--background", str(blend), "--python", str(script), "--", str(out)]
        kw = dict(creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        with open(log or os.devnull, "w", encoding="utf-8", errors="replace") as f:
            subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, **kw)
    return Path(out).is_file()


def export_command(graywolf, game_dir, code, out, textures="1k"):
    if textures not in ("1k", "2k", "full"):
        raise ValueError(textures)
    return [str(graywolf), "disk-export", "--game", "mw4", str(Path(game_dir) / "cod26" / (code + ".ff")),
            "--install", str(game_dir), "--out", str(out), "--type", "map", "--image-format", "dds",
            "--map-textures", textures, "--map-textures-encoder", "fast"]


def _run(cmd, log, should_stop, env=None):
    """Runs a program with its output in log. Stops it when should_stop() says so."""
    with open(log, "w", encoding="utf-8", errors="replace") as f:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, env=env,
                                creationflags=_NO_WINDOW)
        while True:
            try:
                return proc.wait(0.5)
            except subprocess.TimeoutExpired:
                if should_stop and should_stop():
                    proc.kill()
                    proc.wait()
                    raise MapError("Cancelled")


def build(cfg, code, textures="1k", on_line=print, should_stop=None):
    """Exports the map and saves <maps>/<code>.blend, lit and with a camera inside. Returns its path."""
    graywolf = find_graywolf(cfg)
    if graywolf is None:
        raise MapError("GrayWolf is not installed")
    exe = pick_blender(cfg)
    if not exe:
        raise MapError("Maps need Blender 5.0 or newer")
    if not (Path(cfg.game_dir) / "cod26" / (code + ".ff")).is_file():
        raise MapError(f"{code} is not in the installed game")
    out = maps_dir(cfg)
    out.mkdir(parents=True, exist_ok=True)
    started = time.time() - 2            # file times can be a little coarse
    on_line("Exporting the map (the first one also reads the whole game: about 7 minutes)...")
    env = dict(os.environ, GRAYWOLF_NO_UPDATE="1")
    rc = _run(export_command(graywolf, cfg.game_dir, code, out, textures), out / f"{code}_export.txt",
              should_stop, env)
    script = out / "mw4" / "maps" / f"{code}_import.py"
    if rc or not script.is_file() or script.stat().st_mtime < started:
        raise MapError(f"GrayWolf could not export {code}. Its log: {out / 'mw4' / 'export.log'}")
    on_line("Building the Blender scene...")
    final, part = blend_path(cfg, code), out / f"{code}.part.blend"
    part.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        prep = Path(tmp) / "fae_map_scene.py"
        prep.write_text(SCENE_SCRIPT, encoding="utf-8")
        rc = _run([exe, "--background", "--factory-startup", "--python-exit-code", "1",
                   "--python", str(script), "--python", str(prep), "--", "--baked-light", "off",
                   "--fae-out", str(part), "--fae-ents", str(script.with_name(code + ".map_ents"))],
                  out / f"{code}_blender.txt", should_stop)
    if rc or not part.is_file():
        raise MapError(f"Blender could not build the scene. Its log: {out / (code + '_blender.txt')}")
    if final.is_file():                  # the user may have worked in it: keep it
        shutil.move(final, final.with_name(f"{code} {time.strftime('%Y-%m-%d %H%M%S')}.blend"))
    part.replace(final)
    on_line("Taking a picture for the map's card...")
    thumb = thumb_path(cfg, code)
    thumb.unlink(missing_ok=True)
    make_thumbnail(exe, final, thumb, out / f"{code}_thumb.txt")
    on_line(f"Map ready: {final}")
    return final


def open_map(blender_exe, blend):
    """Opens the map. Pass pick_blender(cfg): an older Blender can't read the file and just closes."""
    return subprocess.Popen([str(blender_exe), str(blend)])


# Runs in Blender after GrayWolf's import script. The game's own baked light is exposed for the game's
# camera (-12 EV) and leaves anything that isn't part of the map black, so the scene gets plain Blender
# light instead: the map's sky as the world and its sun at a normal strength.
SCENE_SCRIPT = r'''
import bpy, math, os, re, sys
import numpy as np
from mathutils import Vector
args = sys.argv[sys.argv.index("--") + 1:]
out, ents = args[args.index("--fae-out") + 1], args[args.index("--fae-ents") + 1]
MANY_TEXTURES = 800
sc = bpy.context.scene
if len(sc.objects) < 5:
    raise RuntimeError("the map was not imported")
for name, kind in (("Cube", "MESH"), ("Light", "LIGHT")):
    o = bpy.data.objects.get(name)
    if o and o.type == kind:
        bpy.data.objects.remove(o)

if hasattr(sc, "compositing_node_group"):
    sc.compositing_node_group = None
sc.render.use_compositing = False
sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = "AgX", "None", 0.0
sky = next((i for i in bpy.data.images if "_sky" in i.name and i.size[0]), None)
if sc.world is None:
    sc.world = bpy.data.worlds.new("World")
nt = sc.world.node_tree
if nt is None:
    sc.world.use_nodes = True
    nt = sc.world.node_tree
nt.nodes.clear()
bg, end = nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(bg.outputs[0], end.inputs[0])
if sky:
    px = np.empty(sky.size[0] * sky.size[1] * sky.channels, dtype=np.float32)
    sky.pixels.foreach_get(px)
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = sky
    nt.links.new(env.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 0.6 / max(float(px.reshape(-1, sky.channels)[:, :3].mean()), 1e-6)
else:
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.55, 0.62, 0.7, 1.0), 0.6
for o in sc.objects:
    if o.type == "LIGHT" and o.data.type == "SUN":
        o.data.energy = 3.5
sc.eevee.shadow_pool_size = "1024"       # 512 MB is not enough for the bigger maps, 2 GB is too much

# Blender unpacks these textures in the graphics card: a map with many 1K ones fills a 10 GB card and
# the viewport stalls. Those maps use half-size copies, in their own folder (the export is left alone).
big = [i for i in bpy.data.images if i.filepath.lower().endswith(".dds") and max(i.size) >= 1024]
if len(big) > MANY_TEXTURES:
    folder = os.path.join(os.path.dirname(out), "light", os.path.basename(out).split(".")[0])
    os.makedirs(folder, exist_ok=True)
    for i in big:
        space, alpha = i.colorspace_settings.name, i.alpha_mode
        name = os.path.splitext(os.path.basename(i.filepath))[0]
        i.scale(max(1, i.size[0] // 2), max(1, i.size[1] // 2))
        i.file_format = "PNG"
        i.save(filepath=os.path.join(folder, name + ".png"))
        i.colorspace_settings.name, i.alpha_mode = space, alpha
        i.buffers_free()
    print("FAE map: half-size textures", len(big))
# the camera: at eye height where the bots walk (the AI nodes, in inches), looking down the longest view
dg = bpy.context.evaluated_depsgraph_get()
def ray(p, d, dist):
    hit, loc, *_ = sc.ray_cast(dg, p, d, distance=dist)
    return (loc - p).length if hit else None
try:
    text = open(ents, encoding="utf-8", errors="replace").read()
except OSError:
    text = ""
spots = []
for block in text.split("}"):
    if '"classname" "node_' in block:
        m = re.search(r'"origin" "([-\d.]+) ([-\d.]+) ([-\d.]+)"', block)
        if m:
            spots.append(Vector([float(v) * 0.0254 for v in m.groups()]))
spots = spots[::max(1, len(spots) // 300)] + [Vector((x * 2.0, y * 2.0, 1.0)) for x in range(-6, 7) for y in range(-6, 7)]
dirs = [Vector((math.cos(a * math.pi / 12), math.sin(a * math.pi / 12), 0)) for a in range(24)]
best = None
for s in spots:
    down = ray(s + Vector((0, 0, 0.5)), Vector((0, 0, -1)), 4.0)
    if down is None:
        continue
    eye = s + Vector((0, 0, 0.5 - down + 1.6))
    d = [ray(eye, v, 60.0) for v in dirs]
    near = [60.0 if v is None else v for v in d]
    if min(near) < 0.8 or sum(v is None for v in d) > 8:         # in a wall, or out in the open
        continue
    k = max(range(24), key=lambda i: min(near[i - 1], near[i], near[(i + 1) % 24], 25.0))
    view = min(near[k - 1], near[k], near[(k + 1) % 24], 25.0)
    if best is None or view > best[0]:
        best = (view, eye, dirs[k])
cam = sc.camera
if cam is None:
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    sc.collection.objects.link(cam)
    sc.camera = cam
cam.data.lens, cam.data.clip_start, cam.data.clip_end = 24, 0.02, 5000
if best:
    cam.location = best[1]
    cam.rotation_euler = best[2].to_track_quat("-Z", "Y").to_euler()
print("FAE map: camera", "nodes" if best else "default", len(spots), best and round(best[0], 1), "sky", bool(sky))
for screen in bpy.data.screens:
    for area in screen.areas:
        for sp in area.spaces:
            if sp.type == "VIEW_3D":
                sp.shading.type, sp.clip_end = "SOLID", 5000
                sp.region_3d.view_perspective = "CAMERA"
for text in bpy.data.texts:              # GrayWolf's helper: kept, but not run on open (Blender warns about it)
    text.use_module = False
bpy.ops.wm.save_as_mainfile(filepath=out, relative_remap=True)
'''