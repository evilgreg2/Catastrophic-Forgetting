import csv

from PySide6.QtCharts import QChart, QChartView, QLineSeries, QValueAxis
from PySide6.QtCore import QMargins, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QHeaderView, QLabel, QPushButton, QScrollArea, QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

import colors
import graph
from shared import FONT_BIG, FONT_SMALL, SPACE_LARGE

forgetDrop = 20
tourMin = 5
forgottenDrop = 50
weakBelow = 50
summary = None
pages = None
oldLine = None
newLine = None
table = None
numbers = {}
lostButton = None
allButton = None
lostNote = None
onFactClick = None


# the page that explains what the AI learned and forgot
def makeStatsTab():
    global summary, pages
    pages = QStackedWidget()
    summary = QLabel("Teach a lesson to see what the AI learned and forgot.")
    summary.setWordWrap(True)
    why = QLabel("Why does it forget? The AI learns by nudging its numbers a little. Every new lesson nudges them to fit the new facts, "
                 "which can overwrite the numbers that held older facts. That is called catastrophic forgetting.")
    why.setWordWrap(True)
    caption = QLabel("The white line is what the AI already knew. It falls each time it learns something new.")
    caption.setWordWrap(True)
    caption.setStyleSheet("color: #777777;")
    why.setStyleSheet("color: #777777;")

    tab = QWidget()
    layout = QVBoxLayout(tab)
    layout.setSpacing(SPACE_LARGE)
    layout.addWidget(makeSection("Latest lesson", makeNumberCards(), summary))
    layout.addWidget(makeSection("Over time", makeForgettingChart(), caption, why))
    layout.addWidget(makeSection("Facts", makeTableFilter(), makeFactsTable()), 1)

    # the page is taller than a small window, so it scrolls
    scroll = QScrollArea()
    scroll.setObjectName("statsScroll")
    scroll.setWidget(tab)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QScrollArea.NoFrame)

    empty = QLabel("Nothing to show yet.\nTeach the first lesson and what the AI learned and forgot will show up here.")
    empty.setAlignment(Qt.AlignCenter)
    empty.setStyleSheet(f"color: {colors.MUTED};")
    pages.addWidget(empty)
    pages.addWidget(scroll)
    return pages


# works out how sure the AI is of new and old facts after each lesson and which old facts dropped a lot
def lessonStats(history):
    stats = []
    for k in range(1, len(history)):
        now = history[k]["nodes"]
        before = history[k - 1]["nodes"]
        new, old, oldBefore, dropped = [], [], [], []
        kept = lost = 0
        for name, data in now.items():
            if not data["taught"]:
                continue
            if graph.factInfo[name]["lesson"] == k:
                new.append(data["confidence"])
                continue
            old.append(data["confidence"])
            oldBefore.append(before[name]["confidence"])
            status = factStatus(data["confidence"], bestConfidence(history[:k + 1], name))
            if status == "Learned":
                kept += 1
            elif status != "Weak":
                lost += 1
            drop = before[name]["confidence"] - data["confidence"]
            if drop > forgetDrop:
                dropped.append((drop, name))
        dropped.sort(reverse=True)
        stats.append({
            "lesson": k,
            "newCount": len(new),
            "new": sum(new) / len(new) if new else None,
            "old": sum(old) / len(old) if old else None,
            "oldBefore": sum(oldBefore) / len(oldBefore) if oldBefore else None,
            "dropped": dropped,
            "oldCount": len(old),
            "kept": kept,
            "lost": lost,
        })
    return stats


# one plain paragraph about the latest lesson
def summaryText(stats):
    if not stats:
        return "Teach a lesson to see what the AI learned and forgot."
    s = stats[-1]
    text = f"Lesson {s['lesson']}: learned {s['newCount']} new facts and is {s['new']:.0f}% sure of them on average."
    if s["old"] is None:
        return text + " There are no older facts to forget yet."
    text += f" The older facts went from {s['oldBefore']:.0f}% to {s['old']:.0f}% sure."
    if not s["dropped"]:
        return text + f" None of them dropped by more than {forgetDrop} points."
    drop, name = s["dropped"][0]
    return text + f" {len(s['dropped'])} dropped by more than {forgetDrop} points. The biggest was \"{graph.factInfo[name]['text']}\" which fell {drop:.0f} points."


# the older facts that moved at least tourMin points in the latest lesson, biggest drops first and then the gains
def changedFacts(history):
    before, now = history[-2]["nodes"], history[-1]["nodes"]
    lesson = len(history) - 1
    drops, gains = [], []
    for name, data in now.items():
        if not data["taught"] or graph.factInfo[name]["lesson"] == lesson:
            continue
        change = data["confidence"] - before[name]["confidence"]
        if change <= -tourMin:
            drops.append((change, name))
        elif change >= tourMin:
            gains.append((-change, name))
    return [name for change, name in sorted(drops) + sorted(gains)]


