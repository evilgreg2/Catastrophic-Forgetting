import math
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, QSettings, Qt, QTimer, Signal
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFileDialog, QGraphicsOpacityEffect, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
                               QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSlider, QSpinBox, QTabWidget, QVBoxLayout, QWidget)

import colors
import compare
import graph
import helpWindow
import nodeSystem
import shared
import stats
from shared import FONT_HEADING, FONT_LARGE, FONT_SMALL, MAIN_STYLESHEET, PANEL_WIDTH, SIDEBAR_WIDTH, SPACE_LARGE, SPACE_MEDIUM, SPACE_SMALL, WINDOW_SIZE, Worker


LOG_HEIGHT = 200

# plain explanation of each method for the card in the settings panel
METHOD_CARDS = {
    "Plain": "Trains on each new lesson and nothing else, so it forgets the most.",
    "LoRA": "Trains only small add-on layers, which is gentler on older facts.",
    "Replay": "Mixes older facts back into every lesson so they keep getting practice.",
    "EWC": "Protects the numbers that mattered most for the older facts.",
}


# small muted title for a group of controls
def heading(text):
    label = QLabel(text)
    label.setStyleSheet(f"color: {colors.MUTED}; font-size: {FONT_SMALL}px;")
    return label


# label on top, control under it
def add_setting(layout, label_text, widget):
    layout.addWidget(QLabel(label_text))
    layout.addWidget(widget)
    layout.addSpacing(SPACE_MEDIUM)


