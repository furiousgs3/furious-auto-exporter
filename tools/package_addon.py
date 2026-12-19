"""Builds dist/furious_auto_exporter-<version>.zip for Blender (Get Extensions > Install from Disk)."""
import re, sys, zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
src = root / "blender" / "furious_auto_exporter"
version = re.search(r'^version = "(.+)"', (src / "blender_manifest.toml").read_text(), re.M).group(1)
out = root / "dist" / f"furious_auto_exporter-{version}.zip"
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(src.rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts:
            z.write(f, f.relative_to(src.parent))
print(out)
sys.exit(0)
