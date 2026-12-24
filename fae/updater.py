"""Updates from GitHub: the name database (small, applied on the next start) and the launcher itself.

- Data: data/mw7_names.json from the main branch is saved to %APPDATA%\\FuriousAutoExporter\\data
  when its "updated" stamp is newer than the one shipped with the launcher and its "schema" is one
  this launcher understands. names.DATA picks the newer of the two.
- Launcher: the latest GitHub release (tag vX.Y.Z, asset FuriousAutoExporter-win64.zip). Updating
  downloads the zip, unpacks it next to the launcher and a small script swaps the files once the
  launcher has closed, then starts it again.

Everything fails quietly: no internet (or a private repository) just means no update.
"""
import json, os, re, subprocess, sys, tempfile, urllib.request, zipfile
from pathlib import Path
from . import __version__
from .config import config_path

REPO = "furiousgs3/furious-auto-exporter"
API = f"https://api.github.com/repos/{REPO}"
RAW_DATA = f"https://raw.githubusercontent.com/{REPO}/main/data/mw7_names.json"
SCHEMA = 1
ASSET = "FuriousAutoExporter-win64.zip"
UA = {"User-Agent": "FuriousAutoExporter", "Accept": "application/vnd.github+json"}


def _get(url, timeout=8):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:3])


# -- data ---------------------------------------------------------------------------------
def user_data_path():
    return config_path().parent / "data" / "mw7_names.json"


def stamp(path):
    """(schema, updated) of a name database file, or (0, "") if unreadable."""
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return d.get("schema", 0), d.get("updated", "")
    except (OSError, ValueError):
        return 0, ""


def pick_data(bundled):
    """The downloaded database if it is newer than the bundled one and readable by this launcher."""
    user = user_data_path()
    schema, updated = stamp(user) if user.is_file() else (0, "")
    if schema == SCHEMA and updated > stamp(bundled)[1]:
        return user
    return bundled


def update_data(bundled):
    """Downloads a newer name database if there is one. Returns its "updated" stamp, or ""."""
    try:
        raw = _get(RAW_DATA)
        d = json.loads(raw)
    except Exception:
        return ""
    if d.get("schema") != SCHEMA or not d.get("weapons"):
        return ""
    current = stamp(pick_data(bundled))[1]
    if d.get("updated", "") <= current:
        return ""
    user_data_path().parent.mkdir(parents=True, exist_ok=True)
    tmp = user_data_path().with_suffix(".tmp")
    tmp.write_bytes(raw)
    tmp.replace(user_data_path())
    return d["updated"]


# -- launcher -----------------------------------------------------------------------------
def latest_release():
    """{"version", "url", "notes", "page"} of the newest release if it is newer than this one, else None."""
    try:
        rel = json.loads(_get(API + "/releases/latest"))
    except Exception:
        return None
    v = rel.get("tag_name", "")
    asset = next((a for a in rel.get("assets", []) if a.get("name") == ASSET), None)
    if not asset or vtuple(v) <= vtuple(__version__):
        return None
    return {"version": v.lstrip("v"), "url": asset["browser_download_url"], "notes": rel.get("body", ""),
            "page": rel.get("html_url", "")}


def install_dir():
    """Folder of the running FuriousAutoExporter.exe (None when running from source)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return None


def download_and_stage(url, progress=None):
    """Downloads the release zip and unpacks it to a staging folder. Returns the folder with the exe."""
    stage = Path(tempfile.mkdtemp(prefix="fae_update_"))
    zpath = stage / ASSET
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "FuriousAutoExporter"}),
                                timeout=60) as r, open(zpath, "wb") as f:
        total, done = int(r.headers.get("Content-Length") or 0), 0
        while chunk := r.read(1 << 16):
            f.write(chunk)
            done += len(chunk)
            if progress and total:
                progress(done / total)
    with zipfile.ZipFile(zpath) as z:
        z.extractall(stage / "new")
    exe = next((stage / "new").rglob("FuriousAutoExporter.exe"), None)
    if not exe:
        raise RuntimeError("The update has no FuriousAutoExporter.exe")
    return exe.parent


def apply_and_restart(new_dir):
    """Starts a script that waits for this launcher to close, copies the new files over it and
    starts it again. The caller quits right after."""
    target = install_dir()
    if not target:
        raise RuntimeError("Updating only works in the packaged launcher")
    script = Path(new_dir).parent / "apply_update.bat"
    script.write_text(
        "@echo off\r\n"
        f"set PID={os.getpid()}\r\n"
        ":wait\r\n"
        'tasklist /FI "PID eq %PID%" | find "%PID%" >nul && (timeout /t 1 /nobreak >nul & goto wait)\r\n'
        f'robocopy "{new_dir}" "{target}" /E /NFL /NDL /NJH /NJS /R:3 /W:1 >nul\r\n'
        f'start "" "{target / "FuriousAutoExporter.exe"}"\r\n', encoding="utf-8")
    subprocess.Popen(["cmd", "/c", str(script)], creationflags=0x08000000)   # no console window