class MainWindow(QMainWindow):
    progress = Signal(str)

    # builds the layout and starts loading the model
    def __init__(self):
        super().__init__()
        self.resize(*WINDOW_SIZE)
        self.setStyleSheet(MAIN_STYLESHEET)

        self.experiment = None
        self.helpWin = None
        self.worker = None
        self.busy = False
        self.graphBuilt = False
        self.story = ""
        self.lessonText = ""
        self.tour = []
        self.tourIdx = 0
        self.create_controls()
        graph_layout = self.build_left_side()
        sidebar = self.build_sidebar()
        settings_panel = self.build_settings_panel()
        self.assemble_window(sidebar, settings_panel, graph_layout)

        self.helpButton.clicked.connect(self.open_help)
        self.restartButton.clicked.connect(self.restart_training)
        self.runButton.clicked.connect(self.run_session)
        self.historySlider.valueChanged.connect(self.show_history)
        self.historySlider.rangeChanged.connect(self.show_history_label)
        self.speedSlider.valueChanged.connect(self.show_speed)
        self.progress.connect(self.show_message)
        self.methodBox.currentTextChanged.connect(self.sync_buttons)
        self.methodBox.currentTextChanged.connect(self.pick_learning_rate)
        self.methodBox.currentTextChanged.connect(self.show_method_card)
        self.show_method_card(self.methodBox.currentText())
        self.modelBox.currentTextChanged.connect(self.sync_buttons)
        self.seedBox.valueChanged.connect(self.sync_buttons)

        self.runStatus = QLabel()
        self.statusBar().addWidget(self.runStatus)

        self.restart_training()

    # makes all the settings boxes and buttons, they get placed in the build functions
    def create_controls(self):
        self.learningRateBox = QDoubleSpinBox()
        self.learningRateBox.setDecimals(5)
        self.learningRateBox.setRange(0.00001, 0.01)
        self.learningRateBox.setSingleStep(0.0001)
        self.learningRateBox.setValue(shared.AI.METHOD_LR[shared.AI.METHODS[0]])

        self.seedBox = QSpinBox()
        self.seedBox.setRange(0, 9999)
        self.seedBox.setValue(42)

        self.epochsBox = QSpinBox()
        self.epochsBox.setRange(1, 1000)
        self.epochsBox.setValue(10)

        self.methodBox = QComboBox()
        self.methodBox.addItems(shared.AI.METHODS)

        self.modelBox = QComboBox()
        self.modelBox.addItems(shared.AI.all_models())

        self.addModelButton = QPushButton("Add your own model...")
        menu = QMenu(self.addModelButton)
        menu.addAction("From a folder...", self.add_model_folder)
        menu.addAction("From a .safetensors file...", self.add_model_file)
        self.addModelButton.setMenu(menu)

        self.removeModelButton = QPushButton("Remove this model")
        self.removeModelButton.clicked.connect(self.remove_model)

        self.methodCard = QLabel()
        self.methodCard.setObjectName("card")
        self.methodCard.setWordWrap(True)

        self.restartButton = QPushButton("Start over")
        self.runButton = QPushButton("Teach lesson")
        self.runButton.setObjectName("primary")

        self.historyLabel = QLabel("Past lessons 0/0")
        self.historySlider = QSlider(Qt.Horizontal)
        self.historySlider.setRange(0, 0)

        self.speedLabel = QLabel("Animation Speed 1.0x")
        self.speedSlider = QSlider(Qt.Horizontal)
        self.speedSlider.setRange(1, 30)
        self.speedSlider.setValue(10)
        self.speedSlider.setFixedWidth(140)

        self.nodeInfo = QLabel()
        self.nodeInfo.setWordWrap(True)
        self.nodeInfo.setAlignment(Qt.AlignTop | Qt.AlignLeft)

        self.tourButton = QPushButton("Walk through what changed")
        self.tourButton.setCheckable(True)
        self.tourButton.hide()
        self.tourButton.toggled.connect(self.toggle_tour)

        self.whyButton = QPushButton("Why?")
        self.whyButton.clicked.connect(self.show_why)
        self.nextStepButton = QPushButton("Next")
        self.nextStepButton.clicked.connect(self.next_step)
        self.autoButton = QPushButton("Auto")
        self.autoButton.setCheckable(True)
        self.autoButton.toggled.connect(self.toggle_auto)
        self.autoTimer = QTimer(self)
        self.autoTimer.setSingleShot(True)
        self.autoTimer.timeout.connect(self.auto_step)
        self.tourRow = QWidget()
        row = QHBoxLayout(self.tourRow)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.whyButton)
        row.addWidget(self.nextStepButton)
        row.addWidget(self.autoButton)
        self.tourRow.hide()

        self.resetCamButton = QPushButton("Reset camera")
        self.resetCamButton.clicked.connect(lambda: self.graphArea.resetCam())

        self.fitButton = QPushButton("Fit whole web")
        self.fitButton.clicked.connect(self.fit_web)

        self.searchBox = QLineEdit()
        self.searchBox.setPlaceholderText("Find a fact")
        self.searchBox.setClearButtonEnabled(True)

        self.matchLabel = QLabel()
        self.matchLabel.setStyleSheet("color: #777777;")
        self.matchLabel.hide()




    # starts or ends the walk through the facts that changed in the latest lesson
    def toggle_tour(self, on):
        self.tourButton.setText("End walkthrough" if on else "Walk through what changed")
        self.tourRow.setVisible(on)
        if on:
            self.tourIdx = 0
            self.show_step()
        else:
            self.autoButton.setChecked(False)
            self.story = self.lessonText
            self.changeTag.hide()
            nodeSystem.stopPulse()
            nodeSystem.selectNode(None)

    # flies to one fact and shows how sure the AI was before the lesson and after it, the last stop is the new facts
    def show_step(self):
        last = self.tourIdx == len(self.tour)
        self.nextStepButton.setText("Finish" if last else "Next")
        self.whyButton.setEnabled(not last)
        if self.autoButton.isChecked():
            self.autoTimer.start(nodeSystem.animTime(2500))
        if last:
            self.show_new_facts()
            return
        name = self.tour[self.tourIdx]
        before = graph.history[-2]["nodes"][name]["confidence"]
        now = graph.history[-1]["nodes"][name]["confidence"]
        dropped = now < before
        color = "#c75d5d" if dropped else "#5daa78"
        self.story = (f"Fact {self.tourIdx + 1} of {len(self.tour)}<br><br>{graph.factInfo[name]['text']}<br><br>"
                      f'<span style="font-size: {FONT_LARGE}px; color: {color};">{before:.0f}% → {now:.0f}%</span>')
        self.changeTag.setText(f"{'−' if dropped else '+'}{abs(now - before):.0f}%")
        self.changeTag.setStyleSheet(f"color: {color}; font-size: {FONT_HEADING}px; background-color: rgba(0, 0, 0, 170); border-radius: 4px; padding: 2px 6px;")
        self.changeTag.adjustSize()
        nodeSystem.pulseNodes({name}, nodeSystem.forgottenRed if dropped else nodeSystem.gainGreen)
        self.graphArea.lookAtNode(name, graph.tourDist)

    # every fact from the latest lesson pulses green and the camera pulls back to fit them all
    def show_new_facts(self):
        lesson = len(graph.history) - 1
        new = {name for name, info in graph.factInfo.items() if info["lesson"] == lesson}
        self.story = f"It {'also ' if self.tour else ''}learned {len(new)} new facts in lesson {lesson}. They're the ones pulsing green."
        self.changeTag.hide()
        nodeSystem.pulseNodes(new, nodeSystem.gainGreen)
        pts = [graph.worldPos(graph.nodes[name]) for name in new]
        mid = [sum(p[i] for p in pts) / len(pts) for i in range(3)]
        self.graphArea.glideCam(mid, max(graph.tourDist, 3 * max(math.dist(p, mid) for p in pts)))

    # lights up the newer fact that shares this one's name and adds the reason it moved to the card
    def show_why(self):
        name = self.tour[self.tourIdx]
        newer = graph.newerFacts(name, len(graph.history) - 1)
        self.story += "<br><br>" + stats.whyText(graph.history, name)
        self.whyButton.setEnabled(False)
        nodeSystem.highlightNodes({name, *newer})
        for other in newer:
            nodeSystem.auraNode(other)
        # pull back so the fact and the one that pushed it out are both on screen
        if newer:
            a, b = graph.worldPos(graph.nodes[name]), graph.worldPos(graph.nodes[newer[0]])
            mid = [(x + y) / 2 for x, y in zip(a, b)]
            self.graphArea.glideCam(mid, max(graph.tourDist, math.dist(a, b) * 1.5))

    # shows the fact text next to the node the mouse is over
    def show_hover(self, name):
        self.hoverName = name
        self.hoverFade.stop()
        self.hoverFade.setStartValue(self.hoverTag.graphicsEffect().opacity())
        self.hoverFade.setEndValue(0.0 if name is None else 1.0)
        if name is not None:
            self.hoverTag.setText(graph.factInfo[name]["text"])
            self.hoverTag.adjustSize()
            self.hoverTag.show()
            self.place_hover()
        self.hoverFade.start()

    # the label only hides once it has faded out and nothing new is hovered
    def finish_hover_fade(self):
        if self.hoverName is None:
            self.hoverTag.hide()

    # the nodes drift, so the label has to follow its node every frame
    def place_hover(self):
        if self.hoverName is None:
            return
        pos = nodeSystem.screenPos(self.hoverName)
        self.hoverTag.setVisible(pos is not None)
        if pos:
            x = min(int(pos[0]) + 20, self.graphArea.width() - self.hoverTag.width())
            self.hoverTag.move(x, int(pos[1]) - self.hoverTag.height() // 2)

    # keeps the change label next to the fact the walkthrough is on, it hides when the fact is off screen
    def place_tag(self):
        self.place_hover()
        if not self.tourButton.isChecked() or self.tourIdx == len(self.tour):
            return
        pos = nodeSystem.screenPos(self.tour[self.tourIdx])
        self.changeTag.setVisible(pos is not None)
        if pos:
            self.changeTag.move(int(pos[0]) + 24, int(pos[1]) - self.changeTag.height() // 2)

    def next_step(self):
        if self.tourIdx == len(self.tour):
            self.tourButton.setChecked(False)
            return
        self.tourIdx += 1
        self.show_step()

    def toggle_auto(self, on):
        self.autoButton.setText("Stop" if on else "Auto")
        if on:
            self.autoTimer.start(nodeSystem.animTime(2500))
        else:
            self.autoTimer.stop()

    # auto stops on the last stop instead of closing the walkthrough
    def auto_step(self):
        if self.tourIdx == len(self.tour):
            self.autoButton.setChecked(False)
        else:
            self.next_step()

    # grabbing the camera while auto is running stops it so the two don't fight
    def eventFilter(self, obj, event):
        if obj is self.graphArea and event.type() in (QEvent.MouseButtonPress, QEvent.Wheel, QEvent.KeyPress):
            self.autoButton.setChecked(False)
        return super().eventFilter(obj, event)

    # nothing to fit until the first lesson has put nodes on the graph
    def fit_web(self):
        if self.graphBuilt:
            self.graphArea.glideFit()

    # shows the info of the picked node, or the story of the lesson when nothing is picked
    def show_info(self, text):
        self.nodeInfo.setText(text or self.story)

    # runs the search and says how many nodes matched, the label is hidden while the box is empty
    def show_matches(self, word):
        count = nodeSystem.searchFor(word)
        self.matchLabel.setVisible(bool(word.strip()))
        self.matchLabel.setText("No matches" if count == 0 else f"{count} match" + ("es" if count > 1 else ""))

    # keeps the compare page current while it's open, the lesson that just finished is already saved
    def refresh_compare(self):
        if self.tabs.currentWidget() is self.compareTab:
            compare.showCompare()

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

        self.hint = QWidget()
        self.hint.setObjectName("hint")
        hint_row = QHBoxLayout(self.hint)
        hint_row.setContentsMargins(SPACE_LARGE, SPACE_MEDIUM, SPACE_MEDIUM, SPACE_MEDIUM)
        hint_text = QLabel("New here? Press Teach lesson to start. The Help button explains what you're looking at.")
        hint_text.setWordWrap(True)
        openHelp = QPushButton("Open help")
        openHelp.clicked.connect(self.open_help)
        closeHint = QPushButton("Got it")
        closeHint.clicked.connect(self.hint.hide)
        hideHint = QPushButton("Don't show again")
        hideHint.clicked.connect(self.hide_hint_forever)
        hint_row.addWidget(hint_text, 1)
        hint_row.addWidget(openHelp)
        hint_row.addWidget(closeHint)
        hint_row.addWidget(hideHint)
        self.hint.setVisible(not QSettings("Recall", "Recall").value("hideHint", False, type=bool))
        layout.addWidget(self.hint)

        self.graphArea = graph.Graph3D()
        self.graphArea.setObjectName("graphArea")
        self.graphArea.setMinimumSize(300, 200)
        self.graphArea.moved.connect(nodeSystem.hoverRay)
        self.graphArea.timer.timeout.connect(self.place_tag)
        self.graphArea.installEventFilter(self)
        self.changeTag = QLabel(self.graphArea)
        self.changeTag.hide()
        self.hoverTag = QLabel(self.graphArea)
        self.hoverTag.setWordWrap(True)
        self.hoverTag.setMaximumWidth(260)
        self.hoverTag.setStyleSheet("color: #e6e6e6; background-color: rgba(0, 0, 0, 200); border: 1px solid #3a3a3a; border-radius: 4px; padding: 4px 8px;")
        self.hoverTag.hide()
        fade = QGraphicsOpacityEffect(self.hoverTag)
        self.hoverTag.setGraphicsEffect(fade)
        self.hoverFade = QPropertyAnimation(fade, b"opacity", self)
        self.hoverFade.setDuration(150)
        self.hoverFade.finished.connect(self.finish_hover_fade)
        self.hoverName = None
        nodeSystem.onHover = self.show_hover
        nodeSystem.onSelect = self.show_info
        self.searchBox.textChanged.connect(self.show_matches)
        nodeSystem.onCount = lambda nodes, conns: self.tabs.setTabToolTip(0, f"{nodes} facts, {conns} connections")
        self.tabs = QTabWidget()
        web = QWidget()
        web_box = QVBoxLayout(web)
        web_box.setContentsMargins(0, 0, 0, 0)
        web_box.setSpacing(0)
        web_box.addWidget(self.graphArea, 1)
        timeline = QHBoxLayout()
        timeline.setContentsMargins(SPACE_MEDIUM, SPACE_MEDIUM, SPACE_MEDIUM, 0)
        timeline.setSpacing(SPACE_MEDIUM)
        timeline.addWidget(self.historyLabel)
        timeline.addWidget(self.historySlider, 1)
        web_box.addLayout(timeline)
        controls = QHBoxLayout()
        controls.setContentsMargins(SPACE_MEDIUM, SPACE_MEDIUM, SPACE_MEDIUM, SPACE_MEDIUM)
        controls.setSpacing(SPACE_MEDIUM)
        controls.addWidget(self.build_legend())
        controls.addStretch()
        controls.addWidget(self.resetCamButton)
        controls.addWidget(self.fitButton)
        controls.addWidget(self.speedLabel)
        controls.addWidget(self.speedSlider)
        web_box.addLayout(controls)
        self.tabs.addTab(web, "Web")
        self.tabs.addTab(stats.makeStatsTab(), "Stats")
        self.compareTab = compare.makeCompareTab()
        self.tabs.addTab(self.compareTab, "Compare")
        stats.onFactClick = self.jump_to_fact
        self.tabs.currentChanged.connect(self.fade_tab)
        layout.addWidget(self.tabs, 1)



        self.terminalLabel = QLabel(" Terminal ")
        self.foldButton = QPushButton("Hide")
        self.foldButton.setObjectName("fold")
        self.foldButton.setCheckable(True)
        self.foldButton.toggled.connect(self.fold_terminal)
        header = QHBoxLayout()
        header.addWidget(self.terminalLabel)
        header.addStretch()
        header.addWidget(self.foldButton)
        layout.addLayout(header)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log)
        self.logSlide = QPropertyAnimation(self.log, b"maximumHeight")
        self.logSlide.setDuration(250)
        self.logSlide.setEasingCurve(QEasingCurve.InOutCubic)
        self.logSlide.valueChanged.connect(self.log.setMinimumHeight)
        self.logSlide.finished.connect(lambda: self.log.setVisible(not self.foldButton.isChecked()))
        self.log.setMaximumHeight(0)
        self.log.hide()
        self.foldButton.setChecked(True)

        return layout




    # a row of color dots so the node colors make sense, hover one for the number
    def build_legend(self):
        box = QWidget()
        row = QHBoxLayout(box)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(SPACE_SMALL)
        row.addWidget(heading("Forgotten"))
        for label, color in nodeSystem.legendColors():
            dot = QLabel()
            dot.setFixedSize(12, 12)
            dot.setStyleSheet(f"background-color: {color.name()}; border: 1px solid #3a3a3a; border-radius: 6px;")
            dot.setToolTip(f"{label} sure")
            row.addWidget(dot)
        row.addWidget(heading("Remembered"))
        return box

    # run buttons and settings on top, then the node info and walkthrough
    def build_sidebar(self):
        self.settingsButton = QPushButton("Settings")

        self.settingsButton.setCheckable(True)

        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(SPACE_MEDIUM, SPACE_MEDIUM, SPACE_MEDIUM, SPACE_MEDIUM)
        layout.setSpacing(SPACE_MEDIUM)

        self.helpButton = QPushButton("Help")
        top = QHBoxLayout()
        top.addWidget(self.settingsButton)
        top.addWidget(self.helpButton)
        layout.addWidget(self.runButton)
        layout.addWidget(self.restartButton)
        layout.addLayout(top)
        layout.addWidget(self.searchBox)
        layout.addWidget(self.matchLabel)
        layout.addWidget(self.nodeInfo)
        layout.addWidget(self.tourButton)
        layout.addWidget(self.tourRow)
        layout.addStretch()
        return sidebar

    # the settings panel that slides out next to the sidebar, starts closed
    def build_settings_panel(self):
        container = QWidget()
        container.setObjectName("settingsContent")
        container.setFixedWidth(PANEL_WIDTH)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(SPACE_MEDIUM, SPACE_MEDIUM, SPACE_MEDIUM, SPACE_MEDIUM)
        layout.setSpacing(SPACE_SMALL)

        layout.addWidget(heading("Training"))
        add_setting(layout, "How fast it learns", self.learningRateBox)
        add_setting(layout, "Practice rounds per lesson", self.epochsBox)
        layout.addWidget(heading("Model"))
        layout.addWidget(self.modelBox)
        layout.addWidget(self.addModelButton)
        layout.addWidget(self.removeModelButton)
        layout.addSpacing(SPACE_MEDIUM)
        add_setting(layout, "Way of learning", self.methodBox)
        layout.addWidget(self.methodCard)
        layout.addSpacing(SPACE_MEDIUM)
        add_setting(layout, "Seed (same number, same facts)", self.seedBox)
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
        # the sidebar scrolls when the window is too short to fit all of it
        sidebar_scroll = QScrollArea()
        sidebar_scroll.setObjectName("sidebarScroll")
        sidebar_scroll.setWidget(sidebar)
        sidebar_scroll.setWidgetResizable(True)
        sidebar_scroll.setFixedWidth(SIDEBAR_WIDTH)
        sidebar_scroll.setFrameShape(QScrollArea.NoFrame)
        sidebar_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        row.addWidget(sidebar_scroll)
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

    # picks a model folder and checks it has everything
    def add_model_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Pick the folder your model is in")
        if not folder:
            return
        problem = shared.AI.check_model_folder(folder)
        if problem:
            QMessageBox.warning(self, "Can't use this folder", problem)
            return
        self.save_model(Path(folder).name, folder)

    # a single weights file doesn't say what shape the model is, so it also asks which built in model it matches
    def add_model_file(self):
        file, _ = QFileDialog.getOpenFileName(self, "Pick the .safetensors file", "", "Safetensors files (*.safetensors)")
        if not file:
            return
        base, ok = QInputDialog.getItem(self, "Which model is it built like?", "Same shape as:", list(shared.AI.MODELS), 0, False)
        if ok:
            self.save_model(Path(file).stem, file, base)

    # asks for a name, saves the model under it and picks it
    def save_model(self, suggestion, path, base=None):
        name, ok = QInputDialog.getText(self, "Name your model", "Name:", text=suggestion)
        name = name.strip()
        if not ok or not name:
            return
        if name in shared.AI.MODELS or name in shared.AI.custom_models():
            QMessageBox.warning(self, "Name already used", f'There is already a model called "{name}".')
            return
        shared.AI.add_custom_model(name, path, base)
        self.refresh_models(name)
        self.show_message(f"Added {name} and picked it. Press Start over to load it.")

    # fills the model box again after the list changed and puts the pick back
    def refresh_models(self, pick):
        self.modelBox.blockSignals(True)
        self.modelBox.clear()
        self.modelBox.addItems(shared.AI.all_models())
        self.modelBox.setCurrentText(pick)
        self.modelBox.blockSignals(False)
        self.sync_buttons()

    # takes the picked model off the list, the files stay where they are
    def remove_model(self):
        name = self.modelBox.currentText()
        answer = QMessageBox.question(self, "Remove model", f'Remove "{name}" from the list? Your files are not deleted.')
        if answer != QMessageBox.Yes:
            return
        shared.AI.remove_custom_model(name)
        self.refresh_models(next(iter(shared.AI.MODELS)))
        self.show_message(f"Removed {name} from your models.")

    # remembers the choice between launches
    def hide_hint_forever(self):
        QSettings("Recall", "Recall").setValue("hideHint", True)
        self.hint.hide()

    # one help window, opening it again brings it back to the front
    def open_help(self):
        if self.helpWin is None:
            self.helpWin = helpWindow.HelpWindow(self)
        self.helpWin.show()
        self.helpWin.raise_()

    # a black cover over the new page that fades off, an effect on the page itself would fight with the hover label's
    def fade_tab(self):
        cover = QWidget(self.tabs)
        cover.setAttribute(Qt.WA_TransparentForMouseEvents)
        cover.setAttribute(Qt.WA_StyledBackground)
        cover.setStyleSheet(f"background-color: {colors.BG};")
        top = self.tabs.tabBar().height()
        cover.setGeometry(0, top, self.tabs.width(), self.tabs.height() - top)
        effect = QGraphicsOpacityEffect(cover)
        cover.setGraphicsEffect(effect)
        cover.show()
        fade = QPropertyAnimation(effect, b"opacity", cover)
        fade.setDuration(220)
        fade.setStartValue(1.0)
        fade.setEndValue(0.0)
        fade.finished.connect(cover.deleteLater)
        fade.start()

    # slides the log away so the graph gets its space back
    def fold_terminal(self, folded):
        self.foldButton.setText("Show" if folded else "Hide")
        self.logSlide.stop()
        self.logSlide.setStartValue(self.log.maximumHeight())
        self.logSlide.setEndValue(0 if folded else LOG_HEIGHT)
        self.log.show()
        self.logSlide.start()

    # which model and method is loaded and how far along it is, taken from the loaded run and not from the settings boxes
    def show_run_status(self):
        run = self.experiment
        if run is None:
            self.runStatus.setText("Loading the model...")
            return
        self.runStatus.setText(f"{run.model_name}, {run.method}, seed {run.seed}, "
                               f"lesson {run.lesson} of {shared.AI.N_LESSONS}")

    # adds a line to the terminal log
    def show_message(self, text):
        self.log.appendPlainText(text)
        # problems only get printed here, so it can't stay folded for them
        if text.startswith(("ERROR", "WARNING")):
            self.foldButton.setChecked(False)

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
        self.show_message(f"Saved to {shared.AI.RESULTS_FILE.name}")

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
        self.hint.hide()
        self.show_message(stats.summaryText(stats.lessonStats(graph.history)))

        self.tour = stats.changedFacts(graph.history)
        lesson = len(graph.history) - 1
        if lesson == 1:
            self.lessonText = "Lesson 1 is learned. Run the next lesson to see what the AI forgets."
        elif self.tour:
            self.lessonText = f"Lesson {lesson} is done and {len(self.tour)} older facts changed. Walk through them to see what it forgot and why."
        else:
            self.lessonText = f"Lesson {lesson} is done. None of the older facts moved more than {stats.tourMin} points."
        self.story = self.lessonText
        self.tourButton.show()
        nodeSystem.selectNode(None)

        self.historySlider.setMaximum(len(graph.history) - 1)
        self.historySlider.setValue(self.historySlider.maximum())
        self.refresh_compare()
        self.show_run_status()

        # nothing left to run after the last lesson
        if result["lesson"] >= shared.AI.N_LESSONS:
            self.runButton.hide()
            self.show_message("Training has finished. Press Start over to go again.")

    # the slider goes in tenths so 10 is normal speed, this updates the label and the animations
    def show_speed(self, value):
        self.speedLabel.setText(f"Animation Speed {value / 10}x")
        nodeSystem.animSpeed = value / 10

    # shows the graph from an earlier lesson when you move the slider
    def show_history(self, value):
        nodeSystem.readHistory(value)
        self.show_history_label()

    # the label also has to follow the slider's range, a new lesson makes the last number grow
    def show_history_label(self, *args):
        self.historyLabel.setText(f"Past lessons {self.historySlider.value()}/{self.historySlider.maximum()}")

    # throws out the current run and loads a fresh model
    def restart_training(self):
        model = self.modelBox.currentText()
        method = self.methodBox.currentText()
        self.experiment = None
        self.show_run_status()
        self.tourButton.setChecked(False)
        self.tourButton.hide()
        self.runButton.show()
        self.log.clear()
        self.searchBox.clear()
        self.story = ""
        self.nodeInfo.setText("")
        nodeSystem.clearGraph()
        stats.showStats(graph.history)
        stats.clearStats()
        self.graphBuilt = False
        self.historySlider.setMaximum(0)
        self.historySlider.setValue(0)
        self.historyLabel.setText("Past lessons 0/0")
        self.show_message(f"Loading {model} ({method}). The first time, the model downloads, "
                          f"so this can take a while...")
        self.start_task(shared.AI.Experiment, self.on_experiment_loaded, model, method, self.seedBox.value())

    # the model finished loading so we can start running lessons
    def on_experiment_loaded(self, experiment):
        self.experiment = experiment
        experiment.progress = self.progress.emit
        self.show_run_status()
        self.show_message(f"Ready on {experiment.device.upper()}: {experiment.model_name}, "
                          f"{experiment.method}, seed {experiment.seed}.")
        self.show_message(shared.AI.METHOD_TIPS[experiment.method])
        self.show_message("Press Teach lesson to teach lesson 1.")
        self.sync_buttons()

    # teaches the next lesson with whatever learning rate and epochs are set
    def run_session(self):
        if self.experiment is None:
            self.show_message("The model isn't loaded yet.")
            return
        self.tourButton.setChecked(False)
        self.tourButton.hide()
        self.show_message(f"Teaching lesson {self.experiment.lesson + 1}...")
        self.runStatus.setText(f"Teaching lesson {self.experiment.lesson + 1}...")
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
        self.runStatus.setText("Something went wrong, the terminal says what")

    # can't press run or restart while something is already running
    def set_busy(self, busy):
        self.busy = busy
        self.sync_buttons()

    # the card under the method box explains the picked method, it hides for a method without one
    def show_method_card(self, method):
        self.methodCard.setText(METHOD_CARDS.get(method, ""))
        self.methodCard.setVisible(method in METHOD_CARDS)

    # each method has its own default, LoRA's is higher because it only trains the small adapter layers
    def pick_learning_rate(self, method):
        self.learningRateBox.setValue(shared.AI.METHOD_LR[method])

    # settings only take effect on a restart, so run stays locked while the boxes differ from the loaded model
    def sync_buttons(self, *args):
        loaded = self.experiment
        stale = loaded is not None and (loaded.model_name, loaded.method, loaded.seed) != (
            self.modelBox.currentText(), self.methodBox.currentText(), self.seedBox.value())
        self.removeModelButton.setVisible(self.modelBox.currentText() not in shared.AI.MODELS)
        self.removeModelButton.setEnabled(not self.busy)
        self.runButton.setEnabled(not self.busy and not stale)
        self.restartButton.setEnabled(not self.busy)
        self.restartButton.setText(f"Restart with {self.methodBox.currentText()}" if stale else "Start over")
        self.runButton.setText("Teach next lesson" if loaded and loaded.lesson else "Teach lesson")
