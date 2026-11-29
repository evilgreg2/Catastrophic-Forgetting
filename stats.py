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


# one plain paragraph about the latest lesson
def summaryText(stats):
    if not stats:
        return "Run a session to see what the AI learned and forgot."
    s = stats[-1]
    text = f"Lesson {s['lesson']}: learned {s['newCount']} new facts and is {s['new']:.0f}% sure of them on average."
    if s["old"] is None:
        return text + " There are no older facts to forget yet."
    text += f" The older facts went from {s['oldBefore']:.0f}% to {s['old']:.0f}% sure."
    if not s["dropped"]:
        return text + f" None of them dropped by more than {forgetDrop} points."
    drop, name = s["dropped"][0]
    return text + f" {len(s['dropped'])} dropped by more than {forgetDrop} points. The biggest was \"{graph.factInfo[name]['text']}\" which fell {drop:.0f} points."
