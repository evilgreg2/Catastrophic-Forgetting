import os
import sys

from PySide6.QtWidgets import QApplication

import shared
from startScreen import StartWindow


if __name__ == "__main__":
    app = QApplication(sys.argv)
    shared.useFont()
    app.setWindowIcon(shared.appIcon())
    window = StartWindow()
    window.show()
    code = app.exec()
    # worker threads can't be cancelled and Qt aborts if it destroys one that's running
    os._exit(code)
