from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, Signal
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QPlainTextEdit,
                               QPushButton, QScrollArea, QSlider, QSpinBox, QTabWidget, QVBoxLayout, QWidget)

import graph
import nodeSystem
import shared
import stats
from shared import MAIN_STYLESHEET, PANEL_WIDTH, SIDEBAR_WIDTH, WINDOW_SIZE, Worker


# label on top, control under it
def add_setting(layout, label_text, widget):
    layout.addWidget(QLabel(label_text))
    layout.addWidget(widget)


class MainWindow(QMainWindow):
    progress = Signal(str)

    # builds the layout and starts loading the model
    def __init__(self):
        super().__init__()
        self.resize(*WINDOW_SIZE)
        self.setStyleSheet(MAIN_STYLESHEET)

        self.experiment = None
        self.worker = None
        self.graphBuilt = False
        self.story = ""
        self.pick = None
        self.examples = []
        self.exampleIdx = 0
        self.create_controls()
        graph_layout = self.build_left_side()
        sidebar = self.build_sidebar()
        settings_panel = self.build_settings_panel()
        self.assemble_window(sidebar, settings_panel, graph_layout)

        self.restartButton.clicked.connect(self.restart_training)
        self.runButton.clicked.connect(self.run_session)
        self.historySlider.valueChanged.connect(self.show_history)
        self.speedSlider.valueChanged.connect(self.show_speed)
        self.progress.connect(self.show_message)

        self.restart_training()

    # makes all the settings boxes and buttons, they get placed in the build functions
    def create_controls(self):
        self.learningRateBox = QDoubleSpinBox()
        self.learningRateBox.setDecimals(5)
        self.learningRateBox.setRange(0.00001, 0.01)
        self.learningRateBox.setSingleStep(0.0001)
        self.learningRateBox.setValue(0.0002)

        self.seedBox = QSpinBox()
        self.seedBox.setRange(0, 9999)
        self.seedBox.setValue(42)

        self.epochsBox = QSpinBox()
        self.epochsBox.setRange(1, 1000)
        self.epochsBox.setValue(10)

        self.methodBox = QComboBox()
        self.methodBox.addItems(shared.AI.METHODS)

        self.modelBox = QComboBox()
        self.modelBox.addItems(list(shared.AI.MODELS))

        self.restartButton = QPushButton("Restart Training")
        self.runButton = QPushButton("Run Session")

        self.historyLabel = QLabel("History 0/0")
        self.historySlider = QSlider(Qt.Horizontal)
        self.historySlider.setRange(0, 0)

        self.speedLabel = QLabel("Animation Speed 1.0x")
        self.speedSlider = QSlider(Qt.Horizontal)
        self.speedSlider.setRange(1, 30)
        self.speedSlider.setValue(10)

        self.nodeInfo = QLabel()
        self.nodeInfo.setWordWrap(True)
        self.nodeInfo.setAlignment(Qt.AlignTop | Qt.AlignLeft)

        self.nextButton = QPushButton("Next example")
        self.nextButton.hide()
        self.nextButton.clicked.connect(self.next_example)

        self.countLabel = QLabel("Nodes: 0\nConnections: 0")

        self.searchBox = QLineEdit()
        self.searchBox.setPlaceholderText("Find a fact")
        self.searchBox.setClearButtonEnabled(True)

        self.matchLabel = QLabel()
        self.matchLabel.setStyleSheet("color: #777777;")
        self.matchLabel.hide()




    # once the new nodes have arrived the story fact lights up and the camera glides to it, a node you picked yourself is left alone
    def focus_story(self):
        nodeSystem.onSettled = None
        if not self.pick or nodeSystem.selected is not None:
            return
        name = self.pick[1]
        nodeSystem.spotlight(name, len(graph.history) - 1)
        self.graphArea.lookAtNode(name)

    # moves on to the next forgotten fact in the list, tells its story and flies to it
    def next_example(self):
        self.exampleIdx = (self.exampleIdx + 1) % len(self.examples)
        self.pick = self.examples[self.exampleIdx]
        self.story = stats.storyText(graph.history, self.pick[1])
        nodeSystem.selectNode(None)
        self.focus_story()

    # shows the info of the picked node, or the story of the lesson when nothing is picked
    def show_info(self, text):
        self.nodeInfo.setText(text or self.story)

    # runs the search and says how many nodes matched, the label is hidden while the box is empty
    def show_matches(self, word):
        count = nodeSystem.searchFor(word)
        self.matchLabel.setVisible(bool(word.strip()))
        self.matchLabel.setText("No matches" if count == 0 else f"{count} match" + ("es" if count > 1 else ""))

    # clicking a fact in the Stats table opens the Web tab on that node, nodes that aren't on screen yet are skipped
    def jump_to_fact(self, name):
        if nodeSystem.balls[name].isHidden():
            return
        self.tabs.setCurrentIndex(0)
        nodeSystem.selectNode(name)
        self.graphArea.lookAtNode(name)

    # graph on top and the terminal log under it
    def build_left_side(self):
        layout = QVBoxLayout()

        self.titleLabel = QLabel(" Node Graph ")
        layout.addWidget(self.titleLabel)

        self.graphArea = graph.Graph3D()
        self.graphArea.setObjectName("graphArea")
        self.graphArea.moved.connect(nodeSystem.hoverRay)
        nodeSystem.onSelect = self.show_info
        self.searchBox.textChanged.connect(self.show_matches)
        nodeSystem.onCount = lambda nodes, conns: self.countLabel.setText(f"Nodes: {nodes}\nConnections: {conns}")
        self.tabs = QTabWidget()
        self.tabs.addTab(self.graphArea, "Web")
        self.tabs.addTab(stats.makeStatsTab(), "Stats")
        stats.onFactClick = self.jump_to_fact
        layout.addWidget(self.tabs, 3)



        self.terminalLabel = QLabel(" Terminal ")
        layout.addWidget(self.terminalLabel)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log, 1)

        return layout




    # a row of color dots with the confidence under each so the node colors make sense
    def build_legend(self):
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        title = QLabel("Node color is how sure the AI is, red means forgotten")
        title.setWordWrap(True)
        title.setStyleSheet("color: #777777;")
        layout.addWidget(title)

        row = QHBoxLayout()
        for label, color in nodeSystem.legendColors():
            col = QVBoxLayout()
            col.setSpacing(2)
            dot = QLabel()
            dot.setFixedSize(12, 12)
            dot.setStyleSheet(f"background-color: {color.name()}; border: 1px solid #3a3a3a; border-radius: 6px;")
            text = QLabel(label)
            text.setStyleSheet("color: #777777; font-size: 10px;")
            col.addWidget(dot, 0, Qt.AlignHCenter)
            col.addWidget(text, 0, Qt.AlignHCenter)
            row.addLayout(col)
        layout.addLayout(row)
        return box

    # settings button and node info on top, history slider and run buttons on the bottom
    def build_sidebar(self):
        self.settingsButton = QPushButton("Settings")

        self.settingsButton.setCheckable(True)

        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(SIDEBAR_WIDTH)
        layout = QVBoxLayout(sidebar)

        layout.addWidget(self.settingsButton)
        layout.addWidget(self.searchBox)
        layout.addWidget(self.matchLabel)
        layout.addWidget(self.nodeInfo, 1)
        layout.addWidget(self.nextButton)
        layout.addWidget(self.countLabel)
        layout.addWidget(self.build_legend())
        layout.addWidget(self.speedLabel)
        layout.addWidget(self.speedSlider)
        layout.addWidget(self.historyLabel)
        layout.addWidget(self.historySlider)
        layout.addWidget(self.restartButton)
        layout.addWidget(self.runButton)
        return sidebar

    # the settings panel that slides out next to the sidebar, starts closed
    def build_settings_panel(self):
        container = QWidget()
        container.setObjectName("settingsContent")
        container.setFixedWidth(PANEL_WIDTH)
        layout = QVBoxLayout(container)

        add_setting(layout, "Learning Rate", self.learningRateBox)
        add_setting(layout, "Random Seed", self.seedBox)
        add_setting(layout, "Epochs Per Run", self.epochsBox)
        add_setting(layout, "Learning Method", self.methodBox)
        add_setting(layout, "Model", self.modelBox)
        layout.addStretch()

        scroll_area = QScrollArea()
        scroll_area.setObjectName("settingsPanel")
        scroll_area.setWidget(container)
        scroll_area.setWidgetResizable(True)
        scroll_area.setMinimumWidth(0)
        scroll_area.setMaximumWidth(0)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        return scroll_area

    # puts the sidebar, settings panel and graph in a row
    def assemble_window(self, sidebar, settings_panel, graph_layout):
        central = QWidget()
        central.setObjectName("page")
        row = QHBoxLayout(central)
        row.addWidget(sidebar)
        row.addWidget(settings_panel)
        row.addLayout(graph_layout, 1)
        self.setCentralWidget(central)

        self.panelAnimation = QPropertyAnimation(settings_panel, b"maximumWidth")
        self.panelAnimation.setDuration(300)
        self.panelAnimation.setEasingCurve(QEasingCurve.InOutCubic)
        self.panelAnimation.valueChanged.connect(settings_panel.setMinimumWidth)
        self.settingsButton.toggled.connect(self.slide_settings_panel)

    # slides the settings panel open or closed
    def slide_settings_panel(self, opening):
        self.panelAnimation.stop()
        self.panelAnimation.setStartValue(self.panelAnimation.targetObject().maximumWidth())
        self.panelAnimation.setEndValue(PANEL_WIDTH if opening else 0)
        self.panelAnimation.start()

    # adds a line to the terminal log
    def show_message(self, text):
        self.log.appendPlainText(text)

    # prints the lesson results and updates the graph with them
    def show_lesson_result(self, result):
        self.show_message(f"--- Lesson {result['lesson']}/{shared.AI.N_LESSONS} done "
                          f"(final loss {result['loss']:.3f}) ---")
        self.show_message(f"New facts:  {result['new_before']:.0%} -> {result['new_after']:.0%} confidence")

        if result["old_before"] is not None:
            self.show_message(f"Old facts:  {result['old_before']:.0%} -> {result['old_after']:.0%} "
                              f"confidence (a drop here is forgetting)")

        weakest = sorted(result["facts"], key=lambda fact: fact["confidence"])[:3]
        self.show_message("Weakest facts: " + ", ".join(
            f"{fact['subject']} ({fact['confidence']:.0%})" for fact in weakest))
        self.show_message(f"Saved to {shared.AI.RESULTS_FILE}")

        if not self.graphBuilt:
            graph.loadGraph(self.experiment.facts, self.experiment.links)
            nodeSystem.drawNodes(self.graphArea)
            graph.saveHistory()
            self.graphBuilt = True

        newConfidence = {fact["fact_id"]: fact["confidence"] * 100 for fact in result["facts"]}
        newStrengths = {(row["from_fact"], row["to_fact"]): row["dependency"] * 100 for row in result["links"]}
        graph.updateNodes(newConfidence)
        graph.updateConnections(newStrengths)
        nodeSystem.showNodes()
        nodeSystem.showConnections()
        graph.saveHistory()
        stats.showStats(graph.history)
        self.show_message(stats.summaryText(stats.lessonStats(graph.history)))

        pick = stats.pickExample(graph.history)
        if pick:
            self.story = stats.storyText(graph.history, pick[1])
        elif len(graph.history) == 2:
            self.story = "Lesson 1 is learned. Run the next lesson and the app will show you a fact the AI forgets and explain why."
        else:
            self.story = f"Lesson {len(graph.history) - 1}: no older fact lost more than {stats.forgetDrop} points this time."
        self.pick = pick
        dropped = stats.lessonStats(graph.history)[-1]["dropped"][:3]
        self.examples = ([pick] + [d for d in dropped if d[1] != pick[1]])[:3] if pick else []
        self.exampleIdx = 0
        self.nextButton.setVisible(len(self.examples) > 1)
        nodeSystem.selectNode(None)
        if nodeSystem.connectionQueue:
            nodeSystem.onSettled = self.focus_story
        else:
            self.focus_story()

        self.historySlider.setMaximum(len(graph.history) - 1)
        self.historySlider.setValue(self.historySlider.maximum())

        # nothing left to run after the last lesson
        if result["lesson"] >= shared.AI.N_LESSONS:
            self.runButton.hide()
            self.show_message("Training has finished. Press Restart Training to go again.")

    # the slider goes in tenths so 10 is normal speed, this updates the label and the animations
    def show_speed(self, value):
        self.speedLabel.setText(f"Animation Speed {value / 10}x")
        nodeSystem.animSpeed = value / 10

    # shows the graph from an earlier lesson when you move the slider
    def show_history(self, value):
        nodeSystem.readHistory(value)
        self.historyLabel.setText(f"History {value}/{self.historySlider.maximum()}")

    # throws out the current run and loads a fresh model
    def restart_training(self):
        model = self.modelBox.currentText()
        method = self.methodBox.currentText()
        self.experiment = None
        self.runButton.show()
        self.log.clear()
        self.searchBox.clear()
        self.story = ""
        self.pick = None
        self.examples = []
        self.nextButton.hide()
        self.nodeInfo.setText("")
        nodeSystem.clearGraph()
        stats.showStats(graph.history)
        self.graphBuilt = False
        self.historySlider.setMaximum(0)
        self.historySlider.setValue(0)
        self.historyLabel.setText("History 0/0")
        self.show_message(f"Loading {model} ({method}). The first time, the model downloads, "
                          f"so this can take a while...")
        self.start_task(shared.AI.Experiment, self.on_experiment_loaded, model, method, self.seedBox.value())

    # the model finished loading so we can start running lessons
    def on_experiment_loaded(self, experiment):
        self.experiment = experiment
        experiment.progress = self.progress.emit
        self.show_message(f"Ready on {experiment.device.upper()}: {experiment.model_name}, "
                          f"{experiment.method}, seed {experiment.seed}.")
        self.show_message(shared.AI.METHOD_TIPS[experiment.method])
        self.show_message("Press Run Session to teach lesson 1.")

    # teaches the next lesson with whatever learning rate and epochs are set
    def run_session(self):
        if self.experiment is None:
            self.show_message("The model isn't loaded yet.")
            return
        self.show_message(f"Teaching lesson {self.experiment.lesson + 1}...")
        self.start_task(self.experiment.teach_next_lesson, self.show_lesson_result,
                        self.learningRateBox.value(), self.epochsBox.value())

    # runs slow stuff in the background so the window doesn't freeze
    def start_task(self, function, on_done, *args):
        self.set_busy(True)
        self.worker = Worker(function, *args)
        self.worker.done.connect(lambda result: self.finish_task(on_done, result))
        self.worker.failed.connect(self.on_failed)
        self.worker.start()

    # unlocks the buttons and hands the result over
    def finish_task(self, on_done, result):
        self.set_busy(False)
        on_done(result)

    # unlocks the buttons and prints the error
    def on_failed(self, error):
        self.set_busy(False)
        self.show_message(f"ERROR: {error}")

    # can't press run or restart while something is already running
    def set_busy(self, busy):
        self.runButton.setEnabled(not busy)
        self.restartButton.setEnabled(not busy)
