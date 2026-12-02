"""adb wrapper: device discovery, wireless pairing, app control."""
from .proc import run

class Adb:
    def __init__(self, path): self.path = path

    def _a(self, serial, *args, timeout=30, binary=False):
        cmd = [self.path] + (["-s", serial] if serial else []) + list(args)
        return run(cmd, timeout=timeout, binary=binary)

    def start_server(self): return self._a(None, "start-server", timeout=20)[0] == 0

    def devices(self):
        _, out, _ = self._a(None, "devices")
        return [tuple(l.split()[:2]) for l in out.splitlines()[1:] if len(l.split()) >= 2]

    def prop(self, serial, name):
        return self._a(serial, "shell", "getprop", name, timeout=8)[1].strip()

    def model(self, serial):
        return self.prop(serial, "ro.product.model") or serial

    def pair(self, hostport, code):
        rc, out, err = run([self.path, "pair", hostport, code], timeout=30)
        return "Successfully" in out, (out + err).strip()

    def connect(self, hostport):
        rc, out, err = run([self.path, "connect", hostport], timeout=20)
        return ("connected" in out.lower()) and "cannot" not in out.lower(), (out + err).strip()

    def tcpip(self, serial, port=5555): return self._a(serial, "tcpip", str(port))[0] == 0

    def ip(self, serial):
        _, out, _ = self._a(serial, "shell", "ip", "route")
        for l in out.splitlines():
            if "src" in l: return l.split("src")[1].split()[0]
        return ""

    def push(self, serial, local, remote): return self._a(serial, "push", local, remote, timeout=60)[0] == 0
    def forward(self, serial, port, name): return self._a(serial, "forward", f"tcp:{port}", name)[0] == 0
    def forward_remove(self, serial, port): self._a(serial, "forward", "--remove", f"tcp:{port}")

    def install(self, serial, apk):
        rc, out, err = self._a(serial, "install", "-r", "-g", apk, timeout=300)
        return rc == 0 and "Success" in out, (out + err).strip()
