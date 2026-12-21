import math
import random
import time

from PySide6.QtCore import Property, QPointF, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QLabel, QMainWindow, QProgressBar, QPushButton, QVBoxLayout, QWidget

import colors
import graph
import shared
from mainWindow import MainWindow
from shared import FONT_HEADING, FONT_LARGE, FONT_SMALL, FONT_TITLE, SPACE_LARGE, SPACE_MEDIUM, WINDOW_SIZE, Worker


NODE_COUNT = 60
NODE_SPEED = 8
LINK_DISTANCE = 140
BACKGROUND_COLOR = (0, 0, 0)
NODE_COLOR = (255, 255, 255)
GLOW_RADIUS_SCALE = 9
GLOW_ALPHA = 70
SCRIM_RADIUS = 340
SCRIM_ALPHA = 200
COLUMN_WIDTH = 520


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

        # dark patch behind the title column so dots drifting past don't cut across the text
        center = QPointF(self.width() / 2, self.height() * 0.45)
        scrim = QRadialGradient(center, SCRIM_RADIUS)
        scrim.setColorAt(0, QColor(*BACKGROUND_COLOR, SCRIM_ALPHA))
        scrim.setColorAt(1, QColor(*BACKGROUND_COLOR, 0))
        painter.setBrush(scrim)
        painter.drawEllipse(center, SCRIM_RADIUS, SCRIM_RADIUS)


class StartButton(QPushButton):
    # text size starts at 20 and has an animation for the hover grow
    def __init__(self, text):
        super().__init__(text)
        self.normalSize = FONT_LARGE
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
    loadStep = Signal(int)

    # loads the AI in the background and keeps the start button locked until it's done
    def __init__(self):
        super().__init__()
        self.resize(*WINDOW_SIZE)
        self.setWindowTitle("Recall")

        self.create_UI()
        self.startButton.clicked.connect(self.open_main_window)

        self.startButton.setEnabled(False)
        self.startButton.setText("Loading...")
        self.loader = Worker(shared.loadAll, self.loadStep.emit)
        self.loadStep.connect(self.show_step)
        self.loader.done.connect(self.aiReady)
        self.loader.failed.connect(self.aiFailed)
        QTimer.singleShot(50, self.loader.start)

    # moves the bar and says which step is running now
    def show_step(self, done):
        self.loadBar.setValue(done)
        if done < len(shared.LOAD_STEPS):
            self.stepText.setText(shared.LOAD_STEPS[done] + "...")
        else:
            self.stepText.setText("Ready")

    # loading finished, so unlock the start button
    def aiReady(self, result):
        if result:
            print(result)
        shared.useFont()
        self.titleText.setStyleSheet(self.titleText.styleSheet())
        self.subtitleText.setStyleSheet(self.subtitleText.styleSheet())
        self.loadBar.hide()
        self.startButton.setText("Start")
        self.startButton.setEnabled(True)

    # the AI didn't load so there's nothing to start
    def aiFailed(self, error):
        self.loadBar.hide()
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
        self.titleText.setStyleSheet(f"font-size: {FONT_TITLE}px; font-weight: 300; letter-spacing: 10px; color: white;")
        self.titleText.setAlignment(Qt.AlignCenter)
        self.subtitleText = QLabel("Local AI Model Learning and Forgetting Visualizer")
        self.subtitleText.setWordWrap(True)
        self.subtitleText.setStyleSheet(f"font-size: {FONT_HEADING}px; letter-spacing: 2px; color: #aaaaaa;")
        self.subtitleText.setAlignment(Qt.AlignCenter)

        self.loadBar = QProgressBar()
        self.loadBar.setRange(0, len(shared.LOAD_STEPS))
        self.loadBar.setTextVisible(False)
        self.loadBar.setFixedSize(320, 4)
        self.loadBar.setStyleSheet(f"QProgressBar {{ background-color: {colors.LINE}; border: none; border-radius: 2px; }}"
                                   f"QProgressBar::chunk {{ background-color: {colors.TEXT}; border-radius: 2px; }}")

        self.stepText = QLabel(shared.LOAD_STEPS[0] + "...")
        self.stepText.setAlignment(Qt.AlignCenter)
        self.stepText.setStyleSheet(f"font-size: {FONT_SMALL}px; letter-spacing: 1px; color: {colors.MUTED};")

        # one centered column, a bit above the middle so it looks balanced
        column = QWidget()
        column.setFixedWidth(COLUMN_WIDTH)
        col = QVBoxLayout(column)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(SPACE_MEDIUM)
        col.addWidget(self.titleText)
        col.addSpacing(SPACE_MEDIUM)
        col.addWidget(self.subtitleText)
        col.addSpacing(SPACE_LARGE * 2)
        col.addWidget(self.loadBar, alignment=Qt.AlignHCenter)
        col.addWidget(self.stepText)
        col.addSpacing(SPACE_LARGE)
        col.addWidget(self.startButton, alignment=Qt.AlignHCenter)

        layout = QVBoxLayout()
        layout.addStretch(2)
        layout.addWidget(column, alignment=Qt.AlignHCenter)
        layout.addStretch(3)

        central = DriftingNodes()
        central.setLayout(layout)
        self.setCentralWidget(central)

    # swaps the start screen for the main window
    def open_main_window(self):
        self.main_window = MainWindow()
        self.setCentralWidget(self.main_window)
