"""Find bundled adb / scrcpy-server (next to the exe in a tools/ folder) or on PATH."""
import os, shutil, sys
from pathlib import Path

SERVER_VERSION = "2.7"   # must match the scrcpy-server jar you bundle
EXE = ".exe" if os.name == "nt" else ""

def base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent

def find_adb():
    for d in (base_dir() / "tools", Path(sys.executable).parent / "tools"):
        p = d / f"adb{EXE}"
        if p.exists(): return str(p)
    return shutil.which("adb")

def find_server():
    for d in (base_dir() / "tools", Path(sys.executable).parent / "tools"):
        p = d / "scrcpy-server.jar"
        if p.exists(): return str(p)
    return None
