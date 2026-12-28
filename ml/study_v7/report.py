import csv
import json
from math import sqrt
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
fit = json.loads((ROOT / "model.metrics.json").read_text())
epochs = fit["epochs"]
steps = [item["epoch"] for item in epochs]
best = min(epochs, key=lambda item: item["validation"]["loss"])
fig, ax = plt.subplots(figsize=(7.2, 4.2), layout="constrained")
ax.plot(steps, [e["train"]["loss"] for e in epochs], label="Training evaluation", color="#26746c")
ax.plot(steps, [e["validation"]["loss"] for e in epochs], label="Validation", color="#be5537")
ax.plot(steps, [e["optimization_loss"] for e in epochs], label="Weighted training objective",
        color="#5c5b79", linestyle="--", alpha=.8)
ax.scatter(best["epoch"], best["validation"]["loss"], color="#be5537", zorder=3)
ax.set(xlabel="Epoch", ylabel="Binary cross-entropy", title="DentalGuard synthetic-image experiment")
ax.grid(alpha=.2)
ax.legend(frameon=False)
for ext in ("png", "pdf"):
    fig.savefig(ROOT / f"loss.{ext}", dpi=250)

def interval(k, n):
    if not n:
        return "NA"
    z = 1.959964
    f = k / n
    denom = 1 + z * z / n
    center = (f + z * z / (2 * n)) / denom
    half = z * sqrt(f * (1 - f) / n + z * z / (4 * n * n)) / denom
    return f"{k}/{n} ({max(0,center-half):.1%}–{min(1,center+half):.1%})"

def export(test, output):
    rows = []
    for label, m in test["metrics"].items():
        tp, fp, tn, fn = (m[k] for k in ("tp", "fp", "tn", "fn"))
        gated = test["gated_signs"].get(label, {})
        rows.append([label, tp, fp, tn, fn, interval(tp, tp + fn), interval(tn, tn + fp),
                     gated.get("reported_positives", ""), gated.get("reported_false_positives", "")])

    with (ROOT / output).open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["label", "TP", "FP", "TN", "FN", "sensitivity (95% Wilson CI)",
                    "specificity (95% Wilson CI)", "gated TP", "gated FP"])
        w.writerows(rows)
    print(output, "test BCE:", test["loss"])
    for row in rows:
        print(row)

for e in (epochs[0], best, epochs[-1]):
    print(e["epoch"], e["optimization_loss"], e["train"]["loss"], e["validation"]["loss"])
export(json.loads((ROOT / "test.json").read_text()), "test_metrics.csv")
best_test = ROOT / "best_val.test.json"
if not best_test.exists():
    best_test = ROOT.parent / "demo_app" / "evaluation.json"
export(json.loads(best_test.read_text()), "best_val.test_metrics.csv")
