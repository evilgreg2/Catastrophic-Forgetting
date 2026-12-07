import csv

import shared


# the saved run with the most lessons for each method of one model, a later run wins a tie
# each run is {lesson: {fact id: (lesson it was learned in, confidence in %)}}
def loadRuns(model):
    path = shared.AI.RESULTS_FILE
    if not path.exists():
        return {}
    runs = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["model"] != model:
                continue
            run = runs.setdefault((row["method"], row["run_id"]), {})
            facts = run.setdefault(int(row["lesson"]), {})
            facts[int(row["fact_id"])] = (int(row["learned_in_lesson"]), float(row["confidence"]) * 100)
    best = {}
    for (method, runId), lessons in sorted(runs.items(), key=lambda item: item[0][1]):
        if method not in best or len(lessons) >= len(best[method]):
            best[method] = lessons
    return best
