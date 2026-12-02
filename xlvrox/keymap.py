"""Game keymapping: turns keyboard/mouse events into multi-touch fingers."""
import json, math, time
from .config import data_dir
from .scrcpy_client import DOWN, UP, MOVE, ANDROID_KEYS

DEFAULT_PROFILE = {
    "name": "Default",
    "aim_sensitivity": 0.0015,
    "bindings": [
        {"type": "joystick", "keys": {"up": "W", "down": "S", "left": "A", "right": "D"},
         "center": [0.16, 0.70], "radius": 0.12},
        {"type": "aim", "toggle": "F1", "center": [0.70, 0.50], "radius": 0.22},
        {"type": "mouse_button", "button": "left", "at": [0.88, 0.72]},
        {"type": "tap", "key": "Space", "at": [0.92, 0.55]},
        {"type": "tap", "key": "E", "at": [0.80, 0.80]},
        {"type": "tap", "key": "R", "at": [0.74, 0.88]},
        {"type": "tap", "key": "Shift", "at": [0.06, 0.45]},
        {"type": "tap", "key": "Ctrl", "at": [0.95, 0.88]},
        {"type": "key", "key": "Escape", "android": "BACK"},
        {"type": "key", "key": "Home", "android": "HOME"},
    ],
}

def profiles_dir():
    p = data_dir() / "keymaps"; p.mkdir(exist_ok=True); return p

def load(name="Default"):
    f = profiles_dir() / f"{name}.json"
    if f.exists():
        try: return json.loads(f.read_text("utf-8"))
        except ValueError: pass
    return json.loads(json.dumps(DEFAULT_PROFILE))

def save(profile):
    (profiles_dir() / f"{profile['name']}.json").write_text(json.dumps(profile, indent=2), "utf-8")

FINGER_MOUSE, FINGER_JOY, FINGER_AIM, FINGER_FIRE, FINGER_TAP0 = 0, 1, 2, 3, 10

class KeyEngine:
    """Feed it key/mouse events; it drives `client.touch(action, finger, nx, ny)`."""
    def __init__(self, client, profile):
        self.c = client
        self.profile = profile
        self.down = set()
        self.aim_on = False
        self._aim_pos = None
        self._joy_active = False
        self._last_aim_move = 0.0

    def _b(self, kind): return [b for b in self.profile["bindings"] if b["type"] == kind]
    def _aspect(self):
        w, h = self.c.size
        return (h / w) if w else 1.0     # converts a height-based radius into an x fraction

    # ---- keyboard
    def key_down(self, name):
        if name in self.down: return
        self.down.add(name)
        for i, b in enumerate(self.profile["bindings"]):
            t = b["type"]
            if t == "tap" and b["key"] == name and not self._skip_tap(b):
                self.c.touch(DOWN, FINGER_TAP0 + i, *b["at"])
            elif t == "key" and b["key"] == name:
                self.c.key(ANDROID_KEYS.get(b.get("android", ""), b.get("code", 4)))
            elif t == "aim" and b["toggle"] == name:
                self.set_aim(not self.aim_on)
        self._update_joystick()

    def key_up(self, name):
        if name not in self.down: return
        self.down.discard(name)
        for i, b in enumerate(self.profile["bindings"]):
            if b["type"] == "tap" and b["key"] == name and not self._skip_tap(b):
                self.c.touch(UP, FINGER_TAP0 + i, *b["at"])
        self._update_joystick()

    def _skip_tap(self, b): return False

    def _update_joystick(self):
        for b in self._b("joystick"):
            k = b["keys"]
            dx = (k["right"] in self.down) - (k["left"] in self.down)
            dy = (k["down"] in self.down) - (k["up"] in self.down)
            cx, cy = b["center"]
            if dx == 0 and dy == 0:
                if self._joy_active:
                    self.c.touch(UP, FINGER_JOY, cx, cy); self._joy_active = False
                return
            n = math.hypot(dx, dy); dx, dy = dx / n, dy / n
            r = b["radius"]
            if not self._joy_active:
                self.c.touch(DOWN, FINGER_JOY, cx, cy); self._joy_active = True
            self.c.touch(MOVE, FINGER_JOY, cx + dx * r * self._aspect(), cy + dy * r)

    # ---- mouse look
    def set_aim(self, on):
        self.aim_on = on
        if not on: self._aim_release()

    def _aim_release(self):
        for b in self._b("aim"):
            if self._aim_pos is not None:
                self.c.touch(UP, FINGER_AIM, *self._aim_pos)
        self._aim_pos = None

    def mouse_move(self, dx, dy):
        """Raw pixel deltas from the mouse while aim mode is on."""
        if not self.aim_on: return
        for b in self._b("aim"):
            cx, cy = b["center"]; r = b["radius"]
            s = self.profile.get("aim_sensitivity", 0.0015)
            if self._aim_pos is None:
                self._aim_pos = [cx, cy]
                self.c.touch(DOWN, FINGER_AIM, cx, cy)
            self._aim_pos[0] += dx * s * self._aspect()
            self._aim_pos[1] += dy * s
            out = abs(self._aim_pos[0] - cx) > r * self._aspect() or abs(self._aim_pos[1] - cy) > r
            self.c.touch(MOVE, FINGER_AIM, *self._aim_pos)
            if out:                               # hit the edge: lift and restart from centre
                self._aim_release()
            self._last_aim_move = time.time()
            return

    def aim_idle_check(self, idle=0.25):
        if self._aim_pos is not None and time.time() - self._last_aim_move > idle:
            self._aim_release()

    def mouse_button(self, button, is_down):
        """Returns True if the engine consumed it (aim mode fire button)."""
        if not self.aim_on: return False
        for b in self._b("mouse_button"):
            if b["button"] == button:
                self.c.touch(DOWN if is_down else UP, FINGER_FIRE, *b["at"])
                return True
        return False

    def release_all(self):
        for i, b in enumerate(self.profile["bindings"]):
            if b["type"] == "tap" and b["key"] in self.down:
                self.c.touch(UP, FINGER_TAP0 + i, *b["at"])
        if self._joy_active:
            b = self._b("joystick")[0]; self.c.touch(UP, FINGER_JOY, *b["center"])
        self._joy_active = False
        self._aim_release(); self.down.clear(); self.aim_on = False
