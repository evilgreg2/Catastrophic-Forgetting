import hashlib
import urllib.request
from pathlib import Path
from string import Template

from PySide6.QtCore import QPointF, QThread, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication

import colors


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


LOAD_STEPS = ["Checking the font", "Loading torch", "Loading the AI code"]


# everything slow the start screen waits on, a font failure isn't fatal so it just gets returned as a note
# report gets the number of steps that are done so far
def loadAll(report):
    note = None
    report(0)
    try:
        downloadFont()
    except Exception as err:
        note = f"Couldn't download the font ({err}), using the default one"
    report(1)
    # torch is the slowest import, doing it on its own is what lets the bar move before the AI code loads
    import torch
    report(2)
    loadAI()
    report(len(LOAD_STEPS))
    return note


# three linked dots on a dark square, the same look as the web in the graph
def appIcon():
    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(colors.PANEL))
    p.drawRoundedRect(0, 0, 64, 64, 14, 14)
    dots = [QPointF(18, 44), QPointF(32, 18), QPointF(48, 40)]
    p.setPen(QPen(QColor(colors.MUTED), 3))
    p.drawLine(dots[0], dots[1])
    p.drawLine(dots[1], dots[2])
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(colors.TEXT))
    for dot in dots:
        p.drawEllipse(dot, 6, 6)
    p.end()
    return QIcon(pix)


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


FONT_SMALL = 10
FONT_HEADING = 16
FONT_LARGE = 20
FONT_BIG = 30
FONT_TITLE = 72

SPACE_TINY = 2
SPACE_SMALL = 4
SPACE_MEDIUM = 8
SPACE_LARGE = 16

WINDOW_SIZE = (1500, 900)
SIDEBAR_WIDTH = 200
PANEL_WIDTH = 260

MAIN_STYLESHEET = Template("""
QMainWindow, QWidget#page, QWidget#helpWindow { background-color: $BG; }
QWidget { color: $TEXT; }
QLabel { background: transparent; }

QWidget#sidebar, QWidget#settingsContent, QScrollArea#settingsPanel,
QScrollArea#settingsPanel QWidget#qt_scrollarea_viewport { background-color: $PANEL; }
QScrollArea#sidebarScroll, QScrollArea#sidebarScroll QWidget#qt_scrollarea_viewport { background: transparent; border: none; }
QScrollArea#statsScroll, QScrollArea#statsScroll QWidget#qt_scrollarea_viewport { background-color: $BG; border: none; }
QLabel#card { background-color: $RAISED; border: 1px solid $EDGE; border-radius: 6px; padding: ${SPACE_MEDIUM}px; color: $TEXT_SOFT; }
QWidget#hint { background-color: $PANEL; border: 1px solid $LINE; border-radius: 6px; }
QWidget#sidebar { border: 1px solid $LINE; border-radius: 6px; }
QWidget#section { border-top: 1px solid $LINE; }
QScrollArea#settingsPanel { border: none; }

QWidget#graphArea { background-color: $BG; border: 1px solid $LINE; }
QPlainTextEdit { background-color: $BG; color: $TEXT_SOFT; border: none; border-top: 1px solid $LINE; padding: ${SPACE_MEDIUM}px; font-family: monospace; }

QTabWidget::pane { border: 1px solid $LINE; background-color: $BG; top: -1px; }
QTabBar::tab { background-color: $BG; color: $MUTED; padding: ${SPACE_MEDIUM}px 20px; margin-right: ${SPACE_SMALL}px; border: none; border-bottom: 2px solid transparent; }
QTabBar::tab:selected { color: $TEXT; border-bottom: 2px solid $TEXT; }
QTabBar::tab:hover { color: $TEXT; }

QTableWidget { background-color: $BG; gridline-color: $LINE; border: none; selection-background-color: $RAISED; selection-color: $TEXT; }
QTableWidget::item { padding: ${SPACE_SMALL}px ${SPACE_MEDIUM}px; }
QHeaderView::section { background-color: $PANEL; color: $MUTED; border: none; border-bottom: 1px solid $LINE; padding: ${SPACE_MEDIUM}px; }

QPushButton { background-color: $RAISED; border: 1px solid $EDGE; border-radius: 6px; padding: ${SPACE_MEDIUM}px; }
QPushButton:hover { background-color: $RAISED_HOVER; border-color: $MUTED; }
QPushButton:pressed { background-color: $RAISED_PRESSED; }
QPushButton:checked { background-color: $RAISED_PRESSED; border-color: $TEXT; }
QPushButton:focus { border-color: $MUTED; }
QPushButton#fold { padding: ${SPACE_TINY}px ${SPACE_MEDIUM}px; }
QPushButton:disabled { background-color: $LINE; color: $MUTED; }
QPushButton#primary { background-color: $TEXT; color: $BG; border-color: $TEXT; font-weight: bold; }
QPushButton#primary:hover { background-color: #ffffff; }
QPushButton#primary:pressed { background-color: $TEXT_SOFT; }
QPushButton#primary:disabled { background-color: $LINE; color: $MUTED; border-color: $EDGE; }

QToolTip { background-color: $RAISED; color: $TEXT; border: 1px solid $EDGE; padding: ${SPACE_SMALL}px; }

QMenu { background-color: $RAISED; border: 1px solid $EDGE; padding: ${SPACE_SMALL}px; }
QMenu::item { padding: ${SPACE_SMALL}px ${SPACE_LARGE}px; border-radius: 4px; }
QMenu::item:selected { background-color: $RAISED_PRESSED; }

QListWidget { background-color: $PANEL; border: none; outline: none; padding: ${SPACE_SMALL}px; }
QListWidget::item { padding: ${SPACE_MEDIUM}px; border-radius: 4px; }
QListWidget::item:selected { background-color: $RAISED; color: $TEXT; }
QTextBrowser { background-color: $BG; border: none; padding: ${SPACE_LARGE}px; }

QStatusBar { background-color: $PANEL; color: $MUTED; border-top: 1px solid $LINE; padding-left: ${SPACE_MEDIUM}px; }
QStatusBar::item { border: none; }

QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: $RAISED; border: 1px solid $EDGE; border-radius: 4px; padding: 3px;
}
QLineEdit { background-color: $RAISED; border: 1px solid $EDGE; border-radius: 4px; padding: 6px; }
QLineEdit:focus { border: 1px solid $MUTED; }
QComboBox QAbstractItemView {
    background-color: $LINE; border: 1px solid $EDGE; selection-background-color: $RAISED_PRESSED;
}

QScrollBar:vertical { background: $PANEL; width: 10px; }
QScrollBar::handle:vertical { background: $EDGE; border-radius: 5px; min-height: 20px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }

QSlider::groove:horizontal { background: $EDGE; height: 4px; border-radius: 2px; }
QSlider::sub-page:horizontal { background: $MUTED; border-radius: 2px; }
QSlider::handle:horizontal { background: $TEXT; width: 12px; margin: -5px 0; border-radius: 6px; }
QSlider::handle:horizontal:disabled { background: $DIM; }
""").substitute(vars(colors), SPACE_LARGE=SPACE_LARGE, SPACE_TINY=SPACE_TINY, SPACE_SMALL=SPACE_SMALL, SPACE_MEDIUM=SPACE_MEDIUM)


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
