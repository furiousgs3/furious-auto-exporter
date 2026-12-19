"""User settings (game and tool paths), stored as JSON."""
import json, os
from dataclasses import dataclass, asdict, field
from pathlib import Path

def config_path() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    return Path(base) / "FuriousAutoExporter" / "config.json"

@dataclass
class Config:
    game_dir: str = r"X:\Games\steamapps\common\Call of Duty HQ"   # HQ root, no trailing slash
    cordycep_dir: str = r"X:\COD 3D\ToolsMW4\Cordycep-2.9.4.0"
    saluki_exe: str = r"X:\COD 3D\ToolsMW4\S1R\Saluki.exe"
    handler: str = "mw7"            # MW4 multiplayer
    locale_prefix: str = "eng_"
    extra_load_patterns: list = field(default_factory=list)  # e.g. ["*camo*"]
    export_dir: str = ""            # Saluki's export folder; empty = next to Saluki.exe
    blender_exe: str = ""           # Blender used for "Send to Blender"; empty = newest found

    @property
    def saluki_export_dir(self) -> Path:
        root = Path(self.export_dir) if self.export_dir else Path(self.saluki_exe).parent / "exported_files"
        return root / self.handler

    @classmethod
    def load(cls) -> "Config":
        p = config_path()
        if p.is_file():
            data = json.loads(p.read_text(encoding="utf-8"))
            return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
        return cls()

    @classmethod
    def exists(cls) -> bool:
        return config_path().is_file()

    def save(self) -> None:
        p = config_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
