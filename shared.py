import hashlib
import urllib.request
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication


AI = None


# AI imports torch which is slow, so it only loads once the window is already up
def loadAI():
    global AI
    import AI as ai
    AI = ai


fontPath = Path(__file__).resolve().parent / "fonts" / "Exo2-Light.ttf"
fontUrl = "https://raw.githubusercontent.com/googlefonts/Exo-2.0/master/fonts/ttf/Exo2-Light.ttf"
fontHash = "5bc24704e513d033e71780825684611b907008db7609d6c265cef212200c2a82"
fontReady = False


# grabs the font on first run and checks the hash so we know it's the real file
def downloadFont():
    if fontPath.exists():
        return
    data = urllib.request.urlopen(fontUrl, timeout=15).read()
    if hashlib.sha256(data).hexdigest() != fontHash:
        raise RuntimeError("file didn't match its checksum")
    fontPath.parent.mkdir(exist_ok=True)
    fontPath.write_bytes(data)


# everything slow the start screen waits on, a font failure isn't fatal so it just gets returned as a note
def loadAll():
    note = None
    try:
        downloadFont()
    except Exception as err:
        note = f"Couldn't download the font ({err}), using the default one"
    loadAI()
    return note


# sets the app font once the file exists
def useFont():
    global fontReady
    if fontReady or not fontPath.exists():
        return
    fid = QFontDatabase.addApplicationFont(str(fontPath))
    if fid < 0:
        return
    QApplication.setFont(QFont(QFontDatabase.applicationFontFamilies(fid)[0], 9))
    fontReady = True


WINDOW_SIZE = (1500, 900)
SIDEBAR_WIDTH = 200
PANEL_WIDTH = 260

MAIN_STYLESHEET = """
QMainWindow, QWidget#page { background-color: #000000; }
QWidget { color: #e6e6e6; }
QLabel { background: transparent; }

QWidget#sidebar, QWidget#settingsContent, QScrollArea#settingsPanel,
QScrollArea#settingsPanel QWidget#qt_scrollarea_viewport { background-color: #141414; }
QScrollArea#settingsPanel { border: none; }

QWidget#graphArea { background-color: #000000; border: 1px solid #1c1c1c; }
QPlainTextEdit { background-color: #000000; color: #e6e6e6; border: none; }

QTabWidget::pane { border: 1px solid #1c1c1c; background-color: #000000; top: -1px; }
QTabBar::tab { background-color: #141414; color: #777777; padding: 6px 18px; border: 1px solid #1c1c1c; border-bottom: none; }
QTabBar::tab:selected { background-color: #000000; color: #e6e6e6; }
QTabBar::tab:hover { color: #e6e6e6; }

QTableWidget { background-color: #000000; gridline-color: #1c1c1c; border: none; selection-background-color: #262626; }
QHeaderView::section { background-color: #141414; color: #777777; border: none; border-bottom: 1px solid #1c1c1c; padding: 4px; }

QPushButton { background-color: #262626; border: 1px solid #3a3a3a; border-radius: 4px; padding: 6px; }
QPushButton:hover { background-color: #333333; }
QPushButton:pressed, QPushButton:checked { background-color: #404040; }
QPushButton:disabled { background-color: #1c1c1c; color: #777777; }

QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #262626; border: 1px solid #3a3a3a; border-radius: 4px; padding: 3px;
}
QLineEdit { background-color: #262626; border: 1px solid #3a3a3a; border-radius: 4px; padding: 6px; }
QLineEdit:focus { border: 1px solid #777777; }
QComboBox QAbstractItemView {
    background-color: #1c1c1c; border: 1px solid #3a3a3a; selection-background-color: #404040;
}

QScrollBar:vertical { background: #141414; width: 10px; }
QScrollBar::handle:vertical { background: #3a3a3a; border-radius: 5px; min-height: 20px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }

QSlider::groove:horizontal { background: #3a3a3a; height: 4px; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #777777; border-radius: 2px; }
QSlider::handle:horizontal { background: #e6e6e6; width: 12px; margin: -5px 0; border-radius: 6px; }
QSlider::handle:horizontal:disabled { background: #555555; }
"""


class Worker(QThread):
    done = Signal(object)
    failed = Signal(str)


    # stores what to run and the args for it
    def __init__(self, function, *args):
        super().__init__()
        self.function = function
        self.args = args

    # runs the function off the main thread and sends back the result or the error
    def run(self):
        try:
            self.done.emit(self.function(*self.args))
        except Exception as error:
            self.failed.emit(str(error))
