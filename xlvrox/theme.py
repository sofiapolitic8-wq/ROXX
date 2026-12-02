ACCENT = "#7c5cff"
ACCENT_HOVER = "#947aff"
BG = "#14151c"
PANEL = "#1c1e29"
CARD = "#242736"
TEXT = "#e8e9f0"
MUTED = "#8b8fa8"

QSS = f"""
* {{ font-family: 'Segoe UI', 'Inter', sans-serif; font-size: 13px; color: {TEXT}; }}
QMainWindow, QDialog, QWidget#page {{ background: {BG}; }}
QWidget#sidebar {{ background: {PANEL}; }}
QLabel#title {{ font-size: 22px; font-weight: 700; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#logo {{ font-size: 20px; font-weight: 800; color: {ACCENT}; padding: 18px 12px; }}
QPushButton {{ background: {CARD}; border: 1px solid #323652; border-radius: 8px; padding: 8px 14px; }}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: #555872; }}
QPushButton#primary {{ background: {ACCENT}; border: none; font-weight: 600; color: white; }}
QPushButton#primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#danger:hover {{ border-color: #ff5c7c; }}
QPushButton#nav {{ background: transparent; border: none; text-align: left; padding: 12px 18px;
                   border-radius: 0; font-size: 14px; }}
QPushButton#nav:hover {{ background: {CARD}; }}
QPushButton#nav:checked {{ background: {CARD}; border-left: 3px solid {ACCENT}; font-weight: 600; }}
QPushButton#tool {{ padding: 6px 10px; border-radius: 6px; }}
QLineEdit, QComboBox, QSpinBox {{ background: {CARD}; border: 1px solid #323652; border-radius: 6px; padding: 6px; }}
QComboBox QAbstractItemView {{ background: {CARD}; selection-background-color: {ACCENT}; }}
QListWidget, QTableWidget {{ background: {PANEL}; border: 1px solid #2a2d42; border-radius: 10px; outline: none; }}
QListWidget::item {{ border-radius: 8px; padding: 8px; }}
QListWidget::item:selected, QTableWidget::item:selected {{ background: {ACCENT}; }}
QHeaderView::section {{ background: {PANEL}; border: none; padding: 8px; color: {MUTED}; }}
QPlainTextEdit {{ background: #0f1016; border: 1px solid #2a2d42; border-radius: 8px;
                  font-family: Consolas, monospace; font-size: 12px; }}
QStatusBar {{ background: {PANEL}; color: {MUTED}; }}
QCheckBox::indicator {{ width: 18px; height: 18px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: #3a3e5c; border-radius: 5px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
"""
