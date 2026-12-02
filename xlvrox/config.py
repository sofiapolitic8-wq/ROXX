"""Persistent settings stored as JSON in the user's profile."""
import json, os
from pathlib import Path

def data_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    p = Path(base) / "XlVROX"
    p.mkdir(parents=True, exist_ok=True)
    return p

DEFAULTS = {
    "max_size": 1280,        # longest video side, 0 = native
    "max_fps": 60,
    "bitrate_mbps": 8,
    "stay_awake": True,
    "screen_off": False,     # turn the phone's own screen off while playing
    "keymap_enabled": True,
    "show_overlay": True,
    "profile": "Default",
    "last_serial": "",
}

class Config:
    def __init__(self, path=None):
        self.path = Path(path) if path else data_dir() / "config.json"
        self.data = dict(DEFAULTS)
        if self.path.exists():
            try: self.data.update(json.loads(self.path.read_text("utf-8")))
            except (OSError, ValueError): pass
    def __getitem__(self, k): return self.data[k]
    def __setitem__(self, k, v): self.data[k] = v
    def save(self): self.path.write_text(json.dumps(self.data, indent=2), "utf-8")
