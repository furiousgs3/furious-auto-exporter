"""User settings (game and tool paths), stored as JSON."""
import json, os, re
from dataclasses import dataclass, asdict, field
from pathlib import Path

def config_path() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    return Path(base) / "FuriousAutoExporter" / "config.json"

@dataclass
class Config:
    game_dir: str = ""              # Call of Duty HQ root (no trailing slash); Setup finds it
    cordycep_dir: str = ""          # Cordycep-x.y.z folder (has Cordycep.CLI.exe)
    saluki_exe: str = ""            # Saluki.exe
    handler: str = "mw7"            # MW4 multiplayer
    locale_prefix: str = "eng_"
    extra_load_patterns: list = field(default_factory=list)  # e.g. ["*camo*"]
    export_dir: str = ""            # Saluki's export folder; empty = next to Saluki.exe
    blender_exe: str = ""           # Blender used for "Send to Blender"; empty = newest found
    auto_send: bool = True          # models you export in Saluki yourself go straight to Blender
    language: str = ""              # UI language: "" = the system's, "en", "es"
    discord_webhook: str = ""       # "Share to Discord" posts renders to this channel webhook

    @property
    def saluki_export_dir(self) -> Path:
        root = Path(self.export_dir) if self.export_dir else Path(self.saluki_exe).parent / "exported_files"
        return root / self.handler

    @classmethod
    def load(cls) -> "Config":
        p = config_path()
        if p.is_file():
            data = json.loads(p.read_text(encoding="utf-8"))
            cfg = cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
        else:
            cfg = cls()
        newer = newest_cordycep([Path(cfg.cordycep_dir).parent, Path(cfg.saluki_exe).parent], cfg.cordycep_dir)
        if newer:
            cfg.cordycep_dir = str(newer)
        return cfg

    @classmethod
    def exists(cls) -> bool:
        return config_path().is_file()

    def save(self) -> None:
        p = config_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")


def _version(folder):
    return tuple(int(x) for x in re.findall(r"\d+", Path(folder).name)) or (0,)


def newest_cordycep(roots, current=""):
    """A Cordycep-x.y.z folder next to the current one or next to Saluki that is newer than current."""
    best = Path(current) if current and (Path(current) / "Cordycep.CLI.exe").is_file() else None
    for root in roots:
        try:
            dirs = [d for d in Path(root).iterdir() if d.is_dir() and d.name.lower().startswith("cordycep")]
        except OSError:
            continue
        for d in dirs:
            if (d / "Cordycep.CLI.exe").is_file() and (best is None or _version(d) > _version(best)):
                best = d
    return best if best and str(best) != str(current) else None
