import csv
import time

from PySide6.QtCharts import QChart, QChartView, QLineSeries, QValueAxis
from PySide6.QtCore import QMargins, Qt
from PySide6.QtGui import QBrush, QColor, QCursor, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QToolTip, QVBoxLayout, QWidget

import shared
import stats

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


# the newest finished run for each learning method of each model, a run only counts once it has reached the last lesson
# each run is {lesson: {fact id: (lesson it was learned in, confidence in %)}}
def loadRuns():
    path = shared.AI.RESULTS_FILE
    if not path.exists():
        return {}
    cutoff = resetPath().read_text().strip() if resetPath().exists() else ""
    runs = {}
    finished = set()
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["run_id"] <= cutoff:
                continue
            # files saved before the finished column existed count a run as finished once it reached the last lesson
            if row.get("finished", int(row["lesson"]) >= shared.AI.N_LESSONS) in (True, "True"):
                finished.add(row["run_id"])
            run = runs.setdefault((row["model"], row["method"], row["run_id"]), {})
            facts = run.setdefault(int(row["lesson"]), {})
            facts[int(row["fact_id"])] = (int(row["learned_in_lesson"]), float(row["confidence"]) * 100)
    newest = {}
    for (model, method, runId), lessons in sorted(runs.items(), key=lambda item: item[0][2]):
        if runId not in finished:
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


# how a run's lesson 1 facts look after a lesson as (still remembered, forgotten, average confidence, how many facts)
def firstLessonScore(run, lesson):
    kept = lost = 0
    scores = []
    for fact, (learned, now) in run[lesson].items():
        if learned != 1:
            continue
        scores.append(now)
        status = stats.factStatus(now, max(run[k][fact][1] for k in run if k <= lesson))
        if status == "Learned":
            kept += 1
        elif status != "Weak":
            lost += 1
    return kept, lost, sum(scores) / len(scores), len(scores)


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
    confidence.setTitleText("Confidence (%)")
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
    table = QTableWidget(0, 6)
    table.setHorizontalHeaderLabels(["Model", "Method", "After lesson", "Still remembered", "Forgotten", "Confidence"])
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


# every model gets its own block of rows, best method first, scored on the lesson 1 facts after the last lesson all its methods have reached
# a method with fewer than 2 lessons can't show any forgetting yet, so it's greyed out under the rest
def fillTable(allRuns):
    table.setRowCount(0)
    for model in shared.AI.all_models():
        if model not in allRuns:
            continue
        runs = allRuns[model]
        ready = {method: run for method, run in runs.items() if run and len(run) >= 2}
        lesson = min((len(run) for run in ready.values()), default=0)
        scores = {method: firstLessonScore(run, lesson) for method, run in ready.items()}
        for place, method in enumerate(sorted(scores, key=lambda m: -scores[m][2])):
            kept, lost, avg, total = scores[method]
            addRow([model, method, str(lesson), f"{kept} of {total}", str(lost), f"{avg:.0f}%"],
                   "#5daa78" if place == 0 and len(scores) > 1 else None)
        for method in shared.AI.METHODS:
            if method not in scores:
                addRow([model, method, "", "Run this method to compare" if method not in runs else "Run more lessons to compare"], "#777777")


def addRow(values, color):
    row = table.rowCount()
    table.insertRow(row)
    for col, value in enumerate(values):
        item = QTableWidgetItem(value)
        if color:
            item.setForeground(QColor(color))
        table.setItem(row, col, item)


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
        note.setText("How sure the AI still is of the facts from lesson 1, for every model and method that has been run")
    else:
        note.setText("Nothing to compare yet. Finish all the lessons with a method and it shows up here.")