# a short reason a fact moved in the latest lesson, a newer fact that shares its name is the usual cause
def whyText(history, name):
    k = len(history) - 1
    dropped = history[-1]["nodes"][name]["confidence"] < history[-2]["nodes"][name]["confidence"]
    newer = graph.newerFacts(name, k)
    if newer:
        text = f"Lesson {k} taught a new fact with the same name:<br>{graph.factInfo[newer[0]]['text']}<br><br>"
        if dropped:
            return text + "Learning the new one pushed out the old one."
        return text + "Seeing the name again helped the AI remember this one too."
    if dropped:
        return f"No new fact shares its name. The AI nudged its numbers to fit lesson {k}, and that overwrote some of what held this fact."
    return f"No new fact shares its name. The AI nudged its numbers to fit lesson {k}, and that happened to help this fact."


# line chart of how sure the AI is of old and new facts after each lesson
def makeForgettingChart():
    global oldLine, newLine
    import AI
    oldLine = QLineSeries()
    oldLine.setName("Older facts")
    oldLine.setPen(QPen(QColor("#e6e6e6"), 3))
    oldLine.setPointsVisible(True)
    newLine = QLineSeries()
    newLine.setName("New facts")
    newLine.setPen(QPen(QColor("#777777"), 2))
    newLine.setPointsVisible(True)

    chart = QChart()
    chart.addSeries(oldLine)
    chart.addSeries(newLine)
    chart.setBackgroundBrush(QBrush(QColor("#000000")))
    chart.setBackgroundRoundness(0)
    chart.setMargins(QMargins(0, 0, 0, 0))
    chart.legend().setLabelColor(QColor("#e6e6e6"))
    chart.legend().setAlignment(Qt.AlignBottom)

    lessons = QValueAxis()
    lessons.setRange(1, AI.N_LESSONS)
    lessons.setTickCount(AI.N_LESSONS)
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
    for line in (oldLine, newLine):
        line.attachAxis(lessons)
        line.attachAxis(confidence)

    view = QChartView(chart)
    view.setRenderHint(QPainter.Antialiasing)
    view.setBackgroundBrush(QBrush(QColor("#000000")))
    view.setFrameShape(QChartView.NoFrame)
    view.setMinimumHeight(220)
    return view


# puts one point per lesson on the chart, an empty list clears it
def updateForgettingChart(stats):
    oldLine.clear()
    newLine.clear()
    for s in stats:
        newLine.append(s["lesson"], s["new"])
        if s["old"] is not None:
            oldLine.append(s["lesson"], s["old"])


# redraws the whole stats page for the lessons done so far
def showStats(history):
    stats = lessonStats(history)
    updateForgettingChart(stats)
    updateNumberCards(stats)
    fillFactsTable(history)
    summary.setText(verdictText(history))
    pages.setCurrentIndex(0 if len(history) < 2 else 1)


# empties the facts table, its note and the chart lines
def clearStats():
    oldLine.clear()
    newLine.clear()
    table.setRowCount(0)
    lostNote.setText("")


# one row per fact, click a column header to sort
def makeFactsTable():
    global table
    table = QTableWidget(0, 5)
    table.setHorizontalHeaderLabels(["Learned in lesson", "Fact", "Now", "Change", "Status"])
    table.verticalHeader().hide()
    table.setEditTriggers(QTableWidget.NoEditTriggers)
    table.setSelectionBehavior(QTableWidget.SelectRows)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
    table.setSortingEnabled(True)
    table.sortByColumn(3, Qt.AscendingOrder)
    table.model().layoutChanged.connect(filterFactsTable)
    table.cellClicked.connect(rowClicked)
    return table


# sends out the node name of the row you clicked, the main window decides what to do with it
def rowClicked(row, col):
    if onFactClick:
        onFactClick(table.item(row, 1).data(Qt.UserRole))


# Weak if it never got above 50, Forgotten if it lost over 50 points from its best, Fading if over 20
def factStatus(now, best):
    if best < weakBelow:
        return "Weak"
    if best - now > forgottenDrop:
        return "Forgotten"
    if best - now > forgetDrop:
        return "Fading"
    return "Learned"


# fills the table with every taught fact from the latest lesson, an empty history clears it
def fillFactsTable(history):
    colors = {"Fading": "#9a9a9a", "Forgotten": "#c75d5d", "Weak": "#777777"}
    table.setSortingEnabled(False)
    table.setRowCount(0)
    if len(history) > 1:
        last = history[-1]["nodes"]
        before = history[-2]["nodes"]
        for name, data in last.items():
            if not data["taught"]:
                continue
            best = bestConfidence(history, name)
            now = data["confidence"]
            info = graph.factInfo[name]
            status = factStatus(now, best)
            change = round(now - before[name]["confidence"])
            values = [info["lesson"], info["text"], round(now), change, status]
            row = table.rowCount()
            table.insertRow(row)
            for col, value in enumerate(values):
                item = QTableWidgetItem()
                item.setData(Qt.DisplayRole, value)
                item.setData(Qt.UserRole, name)
                if col == 4 and status in colors:
                    item.setForeground(QColor(colors[status]))
                if col == 3 and value < 0:
                    item.setForeground(QColor("#c75d5d"))
                table.setItem(row, col, item)
    table.setSortingEnabled(True)
    filterFactsTable()


