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
from shared import MAIN_STYLESHEET, PANEL_WIDTH, SIDEBAR_WIDTH, WINDOW_SIZE, Worker

NODE_COUNT = 70
NODE_SPEED = 10
LINK_DISTANCE = 140
BACKGROUND_COLOR = (0, 0, 0)
NODE_COLOR = (255, 255, 255)
GLOW_RADIUS_SCALE = 9
GLOW_ALPHA = 90


class DriftingNodes(QWidget):
    # makes the dots with random spots and speeds, plus the haze and timer
    def __init__(self):
        super().__init__()
        self.last_tick = time.monotonic()
        self.nodes = []
        for _ in range(NODE_COUNT):
            angle = random.uniform(0, 2 * math.pi)
            speed = NODE_SPEED * random.uniform(0.5, 1.5)
            self.nodes.append({
                "x": random.uniform(0, WINDOW_SIZE[0]), "y": random.uniform(0, WINDOW_SIZE[1]),
                "vx": math.cos(angle) * speed, "vy": math.sin(angle) * speed,
                "size": random.uniform(2.0, 3.5),
            })

        self.hazeData = graph.hazePixels(1024)
        self.haze = QImage(self.hazeData.data, 1024, 1024, 1024, QImage.Format_Grayscale8)

        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.step)

    # start moving the dots when the widget shows up
    def showEvent(self, event):
        super().showEvent(event)
        self.last_tick = time.monotonic()
        self.timer.start(16)

    # stop the timer when it's hidden so it isn't running for nothing
    def hideEvent(self, event):
        super().hideEvent(event)
        self.timer.stop()

    # moves every dot a bit and wraps them around the edges
    def step(self):
        now = time.monotonic()
        dt = min(now - self.last_tick, 0.05)
        self.last_tick = now
        width, height = max(self.width(), 1), max(self.height(), 1)
        for node in self.nodes:
            node["x"] = (node["x"] + node["vx"] * dt) % width
            node["y"] = (node["y"] + node["vy"] * dt) % height
        self.update()

    # background, haze, lines between close dots, then glow and the dots
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor(*BACKGROUND_COLOR))
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawImage(self.rect(), self.haze)

        for i, a in enumerate(self.nodes):
            for b in self.nodes[i + 1:]:
                distance = math.hypot(a["x"] - b["x"], a["y"] - b["y"])
                if distance >= LINK_DISTANCE:
                    continue
                closeness = 1 - distance / LINK_DISTANCE
                painter.setPen(QPen(QColor(*NODE_COLOR, int(140 * closeness)), 1.0))
                painter.drawLine(QPointF(a["x"], a["y"]), QPointF(b["x"], b["y"]))

        painter.setPen(Qt.NoPen)

        # plus mode so overlapping glows add up
        painter.setCompositionMode(QPainter.CompositionMode_Plus)
        for node in self.nodes:
            pos = QPointF(node["x"], node["y"])
            r = node["size"] * GLOW_RADIUS_SCALE
            glow = QRadialGradient(pos, r)
            glow.setColorAt(0, QColor(*NODE_COLOR, GLOW_ALPHA))
            glow.setColorAt(0.35, QColor(*NODE_COLOR, 20))
            glow.setColorAt(1, QColor(*NODE_COLOR, 0))
            painter.setBrush(glow)
            painter.drawEllipse(pos, r, r)

        painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
        painter.setBrush(QColor(*NODE_COLOR, 230))
        for node in self.nodes:
            painter.drawEllipse(QPointF(node["x"], node["y"]), node["size"], node["size"])


class StartButton(QPushButton):
    # text size starts at 20 and has an animation for the hover grow
    def __init__(self, text):
        super().__init__(text)
        self.normalSize = 20
        self.grow = QPropertyAnimation(self, b"textSize")
        self.grow.setDuration(120)
        self.setTextSize(self.normalSize)

    # getter for the textSize property below
    def getTextSize(self):
        return self.font().pixelSize()

    # setter for the textSize property so it can be animated
    def setTextSize(self, size):
        font = self.font()
        font.setPixelSize(size)
        self.setFont(font)

    textSize = Property(int, getTextSize, setTextSize)

    # text grows a little when the mouse is over the button
    def enterEvent(self, event):
        self.grow.stop()
        self.grow.setEndValue(self.normalSize + 2)
        self.grow.start()
        super().enterEvent(event)

    # text shrinks back when the mouse leaves
    def leaveEvent(self, event):
        self.grow.stop()
        self.grow.setEndValue(self.normalSize)
        self.grow.start()
        super().leaveEvent(event)


class StartWindow(QMainWindow):
    # loads the AI in the background and keeps the start button locked until it's done
    def __init__(self):
        super().__init__()
        self.resize(*WINDOW_SIZE)

        self.create_UI()
        self.startButton.clicked.connect(self.open_main_window)

        self.startButton.setEnabled(False)
        self.startButton.setText("Loading...")
        self.loader = Worker(shared.loadAll)
        self.loader.done.connect(self.aiReady)
        self.loader.failed.connect(self.aiFailed)
        QTimer.singleShot(50, self.loader.start)

    # loading finished, so unlock the start button
    def aiReady(self, result):
        if result:
            print(result)
        shared.useFont()
        self.titleText.setStyleSheet(self.titleText.styleSheet())
        self.subtitleText.setStyleSheet(self.subtitleText.styleSheet())
        self.startButton.setText("Start")
        self.startButton.setEnabled(True)

    # the AI didn't load so there's nothing to start
    def aiFailed(self, error):
        self.startButton.setText("Couldn't load AI")

    # title, subtitle and start button on top of the moving dots
    def create_UI(self):
        self.startButton = StartButton("Start")
        self.startButton.setMinimumSize(210, 50)
        self.startButton.setStyleSheet("""
            QPushButton { background-color: #262626; color: #e6e6e6; border: 1px solid #3a3a3a; border-radius: 4px; }
            QPushButton:hover { background-color: #333333; }
            QPushButton:pressed { background-color: #404040; }
            QPushButton:disabled { background-color: #1c1c1c; color: #777777; }
        """)
        self.titleText = QLabel("Recall")
        self.titleText.setStyleSheet("font-size: 48px; font-weight: 300; letter-spacing: 4px; color: white;")
        self.titleText.setAlignment(Qt.AlignCenter)
        self.subtitleText = QLabel("Local AI Model Learning and Forgetting Visualizer")
        self.subtitleText.setStyleSheet("font-size: 16px; letter-spacing: 2px; color: #aaaaaa;")
        self.subtitleText.setAlignment(Qt.AlignCenter)

        layout = QVBoxLayout()
        layout.addStretch()
        layout.addWidget(self.titleText)
        layout.addWidget(self.subtitleText)
        layout.addSpacing(18)
        layout.addWidget(self.startButton, alignment=Qt.AlignHCenter)
        layout.addStretch()

        central = DriftingNodes()
        central.setLayout(layout)
        self.setCentralWidget(central)

    # swaps the start screen for the main window
    def open_main_window(self):
        self.main_window = MainWindow()
        self.setCentralWidget(self.main_window)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    shared.useFont()
    window = StartWindow()
    window.show()
    code = app.exec()
    # worker threads can't be cancelled and Qt aborts if it destroys one that's running
    os._exit(code)