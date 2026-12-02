import json, threading, time
from pathlib import Path
from PySide6.QtCore import Qt, QObject, Signal, Slot, QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QPushButton, QLabel,
    QStackedWidget, QListWidget, QListWidgetItem, QLineEdit, QPlainTextEdit, QComboBox, QSpinBox,
    QCheckBox, QFormLayout, QMessageBox, QGroupBox)
from . import APP_NAME, __version__, keymap
from .adb import Adb
from .config import Config
from .gameview import GameView
from .scrcpy_client import ScrcpyClient, ANDROID_KEYS
from .tools import find_adb, find_server, SERVER_VERSION

class Bg(QObject):
    done = Signal(object)
    def __init__(self, cb, parent): super().__init__(parent); self.cb = cb; self.done.connect(self._go)
    @Slot(object)
    def _go(self, r): self.cb(r)

def bg(parent, fn, cb):
    b = Bg(cb, parent)
    def work():
        try: r = fn()
        except Exception as e: r = e
        b.done.emit(r)
    threading.Thread(target=work, daemon=True).start()

class Bridge(QObject):
    frame = Signal(QImage)
    stopped = Signal()
    log = Signal(str)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.resize(1280, 760)
        self.setAcceptDrops(True)
        self.cfg = Config()
        self.adb = Adb(find_adb())
        self.client = None
        self.serial = None
        self.models = {}
        self.frames = 0
        self.bridge = Bridge(self)
        self.bridge.frame.connect(self.on_frame)
        self.bridge.stopped.connect(self.on_stopped)
        self.bridge.log.connect(self.on_log)

        root = QWidget(); self.setCentralWidget(root)
        h = QHBoxLayout(root); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(0)
        side = QWidget(); side.setObjectName("sidebar"); side.setFixedWidth(190)
        sv = QVBoxLayout(side); sv.setContentsMargins(0, 0, 0, 12); sv.setSpacing(0)
        logo = QLabel("XlVROX"); logo.setObjectName("logo"); sv.addWidget(logo)
        self.stack = QStackedWidget()
        self.navs = []
        for i, name in enumerate(["Devices", "Play", "Keymap", "Settings"]):
            b = QPushButton(name); b.setObjectName("nav"); b.setCheckable(True)
            b.clicked.connect(lambda _, i=i: self.goto(i)); sv.addWidget(b); self.navs.append(b)
        sv.addStretch(); v = QLabel(f"v{__version__}"); v.setObjectName("muted"); v.setContentsMargins(18, 0, 0, 0); sv.addWidget(v)
        h.addWidget(side); h.addWidget(self.stack, 1)

        self.stack.addWidget(self._devices_page())
        self.stack.addWidget(self._play_page())
        self.stack.addWidget(self._keymap_page())
        self.stack.addWidget(self._settings_page())
        self.goto(0)

        self.fps = QLabel(""); self.statusBar().addPermanentWidget(self.fps)
        self.timer = QTimer(self); self.timer.timeout.connect(self.refresh_devices); self.timer.start(3000)
        t2 = QTimer(self); t2.timeout.connect(self._tick_fps); t2.start(1000); self._t2 = t2
        self.check_tools()
        if self.adb.path: bg(self, self.adb.start_server, lambda _: self.refresh_devices())

    # ---------- helpers
    def goto(self, i):
        self.stack.setCurrentIndex(i)
        for k, b in enumerate(self.navs): b.setChecked(k == i)
        if i == 1: self.view.setFocus()

    def say(self, msg): self.statusBar().showMessage(msg, 8000)

    def check_tools(self):
        miss = []
        if not self.adb.path: miss.append("adb (put it in the tools folder next to XlVROX)")
        if not find_server(): miss.append("scrcpy-server.jar (put it in the tools folder)")
        self.banner.setVisible(bool(miss))
        self.banner.setText("Missing: " + ", ".join(miss)) if miss else None

    def _tick_fps(self):
        self.fps.setText(f"{self.frames} FPS" if self.client else ""); self.frames = 0

    # ---------- Devices
    def _devices_page(self):
        w = QWidget(); w.setObjectName("page"); l = QVBoxLayout(w); l.setContentsMargins(28, 24, 28, 24)
        t = QLabel("Devices"); t.setObjectName("title"); l.addWidget(t)
        s = QLabel("Turn on Developer options → USB debugging on your phone, plug it in, and tap Allow."); s.setObjectName("muted"); l.addWidget(s)
        self.banner = QLabel(); self.banner.setStyleSheet("color:#ff9a5c"); l.addWidget(self.banner)
        self.devlist = QListWidget(); self.devlist.itemDoubleClicked.connect(lambda _: self.play_selected()); l.addWidget(self.devlist, 1)
        row = QHBoxLayout()
        self.btn_play = QPushButton("Play on selected device"); self.btn_play.setObjectName("primary"); self.btn_play.clicked.connect(self.play_selected)
        rf = QPushButton("Refresh"); rf.clicked.connect(self.refresh_devices)
        row.addWidget(self.btn_play); row.addWidget(rf); row.addStretch(); l.addLayout(row)

        g = QGroupBox("Wireless (Android 11+)"); gl = QFormLayout(g)
        self.pair_addr = QLineEdit(); self.pair_addr.setPlaceholderText("192.168.1.5:37123  (pairing address)")
        self.pair_code = QLineEdit(); self.pair_code.setPlaceholderText("6-digit pairing code")
        self.conn_addr = QLineEdit(); self.conn_addr.setPlaceholderText("192.168.1.5:5555  (connect address)")
        bp = QPushButton("Pair"); bp.clicked.connect(self.do_pair)
        bc = QPushButton("Connect"); bc.clicked.connect(self.do_connect)
        bu = QPushButton("Switch USB phone to wireless"); bu.clicked.connect(self.do_usb_to_wifi)
        gl.addRow(self.pair_addr); gl.addRow(self.pair_code); gl.addRow(bp)
        gl.addRow(self.conn_addr); gl.addRow(bc); gl.addRow(bu)
        l.addWidget(g)
        return w

    def refresh_devices(self):
        if not self.adb.path: return
        def work(): return self.adb.devices()
        def done(devs):
            if isinstance(devs, Exception): return
            cur = self.devlist.currentItem().data(Qt.UserRole) if self.devlist.currentItem() else None
            self.devlist.clear()
            for serial, state in devs:
                if state == "device" and serial not in self.models: self.models[serial] = self.adb.model(serial)
                name = self.models.get(serial, serial)
                it = QListWidgetItem(f"{name}    {serial}    [{state}]"); it.setData(Qt.UserRole, serial)
                if state != "device": it.setToolTip("Unlock the phone and tap Allow on the USB debugging prompt.")
                self.devlist.addItem(it)
                if serial == cur: self.devlist.setCurrentItem(it)
            if self.devlist.count() and not self.devlist.currentItem(): self.devlist.setCurrentRow(0)
        bg(self, work, done)

    def _result(self, r):
        ok, msg = r if isinstance(r, tuple) else (False, str(r))
        self.say(msg.splitlines()[-1] if msg else ("Done" if ok else "Failed")); self.refresh_devices()

    def do_pair(self): bg(self, lambda: self.adb.pair(self.pair_addr.text().strip(), self.pair_code.text().strip()), self._result)
    def do_connect(self): bg(self, lambda: self.adb.connect(self.conn_addr.text().strip()), self._result)
    def do_usb_to_wifi(self):
        it = self.devlist.currentItem()
        if not it: return self.say("Select a USB device first.")
        s = it.data(Qt.UserRole)
        def work():
            ip = self.adb.ip(s)
            if not ip or not self.adb.tcpip(s): return False, "Could not read the phone's Wi-Fi IP."
            time.sleep(1.5); return self.adb.connect(f"{ip}:5555")
        bg(self, work, self._result)

    # ---------- Play
    def _play_page(self):
        w = QWidget(); w.setObjectName("page"); l = QVBoxLayout(w); l.setContentsMargins(12, 12, 12, 12)
        bar = QHBoxLayout()
        def tb(text, fn, tip=""):
            b = QPushButton(text); b.setObjectName("tool"); b.setToolTip(tip); b.clicked.connect(fn); bar.addWidget(b); return b
        tb("◀ Back", lambda: self.press("BACK")); tb("● Home", lambda: self.press("HOME")); tb("▣ Recents", lambda: self.press("RECENTS"))
        tb("Vol +", lambda: self.press("VOL_UP")); tb("Vol −", lambda: self.press("VOL_DOWN")); tb("⏻ Power", lambda: self.press("POWER"))
        tb("📷 Screenshot", self.screenshot)
        self.cb_keys = QCheckBox("Keymap"); self.cb_keys.setChecked(self.cfg["keymap_enabled"]); self.cb_keys.toggled.connect(self.set_keymap); bar.addWidget(self.cb_keys)
        self.cb_over = QCheckBox("Overlay"); self.cb_over.setChecked(self.cfg["show_overlay"]); self.cb_over.toggled.connect(self.set_overlay); bar.addWidget(self.cb_over)
        self.cb_off = QCheckBox("Phone screen off"); self.cb_off.toggled.connect(lambda on: self.client and self.client.screen_power(not on)); bar.addWidget(self.cb_off)
        bar.addStretch()
        tb("Disconnect", self.disconnect)
        tb("⛶ F11", self.toggle_fs, "Fullscreen")
        l.addLayout(bar)
        self.view = GameView(); self.view.overlay = self.cfg["show_overlay"]; self.view.keymap_on = self.cfg["keymap_enabled"]
        l.addWidget(self.view, 1)
        return w

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_F11: self.toggle_fs()
        else: super().keyPressEvent(e)

    def toggle_fs(self): self.showNormal() if self.isFullScreen() else self.showFullScreen()
    def set_keymap(self, on): self.view.keymap_on = on; self.cfg["keymap_enabled"] = on; self.cfg.save(); self.view.update()
    def set_overlay(self, on): self.view.overlay = on; self.cfg["show_overlay"] = on; self.cfg.save(); self.view.update()
    def press(self, name):
        if self.client: self.client.key(ANDROID_KEYS[name])

    def screenshot(self):
        if not self.view.img: return
        d = Path.home() / "Pictures" / "XlVROX"; d.mkdir(parents=True, exist_ok=True)
        f = d / time.strftime("shot_%Y%m%d_%H%M%S.png"); self.view.img.save(str(f)); self.say(f"Saved {f}")

    def play_selected(self):
        it = self.devlist.currentItem()
        if not it: return self.say("No device selected.")
        serial = it.data(Qt.UserRole); jar = find_server()
        if not self.adb.path or not jar: return self.check_tools()
        self.disconnect()
        self.say("Connecting…"); self.btn_play.setEnabled(False)
        c = ScrcpyClient(self.adb, serial, jar, SERVER_VERSION, max_size=self.cfg["max_size"], fps=self.cfg["max_fps"],
                         bitrate_mbps=self.cfg["bitrate_mbps"], stay_awake=self.cfg["stay_awake"],
                         on_frame=self._frame_cb, on_stop=self.bridge.stopped.emit, on_log=self.bridge.log.emit)
        def done(r):
            self.btn_play.setEnabled(True)
            if isinstance(r, Exception):
                QMessageBox.warning(self, APP_NAME, str(r)); c.stop(); return
            self.client, self.serial = c, serial
            self.view.client = c
            self.view.engine = keymap.KeyEngine(c, keymap.load(self.cfg["profile"]))
            self.cfg["last_serial"] = serial; self.cfg.save()
            if self.cfg["screen_off"]: self.cb_off.setChecked(True)
            self.goto(1); self.say(f"Playing on {self.models.get(serial, serial)}")
        bg(self, c.start, done)

    def _frame_cb(self, w, h, data):
        self.bridge.frame.emit(QImage(data, w, h, w * 3, QImage.Format_RGB888).copy())

    @Slot(QImage)
    def on_frame(self, img): self.frames += 1; self.view.set_frame(img)
    @Slot(str)
    def on_log(self, s): self.statusBar().showMessage(s[-120:], 3000)
    @Slot()
    def on_stopped(self):
        if self.client: self.say("Connection closed."); self.disconnect()

    def disconnect(self):
        if self.engine_ok(): self.view.engine.release_all()
        c, self.client = self.client, None
        self.view.clear()
        if c: threading.Thread(target=c.stop, daemon=True).start()

    def engine_ok(self): return bool(self.view.engine)

    # drag & drop APK install
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls(): e.acceptProposedAction()
    def dropEvent(self, e):
        apks = [u.toLocalFile() for u in e.mimeData().urls() if u.toLocalFile().lower().endswith(".apk")]
        if not (apks and self.serial): return self.say("Connect a phone first, then drop an .apk.")
        for a in apks:
            self.say(f"Installing {Path(a).name}…")
            bg(self, lambda a=a: self.adb.install(self.serial, a), self._result)

    # ---------- Keymap
    def _keymap_page(self):
        w = QWidget(); w.setObjectName("page"); l = QVBoxLayout(w); l.setContentsMargins(28, 24, 28, 24)
        t = QLabel("Keymap"); t.setObjectName("title"); l.addWidget(t)
        info = QLabel("Positions are fractions of the screen (0,0 = top-left, 1,1 = bottom-right). Types: joystick (WASD), "
                      "aim (mouse-look, press the toggle key), mouse_button (fire while aiming), tap (hold while key is down), "
                      "key (Android BACK/HOME/RECENTS). Turn on Overlay in Play to see the buttons."); info.setWordWrap(True); info.setObjectName("muted"); l.addWidget(info)
        self.editor = QPlainTextEdit(); self.editor.setPlainText(json.dumps(keymap.load(self.cfg["profile"]), indent=2)); l.addWidget(self.editor, 1)
        row = QHBoxLayout()
        sv = QPushButton("Save & apply"); sv.setObjectName("primary"); sv.clicked.connect(self.save_keymap)
        rs = QPushButton("Reset to default"); rs.clicked.connect(lambda: self.editor.setPlainText(json.dumps(keymap.DEFAULT_PROFILE, indent=2)))
        row.addWidget(sv); row.addWidget(rs); row.addStretch(); l.addLayout(row)
        return w

    def save_keymap(self):
        try:
            p = json.loads(self.editor.toPlainText()); assert isinstance(p["bindings"], list); p["name"] = p.get("name", "Default")
        except Exception as e:
            return QMessageBox.warning(self, APP_NAME, f"Invalid keymap: {e}")
        keymap.save(p); self.cfg["profile"] = p["name"]; self.cfg.save()
        if self.client: self.view.engine = keymap.KeyEngine(self.client, p)
        self.view.update(); self.say("Keymap saved.")

    # ---------- Settings
    def _settings_page(self):
        w = QWidget(); w.setObjectName("page"); l = QVBoxLayout(w); l.setContentsMargins(28, 24, 28, 24)
        t = QLabel("Settings"); t.setObjectName("title"); l.addWidget(t)
        f = QFormLayout()
        self.s_size = QComboBox(); [self.s_size.addItem(n, v) for n, v in [("Native", 0), ("1920", 1920), ("1280 (balanced)", 1280), ("1024", 1024), ("720 (fastest)", 720)]]
        self.s_size.setCurrentIndex(max(0, self.s_size.findData(self.cfg["max_size"])))
        self.s_fps = QSpinBox(); self.s_fps.setRange(15, 120); self.s_fps.setValue(self.cfg["max_fps"])
        self.s_br = QSpinBox(); self.s_br.setRange(2, 50); self.s_br.setSuffix(" Mbps"); self.s_br.setValue(self.cfg["bitrate_mbps"])
        self.s_awake = QCheckBox("Keep phone awake"); self.s_awake.setChecked(self.cfg["stay_awake"])
        self.s_off = QCheckBox("Turn phone screen off while playing"); self.s_off.setChecked(self.cfg["screen_off"])
        f.addRow("Max resolution", self.s_size); f.addRow("Max FPS", self.s_fps); f.addRow("Bitrate", self.s_br)
        f.addRow(self.s_awake); f.addRow(self.s_off); l.addLayout(f)
        sv = QPushButton("Save"); sv.setObjectName("primary"); sv.clicked.connect(self.save_settings); l.addWidget(sv, 0, Qt.AlignLeft)
        n = QLabel("Changes apply the next time you press Play."); n.setObjectName("muted"); l.addWidget(n); l.addStretch()
        return w

    def save_settings(self):
        self.cfg["max_size"] = self.s_size.currentData(); self.cfg["max_fps"] = self.s_fps.value()
        self.cfg["bitrate_mbps"] = self.s_br.value(); self.cfg["stay_awake"] = self.s_awake.isChecked()
        self.cfg["screen_off"] = self.s_off.isChecked(); self.cfg.save(); self.say("Settings saved.")

    def closeEvent(self, e):
        self.disconnect(); super().closeEvent(e)
