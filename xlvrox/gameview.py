"""The game surface: draws the phone screen, key overlay, and forwards input."""
from PySide6.QtCore import Qt, QRectF, QTimer, QPointF
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QKeySequence, QCursor
from PySide6.QtWidgets import QWidget
from .scrcpy_client import DOWN, UP, MOVE

KEY_FIX = {"Esc": "Escape", "Del": "Delete", "Ins": "Insert", "Return": "Enter"}

def key_name(e):
    k = e.key()
    special = {Qt.Key_Shift: "Shift", Qt.Key_Control: "Ctrl", Qt.Key_Alt: "Alt"}
    if k in special: return special[k]
    n = QKeySequence(k).toString()
    return KEY_FIX.get(n, n)

class GameView(QWidget):
    def __init__(self):
        super().__init__()
        self.img = None
        self.client = None
        self.engine = None
        self.keymap_on = True
        self.overlay = True
        self._drag = False
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setMinimumSize(640, 360)
        self.idle = QTimer(self); self.idle.timeout.connect(self._idle); self.idle.start(100)

    # ---- plumbing
    def set_frame(self, img): self.img = img; self.update()
    def clear(self): self.img = None; self.client = self.engine = None; self.unsetCursor(); self.update()
    def _idle(self):
        if self.engine: self.engine.aim_idle_check()

    def _rect(self):
        if not self.img: return QRectF()
        s = min(self.width() / self.img.width(), self.height() / self.img.height())
        w, h = self.img.width() * s, self.img.height() * s
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def _norm(self, p):
        r = self._rect()
        if r.isEmpty() or not r.contains(p): return None
        return (p.x() - r.x()) / r.width(), (p.y() - r.y()) / r.height()

    def _sync_cursor(self):
        aim = bool(self.engine and self.engine.aim_on)
        self.setCursor(Qt.BlankCursor if aim else Qt.ArrowCursor)

    # ---- painting
    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#000"))
        if not self.img:
            p.setPen(QColor("#8b8fa8")); p.setFont(QFont("Segoe UI", 13))
            p.drawText(self.rect(), Qt.AlignCenter, "Connect a phone from the Devices tab")
            return
        r = self._rect(); p.drawImage(r, self.img)
        if self.overlay and self.engine and self.keymap_on:
            self._paint_overlay(p, r)

    def _paint_overlay(self, p, r):
        def pt(n): return QPointF(r.x() + n[0] * r.width(), r.y() + n[1] * r.height())
        def bubble(c, rad, text, dashed=False):
            pen = QPen(QColor(124, 92, 255, 230), 2, Qt.DashLine if dashed else Qt.SolidLine)
            p.setPen(pen); p.setBrush(QColor(20, 21, 28, 120)); p.drawEllipse(c, rad, rad)
            p.setPen(QColor("white")); p.setFont(QFont("Segoe UI", 9, QFont.Bold))
            p.drawText(QRectF(c.x() - rad, c.y() - rad, rad * 2, rad * 2), Qt.AlignCenter, text)
        for b in self.engine.profile["bindings"]:
            t = b["type"]
            if t == "tap": bubble(pt(b["at"]), 20, b["key"])
            elif t == "mouse_button": bubble(pt(b["at"]), 22, "LMB")
            elif t == "joystick":
                k = b["keys"]; bubble(pt(b["center"]), b["radius"] * r.height(),
                                      f'{k["up"]}\n{k["left"]} {k["down"]} {k["right"]}', True)
            elif t == "aim":
                bubble(pt(b["center"]), b["radius"] * r.height(), f'AIM\n{b["toggle"]}', True)

    # ---- mouse
    def mousePressEvent(self, e):
        self.setFocus()
        btn = "left" if e.button() == Qt.LeftButton else "right" if e.button() == Qt.RightButton else "other"
        if self.engine and self.keymap_on and self.engine.mouse_button(btn, True): return
        n = self._norm(e.position())
        if e.button() == Qt.LeftButton and n and self.client:
            self._drag = True; self.client.touch(DOWN, 0, *n)

    def mouseMoveEvent(self, e):
        if self.engine and self.keymap_on and self.engine.aim_on:
            c = self.mapToGlobal(self.rect().center())
            g = e.globalPosition().toPoint()
            dx, dy = g.x() - c.x(), g.y() - c.y()
            if dx or dy:
                self.engine.mouse_move(dx, dy); QCursor.setPos(c)
            return
        if self._drag and self.client:
            n = self._norm(e.position())
            if n: self.client.touch(MOVE, 0, *n)

    def mouseReleaseEvent(self, e):
        btn = "left" if e.button() == Qt.LeftButton else "right" if e.button() == Qt.RightButton else "other"
        if self.engine and self.keymap_on and self.engine.mouse_button(btn, False): return
        if self._drag and self.client:
            n = self._norm(e.position()) or (0.5, 0.5)
            self.client.touch(UP, 0, *n); self._drag = False

    # ---- keyboard
    def keyPressEvent(self, e):
        if not (self.engine and self.keymap_on): return super().keyPressEvent(e)
        if e.isAutoRepeat(): return
        name = key_name(e)
        if name in ("F11",): return super().keyPressEvent(e)
        self.engine.key_down(name); self._sync_cursor()

    def keyReleaseEvent(self, e):
        if self.engine and self.keymap_on and not e.isAutoRepeat():
            self.engine.key_up(key_name(e))

    def focusOutEvent(self, e):
        if self.engine: self.engine.release_all(); self._sync_cursor()
        super().focusOutEvent(e)
