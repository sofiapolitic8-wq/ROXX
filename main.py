import sys
from PySide6.QtWidgets import QApplication
from xlvrox.theme import QSS
from xlvrox.ui import MainWindow

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("XlVROX")
    app.setStyleSheet(QSS)
    w = MainWindow(); w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
