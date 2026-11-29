from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

summary = None


# the page that explains what the AI learned and forgot
def makeStatsTab():
    global summary
    summary = QLabel("Run a session to see what the AI learned and forgot.")
    summary.setWordWrap(True)

    tab = QWidget()
    layout = QVBoxLayout(tab)
    layout.addWidget(summary)
    layout.addStretch()
    return tab
