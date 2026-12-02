import struct, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from xlvrox.scrcpy_client import pack_touch, pack_key, pack_screen_power, DOWN, UP, MOVE
from xlvrox.keymap import KeyEngine, DEFAULT_PROFILE
import copy

class FakeClient:
    size = (1280, 720)
    def __init__(self): self.ev, self.keys = [], []
    def touch(self, a, f, x, y): self.ev.append((a, f, round(x, 3), round(y, 3)))
    def key(self, k): self.keys.append(k)

def test_packing_sizes():
    assert len(pack_touch(DOWN, 1, 10, 20, 1280, 720)) == 32
    assert len(pack_key(0, 4)) == 14
    assert pack_screen_power(False) == bytes([10, 0])
    t = struct.unpack(">BBqiiHHHii", pack_touch(UP, 3, 5, 6, 100, 200))
    assert t[0] == 2 and t[1] == UP and t[2] == 3 and t[7] == 0       # pressure 0 on UP

def test_joystick_hold_and_release():
    c = FakeClient(); e = KeyEngine(c, copy.deepcopy(DEFAULT_PROFILE))
    e.key_down("W"); e.key_down("D")
    assert c.ev[0][:2] == (DOWN, 1)                  # finger 1 down at centre
    assert c.ev[-1][0] == MOVE and c.ev[-1][2] > 0.16 and c.ev[-1][3] < 0.70   # up-right
    e.key_up("W"); e.key_up("D")
    assert c.ev[-1][:2] == (UP, 1)

def test_tap_and_android_key_and_multitouch():
    c = FakeClient(); e = KeyEngine(c, copy.deepcopy(DEFAULT_PROFILE))
    e.key_down("W"); e.key_down("Space")             # move + jump at the same time
    fingers = {ev[1] for ev in c.ev if ev[0] == DOWN}
    assert len(fingers) == 2
    e.key_down("Escape"); assert c.keys == [4]

def test_aim_mode_and_fire():
    c = FakeClient(); e = KeyEngine(c, copy.deepcopy(DEFAULT_PROFILE))
    assert not e.mouse_button("left", True)          # not consumed outside aim mode
    e.key_down("F1"); assert e.aim_on
    e.mouse_move(10, 0); assert c.ev[0][:2] == (DOWN, 2) and c.ev[1][0] == MOVE
    assert e.mouse_button("left", True)
    e.mouse_move(100000, 0)                          # hits the edge -> lifted
    assert c.ev[-1][0] == UP
    e.release_all(); assert not e.aim_on

if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"): f(); print("ok", n)
