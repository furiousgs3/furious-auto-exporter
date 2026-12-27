"""Finds Blender installs and installs the FAE add-on into them.

The add-on ships with the launcher (addon/furious_auto_exporter-<version>.zip). When running
from source, the zip is built from blender/furious_auto_exporter.
"""
import glob, json, os, re, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADDON_SRC = ROOT / "blender" / "furious_auto_exporter"
MIN_VERSION = (4, 2)          # extensions system (blender_manifest.toml)
_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def addon_version() -> str:
    text = (ADDON_SRC / "blender_manifest.toml").read_text(encoding="utf-8")
    return re.search(r'^version = "(.+)"', text, re.M).group(1)


def bundled_zip() -> Path:
    """Path of the add-on zip shipped with the launcher, or built from source."""
    base = Path(getattr(sys, "_MEIPASS", ROOT))  # PyInstaller unpack dir when frozen
    shipped = sorted(base.glob("addon/furious_auto_exporter-*.zip"))
    if shipped:
        return shipped[-1]
    return build_zip(ROOT / "dist")


def build_zip(out_dir: Path) -> Path:
    out = Path(out_dir) / f"furious_auto_exporter-{addon_version()}.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(ADDON_SRC.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                z.write(f, f.relative_to(ADDON_SRC.parent))
    return out


def _candidates():
    """Likely blender.exe locations on Windows (plus PATH everywhere)."""
    seen = []
    pf = [os.environ.get(k) for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
    patterns = []
    for base in filter(None, pf):
        patterns += [os.path.join(base, "Blender Foundation", "blender.exe"),
                     os.path.join(base, "Blender Foundation", "*", "blender.exe"),
                     os.path.join(base, "Programs", "Blender Foundation", "*", "blender.exe")]
    for lib in _steam_libraries():
        patterns.append(os.path.join(lib, "steamapps", "common", "Blender", "blender.exe"))
    for pat in patterns:
        seen += glob.glob(pat)
    reg = _registry_blender()
    if reg:
        seen.append(reg)
    for name in ("blender", "blender.exe"):
        for d in os.environ.get("PATH", "").split(os.pathsep):
            p = os.path.join(d, name)
            if os.path.isfile(p):
                seen.append(p)
    out, keys = [], set()
    for p in seen:
        key = os.path.normcase(os.path.realpath(p))
        if key not in keys:
            keys.add(key)
            out.append(p)
    return out


def _steam_libraries():
    libs = []
    for steam in (r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"):
        vdf = Path(steam) / "steamapps" / "libraryfolders.vdf"
        if vdf.is_file():
            libs.append(steam)
            libs += [p.replace("\\\\", "\\") for p in
                     re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(errors="replace"))]
    return libs


def _registry_blender():
    if sys.platform != "win32":
        return None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"blendfile\shell\open\command") as k:
            cmd = winreg.QueryValueEx(k, "")[0]
        m = re.match(r'\s*"([^"]+blender[^"]*\.exe)"', cmd, re.I)
        return m.group(1) if m else None
    except OSError:
        return None


def version_of(exe) -> tuple:
    """(major, minor, patch) from `blender --version`, or () if it cannot run."""
    try:
        out = subprocess.run([exe, "--factory-startup", "--version"], capture_output=True, text=True,
                             timeout=60, creationflags=_NO_WINDOW).stdout
    except (OSError, subprocess.SubprocessError):
        return ()
    m = re.search(r"Blender (\d+)\.(\d+)(?:\.(\d+))?", out)
    return tuple(int(x or 0) for x in m.groups()) if m else ()


def find_blenders():
    """[(exe, version)] for every Blender found, newest first."""
    found = [(exe, version_of(exe)) for exe in _candidates()]
    return sorted([f for f in found if f[1]], key=lambda f: f[1], reverse=True)


def install_addon(exe, zip_path=None):
    """Installs and enables the add-on in one Blender. Returns (ok, output)."""
    zip_path = str(zip_path or bundled_zip())
    # No --factory-startup here: --enable saves the user's own preferences.
    cmd = [exe, "--command", "extension", "install-file",
           "--repo", "user_default", "--enable", zip_path]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=300, creationflags=_NO_WINDOW)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    return res.returncode == 0, (res.stdout + res.stderr).strip()


ADDON_MODULE = "bl_ext.user_default.furious_auto_exporter"


# Models come in centimetres; this is the scale COD rigs and FPP setups in Blender use
# (weapons and characters alike, so they match).
WEAPON_SCALE = 0.011


def open_with_model(exe, cast_path, camo=None, scale=None):
    """Starts a new Blender that imports the model (and camo) through the add-on once it is ready.
    cast_path can be a list (a character's body, head and arms). Used when no linked Blender is running."""
    paths = cast_path if isinstance(cast_path, (list, tuple)) else [cast_path]
    msgs = [{"cmd": "import", "path": str(p)} for p in paths]
    if camo:
        msgs[0]["camo"] = camo
    for m in msgs:
        if scale:
            m["scale"] = scale
    expr = ("import bpy, importlib, json\n"
            "def _fae_go():\n"
            "    if not bpy.data.filepath:\n"
            "        # the startup file's default cube, camera, light and empty Collection\n"
            "        for n in ('Cube', 'Camera', 'Light'):\n"
            "            o = bpy.data.objects.get(n)\n"
            "            if o:\n"
            "                bpy.data.objects.remove(o)\n"
            "        c = bpy.data.collections.get('Collection')\n"
            "        if c and not c.all_objects:\n"
            "            bpy.data.collections.remove(c)\n"
            f"    link = importlib.import_module({ADDON_MODULE + '.link'!r})\n"
            f"    for m in json.loads({json.dumps(msgs)!r}):\n"
            "        print('FAE:', link._run(m))\n"
            "bpy.app.timers.register(_fae_go, first_interval=1.0)\n")
    return subprocess.Popen([exe, "--python-expr", expr])


def _vtuple(s):
    return tuple(int(x) for x in re.findall(r"\d+", s or "")[:3])


def installed_addon_version(exe):
    """Version of the add-on installed in this Blender's user extensions, or ''."""
    v = version_of(exe)
    if not v:
        return ""
    base = os.environ.get("APPDATA") or os.path.expanduser("~/.config")
    manifest = Path(base) / "Blender Foundation" / "Blender" / f"{v[0]}.{v[1]}" / "extensions" / \
        "user_default" / "furious_auto_exporter" / "blender_manifest.toml"
    if not manifest.is_file():
        return ""
    m = re.search(r'^version = "(.+)"', manifest.read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else ""


def update_addon_if_old(exe):
    """Installs the bundled add-on when the one in Blender is older. Returns a message or ''."""
    z = bundled_zip()
    m = re.search(r"furious_auto_exporter-(.+)\.zip$", z.name)
    bundled = m.group(1) if m else addon_version()
    have = installed_addon_version(exe)
    if not have or _vtuple(have) >= _vtuple(bundled):
        return ""          # not installed (setup does that) or already current
    ok, out = install_addon(exe, z)
    return f"Updated the Blender add-on {have} -> {bundled}" if ok else f"Add-on update failed: {out[-200:]}"