# the highest confidence a fact has had so far
def bestConfidence(history, name):
    best = 0
    for saved in history:
        best = max(best, saved["nodes"][name]["confidence"])
    return best


# three big numbers for the latest lesson
def makeNumberCards():
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    cards = [("learned", "New facts learned", "The facts taught in this lesson."),
             ("kept", "Older facts still remembered", f"Older facts that haven't dropped more than {forgetDrop} points from their best."),
             ("forgotten", "Older facts forgotten", f"Older facts that have dropped more than {forgetDrop} points from their best.")]
    for key, title, explain in cards:
        card = QWidget()
        card.setStyleSheet("background-color: #141414;")
        box = QVBoxLayout(card)
        numbers[key] = QLabel("-")
        numbers[key].setStyleSheet(f"font-size: {FONT_BIG}px;")
        caption = QLabel(title)
        caption.setStyleSheet("color: #777777;")
        note = QLabel(explain)
        note.setWordWrap(True)
        note.setStyleSheet(f"color: {colors.MUTED}; font-size: {FONT_SMALL}px;")
        box.addWidget(numbers[key])
        box.addWidget(caption)
        box.addWidget(note)
        layout.addWidget(card)
    return row


# fills the three numbers from the latest lesson, dashes when there is nothing to show yet
def updateNumberCards(stats):
    shown = {"learned": "-", "kept": "-", "forgotten": "-"}
    if stats:
        s = stats[-1]
        shown["learned"] = str(s["newCount"])
        if s["oldCount"]:
            shown["kept"] = f"{s['kept']} of {s['oldCount']}"
            shown["forgotten"] = str(s["lost"])
    for key, text in shown.items():
        numbers[key].setText(text)
    red = shown["forgotten"] not in ("-", "0")
    numbers["forgotten"].setStyleSheet(f"font-size: {FONT_BIG}px; color: #c75d5d;" if red else f"font-size: {FONT_BIG}px;")


# one line about how the first lesson's facts are holding up
def verdictText(history):
    if len(history) < 2:
        return "Teach a lesson to see what the AI learned and forgot."
    if len(history) == 2:
        return "The first lesson is learned. Run another lesson to see what the AI forgets."
    total = lost = 0
    for name, data in history[-1]["nodes"].items():
        if graph.factInfo[name]["lesson"] != 1:
            continue
        total += 1
        if factStatus(data["confidence"], bestConfidence(history, name)) in ("Fading", "Forgotten"):
            lost += 1
    return f"By lesson {len(history) - 1} it has forgotten {lost} of the {total} facts it learned in lesson 1."


# buttons above the table to pick between lost facts and all facts
def makeTableFilter():
    global lostButton, allButton, lostNote
    lostButton = QPushButton("Lost facts")
    allButton = QPushButton("All facts")
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    for button in (lostButton, allButton):
        button.setCheckable(True)
        button.setAutoExclusive(True)
        layout.addWidget(button)
    lostButton.setChecked(True)
    lostNote = QLabel("")
    lostNote.setStyleSheet("color: #777777;")
    layout.addWidget(lostNote)
    layout.addStretch()
    exportButton = QPushButton("Export CSV")
    layout.addWidget(exportButton)
    lostButton.clicked.connect(filterFactsTable)
    allButton.clicked.connect(filterFactsTable)
    exportButton.clicked.connect(exportTable)
    return row


# asks where to save and writes the table there, nothing happens if you cancel
def exportTable():
    path, _ = QFileDialog.getSaveFileName(table, "Save facts table", "facts.csv", "CSV files (*.csv)")
    if path:
        saveTable(path)


# hides the facts that were not lost when Lost facts is picked, it has to run again after every sort
def filterFactsTable(*args):
    onlyLost = lostButton.isChecked()
    shown = 0
    for row in range(table.rowCount()):
        status = table.item(row, 4).text()
        hide = onlyLost and status not in ("Fading", "Forgotten")
        table.setRowHidden(row, hide)
        if not hide:
            shown += 1
    lostNote.setText("Nothing forgotten yet" if onlyLost and table.rowCount() and not shown else "")


# the header and every row you can see, in the order the table shows them
def tableRows():
    rows = [[table.horizontalHeaderItem(col).text() for col in range(table.columnCount())]]
    for row in range(table.rowCount()):
        if table.isRowHidden(row):
            continue
        rows.append([table.item(row, col).text() for col in range(table.columnCount())])
    return rows


# writes the table rows to a csv file
def saveTable(path):
    with open(path, "w", newline="") as f:
        csv.writer(f).writerows(tableRows())


# a small heading with the widgets for that part of the page under it
def makeSection(title, *widgets):
    section = QWidget()
    layout = QVBoxLayout(section)
    layout.setContentsMargins(0, 0, 0, 0)
    heading = QLabel(title)
    heading.setStyleSheet("color: #777777;")
    layout.addWidget(heading)
    for widget in widgets:
        layout.addWidget(widget)
    return section
