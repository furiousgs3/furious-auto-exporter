"""Saluki has no command line: we open it, put the search text on the clipboard
and watch the export folder to pick up the new .cast files."""
import subprocess, sys, time
from pathlib import Path

def copy_to_clipboard(text):
    if sys.platform == "win32":
        subprocess.run(["clip"], input=text.encode("utf-16-le"), check=True)
    else:
        print(f"(clipboard) {text}")

def open_saluki(exe):
    exe = Path(exe)
    if sys.platform == "win32":
        # Saluki requires admin rights; "start" lets Windows show the UAC prompt.
        subprocess.run(["cmd", "/c", "start", "", str(exe)], cwd=exe.parent, check=False)
    else:
        raise RuntimeError("Saluki only runs on Windows")

def snapshot(folder):
    folder = Path(folder)
    return {p: p.stat().st_mtime for p in folder.rglob("*.cast")} if folder.is_dir() else {}

def wait_for_new_casts(folder, before, expected=1, timeout=1800, settle=3.0, on_found=None, should_stop=None):
    """Waits until `expected` new or changed .cast files appear and stop changing."""
    start, found, last_change = time.monotonic(), {}, None
    while time.monotonic() - start < timeout:
        if should_stop and should_stop():
            break
        now = snapshot(folder)
        new = {p: m for p, m in now.items() if before.get(p) != m}
        if new != found:
            for p in set(new) - set(found):
                on_found and on_found(p)
            found, last_change = new, time.monotonic()
        if len(found) >= expected and last_change and time.monotonic() - last_change >= settle:
            return sorted(found)
        time.sleep(1)
    return sorted(found)
