"""Native scrcpy-server client: H.264 video in, real multi-touch + keys out.

Protocol notes (scrcpy 2.x, raw_stream mode): the video socket carries a bare
H.264 stream; the control socket takes fixed-size big-endian messages.
"""
import secrets, socket, struct, subprocess, threading, time
from .proc import NO_WINDOW

DOWN, UP, MOVE = 0, 1, 2
KEY_DOWN, KEY_UP = 0, 1
ANDROID_KEYS = {"BACK": 4, "HOME": 3, "RECENTS": 187, "VOL_UP": 24, "VOL_DOWN": 25, "POWER": 26}

def pack_touch(action, pointer_id, x, y, w, h, pressure=None):
    if pressure is None: pressure = 0 if action == UP else 0xFFFF
    return struct.pack(">BBqiiHHHii", 2, action, pointer_id, int(x), int(y),
                       int(w), int(h), pressure, 0, 0)

def pack_key(action, keycode):
    return struct.pack(">BBiii", 0, action, keycode, 0, 0)

def pack_screen_power(on: bool):
    return struct.pack(">BB", 10, 2 if on else 0)

class ScrcpyClient:
    REMOTE_JAR = "/data/local/tmp/scrcpy-server.jar"

    def __init__(self, adb, serial, jar, version, max_size=1280, fps=60,
                 bitrate_mbps=8, stay_awake=True, on_frame=None, on_stop=None, on_log=None):
        self.adb, self.serial, self.jar, self.version = adb, serial, jar, version
        self.max_size, self.fps, self.bitrate = max_size, fps, bitrate_mbps * 1_000_000
        self.stay_awake = stay_awake
        self.on_frame = on_frame or (lambda w, h, data: None)
        self.on_stop = on_stop or (lambda: None)
        self.log = on_log or (lambda s: None)
        self.size = (0, 0)
        self._video = self._ctrl = self._proc = None
        self._lock = threading.Lock()
        self._alive = False
        self._port = 0

    # ---- lifecycle
    def start(self):
        if not self.adb.push(self.serial, self.jar, self.REMOTE_JAR):
            raise RuntimeError("Could not push scrcpy-server to the phone. Is USB debugging authorised?")
        scid = f"{secrets.randbits(31):08x}"
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0)); self._port = s.getsockname()[1]
        if not self.adb.forward(self.serial, self._port, f"localabstract:scrcpy_{scid}"):
            raise RuntimeError("adb forward failed.")
        opts = [f"scid={scid}", "log_level=info", "audio=false", "video=true", "control=true",
                "tunnel_forward=true", "raw_stream=true", "video_codec=h264",
                f"max_fps={self.fps}", f"video_bit_rate={self.bitrate}",
                f"stay_awake={'true' if self.stay_awake else 'false'}", "cleanup=true"]
        if self.max_size: opts.append(f"max_size={self.max_size}")
        cmd = [self.adb.path, "-s", self.serial, "shell",
               f"CLASSPATH={self.REMOTE_JAR} app_process / com.genymobile.scrcpy.Server "
               f"{self.version} " + " ".join(opts)]
        self._proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                      creationflags=NO_WINDOW)
        threading.Thread(target=self._pump_server_log, daemon=True).start()
        self._video = self._connect(first=True)
        self._ctrl = self._connect(first=False)
        self._alive = True
        threading.Thread(target=self._video_loop, daemon=True).start()

    def _connect(self, first, timeout=12.0):
        end = time.time() + timeout
        while time.time() < end:
            try:
                s = socket.create_connection(("127.0.0.1", self._port), timeout=2)
                if first:                       # server sends one dummy byte on the first socket
                    s.settimeout(1.0)
                    if not s.recv(1): raise OSError("no dummy byte")
                s.settimeout(None)
                return s
            except OSError:
                time.sleep(0.25)
        raise RuntimeError("Timed out connecting to scrcpy-server. Version mismatch or phone locked?")

    def _pump_server_log(self):
        for line in iter(self._proc.stdout.readline, b""):
            self.log(line.decode(errors="replace").rstrip())

    def stop(self):
        self._alive = False
        for s in (self._ctrl, self._video):
            try: s and s.close()
            except OSError: pass
        if self._proc and self._proc.poll() is None: self._proc.terminate()
        if self._port: self.adb.forward_remove(self.serial, self._port)

    @property
    def alive(self): return self._alive

    # ---- video
    def _video_loop(self):
        try:
            import av
            codec = av.CodecContext.create("h264", "r")
            while self._alive:
                data = self._video.recv(1 << 16)
                if not data: break
                for packet in codec.parse(data):
                    for frame in codec.decode(packet):
                        arr = frame.to_ndarray(format="rgb24")
                        h, w = arr.shape[:2]
                        self.size = (w, h)
                        self.on_frame(w, h, arr.tobytes())
        except Exception as e:                         # connection closed / decoder error
            if self._alive: self.log(f"video stopped: {e}")
        self._alive = False
        self.on_stop()

    # ---- control
    def _send(self, payload):
        if not self._ctrl: return
        try:
            with self._lock: self._ctrl.sendall(payload)
        except OSError:
            self._alive = False

    def touch(self, action, finger, nx, ny):
        """nx, ny are fractions 0..1 of the video frame."""
        w, h = self.size
        if not w: return
        nx, ny = min(max(nx, 0.0), 1.0), min(max(ny, 0.0), 1.0)
        self._send(pack_touch(action, finger, nx * (w - 1), ny * (h - 1), w, h))

    def key(self, keycode):
        self._send(pack_key(KEY_DOWN, keycode) + pack_key(KEY_UP, keycode))

    def screen_power(self, on): self._send(pack_screen_power(on))
