from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QListWidget, QTextBrowser, QWidget

PAGES = []


class HelpWindow(QWidget):
    def __init__(self, parent):
        super().__init__(parent, Qt.Window)
        self.setObjectName("helpWindow")
        self.setWindowTitle("Help")
        self.resize(760, 520)

        self.titles = QListWidget()
        self.titles.setFixedWidth(200)
        self.text = QTextBrowser()
        for title, html in PAGES:
            self.titles.addItem(title)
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
