import hashlib
import math
import os
import random
import sys
import time
import urllib.request
from pathlib import Path

from PySide6.QtCore import Property, QPointF, Qt, QThread, QTimer, Signal, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import (QApplication, QComboBox, QDoubleSpinBox, QHBoxLayout, QLabel,
                               QMainWindow, QPlainTextEdit, QPushButton, QScrollArea, QSpinBox,
                               QVBoxLayout, QWidget, QSlider, QTabWidget)
import graph
import nodeSystem
import shared
import stats
from mainWindow import MainWindow
from startScreen import StartWindow
from shared import MAIN_STYLESHEET, PANEL_WIDTH, SIDEBAR_WIDTH, WINDOW_SIZE, Worker

if __name__ == "__main__":
    app = QApplication(sys.argv)
    shared.useFont()
    window = StartWindow()
    window.show()
    code = app.exec()
    # worker threads can't be cancelled and Qt aborts if it destroys one that's running
    os._exit(code)