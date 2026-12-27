from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QHBoxLayout, QListWidget, QListWidgetItem, QTextBrowser, QWidget

import colors
from shared import FONT_HEADING

PAGE_STYLE = f"""
body {{ color: {colors.TEXT}; }}
h2 {{ font-size: {FONT_HEADING + 4}px; font-weight: 300; }}
h3 {{ font-size: {FONT_HEADING}px; margin-bottom: 0; }}
p, li {{ color: {colors.TEXT_SOFT}; }}
"""

PAGES = [
    ("Quick start", """
<h2>Quick start</h2>
<p>You teach a small AI a set of made up facts, a lesson at a time, and watch what it forgets along the way.</p>
<ol>
<li>Wait for the bar at the bottom to stop saying the model is loading. The first time, the model has to download.</li>
<li>Press <b>Teach lesson</b>. Lesson 1 teaches the AI ten new facts, and each fact shows up as a node in the web.</li>
<li>Press <b>Teach next lesson</b>. Lesson 2 teaches ten more, and the AI may lose some of the first ten while it does.</li>
<li>Press <b>Walk through what changed</b> to fly to each older fact that moved and see why.</li>
<li>Open the <b>Stats</b> tab for the numbers, and <b>Compare</b> once you have taught at least two lessons with more than one method.</li>
</ol>
<p>The settings already have sensible values, so you can skip them the first time.</p>
"""),
    ("Why it forgets", """
<h2>Why it forgets</h2>
<p>An AI learns by nudging a lot of numbers a little bit. Every lesson nudges them so the new facts fit.</p>
<p>The same numbers also hold the older facts, so a nudge for something new can overwrite something old. That is called <b>catastrophic forgetting</b>.</p>
<p>The Stats tab counts a fact as forgotten once it drops more than 20 points from its best. In the table, a drop of 20 to 50 points says <b>Fading</b>, and a bigger one says <b>Forgotten</b>.</p>
<h3>How you can see it</h3>
<p>The facts here are invented, so the AI cannot know them from before. Any drop in how sure it is of an older fact is forgetting, and nothing else.</p>
<p>On the web, a node turning red and sinking means the AI has mostly lost that fact. The Stats tab counts how many have gone, and <b>Why?</b> in the walkthrough explains each one.</p>
"""),
    ("The four methods", """
<h2>The four methods</h2>
<p>Each method is a different way of teaching the same lessons. Pick one under <b>Way of learning</b> in the settings, press <b>Start over</b>, and compare how much each one forgets.</p>
<h3>Plain</h3>
<p>Trains on each new lesson and nothing else. Nothing protects the older facts, so this forgets the most. It is the one to measure the others against.</p>
<h3>LoRA</h3>
<p>Leaves the main model alone and trains small add-on layers instead. It is gentler on older facts, but it needs a higher learning rate, which the app sets for you.</p>
<h3>Replay</h3>
<p>Mixes a sample of older facts back into every new lesson, so the AI keeps practicing what it already knew.</p>
<h3>EWC</h3>
<p>After each lesson it marks the numbers that mattered most and makes them hard to change. Older facts are protected, but new ones can be slower to stick.</p>
"""),
    ('Controls', """
<h2>Controls</h2>
<h3>Looking around the web</h3>
<p>Drag with the left mouse button to turn the view. Scroll to zoom in toward the mouse, and scroll back to zoom out. <b>Reset camera</b> goes back to where you started, and <b>Fit whole web</b> zooms out until every fact fits.</p>
<h3>Facts</h3>
<p>Higher nodes are more sure. A line joins facts that share a name, and a stronger line means one fact leans on the other.</p>
<p>Hover a node to read its fact. Click a node to pick it and the facts it connects to, and click it again, or empty space, to put everything back. The <b>Find a fact</b> box lights up every fact that has your word in it.</p>
<h3>Walkthrough</h3>
<p>After a lesson, <b>Walk through what changed</b> flies to each older fact that moved. <b>Next</b> goes to the next fact, <b>Auto</b> keeps going on its own, and <b>Why?</b> shows what pushed the fact out.</p>
<h3>Time</h3>
<p>The <b>Past lessons</b> slider shows the web as it looked after any earlier lesson. <b>Animation Speed</b> makes the movement slower or faster.</p>
"""),
    ('Keyboard shortcuts', """
<h2>Keyboard shortcuts</h2>
<p>These move the camera through the web. Click the graph first so it can hear the keys.</p>
<table cellspacing="0" cellpadding="6">
<tr><td><b>W</b></td><td>Move forward</td></tr>
<tr><td><b>S</b></td><td>Move back</td></tr>
<tr><td><b>A</b></td><td>Move left</td></tr>
<tr><td><b>D</b></td><td>Move right</td></tr>
</table>
<p>The closer you are to a node, the slower you move, so you can get right up to a fact. Pressing a key while <b>Auto</b> is running in the walkthrough stops it, so the two don't fight over the camera.</p>
"""),
    ('Adding your own model', """
<h2>Adding your own model</h2>
<p>You can teach your own model and watch it learn and forget. Open the settings, press <b>Add your own model...</b> and pick one of the two options.</p>
<h3>From a folder</h3>
<p>This is the usual way. The folder needs <b>config.json</b>, the weights (a <b>.safetensors</b> or <b>.bin</b> file) and the tokenizer files, like <b>tokenizer.json</b>. Models downloaded from Hugging Face, or saved with <b>save_pretrained</b>, already look like this. If something is missing, the app says what.</p>
<h3>From a single .safetensors file</h3>
<p>A lone weights file doesn't say what shape the model is, so you also pick which built in model it was built like. The app uses that model's shape and tokenizer and fills in your weights. It only works if your model has exactly the same size and layers as the one you pick.</p>
<h3>What doesn't work</h3>
<p>Quantized models (4-bit, 8-bit, GGUF) and models from Ollama can't be trained, so they can't be used here. Models that need to run their own code to load are refused for safety.</p>
<h3>After you add it</h3>
<p>Your model shows up in the <b>AI model</b> box under the name you gave it and gets picked. Press <b>Start over</b> to load it. Its results show up in Stats and Compare next to the built in models. <b>Remove this model</b> only takes it off the list, and your files stay where they are.</p>
<h3>Size</h3>
<p>Training changes every weight, so a model needs a few times its file size in memory. On a CPU, models much bigger than about a billion weights get very slow. LoRA uses less memory and finds the layers it needs on its own.</p>
"""),
]


class HelpWindow(QWidget):
    def __init__(self, parent):
        super().__init__(parent, Qt.Window)
        self.setObjectName("helpWindow")
        self.setWindowTitle("Help")
        self.resize(760, 520)

        self.titles = QListWidget()
        self.titles.setFixedWidth(200)
        self.text = QTextBrowser()
        self.text.document().setDefaultStyleSheet(PAGE_STYLE)
        for title, html in PAGES:
            item = QListWidgetItem(title)
            item.setSizeHint(QSize(0, 34))
            self.titles.addItem(item)
        self.titles.currentRowChanged.connect(self.show_page)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.titles)
        layout.addWidget(self.text, 1)
        self.titles.setCurrentRow(0)

    # shows the page picked in the list
    def show_page(self, row):
        self.text.setHtml(PAGES[row][1])
