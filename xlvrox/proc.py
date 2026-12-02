import os, subprocess
NO_WINDOW = 0x08000000 if os.name == "nt" else 0

def run(cmd, timeout=60, binary=False):
    """Run a command without a console window. Returns (rc, stdout, stderr)."""
    empty = b"" if binary else ""
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=NO_WINDOW)
    except FileNotFoundError:
        return 127, empty, f"not found: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 124, empty, "timeout"
    out = p.stdout if binary else p.stdout.decode(errors="replace")
    return p.returncode, out, p.stderr.decode(errors="replace")
