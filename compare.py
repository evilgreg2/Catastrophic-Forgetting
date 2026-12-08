import csv

from PySide6.QtCharts import QChart, QChartView, QLineSeries, QValueAxis
from PySide6.QtCore import QMargins, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen
from PySide6.QtWidgets import QHeaderView, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

import shared
import stats

methodColors = {"Plain": "#c75d5d", "LoRA": "#d0a85d", "Replay": "#5daa78", "EWC": "#6a9fd0"}
lines = {}
note = None
table = None
tableNote = None


# the saved run with the most lessons for each learning method of each model, a later run wins a tie
# each run is {lesson: {fact id: (lesson it was learned in, confidence in %)}}
def loadRuns():
    path = shared.AI.RESULTS_FILE
    if not path.exists():
        return {}
    runs = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            run = runs.setdefault((row["model"], row["method"], row["run_id"]), {})
            facts = run.setdefault(int(row["lesson"]), {})
            facts[int(row["fact_id"])] = (int(row["learned_in_lesson"]), float(row["confidence"]) * 100)
    best = {}
    for (model, method, runId), lessons in sorted(runs.items(), key=lambda item: item[0][2]):
        mine = best.setdefault(model, {})
        if method not in mine or len(lessons) >= len(mine[method]):
            mine[method] = lessons
    return best


# how sure the AI is of the lesson 1 facts after each lesson, as (lesson, average confidence)
def firstLessonCurve(run):
    points = []
    for k in sorted(run):
        scores = [conf for learned, conf in run[k].values() if learned == 1]
        points.append((k, sum(scores) / len(scores)))
    return points


# how a run's lesson 1 facts look after a lesson as (still remembered, forgotten, average confidence)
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
    return kept, lost, sum(scores) / len(scores)


# the page that compares the learning methods on the model picked in settings
def makeCompareTab():
    global note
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

    for method in shared.AI.METHODS:
        line = QLineSeries()
        line.setName(method)
        line.setPen(QPen(QColor(methodColors[method]), 3))
        line.setPointsVisible(True)
        chart.addSeries(line)
        line.attachAxis(lessons)
        line.attachAxis(confidence)
        lines[method] = line

    view = QChartView(chart)
    view.setRenderHint(QPainter.Antialiasing)
    view.setBackgroundBrush(QBrush(QColor("#000000")))
    view.setFrameShape(QChartView.NoFrame)

    global table, tableNote
    table = QTableWidget(0, 4)
    table.setHorizontalHeaderLabels(["Method", "Still remembered", "Forgotten", "Confidence"])
    table.verticalHeader().hide()
    table.setEditTriggers(QTableWidget.NoEditTriggers)
    table.setSelectionMode(QTableWidget.NoSelection)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    table.setFixedHeight(40 + 30 * len(shared.AI.METHODS))
    tableNote = QLabel()
    tableNote.setStyleSheet("color: #777777;")

    tab = QWidget()
    layout = QVBoxLayout(tab)
    layout.addWidget(note)
    layout.addWidget(view, 1)
    layout.addWidget(tableNote)
    layout.addWidget(table)
    return tab


# one row per method, best first, scored on the lesson 1 facts after the last lesson every method has reached
# a method with fewer than 2 lessons can't show any forgetting yet, so it's greyed out under the rest
def fillTable(runs):
    table.setRowCount(0)
    ready = {method: run for method, run in runs.items() if len(run) >= 2}
    scores = {}
    if ready:
        lesson = min(len(run) for run in ready.values())
        tableNote.setText(f"After lesson {lesson}, the last one every method has reached")
        scores = {method: firstLessonScore(run, lesson) for method, run in ready.items()}
    else:
        tableNote.setText("Run a method for at least 2 lessons to see how it compares")
    for method in sorted(scores, key=lambda m: -scores[m][2]):
        kept, lost, avg = scores[method]
        row = table.rowCount()
        table.insertRow(row)
        for col, value in enumerate([method, f"{kept} of {kept + lost}", str(lost), f"{avg:.0f}%"]):
            item = QTableWidgetItem(value)
            if row == 0 and len(scores) > 1:
                item.setForeground(QColor("#5daa78"))
            table.setItem(row, col, item)
    for method in shared.AI.METHODS:
        if method in scores:
            continue
        row = table.rowCount()
        table.insertRow(row)
        table.setItem(row, 0, QTableWidgetItem(method))
        table.setItem(row, 1, QTableWidgetItem("Run this method to compare" if method not in runs else "Run more lessons to compare"))
        for col in range(2):
            table.item(row, col).setForeground(QColor("#777777"))


# redraws the chart from the saved runs of one model
def showCompare(model):
    runs = loadRuns().get(model, {})
    for method, line in lines.items():
        line.clear()
        if method in runs:
            for k, avg in firstLessonCurve(runs[method]):
                line.append(k, avg)
    fillTable(runs)
    note.setText(f"{model}: how sure the AI still is of the facts from lesson 1")
