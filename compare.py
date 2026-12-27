import csv
import time

from PySide6.QtCharts import QChart, QChartView, QLineSeries, QValueAxis
from PySide6.QtCore import QMargins, Qt
from PySide6.QtGui import QBrush, QColor, QCursor, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QToolTip, QVBoxLayout, QWidget

import shared

modelDashes = [Qt.SolidLine, Qt.DashLine, Qt.DotLine]
methodColors = {"Plain": "#c75d5d", "LoRA": "#d0a85d", "Replay": "#5daa78", "EWC": "#6a9fd0"}
chart = None
axes = []
note = None
table = None


# the run id of the moment the comparison was last reset, runs from before it are ignored but stay in the csv
def resetPath():
    return shared.AI.RESULTS_FILE.with_name("compare_reset.txt")


def resetCompare():
    resetPath().write_text(time.strftime("%Y%m%d-%H%M%S"))
    showCompare()


# the newest run for each learning method of each model, it needs two lessons before there is anything to forget
# each run is {lesson: {fact id: (lesson it was learned in, confidence in %)}}
def loadRuns():
    path = shared.AI.RESULTS_FILE
    if not path.exists():
        return {}
    cutoff = resetPath().read_text().strip() if resetPath().exists() else ""
    runs = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["run_id"] <= cutoff:
                continue
            run = runs.setdefault((row["model"], row["method"], row["run_id"]), {})
            facts = run.setdefault(int(row["lesson"]), {})
            facts[int(row["fact_id"])] = (int(row["learned_in_lesson"]), float(row["confidence"]) * 100)
    newest = {}
    for (model, method, runId), lessons in sorted(runs.items(), key=lambda item: item[0][2]):
        # a few old runs are missing their first lesson, there is nothing to score in those
        if 1 not in lessons or len(lessons) < 2:
            continue
        newest.setdefault(model, {})[method] = lessons
    return newest


# how sure the AI is of the lesson 1 facts after each lesson, as (lesson, average confidence)
def firstLessonCurve(run):
    points = []
    for k in sorted(run):
        scores = [conf for learned, conf in run[k].values() if learned == 1]
        points.append((k, sum(scores) / len(scores)))
    return points


# shows the lesson and confidence of the point under the mouse
def showPoint(name, point, over):
    if over:
        QToolTip.showText(QCursor.pos(), f"{name}\nLesson {point.x():.0f}: {point.y():.0f}%")
    else:
        QToolTip.hideText()


# redraws every time the page is shown so it never comes back blank
class CompareTab(QWidget):
    def showEvent(self, event):
        super().showEvent(event)
        showCompare()


# the page that compares the learning methods on the model picked in settings
def makeCompareTab():
    global note, chart
    note = QLabel()
    note.setWordWrap(True)
    note.setStyleSheet("color: #777777;")

    chart = QChart()
    chart.setBackgroundBrush(QBrush(QColor("#000000")))
    chart.setBackgroundRoundness(0)
    chart.setMargins(QMargins(0, 0, 0, 0))
    chart.legend().setLabelColor(QColor("#e6e6e6"))
    chart.legend().setAlignment(Qt.AlignBottom)

    lessons = QValueAxis()
    lessons.setRange(1, shared.AI.N_LESSONS)
    lessons.setTickCount(shared.AI.N_LESSONS)
    lessons.setLabelFormat("%d")
    lessons.setTitleText("Lesson")
    confidence = QValueAxis()
    confidence.setRange(0, 100)
    confidence.setTickCount(6)
    confidence.setLabelFormat("%d")
    confidence.setTitleText("Confidence in lesson 1 facts (%)")
    for axis in (lessons, confidence):
        axis.setLabelsColor(QColor("#e6e6e6"))
        axis.setTitleBrush(QBrush(QColor("#777777")))
        axis.setGridLineColor(QColor("#1c1c1c"))
        axis.setLinePenColor(QColor("#3a3a3a"))
    chart.addAxis(lessons, Qt.AlignBottom)
    chart.addAxis(confidence, Qt.AlignLeft)

    axes.extend([lessons, confidence])

    view = QChartView(chart)
    view.setRenderHint(QPainter.Antialiasing)
    view.setBackgroundBrush(QBrush(QColor("#000000")))
    view.setFrameShape(QChartView.NoFrame)

    global table
    table = QTableWidget(0, 4)
    table.setHorizontalHeaderLabels(["Model", "Method", "Lessons done", "Confidence in lesson 1 facts"])
    table.verticalHeader().hide()
    table.setEditTriggers(QTableWidget.NoEditTriggers)
    table.setSelectionMode(QTableWidget.NoSelection)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

    tab = CompareTab()
    layout = QVBoxLayout(tab)
    top = QHBoxLayout()
    top.addWidget(note, 1)
    resetButton = QPushButton("Reset comparison")
    resetButton.clicked.connect(resetCompare)
    top.addWidget(resetButton)
    layout.addLayout(top)
    layout.addWidget(view, 2)
    layout.addWidget(table, 1)
    return tab


# one row per run, showing how sure it still is of the lesson 1 facts
def fillTable(allRuns):
    table.setRowCount(0)
    for model in shared.AI.all_models():
        for method in shared.AI.METHODS:
            run = allRuns.get(model, {}).get(method)
            if not run:
                continue
            lesson, avg = firstLessonCurve(run)[-1]
            row = table.rowCount()
            table.insertRow(row)
            for col, value in enumerate([model, method, str(lesson), f"{avg:.0f}%"]):
                table.setItem(row, col, QTableWidgetItem(value))


# redraws the chart and table from every saved run, colors are the methods and the line style is the model
def showCompare():
    allRuns = loadRuns()
    chart.removeAllSeries()
    for place, model in enumerate(m for m in shared.AI.all_models() if m in allRuns):
        for method, run in allRuns[model].items():
            if not run:
                continue
            line = QLineSeries()
            line.setName(f"{model} {method}")
            line.setPen(QPen(QColor(methodColors[method]), 3, modelDashes[place % len(modelDashes)]))
            line.setPointsVisible(True)
            line.hovered.connect(lambda point, over, name=line.name(): showPoint(name, point, over))
            for k, avg in firstLessonCurve(run):
                line.append(k, avg)
            chart.addSeries(line)
            for axis in axes:
                line.attachAxis(axis)
    longest = max((len(run) for runs in allRuns.values() for run in runs.values()), default=0)
    axes[0].setRange(1, max(2, longest))
    axes[0].setTickCount(max(2, longest))
    fillTable(allRuns)
    if allRuns:
        note.setText("")
    else:
        note.setText("Nothing to compare yet")
