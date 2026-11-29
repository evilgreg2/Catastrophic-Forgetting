from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

import graph

forgetDrop = 20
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


# works out how sure the AI is of new and old facts after each lesson and which old facts dropped a lot
def lessonStats(history):
    stats = []
    for k in range(1, len(history)):
        now = history[k]["nodes"]
        before = history[k - 1]["nodes"]
        new, old, oldBefore, dropped = [], [], [], []
        for name, data in now.items():
            if not data["taught"]:
                continue
            if graph.factInfo[name]["lesson"] == k:
                new.append(data["confidence"])
                continue
            old.append(data["confidence"])
            oldBefore.append(before[name]["confidence"])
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
        })
    return stats
